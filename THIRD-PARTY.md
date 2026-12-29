# Third-party material

Korotkoff as a whole is Copyright (c) 2026 William Holt and under the [MIT License](LICENSE). These parts of it come from others, and their notices have to stay with it.

`src/opus_tables.blood` has the tables of numbers from the reference decoder in [RFC 6716](https://www.rfc-editor.org/rfc/rfc6716). `opus_voice.blood`, `opus_fill.blood`, `opus_share.blood`, `opus_bands.blood`, `opus_music.blood` and `opus_guess.blood` are written in Blood after its code, so they come under its licence too:

> Copyright 1994-2011 IETF Trust, Xiph.Org, Skype Limited, Octasic,
>                     Jean-Marc Valin, Timothy B. Terriberry,
>                     CSIRO, Gregory Maxwell, Mark Borgerding,
>                     Erik de Castro Lopo. All rights reserved.
>
> This file is extracted from RFC6716. Please see that RFC for additional
> information.
>
> Redistribution and use in source and binary forms, with or without
> modification, are permitted provided that the following conditions
> are met:
>
> - Redistributions of source code must retain the above copyright
> notice, this list of conditions and the following disclaimer.
>
> - Redistributions in binary form must reproduce the above copyright
> notice, this list of conditions and the following disclaimer in the
> documentation and/or other materials provided with the distribution.
>
> - Neither the name of Internet Society, IETF or IETF Trust, nor the
> names of specific contributors, may be used to endorse or promote
> products derived from this software without specific prior written
> permission.
>
> THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
> ``AS IS'' AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
> LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
> A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER
> OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
> EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
> PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
> PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
> LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
> NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
> SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

`src/aac_tables.blood` has the code and band tables from `aac_rom.c` of [vo-aacenc](https://sourceforge.net/projects/opencore-amr/files/vo-aacenc/), rearranged for decoding and used for encoding, too:

> Copyright 2003-2010, VisualOn, Inc.
>
> Licensed under the Apache License, Version 2.0. Its text is in [licenses/Apache-2.0.txt](licenses/Apache-2.0.txt).

`src/sbr_tables.blood` and `src/sides_tables.blood` have the code tables, the window and the noise for HE-AAC from [libxaac](https://github.com/ittiam-systems/libxaac), rearranged:

> Copyright (C) 2018 The Android Open Source Project
>
> Originally developed and contributed by Ittiam Systems Pvt. Ltd, Bangalore
>
> Licensed under the Apache License, Version 2.0. Its text is in [licenses/Apache-2.0.txt](licenses/Apache-2.0.txt).

`src/alac.blood` is written in Blood, and works as [Apple's own decoder](https://github.com/macosforge/alac) does, which is open under the same license:

> Copyright (c) 2011 Apple Inc. All rights reserved.
>
> Licensed under the Apache License, Version 2.0. Its text is in [licenses/Apache-2.0.txt](licenses/Apache-2.0.txt).

`src/mp3_frame.blood` follows [minimp3](https://github.com/lieff/minimp3), and `src/mp3_tables.blood` has its tables. minimp3 is in the public domain, under CC0 1.0, and asks for no notice. `src/mp2_frame.blood` uses the last stage from there.
