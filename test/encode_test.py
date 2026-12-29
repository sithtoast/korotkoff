"""Encodes all kinds of sound to AAC, and has FFmpeg's decoder (and on a Mac, Apple's) decode it. usage: encode_test.py ENCODE
ENCODE comes from `blood build korotkoff.examples.encode.main -o ENCODE`. It needs ffmpeg."""
import array, concurrent.futures, math, os, random, shutil, subprocess, sys, tempfile, wave
ENCODE = os.path.abspath(sys.argv[1]); D = tempfile.mkdtemp(); RATES = [96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350]
def sounds(rate, n):
    """Two channels of each, from -1 to 1."""
    r = random.Random(5); t = [i / rate for i in range(n)]; w = 2 * math.pi
    yield "silence", [0.0] * n, [0.0] * n
    yield "tones", [0.4 * math.sin(w * 440 * x) for x in t], [0.3 * math.sin(w * 330 * x) + 0.1 * math.sin(w * 2500 * x) for x in t]
    yield "noise", [r.uniform(-0.5, 0.5) for _ in t], [r.uniform(-0.5, 0.5) for _ in t]
    yield "loudest", [r.choice((-1.0, 1.0)) for _ in t], [r.choice((-1.0, 1.0)) for _ in t]
    yield "square", [1.0 if math.sin(w * 100 * x) > 0 else -1.0 for x in t], [-1.0 if math.sin(w * 100 * x) > 0 else 1.0 for x in t]
    yield "clicks", [1.0 if i % 3001 == 7 else 0.0 for i in range(n)], [-1.0 if i % 1777 == 9 else 0.0 for i in range(n)]
    yield "one side", [0.8 * math.sin(w * 700 * x * (1 + x)) for x in t], [0.0] * n
    yield "in and out", [(0.9 if int(x * 7) % 2 else 1e-4) * r.uniform(-1, 1) for x in t], [(0.9 if int(x * 5) % 2 else 0) * math.sin(w * 1000 * x) for x in t]
    yield "barely there", [r.choice((0, 0, 1 / 32768)) for _ in t], [r.choice((0, 0, 1 / 32768)) for _ in t]
def ff(*a): return subprocess.run(["ffmpeg", "-v", "warning", "-y", *map(str, a)], capture_output=True)
def one(job):
    rate, ch, bits = job; bad = []; n = int(rate * 1.1) + 5; f = f"{D}/{rate}-{ch}-{bits}"
    for name, a, b in sounds(rate, n):
        with wave.open(f + ".wav", "wb") as w:
            w.setnchannels(ch); w.setsampwidth(2); w.setframerate(rate); x = [int(max(-32768, min(32767, round(s * 32768)))) for p in zip(a, b) for s in p[:ch]]; w.writeframes(array.array("h", x).tobytes())
        e = subprocess.run([ENCODE, f + ".wav", f + ".aac", str(bits)], capture_output=True, text=True)
        if e.returncode: bad.append(f"{name}: {e.stderr[:300]}"); continue
        d = open(f + ".aac", "rb").read(); i = 0; sizes = []
        while i < len(d): k = (d[i + 3] & 3) << 11 | d[i + 4] << 3 | d[i + 5] >> 5; sizes.append(k - 7); i += k
        if len(sizes) != -(-n // 1024) + 1: bad.append(f"{name}: {len(sizes)} packets for {n} samples")
        if max(sizes) > 768 * ch: bad.append(f"{name}: a packet with {max(sizes)} bytes")
        # Never more bits than asked for, apart from what a decoder has room for.
        want = min(max(bits * 1024 / rate, 400), 6144 * ch)
        if sum(sizes) * 8 > want * len(sizes) + 6144 * ch: bad.append(f"{name}: {sum(sizes) * 8 / len(sizes):.0f} bits a packet, not {want:.0f}")
        o = ff("-xerror", "-err_detect", "explode", "-i", f + ".aac", "-f", "f32le", "-"); y = array.array("f", o.stdout)
        said = [l for l in o.stderr.decode().splitlines() if "Estimating duration" not in l]
        if said or len(y) != len(sizes) * 1024 * ch: bad.append(f"{name}: FFmpeg {len(y)} {said[:2]}"); continue
        if shutil.which("afconvert") and rate <= 48000 and rate >= 8000:
            o = subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEF32", f + ".aac", f + ".out.wav"], capture_output=True)
            if o.returncode: bad.append(f"{name}: Apple {o.stderr[:200]}")
        # The noise is well below the sound where there are enough bits for that. Only the lower tones can be compared.
        if name in ("tones", "square", "one side") and bits / ch >= 1.2 * rate:
            y = y[1024 * ch:]; err = sum((x[i] / 32768 - y[i]) ** 2 for i in range(n * ch)); size = sum((v / 32768) ** 2 for v in x); db = 10 * math.log10(size / max(err, 1e-12))
            if db < (15 if name == "square" else 25): bad.append(f"{name}: only {db:.1f} dB above its noise")
    for e in (".wav", ".aac", ".out.wav"):
        if os.path.exists(f + e): os.remove(f + e)
    return job, bad
jobs = [(r, c, b) for r in RATES for c in (1, 2) for b in (r * c * 4 // 3, r * c * 5 // 2)] + [(48000, 2, 8000), (48000, 2, 1000000), (48000, 2, 64000), (48000, 1, 32000)]; wrong = 0
with concurrent.futures.ThreadPoolExecutor(6) as p:
    for (rate, ch, bits), bad in p.map(one, jobs):
        wrong += bool(bad)
        if bad or "-v" in sys.argv: print(("BAD " if bad else "ok  ") + f"{rate} Hz, {ch} channels, {bits} bits/s", *bad, sep="\n       ")
shutil.rmtree(D); print("PASS" if not wrong else f"FAIL: {wrong} of {len(jobs)}"); sys.exit(wrong > 0)
