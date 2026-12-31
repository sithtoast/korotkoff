"""Sends all kinds of sound through FLAC and back, with the official `flac` and FFmpeg on the other side. usage: flac_test.py ENCODE DECODE
They come from `blood build korotkoff.examples.encode.main -o ENCODE` and the same for `decode`. It needs flac 1.4 or later, and ffmpeg.
`flac` only takes 8, 16, 24 and 32 bits. The others are in src/flac_encoder_tests.blood."""
import concurrent.futures, os, random, shutil, subprocess, sys, tempfile
ENCODE, DECODE = map(os.path.abspath, sys.argv[1:3]); D = tempfile.mkdtemp()
def sounds(bits, ch, n):
    """Whole numbers, with the channels in turn."""
    r = random.Random(bits * 100 + ch); top = 2 ** (bits - 1) - 1; low = -top - 1
    def walk(step):
        v = [0] * ch; out = []
        for i in range(n):
            s = r.gauss(0, step)
            for c in range(ch): v[c] = max(low, min(top, int(v[c] * 0.98 + s + r.gauss(0, step / 8)))); out.append(v[c])
        return out
    yield "silence", [0] * (n * ch)
    yield "one value", [low] * (n * ch)
    yield "noise", [r.randint(low, top) for _ in range(n * ch)]
    yield "loudest", [r.choice((low, top)) for _ in range(n * ch)]
    yield "against each other", [(top if (i // 50 + c) % 2 else low) for i in range(n) for c in range(ch)]
    yield "music", walk(top / 30)
    yield "quiet", walk(max(top / 3000, 0.6))
    yield "clicks", [(top if i % 3001 == 7 else 0) for i in range(n) for _ in range(ch)]
    yield "empty low bits", [x >> 3 << 3 for x in walk(top / 30)]
    yield "falls silent", walk(top / 30)[:n * ch // 2] + [0] * (n * ch - n * ch // 2)
def run(*a, **k): return subprocess.run([str(x) for x in a], capture_output=True, **k)
def pack(x, bits): w = (bits + 7) // 8; return b"".join(v.to_bytes(w, "little", signed=True) for v in x)
def one(job):
    rate, ch, bits, n = job; bad = []; f = f"{D}/{rate}-{ch}-{bits}-{n}"
    for name, x in sounds(bits, ch, n):
        raw = pack(x, bits); open(f + ".raw", "wb").write(raw); form = ["--force-raw-format", "--endian=little", "--sign=signed"]
        # The official encoder makes a file, this one reads it and writes another, and the official decoder reads that.
        o = run("flac", "-s", "-f", "--lax", *form, f"--channels={ch}", f"--bps={bits}", f"--sample-rate={rate}", f + ".raw", "-o", f + ".1.flac")
        if o.returncode: bad.append(f"{name}: flac {o.stderr[:200]}"); continue
        o = run(ENCODE, f + ".1.flac", f + ".2.flac")
        if o.returncode: bad.append(f"{name}: {o.stderr[:200]}"); continue
        o = run("flac", "-t", "-s", "-w", f + ".2.flac")
        if o.returncode or o.stderr: bad.append(f"{name}: flac -t says {o.stderr[:200]}")
        o = run("flac", "-d", "-s", "-f", *form, f + ".2.flac", "-o", f + ".out")
        if o.returncode or open(f + ".out", "rb").read() != raw: bad.append(f"{name}: comes back different, {o.stderr[:200]}")
        # This decoder, of both files.
        want = raw
        if bits == 8: want = bytes(b ^ 128 for b in want)
        for k in "12":
            o = run(DECODE, f"{f}.{k}.flac", f + ".wav"); w = open(f + ".wav", "rb").read()[44:][:len(want)] if not o.returncode else b""
            if w != want or b" 0 damaged, its sum (MD5) fits" not in o.stdout: bad.append(f"{name}: decoded from file {k} it's different, {o.stdout} {o.stderr[:200]}")
        if bits in (16, 24, 32):
            o = run("ffmpeg", "-v", "warning", "-xerror", "-i", f + ".2.flac", "-f", f"s{bits}le", "-c:a", f"pcm_s{bits}le", "-")
            if o.stdout != raw: bad.append(f"{name}: FFmpeg {o.stderr[:200]}")
        a, b = (os.path.getsize(f"{f}.{k}.flac") for k in "12")
        # Up to 32 bits, the difference of two channels isn't used, and the start has some room.
        if n > 50000 and bits < 32 and b > a * 1.02 + 9000: bad.append(f"{name}: {b} bytes, and {a} from the official encoder")
        if name == "music" and n > 20000:
            at = n * 2 // 3 + 11; o = run("flac", "-d", "-s", "-f", *form, f"--skip={at}", f + ".2.flac", "-o", f + ".out"); w = (bits + 7) // 8
            if open(f + ".out", "rb").read() != raw[at * ch * w:]: bad.append("jumping lands elsewhere")
    for e in (".raw", ".1.flac", ".2.flac", ".out", ".wav"):
        if os.path.exists(f + e): os.remove(f + e)
    return job, bad
jobs = [(44100, 2, b, 9000) for b in (8, 16, 24, 32)] + [(48000, c, b, 5000) for c in range(1, 9) for b in (16, 24, 32)] \
    + [(44100, c, 16, n) for c in (1, 2) for n in (1, 2, 3, 4, 5, 12, 13, 15, 16, 17, 24, 25, 26, 64, 255, 256, 257, 4095, 4096, 4097, 8192)] \
    + [(r, 2, 16, 6000) for r in (8000, 11025, 22050, 32000, 37800, 48000, 50001, 88200, 96000, 100010, 176400, 192000, 352800, 384000)] \
    + [(44100, 2, 16, 60000), (8000, 1, 24, 200000), (96000, 2, 24, 60000), (192000, 6, 32, 20001)]; wrong = 0
with concurrent.futures.ThreadPoolExecutor(8) as p:
    for (rate, ch, bits, n), bad in p.map(one, jobs):
        wrong += bool(bad)
        if bad or "-v" in sys.argv: print(("BAD " if bad else "ok  ") + f"{rate} Hz, {ch} channels, {bits} bits, {n} samples", *bad, sep="\n       ")
shutil.rmtree(D); print("PASS" if not wrong else f"FAIL: {wrong} of {len(jobs)}"); sys.exit(wrong > 0)
