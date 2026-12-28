"""Compares MP2 with FFmpeg's decoder. FFmpeg's encoder makes only a part of what the standard allows, so most files here are made up bit by bit:
every rate, all four kinds of channels, joint stereo from each band on, checksums, and every way to write a sample.

    python3 mp2_test.py DECODE        DECODE is a build of `korotkoff.examples.decode.main`"""
import array, math, os, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
DECODE = os.path.abspath(sys.argv[1]); T = tempfile.TemporaryDirectory(prefix="mp2-"); D = T.name
K1 = [0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384]; K2 = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160]
# The standard's tables B.2a to d, and B.1 of 13818-3: for each band, the steps that each choice stands for.
full = [2 ** i - 1 for i in range(2, 17)]
A0 = [0, 3, 7, 15, 31, 63, 127, 255, 511, 1023, 2047, 4095, 8191, 16383, 32767, 65535]; A1 = [0, 3, 5, 7, 9, 15, 31, 63, 127, 255, 511, 1023, 2047, 4095, 8191, 65535]
A2 = [0, 3, 5, 7, 9, 15, 31, 65535]; A3 = [0, 3, 5, 65535]; C = [0, 3, 5, 9, 15, 31, 63, 127, 255, 511, 1023, 2047, 4095, 8191, 16383, 32767]
L = [0, 3, 5, 7, 9, 15, 31, 63, 127, 255, 511, 1023, 2047, 4095, 8191, 16383]
HIGH = [A0] * 3 + [A1] * 8 + [A2] * 12 + [A3] * 7; LOW = [C] * 2 + [C[:8]] * 10; HALF = [L] * 4 + [C[:8]] * 7 + [C[:4]] * 19
def plan(v1, rate, each):
    if not v1: return HALF
    if each <= 48: return LOW if rate == 32000 else LOW[:8]
    if each <= 80 or rate == 48000: return HIGH[:27]
    return HIGH
def crc(bits):
    c = 0xffff
    for b in bits: c = (c << 1 ^ (0x8005 if (c >> 15) ^ b else 0)) & 0xffff
    return c
def frame(R, v1, rate, k, mode, ext, check, pad):
    n = 1 if mode == 3 else 2; kbps = (K1 if v1 else K2)[k]; size = 144000 * kbps // rate + pad; P = plan(v1, rate, kbps // n); top = len(P)
    bound = min(ext * 4 + 4, top) if mode == 1 else top; out = []
    def put(v, w): out.extend(v >> (w - 1 - i) & 1 for i in range(w))
    put(0xfff, 12); put(v1, 1); put(2, 2); put(0 if check else 1, 1); put(k, 4); put([44100, 48000, 32000].index(rate * (1 if v1 else 2)), 2); put(pad, 1); put(0, 1); put(mode, 2); put(ext, 2); put(0, 4)
    left = size * 8 - 32 - 16 * check - sum(int(math.log2(len(P[b]))) * (n if b < bound else 1) for b in range(top))
    ways = [[0] * top for _ in range(n)]; who = [[0] * top for _ in range(n)]
    for b in R.sample(range(top), top):
        for c in range(n if b < bound else 1):
            i = R.randrange(len(P[b])); s = P[b][i]; both = n if b >= bound else 1
            if not s: continue
            w = {3: 5, 5: 7, 9: 10}.get(s) or 3 * s.bit_length(); f = [R.randrange(4) for _ in range(both)]; need = 12 * w + sum(2 + 6 * (3, 2, 1, 2)[x] for x in f)
            if need > left: continue
            left -= need
            for j in range(both): ways[c + j][b] = i; who[c + j][b] = f[j]
    for b in range(top):
        for c in range(n if b < bound else 1): put(ways[c][b], int(math.log2(len(P[b]))))
    for b in range(top):
        for c in range(n):
            if ways[c][b]: put(who[c][b], 2)
    if check: sum_ = crc(out[16:]); out[32:32] = [sum_ >> (15 - i) & 1 for i in range(16)]
    for b in range(top):
        for c in range(n):
            if ways[c][b]:
                for _ in range((3, 2, 1, 2)[who[c][b]]): put(R.randrange(14, 63), 6)
    for g in range(12):
        for b in range(top):
            for c in range(n if b < bound else 1):
                s = P[b][ways[c][b]]
                if not s: continue
                v = [R.randrange(s) for _ in range(3)]
                if s in (3, 5, 9): put(v[0] + v[1] * s + v[2] * s * s, {3: 5, 5: 7, 9: 10}[s])
                else: [put(x, s.bit_length()) for x in v]
    out += [0] * (size * 8 - len(out)); assert len(out) == size * 8
    return int("".join(map(str, out)), 2).to_bytes(size, "big")
