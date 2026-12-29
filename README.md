# Korotkoff

Sound in [Blood](https://blood-lang.org) alone: it decodes what music and films have, and encodes AAC. There's no C and no FFmpeg in it, it calls nothing of the system, and it needs no permissions. It's named after the sounds that are heard when taking blood pressure.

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
blood pkg add github:sithtoast/korotkoff@v0.4.0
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

`blood build korotkoff.examples.decode.main -o build/decode` makes a program that turns such files into WAV: `build/decode song.mp3 song.wav`. It takes AAC as radio stations send it (`.aac`) as well, to show how packets are decoded.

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

`blood build korotkoff.examples.encode.main -o build/encode` makes a program for files: `build/encode song.flac song.aac 160000`.

## What it can't do

- The rarer kinds of AAC: Main, LTP, xHE-AAC and those for broadcasting and calls.
- All that HE-AAC v2 can say about its two sides: it leaves out their phases, and has 20 bands where a few files have 34, as the standard allows.
- The moving sounds of Atmos: it gives the 5.1 or 7.1 that's in there too.
- What E-AC-3 does against the hiss before sudden sounds.
- More than 8 channels, or FLAC with more than 24 bits.
- MP1, MP2 in "free format", and the extra channels that MPEG-2 can add to MP2: it plays the two that are for everyone.
- Encode anything but AAC (Low Complexity) with one or two channels.

## Tests

`blood test`. The decoders come from [Bloodamp](https://github.com/sithtoast/bloodamp), which has compared them with libFLAC, LAME, mpg123, libvorbis, libopus and libavcodec. ALAC gives back the same samples that went into FFmpeg's and Apple's own encoders. MP2 and the high tones of AAC were added here. `test/mp2_test.py` and `test/aac_test.py` compare them with libavcodec, also in ways to write them that no encoder at hand uses. Where libavcodec is off, after smoothing of the high tones starts again, Apple's decoder agrees with this one. `test/encode_test.py` encodes all kinds of sound to AAC at every rate, and has libavcodec and Apple's decoder decode it.

## Licence

[MIT](LICENSE). The decoders are from Bloodamp, by the same author, who put these copies under MIT. The Opus decoder, and the tables for AAC and its high tones, come from others under licences that allow this: [THIRD-PARTY.md](THIRD-PARTY.md) has their notices, which have to come with every copy. ALAC works as Apple's own open decoder does. AC-3 and E-AC-3 follow ETSI TS 102 366, and MP2 follows ISO 11172-3 and 13818-3. Dolby and Apple are trademarks of their owners, who have nothing to do with this.
