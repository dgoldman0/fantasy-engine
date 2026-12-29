<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Stories from building Fantasy Engine

## The checker that checked the checker

On 28 December 2026, Uroko's first checker, a prototype in Akashic, read
the Forth source of the new checker for MegaPad. The scan reported
`findings: 0`. The prototype kept a [separate record][record] of definitions
it couldn't finish checking. Beside `_U-SCAN-QUOT`, the new checker's
quotation scanner, it reported `undefined word: "`.

In Uroko, braces enclose a block of code called a quotation. In
`{ S" }" }`, the first `}` belongs to a string and the second ends the
quotation. To tell them apart, the scanner had to recognize `S"`, the
Forth word that starts a string. The first draft tried to spell that
word inside a string of its own, `S" S\""`.

[MegaPad's Forth][string] ends the string at the next double quote, even
after a backslash. That left the last `"` standing alone as a word.
The [revised scanner][fix] looked for an `S` followed by the character
with ASCII code 34, a double quote. On the next pass the first checker
could read the second checker's quotation scanner.

[record]: https://github.com/dgoldman0/akashic/blob/c476b2bda08a76e0efa0c5ce4520806e19ed8265/toolchain/language/checker.py#L214-L224
[string]: https://github.com/dgoldman0/megapad/blob/004602de54904de84abcdf89e8fd7a327621b8c9/bios.asm#L8477-L8495
[fix]: https://github.com/dgoldman0/megapad/blob/004602de54904de84abcdf89e8fd7a327621b8c9/uroko.f#L1882-L1902
