"""Reads and changes tags in files of FFmpeg's and of its own making, and has FFmpeg and metaflac read them. usage: tags_test.py TAGS ENCODE
They come from `blood build korotkoff.examples.tags.main -o TAGS` and the same for `encode`. It needs ffmpeg with libmp3lame and libopus, and flac."""
import concurrent.futures, json, os, shutil, struct, subprocess, sys, tempfile
TAGS, ENCODE = map(os.path.abspath, sys.argv[1:3]); D = tempfile.mkdtemp()
def run(*a): return subprocess.run([str(x) for x in a], capture_output=True)
def ok(*a):
    o = run(*a); assert o.returncode == 0, (a[:3], o.stderr[-300:]); return o.stdout
def show(f): return ok(TAGS, f).decode().splitlines()
def probe(f):
    j = json.loads(ok("ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", f)); t = dict(j["format"].get("tags", {}))
    for s in j["streams"]:
        if s["codec_type"] == "audio": t.update(s.get("tags", {}))
    return {k.lower(): v for k, v in t.items()}, [s for s in j["streams"] if s["codec_type"] == "video"]
def sound(f): return ok("ffmpeg", "-v", "error", "-xerror", "-i", f, "-map", "0:a", "-f", "md5", "-")
PNG = f"{D}/cover.png"; BIG = f"{D}/big.png"
ok("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=64x64", "-frames:v", "1", PNG); ok("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "nullsrc=s=400x400,geq=random(1)*255:128:128", "-frames:v", "1", BIG)
SOUND = ["-f", "lavfi", "-i", "anoisesrc=d=3:r=48000:a=0.2,aformat=channel_layouts=stereo"]
SAID = {"title": "Ein Stück – 曲", "artist": "Somebody", "album": "An Album", "date": "2001", "genre": "Jazz", "track": "3/12"}
KINDS = {"flac": ["-c:a", "flac"], "opus": ["-c:a", "libopus"], "ogg": ["-c:a", "vorbis", "-strict", "-2"], "wav": ["-c:a", "pcm_s16le"], "mp2": ["-c:a", "mp2"],
         "3.mp3": ["-c:a", "libmp3lame", "-id3v2_version", "3", "-write_id3v1", "1"], "4.mp3": ["-c:a", "libmp3lame", "-id3v2_version", "4"]}
def kind(name):
    f = f"{D}/a.{name}"; g = f"{D}/b.{name}"; h = f"{D}/c.{name}"
    ok("ffmpeg", "-v", "error", *SOUND, *[x for k, v in SAID.items() for x in ("-metadata", f"{k}={v}")], *KINDS[name], f)
    if name == "mp2":  # FFmpeg writes no tags into these.
        assert show(f) == []; ok(TAGS, f, h, *[f"{k}={v}" for k, v in {**SAID, "track": ""}.items()], "TRACKNUMBER=3", "TRACKTOTAL=12"); os.replace(h, f)
    t = show(f)
    for x in ("TITLE=Ein Stück – 曲", "ARTIST=Somebody", "ALBUM=An Album", "DATE=2001", "GENRE=Jazz"): assert x in t, (x, t)
    # FFmpeg calls it TRACK in Vorbis comments.
    assert ("TRACKNUMBER=3" in t and "TRACKTOTAL=12" in t) or "TRACK=3/12" in t or name == "wav" and any(x.startswith("TRACKNUMBER=3") for x in t), t
    new = ["title=Neu ü", "TRACKNUMBER=4", "TRACKTOTAL=9", "TRACK=", "ALBUMARTIST=All of Them", "COMMENT=two\nlines", "MY OWN=x=y", "REPLAYGAIN_TRACK_GAIN=-7.03 dB", f"cover={BIG}"]
    ok(TAGS, f, g, *new); t = show(g); big = os.path.getsize(BIG)
    for x in ("TITLE=Neu ü", "ARTIST=Somebody", "TRACKNUMBER=4", "TRACKTOTAL=9", "ALBUMARTIST=All of Them", "MY OWN=x=y", "REPLAYGAIN_TRACK_GAIN=-7.03 dB", "COMMENT=two", "lines", f"picture 3: image/png, {big} bytes "): assert x in t, (x, t)
    assert sound(f) == sound(g), "it sounds different"
    p, pics = probe(g); assert p["title"] == "Neu ü" and p["artist"] == "Somebody" and p.get("comment") == "two\nlines", p
    assert p.get("album_artist", p.get("albumartist")) == "All of Them" and p.get("my own") == "x=y", p
    assert p["track"] in ("4/9", "4"), p
    if name != "wav": assert len(pics) == 1 and pics[0]["width"] == 400, pics
    if name == "opus": assert p["r128_track_gain"] == "-3080" and "replaygain_track_gain" not in p, p
    if name == "flac":
        ok("flac", "-t", "-s", "-w", g); assert "TITLE=Neu ü" in ok("metaflac", "--no-utf8-convert", "--export-tags-to=-", g).decode(); ok("metaflac", "--export-picture-to=" + D + "/out.png", g)
        assert open(D + "/out.png", "rb").read() == open(BIG, "rb").read(), "another picture"
    # The same again changes nothing, and what's taken out is gone.
    ok(TAGS, g, h); assert open(g, "rb").read() == open(h, "rb").read(), "it isn't the same the second time"
    ok(TAGS, g, h, "cover=", *[x.split("=")[0] + "=" for x in t if "=" in x]); assert show(h) == [] and sound(h) == sound(f), show(h)
    assert os.path.getsize(h) <= os.path.getsize(f) + 8300
def joined():
    # Two files end to end: the tags of the first change, and all is still there.
    f = f"{D}/j.opus"; g = f"{D}/k.opus"; a = []
    for n in "12": ok("ffmpeg", "-v", "error", *SOUND, "-metadata", "title=" + n, "-c:a", "libopus", f"{D}/j{n}.opus"); a.append(open(f"{D}/j{n}.opus", "rb").read())
    open(f, "wb").write(a[0] + a[1]); assert show(f)[0:9].count("TITLE=1") == 1; ok(TAGS, f, g, "title=one", f"cover={BIG}")
    d = open(g, "rb").read(); assert d.endswith(a[1]) and "TITLE=one" in show(g)
    # FFmpeg itself has trouble with the times in joined files, so this decoder compares them.
    for x in (f, g): ok(ENCODE, x, x + ".flac"); ok("flac", "-t", "-s", x + ".flac")
    assert sound(f + ".flac") == sound(g + ".flac")
def frame(n, body, v=4, flags=0): return n + (bytes((len(body) >> s & 127) for s in (21, 14, 7, 0)) if v == 4 else struct.pack(">I", len(body))) + struct.pack(">H", flags) + body
def tag(v, frames, flags=0): n = len(frames); return b"ID3" + bytes((v, 0, flags)) + bytes((n >> s & 127) for s in (21, 14, 7, 0)) + frames
def by_hand():
    ok("ffmpeg", "-v", "error", *SOUND, "-c:a", "libmp3lame", "-id3v2_version", "0", "-write_xing", "0", f"{D}/bare.mp3"); bare = open(f"{D}/bare.mp3", "rb").read()
    def put(x, end=b""): open(f"{D}/h.mp3", "wb").write(x + bare + end); return show(f"{D}/h.mp3")
    le = lambda s: b"\xff\xfe" + s.encode("utf-16-le"); be = lambda s: b"\xfe\xff" + s.encode("utf-16-be"); png = open(PNG, "rb").read()
    # Version 2.3: both ways to write UTF-16, a genre's number, the day apart, a comment of a program's own, a frame nobody knows.
    x = frame(b"TIT2", b"\1" + le("Tëst 𝄞") + b"\0\0", 3) + frame(b"TPE1", b"\1" + be("Wer"), 3) + frame(b"TCON", b"\0(17)", 3) + frame(b"TYER", b"\x001999", 3) + frame(b"TDAT", b"\x002403", 3) \
        + frame(b"COMM", b"\0engiTunNORM\0 0000", 3) + frame(b"COMM", b"\1eng" + le("") + b"\0\0" + le("Hallo"), 3) + frame(b"PRIV", b"me\0\1\2\3", 3) + frame(b"TXXX", b"\0MusicBrainz Album Id\0abc", 3) + frame(b"APIC", b"\1image/jpg\0\3" + le("vorn") + b"\0\0" + png, 3)
    t = put(tag(3, x + b"\0" * 500)); assert t == ["TITLE=Tëst 𝄞", "ARTIST=Wer", "GENRE=Rock", "COMMENT=Hallo", "MUSICBRAINZ_ALBUMID=abc", "DATE=1999-03-24", f"picture 3: image/jpeg, {len(png)} bytes vorn"], t
    ok(TAGS, f"{D}/h.mp3", f"{D}/i.mp3", "title=x"); d = open(f"{D}/i.mp3", "rb").read(); assert d.endswith(bare) and b"PRIV\0\0\0\6\0\0me\0\1\2\3" in d and b"iTunNORM" in d and b"MusicBrainz Album Id\0abc" in d and show(f"{D}/i.mp3")[1:] == t[1:]
    p, _ = probe(f"{D}/i.mp3"); assert p["title"] == "x" and p["genre"] == "Rock" and p["date"] == "1999-03-24", p
    # The whole tag with zeros put after each 0xff, and version 2.2.
    y = x.replace(b"\xff\0", b"\xff\0\0").replace(b"\xff\xfe", b"\xff\0\xfe"); assert put(tag(3, y, 128))[:2] == t[:2]
    old = lambda n, b: n + struct.pack(">I", len(b))[1:] + b; t = put(tag(2, old(b"TT2", b"\0Alt") + old(b"TRK", b"\x007/8") + old(b"PIC", b"\0PNG\3\0" + png))); assert t == ["TITLE=Alt", "TRACKNUMBER=7", "TRACKTOTAL=8", f"picture 3: image/png, {len(png)} bytes "], t
    # Version 2.4: several values, a frame that says how long it is, and one with plain sizes as some programs wrote.
    t = put(tag(4, frame(b"TPE1", b"\3A\0B") + frame(b"TIT2", struct.pack(">I", 4) + b"\3abc", 4, 1))); assert t == ["ARTIST=A", "ARTIST=B", "TITLE=abc"], t
    ok(TAGS, f"{D}/h.mp3", f"{D}/i.mp3"); assert show(f"{D}/i.mp3") == t
    t = put(tag(4, b"TIT2" + struct.pack(">I", 201) + b"\0\0\3" + b"z" * 200 + frame(b"TPE1", b"\3A"))); assert t == ["TITLE=" + "z" * 200, "ARTIST=A"], t
    # The old kind at the end. A newer one counts more, and writing leaves the old one out.
    v1 = b"TAG" + b"Old".ljust(30, b"\0") + b"Who".ljust(30, b" ") + b"".ljust(30, b"\0") + b"1987" + b"note".ljust(28, b"\0") + b"\0\5" + bytes([8]); assert len(v1) == 128
    t = put(tag(4, frame(b"TIT2", b"\3New")), v1); assert t == ["TITLE=New", "ARTIST=Who", "DATE=1987", "COMMENT=note", "TRACKNUMBER=5", "GENRE=Jazz"], t
    ok(TAGS, f"{D}/h.mp3", f"{D}/i.mp3"); d = open(f"{D}/i.mp3", "rb").read(); assert d.endswith(bare) and show(f"{D}/i.mp3") == t
    # Broken ones say nothing, or what's still whole, and never stop the program.
    whole = tag(3, x)
    for k in list(range(0, 90)) + list(range(90, len(whole), 97)): open(f"{D}/h.mp3", "wb").write(whole[:k]); show(f"{D}/h.mp3")
def broken(name):
    d = open(f"{D}/a.{name}", "rb").read(); f = f"{D}/x{name}"; import random; r = random.Random(3)
    for k in range(60):
        b = bytearray(d[:r.choice((len(d), 200, 60, 300, 5000))]); 
        for _ in range(3): b[r.randrange(min(len(b), 400))] = r.randrange(256)
        open(f, "wb").write(b); show(f); o = run(TAGS, f, f + "2", "title=x", "TRACKNUMBER=3"); assert o.returncode in (0, 1) and b"trap" not in o.stderr, o.stderr
def refused():
    open(f"{D}/w", "wb").write(b"just words" * 50); o = run(TAGS, f"{D}/w", f"{D}/w2", "title=x"); assert o.returncode == 1 and b"this kind of file" in o.stderr, o
    ok("ffmpeg", "-v", "error", *SOUND, "-metadata", "title=In Ogg", "-c:a", "flac", f"{D}/f.oga"); assert "TITLE=In Ogg" in show(f"{D}/f.oga"); o = run(TAGS, f"{D}/f.oga", f"{D}/w2", "title=x"); assert o.returncode == 1, o
def carried():
    ok("ffmpeg", "-v", "error", *SOUND, "-i", PNG, "-map", "0", "-map", "1", "-c:v", "copy", "-metadata", "title=Carried", "-metadata", "track=2/3", "-c:a", "libmp3lame", f"{D}/m.mp3"); ok(ENCODE, f"{D}/m.mp3", f"{D}/m.flac"); ok("flac", "-t", "-s", "-w", f"{D}/m.flac")
    t = show(f"{D}/m.flac"); assert "TITLE=Carried" in t and "TRACKTOTAL=3" in t and any(x.startswith("picture") for x in t), t
jobs = [(kind, k) for k in KINDS] + [(joined,), (by_hand,), (refused,), (carried,)]; wrong = 0
def one(j):
    try: j[0](*j[1:]); return j, ""
    except Exception as e: return j, f"{type(e).__name__}: {str(e)[:900]} at line {e.__traceback__.tb_next.tb_lineno}"
with concurrent.futures.ThreadPoolExecutor(6) as p:
    for some in (jobs, [(broken, k) for k in KINDS]):
        for j, why in p.map(one, some): wrong += bool(why); print("BAD" if why else "ok ", j[0].__name__, *j[1:], why)
shutil.rmtree(D); print("PASS" if not wrong else f"FAIL: {wrong}"); sys.exit(wrong > 0)