def made():
    for v1, rates, K in ((1, (32000, 44100, 48000), K1), (0, (16000, 22050, 24000), K2)):
        for rate in rates:
            for k in range(1, 15):
                for mode in (0, 1, 2, 3):
                    # What MPEG-1 forbids.
                    if v1 and (K[k] > 192 if mode == 3 else K[k] in (32, 48, 56, 80)): continue
                    yield f"{rate}-{K[k]}-{('stereo', 'joint', 'dual', 'mono')[mode]}", v1, rate, k, mode
def sound(cmd): return subprocess.run(cmd, capture_output=True)
def ours(f):
    w = f + ".wav"; r = sound([DECODE, f, w])
    if r.returncode: return None, r.stderr.decode()
    a = array.array("f", open(w, "rb").read()[44:]); os.remove(w); return a, r.stdout.decode()
def theirs(f): r = sound(["ffmpeg", "-v", "error", "-flags2", "+skip_manual", "-err_detect", "crccheck", "-c:a", "mp2float", "-i", f, "-f", "f32le", "-"]); return array.array("f", r.stdout), r.stderr.decode()
def compare(f):
    (a, said), (b, trouble) = ours(f), theirs(f)
    if a is None or not a or trouble or len(a) != len(b): return False, f"{said.strip()} {trouble[:200]} {len(a or [])} and {len(b)} samples"
    e = max(abs(x - y) for x, y in zip(a, b)); loud = max(map(abs, b))
    return loud > 0.01 and e < 2e-5 * max(1, loud) and " 0 damaged" in said and said.startswith("MP2"), f"at most {e:.7f} apart, {loud:.2f} loud"
def one(c):
    name, v1, rate, k, mode = c; R = random.Random(name); f = f"{D}/{name}.mp2"
    open(f, "wb").write(b"".join(frame(R, v1, rate, k, mode, i % 4, i // 4 % 2, R.randrange(2)) for i in range(16))); return name, *compare(f)
def usual(c):
    ch, rate, kb = c; f = f"{D}/ff-{ch}-{rate}-{kb}.mp2"
    sound(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc=exprs={'|'.join(f'0.4*sin({900 + 800 * i}*t*t)+0.1*(random({i})-0.5)' for i in range(ch))}:s={rate}:d=3", "-c:a", "mp2", "-b:a", f"{kb}k", f]); return os.path.basename(f), *compare(f)
def hurt(seed):
    R = random.Random(seed); src = f"{D}/ff-2-48000-192.mp2"; d = bytearray(open(src, "rb").read()); f = f"{D}/hurt{seed}.mp2"
    for _ in range(40): d[R.randrange(3000, len(d))] = R.randrange(256)
    if seed % 3 == 0: del d[20000:20000 + R.randrange(1, 900)]
    if seed % 3 == 1: d = d[:len(d) - R.randrange(1, 570)]
    open(f, "wb").write(d); a, said = ours(f); return f"damaged {seed}", a is not None and 0 < len(a) and max(map(abs, a)) <= 4 and all(x == x for x in a), said.strip()
bad = []; worst = 0
with ThreadPoolExecutor(8) as p:
    sets = [("made up", one, list(made())), ("by FFmpeg", usual, [(c, r, k) for r, ks in ((48000, (64, 128, 192, 384)), (44100, (128, 192, 256)), (32000, (64, 192)), (24000, (64, 160)), (22050, (64,)), (16000, (64,))) for c in (1, 2) for k in ks if not (c == 1 and k > 192)]), ("damaged", hurt, range(60))]
    for what, how, cases in sets:
        got = list(p.map(how, cases)); no = [g for g in got if not g[1]]; bad += no
        for g in no[:12]: print("BAD ", g[0], g[2])
        print("ok  " if not no else "BAD ", f"{len(got) - len(no)} of {len(got)} {what}")
        if what == "made up": print("     such as", got[7][0] + ":", got[7][2])
print("FAIL" if bad else "PASS"); sys.exit(bool(bad))
