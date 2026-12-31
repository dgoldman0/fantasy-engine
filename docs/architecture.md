<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# System architecture

Fantasy Engine runs on **Leviathan**, a two-chip architecture pairing **MegaPad-64** with the **LM-1** dynamic-object processor chiplet, running **KDOS**, **Akashic**, and **Desk**. This reference covers the system architecture end to end and links to the component specifications for bit-level register and encoding details.

## Leviathan overview

```
┌───────────────────────────────────────────┐       ┌──────────────────────────────────────────────┐
│                MegaPad-64                 │       │             LM-1 Chiplet (T3 + M2)           │
│                                           │       │                                              │
│  4 Full Cores  +  3×4 Micro-Clusters      │       │  Cluster 0 (8 tiles)   Cluster 1 (8 tiles)   │
│  512-bit SIMD Tile Engine (3 MiB HBW RAM) │       │  512 KiB SRAM/tile     512 KiB SRAM/tile     │
│  Hardware Crypto (CRC32C, SHA-2/3,        │       │  8 MiB DP Shared SRAM  8 MiB DP Shared SRAM  │
│    Keccak, AES, Field ALU, NTT, WOTS)     │       │  3× GC Movement Engines (64B bursts)         │
│  Uncached Memory + Hard-QoS Bus Arbiters  │       │                   │                          │
│                   │                       │       │     4-Endpoint, 3-VC Hard-QoS NoC            │
│  mp64_extmem_arb / mp64_extmem (64B)      │       │        │                       │             │
│                   │                       │ UCIe  │  EP2: 512 MiB            EP3: lm1_link       │
│  mp64_chiplet_port + mp64_mailbox  ◄──────┼───────┼───────────────────────────────►│             │
│  mp64_tacc_transfer (TACC.STORE)          │ link  │  Private LPDDR4X/5       lm1_link_boot       │
└───────────────────────────────────────────┘       └──────────────────────────────────────────────┘
```

MegaPad-64 boots the machine, owns all external I/O (display, block storage, networking, timer, RTC, entropy), runs KDOS and Desk, and executes dense numeric and cryptographic workloads. LM-1 attaches as a co-processor on MegaPad's generic chiplet interconnect, running capability-sandboxed code, managed-data garbage collection, Uroko task offload, and borrowed tile work.

## MegaPad-64

MegaPad-64 is a 64-bit, byte-addressable, in-order, non-speculative processor designed for Forth execution and tile SIMD compute. Full details live in MegaPad's [architecture guide](https://github.com/dgoldman0/megapad/blob/main/docs/architecture.md) and [ISA reference](https://github.com/dgoldman0/megapad/blob/main/docs/isa-reference.md).

- **Cores:** Up to 4 full cores (each with 32 × 64-bit general registers where any register can act as PC, a private 4 KiB direct-mapped instruction cache, an `EXT.DICT` hardware dictionary lookup cache, an FP unit, and hardware BIST CSRs) plus 3 micro-clusters of 4 compact cores for parallel tile kernels. Shipped configurations allocate 1 or 2 full cores (`desktop`, `publishing`: 1; `everyday`, `study`, `workshop`: 2).
- **Memory domains (all uncached for data):**
  - **System SRAM (Bank 0):** BIOS (`593` words), Forth dictionary, stacks, and kernel structures.
  - **High-Bandwidth Math RAM (HBW, 3 MiB):** Dedicated scratchpad backing the 512-bit SIMD tile engine (`MEX` instructions operating on 64-byte tiles across integer and FP16/FP32/FP64 modes).
  - **Video RAM:** Framebuffer / display state.
  - **External Memory (`384 MiB` default):** KDOS XMEM, dictionary side index, application buffers, and shared ranges lent to LM-1.
- **Cryptography and integrity hardware:** Hardware CRC32C (used across the `ext4` driver), SHA-256/512, SHA-3/SHAKE, raw Keccak-f[1600], AES, Field ALU, NTT, WOTS chain DMA, and hardware TRNG with health checks.
- **1802-lineage 64-bit Port I/O:** Bare 1-byte `OUT 1..7` / `INP 1..7` instructions transfer 64-bit qwords directly between `M64(R(X))` and a remapped MMIO port under a single `mp64_bus` arbiter grant (`F7` / `EXT.IO8` selects 8-bit byte mode), backed by a unified 16-byte Port I/O Bridge CSR (`0x880`–`0x88F`) with a 7-bit per-port enable mask ([1802-lineage.md](1802-lineage.md)).
- **Hard-QoS arbitration:** Both the main bus arbiter (`mp64_bus`) and the external-memory arbiter (`mp64_extmem_arb`) enforce weighted round-robin turns plus per-65,536-cycle bandwidth caps. Multi-beat 64-byte bursts on `mp64_extmem` (covering both the 512-bit tile port and the chiplet path) charge `bw_cnt` and `weight_remain` per 64-bit beat, protecting interactive full cores alongside DMA and chiplet bursts.

