# Korotkoff

Sound in [Blood](https://blood-lang.org) alone: it decodes what music and films have, encodes AAC and FLAC, and reads and writes tags. There's no C and no FFmpeg in it, it calls nothing of the system, and it needs no permissions. It's named after the sounds that are heard when taking blood pressure.

| | From a film, packet by packet | From a file of its own |
|---|---|---|
| AAC (Low Complexity, HE-AAC and HE-AAC v2) | `korotkoff.aac` | |
| AC-3 and E-AC-3 (Dolby Digital and Plus) | `korotkoff.ac3` | |
| ALAC (Apple Lossless) | `korotkoff.alac` | |
| FLAC | `korotkoff.flac` | `.flac`, `.oga` |
| MP2 | `korotkoff.mp2` | `.mp2` |
| MP3 | `korotkoff.mp3` | `.mp3` |
| Opus | `korotkoff.opus` | `.opus` |
| Vorbis | `korotkoff.vorbis` | `.ogg` |
| PCM | | `.wav` |

DTS and TrueHD are in a package of their own, [`korotkoff_lgpl`](https://github.com/sithtoast/korotkoff-lgpl), as they're under another licence.

It needs Blood 0.0.22. To add it to a package of yours:

```sh
blood pkg add github:sithtoast/korotkoff@v0.5.0
```

## Files

```blood
let s = korotkoff.open(std.sys.Fs.read("song.mp3")?)?
let sound: Vec<f32> = []
while s.next(mut sound) > 0 {}
```

- `open` goes by what's in the file, not by its name. `s.info` says what it is, how long, and who it's by.
- Sound comes as `f32` with the channels in turn, mostly from -1 to 1. `next` adds a piece to what's there and says how many frames that was, 0 at the end.
- `seek` goes to a frame, and is exact.
- `next_exact` gives the whole numbers that are in a file, as `i32` and `s.info.bits` wide. FLAC has them, and WAV without floats, which `is_exact` says. An `f32` holds up to 24 bits exactly, so this matters for 32, and for whoever wants to be sure.
- `sum_up` and `sum_fits` tell whether a FLAC file's sound is what the file was made from. Most of them have a sum (MD5) of all their sound. Call `sum_up` before the first `next`, which answers false if there's no sum. Once `next` has answered 0, `sum_fits` has the answer. Damaged frames are found without this, but not those that are missing.

`blood build korotkoff.examples.decode.main -o build/decode` makes a program that turns such files into WAV: `build/decode song.mp3 song.wav`. It takes AAC as radio stations send it (`.aac`) as well, to show how packets are decoded. Lossless files become WAV files of whole numbers, and the others floats.

## Tags

```blood
let file = std.sys.Fs.read("song.mp3")?
let t = korotkoff.tags.read(file)
let title = t.get("TITLE")
t.set("ALBUMARTIST", "Somebody")
t.set_track(3, 12)
std.sys.Fs.write_atomic("song.mp3", korotkoff.tags.write(file, t)?)?
```

| | Read | Written |
|---|---|---|
| FLAC | Vorbis comments, pictures | the same |
| Vorbis and Opus in Ogg | Vorbis comments, with pictures in them | the same |
| FLAC in Ogg | the same | no |
| MP3, MP2 | ID3v2.2 to 2.4, ID3v1 | ID3v2.4 |
| WAV | ID3v2, the INFO list | both |

- Names are the same for all kinds of files, those of Vorbis comments: `TITLE`, `ARTIST`, `ALBUM`, `ALBUMARTIST`, `COMPOSER`, `GENRE`, `DATE`, `TRACKNUMBER`, `TRACKTOTAL`, `DISCNUMBER`, `DISCTOTAL`, `COMMENT`, and any other. A name can be there several times: `all` gives every value, and `add` adds one.
- `t.pictures` has the pictures, and `cover` finds the front cover.
- `gain` and `set_gain` are for ReplayGain. In Opus files it's written the way Opus has it. That has no place for the largest sample, so it's left out there.
- `write` answers the whole new file. The sound in it stays the same bit by bit, and so does what this package doesn't know, such as other frames of ID3. Only ID3v1 is left out, frames of ID3v2.2 that aren't known here, and ID3v2.3's packed or locked ones.
- `korotkoff.open` takes the file away, so read the tags first. They aren't in `s.info`, which only has the title, the artist and the album, as pictures can be large.

`blood build korotkoff.examples.tags.main -o build/tags` makes a program that shows and changes them: `build/tags song.mp3 new.mp3 title=Something cover=front.jpg`.

## Packets

Films keep sound in packets, which something else has to take out of the file:

```blood
let d = korotkoff.ac3.decoder(packets[0])?
for p in packets { let frames = d.feed(p, mut sound) }
```

| | Begin with |
|---|---|
| `aac.decoder` | The setup from the file (`AudioSpecificConfig`) |
| `alac.decoder` | The setup from the file, 24 bytes or more (`ALACSpecificConfig`) |
| `ac3.decoder`, `mp2.packets`, `mp3.packets` | A packet. `ac3.is_ac3`, `mp2.is_frame` and `mp3.is_frame` say whether it's a whole one |
| `flac.open` | The setup from the file, which starts with `fLaC` |
| `opus.decoder` | The setup from the file (`OpusHead`), or `opus.plain_decoder` without one |
| `vorbis.single` | The three packets that Vorbis starts with |

- `feed` takes a packet, adds its sound and says how many frames that was. A damaged packet is silent for as long as it would have lasted, and `bad` counts it.
- Radio stations and some films don't say beforehand that their AAC has high tones (HE-AAC), or that both sides are made from one channel (v2). Give `aac.look` packets before any sound is decoded, until it answers that it knows: it corrects `info`, and with it the sample rate and the channels. Without that such sound is dull, and `dull` says so.
- `alac` and `flac` also have `feed_exact`, which gives whole numbers as `next_exact` does.
- Call `cut` after a jump. ALAC and FLAC have none, as each of their packets stands by itself. The first packets after a jump fade in, so begin a little earlier.
- Whatever fails says why, as a sentence: `korotkoff.pcm.Error`.

## AAC from sound

```blood
let e = korotkoff.aac.encoder(48000, 2, 160000)?
let packets: Vec<std.bytes.Bytes> = []
e.feed(sound, mut packets)
e.finish(mut packets)
```

- It takes the rate, one or two channels, and the bits a second, which it stays below in the long run. `feed` takes any amount of sound, and adds the packets that are ready.
- Each packet has 1024 frames. The first one's sound begins `korotkoff.aac.LEAD` (1024) frames before what went in.
- `e.setup` is what MP4 needs to know (`AudioSpecificConfig`), and `e.header(n)` goes in front of a packet of `n` bytes where there's no such place: ADTS, for `.aac` files and MPEG-TS.
- It uses long and short blocks, sums and differences of two channels, and a guess at what the ear doesn't notice. It doesn't use the format's filters against early noise (TNS), nor its made-up noise and shared high tones for low rates.

By my own measure of audible noise, over 11 short pieces of music, speech and noise, it's about even with Apple's encoder at 160 and 128 kbit/s and better than libavcodec's, on somewhat fewer bits than both. That's a calculation, not a listening test. Two minutes of stereo take half a second on an M5 Pro.

`blood build korotkoff.examples.encode.main -o build/encode` makes a program for files: `build/encode song.flac song.aac 160000`, or `build/encode song.wav song.flac`.

## FLAC from sound

```blood
let e = korotkoff.flac.encoder(44100, 2, 16)?
let packets: Vec<std.bytes.Bytes> = []
e.feed(sound, mut packets)
e.finish(mut packets)
let head = e.start(tags)?
```

- It takes the rate, 1 to 8 channels, and 4 to 32 bits a sample. `feed` takes whole numbers, as `next_exact` gives them. `korotkoff.pcm.round` makes them of `f32`.
- A `.flac` file is `head` and then all packets. `head` has the tags, the pictures, places to jump to, and a sum (MD5) of the sound that players can check. Ask for it after `finish`.
- `e.setup()` is what a film file needs to know instead.
- `korotkoff.flac.file` does all of this at once for sound that's in memory.

Files are about as small as with `flac -8`, from 2% smaller to 0.3% larger over four pieces of music in 16 and 24 bits. Two minutes of stereo take 0.7 seconds on an M5 Pro. Of stereo with 32 bits it writes each side by itself, so that gets larger than it has to.

## What it can't do

- The rarer kinds of AAC: Main, LTP, xHE-AAC and those for broadcasting and calls.
- All that HE-AAC v2 can say about its two sides: it leaves out their phases, and has 20 bands where a few files have 34, as the standard allows.
- The moving sounds of Atmos: it gives the 5.1 or 7.1 that's in there too.
- What E-AC-3 does against the hiss before sudden sounds.
- More than 8 channels.
- MP1, MP2 in "free format", and the extra channels that MPEG-2 can add to MP2: it plays the two that are for everyone.
- Encode anything but FLAC, and AAC (Low Complexity) with one or two channels.
- Tags of MP4 and M4A files, and those that some programs put at the end of MP3 files (APE).

## Tests

`blood test`. The decoders come from [Bloodamp](https://github.com/sithtoast/bloodamp), which has compared them with libFLAC, LAME, mpg123, libvorbis, libopus and libavcodec. ALAC gives back the same samples that went into FFmpeg's and Apple's own encoders. MP2 and the high tones of AAC were added here. `test/mp2_test.py` and `test/aac_test.py` compare them with libavcodec, also in ways to write them that no encoder at hand uses. Where libavcodec is off, after smoothing of the high tones starts again, Apple's decoder agrees with this one. `test/encode_test.py` encodes all kinds of sound to AAC at every rate, and has libavcodec and Apple's decoder decode it. `test/flac_test.py` sends sound of all kinds through this encoder and the official one, and through both decoders and FFmpeg's. `test/tags_test.py` has FFmpeg and metaflac read the tags that were written, and looks whether the sound is still the same.

## Licence

[MIT](LICENSE). The decoders are from Bloodamp, by the same author, who put these copies under MIT. The Opus decoder, and the tables for AAC and its high tones, come from others under licences that allow this: [THIRD-PARTY.md](THIRD-PARTY.md) has their notices, which have to come with every copy. ALAC works as Apple's own open decoder does. AC-3 and E-AC-3 follow ETSI TS 102 366, and MP2 follows ISO 11172-3 and 13818-3. Dolby and Apple are trademarks of their owners, who have nothing to do with this.
