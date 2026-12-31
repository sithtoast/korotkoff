# Changes

What's new in each version of Korotkoff, newest first. **Breaking** marks what programs that use it have to change.

## 0.5.0 (2026-12-30)

- New: an encoder for FLAC, `korotkoff.flac.encoder`, for 1 to 8 channels of 4 to 32 bits. `korotkoff.flac.file` makes a whole file at once, with tags, pictures and places to jump to.
- New: exact samples. `next_exact` gives the whole numbers in FLAC and WAV files, and `feed_exact` those in packets of FLAC and ALAC. Until now all sound came as `f32`, which can't hold 32 bits. `korotkoff.pcm.round` goes from floats to whole numbers.
- New: `korotkoff.tags.read` gives all tags and pictures of FLAC, Ogg, MP3, MP2 and WAV files by the same names, and `korotkoff.tags.write` changes them. The sound stays the same bit by bit. FLAC in Ogg can only be read.
- New: FLAC with 25 to 32 bits can be decoded.
- New: `sum_up` and `sum_fits` check a FLAC file's sound against the sum (MD5) in it, so missing pieces are found, too. The examples `decode` and `encode` say if it doesn't fit.
- New: `korotkoff.examples.encode` makes `.flac` files, too, and `korotkoff.examples.tags` shows and changes tags.
- The example `korotkoff.examples.decode` makes WAV files of whole numbers out of lossless files, and no longer of floats.

## 0.4.0 (2026-12-29)

- New: an encoder for AAC, `korotkoff.aac.encoder`. It takes one or two channels, and makes AAC (Low Complexity) for MP4, MPEG-TS and `.aac` files.
- New: `korotkoff.examples.encode` turns sound files into `.aac`.

## 0.3.0 (2026-12-29)

- New: ALAC (Apple Lossless), packet by packet: `korotkoff.alac`. It takes 16 to 32 bits and up to 8 channels.
- New: AAC with high tones (HE-AAC), and with both sides made from one channel (HE-AAC v2). Such sound was dull before.
- New: `aac.look` finds out from packets whether there are high tones, for radio stations and films that don't say so beforehand. Give it packets before any sound is decoded.
- New: the example `korotkoff.examples.decode` takes `.aac` files, too.
- **Breaking:** HE-AAC usually comes with twice the sample rate of before, and 2048 frames in a packet instead of 1024. HE-AAC v2 comes with two channels. Go by `info` and by what `feed` answers, or by the new `Decoder.frames`, and not by `aac.FRAMES`.

## 0.2.0 (2026-12-28)

The first version on GitHub.

- Decoders for the sound of films, packet by packet: AAC (Low Complexity), AC-3, E-AC-3, FLAC, MP2, MP3, Opus and Vorbis.
- `korotkoff.open` reads whole files: FLAC, MP2, MP3, Opus, Vorbis and WAV. It says how long they are and who they're by, and jumps to any place.