## LM-1 chiplet

LM-1 is a many-tile dynamic-object processor specified in Revision 0.1 of the [LM-1 architecture specs](https://github.com/dgoldman0/lisp-machine-LM1/blob/main/spec/00-overview.md) (`spec/00`–`spec/07`).

- **Production Leviathan scale (`T3 + M2`):** 2 clusters × 8 tiles = 16 tiles (64 hardware threads at 4 threads per tile), `24.5 MiB` total on-chip SRAM (`512 KiB` local SRAM + `29.1 KiB` dedicated per-tile structures; `8 MiB` dual-port shared SRAM + `34.25 KiB` dedicated structures per cluster), and `512 MiB` private 1× 32-bit LPDDR4X/5 behind a 4 GiB aperture.
- **DOP tile core:** In-order, non-speculative, multi-cycle 4-way FGMT core (`~207 kGE`/tile measured with a single shared 64×64 signed multiplier and a 64-entry 2-way SRAM inline-cache table). A thread waiting on cluster SRAM, NoC, LPDDR, or the host link parks its context and yields the core immediately, keeping core utilization at `81%–92%` across 4–50 cycle waits.
- **Tagged word model and `RAW_MASK`:** Every 64-bit word carries low primary tag bits (fixnum, general ref, cons ref, special/char/sfloat, header). Objects exceeding 65,535 payload words use a 2-word `HDR_EXTENDED` header. Each thread maintains a 32-bit `RAW_MASK` register and a hardware-bounded untraced raw stack (`rsp_base`..`rsp_limit`), keeping untagged 64-bit arithmetic isolated from precise GC root scanning.
- **Required hardware capabilities (Family 8) and fault isolation:** `MKCAP`, `CHKCAP`, `NARROW`, `SEAL`, and `UNSEAL` enforce bounded, unforgeable permissions (`PERM_R`, `PERM_W`, `PERM_X`, `PERM_STORE_REF`, `PERM_SEAL`) with read-only propagation on loads and user-mode immediate anti-forgery. Supervisor-only `CTL.RD`/`CTL.WR` controls cover trap tables, templates, barriers, link/lend ranges, and `CTL_ICACHE_FLUSH` (`0x0E`). A second trap raised while `in_trap = 1` halts only the faulting thread fail-closed, preserving original `trap_pc`, `trap_cause`, and `saved_priv_mode`.
- **Unified 48-bit address map and per-home sequential consistency:** MegaPad lent external memory (`0x0000_0000_0000`–`0x0000_FFFF_FFFF`), local tile SRAM alias (`0x0001_0000_0000`+), Cluster 0/1 shared SRAM (`0x0002_1000_0000`+), and private LPDDR (`0x0004_0000_0000`+) occupy disjoint regions of one 48-bit address space. Each home serializes all reads, byte-enabled narrow stores, and single-request atomics (`CAS.TAGGED`, `FAA`).
- **3-VC hard-QoS NoC and burst GC engines:** `lm1_noc` connects Cluster 0 (`EP0`), Cluster 1 (`EP1`), private LPDDR (`EP2`), and the host link (`EP3`) over 3 virtual channels (`VC2` control > `VC1` GC > `VC0` mutator) with bounded anti-starvation and contiguous 64-byte burst locks. Each cluster's scanner, copier, and fixup movement engines walk 1-word and 2-word headers, skip raw words by layout, strip `[63:51]` metadata on shared-heap writes, keep mark bitmaps inside LM-1 memory, and report completion (`POLL.ENGINE`/`AWAIT.ENGINE`/`FENCE.GC`) only after home write acknowledgement.

## Host link and chiplet classes

MegaPad and LM-1 communicate over MegaPad's generic chiplet link ([chiplet-link.md](https://github.com/dgoldman0/megapad/blob/main/docs/chiplet-link.md)), implemented on MegaPad by `mp64_chiplet_port`, `mp64_mailbox`, and `mp64_tacc_transfer`, and on LM-1 by `lm1_link` and `lm1_link_boot`:

1. **Discovery and boot:** While LM-1 is held in reset, MegaPad reads its sideband identity record, lends a read-only range holding LM-1's runtime image (`lm1-runtime.bin`, ~92.7 KiB), writes `BOOT_ADDR`/`BOOT_LEN`/`BOOT_ARG` (pointing to a `CHIPCTRL` control block in shared memory), and releases reset. `lm1_link_boot` fetches the image in 64-byte bursts into Cluster 0 SRAM.
2. **Checked lent memory:** MegaPad lends up to 8 explicit external-memory ranges (read-only or read-write) to LM-1. `mp64_chiplet_port` stages up to 8-word (64-byte) bursts in `rq_buf` to decouple link stalls from DRAM, caps burst chunks to `qos_bwlimit`, and rejects out-of-range or read-only writes while latching `FAULT_ADDR` and `FAULT_INFO`.
3. **Doorbells and `TACC.STORE`:** Bidirectional doorbells travel through `mp64_mailbox` directly into LM-1 Cluster 0 Tile 0 queues `Q0` (inbound) and `Q1` (outbound), raising core IPI/external-flag lines on MegaPad. In the reverse direction, LM-1 lends bounded SRAM ranges into MegaPad's port window, allowing MegaPad's tile engines to push 256-byte score images into LM-1 SRAM via `TACC.STORE`.

LM-1's bootable multi-class runtime serves four work classes over shared-memory ring queues:

| Class | Function | Mechanism |
|---|---|---|
| **Class 1** | Managed data | Hold-coordinated generational shared heap (`docs/managed-data.md`). MegaPad allocates in granted regions and logs reference writes; LM-1 collects during brief holds while MegaPad handles are rewritten, falling back to MegaPad's never-free stand-in if LM-1 stops. |
| **Class 2** | Sandboxed execution | Neutral guest VM (`SBXREQ01`/`SBXRES01`, 55 scalar + 16 typed opcodes) running untrusted Practice scripts and sandbox tests under strict memory, instruction, and cancellation limits. |
| **Class 3** | Async Lisp & code tasks | `TASK_OP_EVAL_LISP` (on-chip Lisp reader/evaluator fed by Uroko's `UROKO-EMIT-LISP`), `TASK_OP_EXEC_CODE` (User-mode `MKCAP PERM_X` capability sandbox with `CTL_ICACHE_FLUSH` and trap recovery), `TASK_OP_PING`, and `OP_CANCEL`. |
| **Class 4** | Borrowed tile work | MegaPad streams tile results via `TACC.STORE` into a lent 10 KiB LM-1 SRAM region (`0x35000`) for score-guided search (used by Daybook's day planner and Study's concept-link suggestions). |

## Storage and volume layout

Every built configuration produces four disk images plus a session manifest:

| Volume | Filesystem | Access | Contents |
|---|---|---|---|
| **Boot** | MP64FS | Read-only at runtime | KDOS kernel, boot loader, initial runtime bootstrap |
| **Settings** | MP64FS | Read-only at runtime | Desk `system.toml` (rich-terminal policy, time zone, network flags, forwarded web authority) |
| **System** | `ext4` (`akashic-ext4-rw-v1`) | Read-only | Pre-tokenized `MFTOKEN1` (`.ft`) Akashic modules and applets; in `workshop`, `.f` sources and `/docs` alongside `.ft` |
| **User** | `ext4` (`akashic-ext4-rw-v1`) | Read-write (JBD2 journaled) | User documents, Practice enrollment, applet records, keyring, and `/workshop` workspace |

The system volume is rebuilt automatically whenever `components.toml`, `configuration.toml`, or seeded system folders change. The user volume is created once and preserved across runs and rebuilds.

## Rich terminal and viewer (APT-1)

Desk and its applets share one draw lifecycle (`UCTX`/`UIDL` + ordinary TUI widgets) with no renderer-specific applet code. When MegaPad boots with `rich-terminal.f`, the unified publisher emits structured semantic frames (styled text, controls, layout metrics, menus, images, and chrome metadata) alongside a complete CELL text fallback.

The host viewer composites rich frames using native font rendering (with Noto fallbacks) and sends revision-bound keyboard and mouse input back over a private local socket (`0700` runtime directory). The same unmodified applets run identically over a plain text terminal when rich output is absent.

## Hosted simulator and execution backends

`fantasy-engine` runs configurations on MegaPad's hosted semantic simulator paired with LM-1's compiled C++ chiplet shared library (`lm1_chiplet.so`, built for `x86-64-v2`). MegaPad's cycle-exact emulator remains in the `megapad` repository as the hardware reference, alongside the Icarus Verilog and Verilator RTL testbenches across MegaPad and LM-1.
