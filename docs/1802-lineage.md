<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# MegaPad and the 1802

MegaPad-64 descends in spirit from the RCA CDP1802 (1976) and carries both its execution idioms and its memory-centric I/O discipline forward to 64 bits. MegaPad pairs **64-bit native bus-snooped port I/O** for direct memory-to-device streaming with **checked bus-mastering DMA** for bulk devices and its partner chiplet LM-1, plus **hardware flag and idle signaling** for zero-bus-bandwidth waits.

## The 1802 I/O model

While contemporaries like the 8080 and 6502 moved I/O bytes through accumulator registers, the 1802 gave peripherals direct access to memory and four hardware mechanisms:

- **Port instructions (`OUT 1..7`, `INP 1..7`):** Transferred data directly between memory (addressed by `R(X)`) and an external I/O port in one bus transaction while the peripheral snooped the data bus.
- **Built-in DMA (`DMA-IN`, `DMA-OUT`):** A peripheral asserted a request line, and the CPU transferred bytes directly between the device and memory using register `R0` as an auto-incrementing pointer (used by the CDP1861 Pixie video chip to scan out framebuffers).
- **External flag lines (`EF1`–`EF4`):** Four hardware inputs tested directly by single conditional branch instructions.
- **Single-bit output (`Q`):** Software-controlled output flip-flop (`SEQ`/`REQ`, `BQ`/`BNQ`).

The CPU maintained pointers and watched flags; devices read and wrote memory themselves.

## What evolved to 64 bits in MegaPad-64

MegaPad-64 is a clean-sheet 64-bit design (up to 4 full cores and 3×4 micro-clusters), retaining the 1802's register-as-PC model (`SEP` switches which register acts as PC for BIOS services and STC `NEXT`/`EXIT`), `SEX` + `STXI` pointer writes, and `IDL` interrupt sleep. The four I/O mechanisms evolved alongside the 64-bit bus:

- **64-bit native bus-snooped Port I/O (`OUT 1..7`, `INP 1..7`) + `F7` byte mode (`OUT.B` / `INP.B`):** Bare 1-byte `OUT`/`INP` instructions transfer full **64-bit qwords** (`M64(R(X)) ↔ port[n]`; `OUT` post-increments `R(X)` by `8` and `INP` writes in place), while prefixing with `F7` (`EXT.IO8`) selects 8-bit byte mode (`R(X) += 1` on `OUT.B`, updating `D`). Inside `mp64_bus`, each `OUT` or `INP` holds a single arbiter grant across its paired memory and remapped-MMIO phases, piping data directly without re-arbitration or touching any general-purpose register, with atomic first-leg fault abort. A unified 16-byte Port I/O Bridge CSR (`0x880`–`0x88F`, with a 7-bit per-port enable mask in `BRIDGE_CTRL` at `0x88E`) maps ports `1`–`7` to MMIO targets. Because Forth's data stack (`R14`) holds 64-bit cells growing downward, `SEX R14` turns 1-byte `OUT` into a direct Forth stack pop `( x -- )` and `SUBI R14, 8; SEX R14; INP` into a direct push `( -- x )`. Live BIOS uses this directly for `RANDOM` (64-bit `INP 2` from `TRNG_RAND64` straight onto `R14` with zero entropy in GPRs), `SEED-RNG` (64-bit `OUT 3` popping TOS into `TRNG_SEED`), and `KEM-LOAD` / `KEM-STORE` (8-bit `OUT.B 6` / `INP.B 7`). Micro-cores omit Family `0x9`.
- **Dedicated arbitrated bus masters:** CPU `R0` DMA pins become dedicated bus-mastering ports on disk, NIC, WOTS, and chiplet controllers, leaving core cycles free.
- **`Q` (`SEQ`/`REQ`):** Internal per-core status bit on full cores (toggled by BIOS around `emit_char`).
- **External flag (`EF` / `BR.EF`) and `IDL`:** `mp64_mailbox` wires every chiplet doorbell to both the target core's IPI line and external-flag input 0 (`ef_flags[0]`) across full cores and micro-cores. On micro-cores—which lack full-core CSR `MBOX` (`0x22`)—`BR.EF` provides the sole zero-bus-cycle chiplet doorbell test. In Forth on full cores, `chiplet.f` polls `IPI-PENDING` (zero-bus CSR `MBOX`, exposing all 64 sender IDs) and sleeps with 1802 `IDL` (`IDLE-UNTIL`) until the mailbox IPI arrives.

## Uncached memory and checked bus masters

What carried over completely is the underlying memory discipline. MegaPad's disk controller, NIC, and WOTS crypto engine master memory directly, bounded by hardware range checks. Because MegaPad's cores carry no data cache, every write committed by a peripheral or another core is visible on the next load with zero cache flushes, invalidations, or coherence directories.

## Extending the pattern to LM-1

Leviathan pairs MegaPad-64 with LM-1, a tagged dynamic-object processor running sandboxed execution, managed-data garbage collection, and Lisp/Uroko tasks. Both chips share direct access to common data structures in memory.

MegaPad accomplishes this by treating LM-1 as another checked bus master on uncached external memory:

- **Lent memory ranges:** MegaPad programs `mp64_chiplet_port` with up to 8 explicit external-memory ranges (read-only or read-write). Every LM-1 request crossing `lm1_link` is bounds- and permission-checked at the bridge before reaching `mp64_extmem_arb` and `mp64_extmem`; out-of-range or read-only writes fault, leaving memory untouched.
- **Single-copy visibility:** Because MegaPad cores read external memory uncached and LM-1 enforces per-home sequential consistency at MegaPad's external-memory controller, both chips operate on the same physical addresses and observe one serialized order of writes.
- **Flag and idle signaling:** When LM-1 completes queued work or requests a managed-data hold, it pushes a doorbell through Cluster 0 Tile 0 `Q1` across the link into `mp64_mailbox`, asserting both the target MegaPad core's IPI line and external-flag input `ef_flags[0]`. Full-core Forth sleeps with `IDL` and inspects all 64 sender IDs through CSR `MBOX`, while micro-core and assembly loops can test `BR.EF` with zero bus transactions.

The two-chip memory architecture rests on the 1802's core habit: devices work directly on uncached memory, and the host enforces the boundaries. That contract runs live across both chips' RTL (`lm1_megapad_chiplet_top_tb`) and in the hosted simulator shipped with Fantasy Engine.
