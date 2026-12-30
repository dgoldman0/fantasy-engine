<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# MegaPad and the 1802

MegaPad-64 descends in spirit from the RCA CDP1802 (1976) and still carries 1802-style I/O instructions. Anyone familiar with the 1802 might assume those port instructions wire MegaPad to its partner chiplet, LM-1. In fact, the chiplet link uses only one inherited instruction—a branch testing an external flag input. What actually shaped the link is the 1802's broader I/O discipline: peripherals act as bus masters on memory directly, and the processor manages bounds and signaling rather than shuttling data through registers.

## The 1802 I/O model

While contemporaries like the 8080 and 6502 moved I/O bytes through accumulator registers, the 1802 gave peripherals direct memory access and four hardware mechanisms:

- **Port instructions (`OUT 1..7`, `INP 1..7`):** Transferred a byte directly between memory (addressed by a register) and an external I/O port while the CPU supplied the address.
- **Built-in DMA (`DMA-IN`, `DMA-OUT`):** A peripheral asserted a request line, and the CPU transferred bytes directly between the device and memory using register `R0` as an auto-incrementing pointer (used by the CDP1861 Pixie video chip to scan out framebuffers).
- **External flag lines (`EF1`–`EF4`):** Four hardware inputs tested directly by single conditional branch instructions.
- **Single-bit output (`Q`):** Software-controlled output flip-flop (`SEQ`/`REQ`, `BQ`/`BNQ`).

The CPU maintained pointers and watched flags; devices read and wrote memory themselves.

## What survived in MegaPad-64

MegaPad-64 is a clean-sheet 64-bit design (up to 4 full cores and 3×4 micro-clusters), retaining the 1802's register-as-PC model—`SEP` switches which register acts as the program counter, which BIOS Forth uses for compact word calls and returns. The four I/O mechanisms carried forward unevenly:

- **Port instructions** remain on full cores, bridged to peripheral MMIO registers, moving one byte at a time across two bus crossings (memory and device). Micro-cores omit them. Bulk inter-chip sharing needs whole memory spans, so the chiplet link does not use port instructions.
- **CPU DMA pins** are gone; MegaPad devices master the system bus directly through dedicated arbitrated ports instead of stealing `R0` cycles from a core.
- **`Q`** became an internal per-core status bit on full cores.
- **External flag lines** became a per-core flag input paired with a single-instruction conditional branch (`EF`). A chiplet signals a MegaPad full core through `mp64_mailbox`, raising both its IPI and external-flag lines.

## Uncached memory and checked bus masters

What carried over completely is the underlying memory discipline. MegaPad's disk controller, NIC, and WOTS crypto engine master memory directly, bounded by hardware range checks. Because MegaPad's cores carry no data cache, any write committed by a peripheral or another core is immediately visible on the next load—no cache flush, invalidation, or hardware coherence directory is required.

## Extending the pattern to LM-1

Leviathan pairs MegaPad-64 with LM-1, a tagged dynamic-object processor running sandboxed execution, managed-data garbage collection, and Lisp/Uroko tasks. Both chips need direct access to shared data structures without marshaling copies across a messaging channel.

MegaPad accomplishes this by treating LM-1 as another checked bus master on uncached external memory:

- **Lent memory ranges:** MegaPad programs `mp64_chiplet_port` with up to 8 explicit external-memory ranges (read-only or read-write). Every LM-1 request crossing `lm1_link` is bounds- and permission-checked at the bridge before reaching `mp64_extmem_arb` and `mp64_extmem`; out-of-range or read-only writes fault without touching memory.
- **Single-copy visibility:** Because MegaPad cores read external memory uncached and LM-1 enforces per-home sequential consistency at MegaPad's external-memory controller, both chips operate on the same physical addresses and observe one serialized order of writes.
- **Flag signaling:** When LM-1 completes queued work or requests a managed-data hold, it pushes a doorbell through Cluster 0 Tile 0 `Q1` across the link into `mp64_mailbox`, asserting the target MegaPad core's external flag input. A waiting core checks that flag entirely inside the core without polling memory or consuming bus bandwidth.

The link uses only one 1802 instruction (the flag branch), but the entire two-chip memory architecture rests on the 1802's core habit: devices work directly on uncached memory, and the host enforces the boundaries. That contract runs live today across both chips' RTL (verified pin-for-pin in LM-1's joint `lm1_megapad_chiplet_top_tb` bench) and in the hosted simulator shipped with Fantasy Engine.
