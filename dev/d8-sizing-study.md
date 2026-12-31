<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# D8 Sizing Study: LM1 Product Scale as a Leviathan Chiplet

**Status:** Study complete and **D8 decided on 2026-12-28** (Decision 45 of
[PLAN.md](PLAN.md)): **`T3 + M2`** — `2` clusters × `8` tiles (`16` tiles,
`64` hardware threads), `512 KiB`/tile local SRAM + `8 MiB`/cluster shared
SRAM (`24.5 MiB` total on-chip SRAM), `512 MiB` private 1× 32-bit LPDDR4X/5
main memory, 4-endpoint 3-VC NoC, 8-to-16 lane UCIe-class host link, 64-byte
bursts on `mp64_extmem` and LM1's movement-engine NoC/link path, and no
direct MegaPad tile-operand reads from LM1 memory. This choice favors
building the general multi-cluster and isolated private-memory architecture
once so additional downstream consumers can attach without a later fabric
redesign.

**Inputs:** `megapad` @ `86161ec1`, `akashic` @ `c476b2bd`, `lm1` @ `865fd759`
(plus `lm1` @ `8500d64` for the thread-handover area delta).

## 1. Executive Summary

Actual RTL synthesis of both chips shows that LM1's core logic is far smaller
than MegaPad's, so LM1's die area is governed almost entirely by on-chip SRAM
and external memory PHYs rather than tile count. After cleaning up an
accidental 128×128 + 64×64 dual multiplier in `lm1_alu.sv` (`46` DSP48E1 down
to `16`) and sizing the inline-cache CAM at 16 entries (or an SRAM-backed
cache), one 4-thread LM1 tile takes `153.5 kGE` (`~0.154 MGE`). By comparison,
MegaPad's synthesized execution units—dominated by seven multi-format
FP16/BF16/FP32/FP64 and 64-lane integer tile engines—total `8.52 MGE` directly
synthesized (`~10.02 MGE` with a `1.50 MGE` allowance for un-flattened
container glues and four crypto peripherals), alongside `4.08 MiB` of internal
SRAM (of which `4.00 MiB` is dual-port Bank 0 and HBW math RAM). Eight LM1
tiles (`32` hardware threads) take `~1.28 MGE` of logic, roughly `13%` of
MegaPad's logic budget.

That logic-to-SRAM ratio points directly to a concrete product scale for
Leviathan: **one 8-tile cluster (`32` hardware threads) with `512 KiB` local
SRAM per tile and `8 MiB` cluster shared SRAM (`12.2 MiB` total on-chip
SRAM)**. In silicon, that configuration lands right around MegaPad's own die
area (`1.01×` at 5 nm, `1.22×` at 12 nm, `1.25×` at 28 nm without a dedicated
DRAM PHY; `1.49×–1.57×` with one 32-bit LPDDR PHY). Crucially, `12.2 MiB` of
on-chip SRAM absorbs Desk's full concurrent sandbox cap (`4` jobs × `1.40 MiB`
= `5.6 MiB`), the Lisp runtime and caches (`~1.5 MiB`), active search
frontiers, tile-work score buffers, and shared-heap GC mark bitmaps (even a
`128 MiB` shared heap needs only `2 MiB` of bitmap) without spilling to
external DRAM during normal operation. Keeping LM1's single-cluster topology
also avoids building and verifying an inter-cluster NoC and cross-cluster DMA
for a software workload whose peak concurrency is `8–16` active threads.

For main memory and the link, the bottleneck is MegaPad's currently serialized
single-beat 64-bit external-memory controller (`mp64_extmem.v`), which yields
only `33.3 MB/s` (`4.17 Mwords/s`) at `100 MHz` with a realistic 21-cycle
HyperRAM/SDRAM PHY. Upgrading `mp64_extmem` to 64-byte (8-word) bursts raises
usable bandwidth `6.2×` to `206.5 MB/s` (`25.8 Mwords/s`). Under that burst
controller, keeping LM1's cold backing store in MegaPad's `384 MiB` external
memory (**Option M1**) avoids a second DRAM package and PHY while holding
average shared-heap GC and interactive tile-work traffic below `3%` of
external-memory bandwidth, whereas adding a single 32-bit LPDDR channel
(**Option M2**, `~6.4 GB/s` usable) buys private-heap capacity and isolation
for large post-alpha symbolic workloads at `+25–48%` die area and higher
package complexity. Letting MegaPad's tile engines read feature operands
directly from LM1's memory **does not repay its hardware cost**: 64-byte
bursts on `mp64_extmem` cut the 64-candidate × 64-byte scoring batch from
`25,056` controller cycles to `4,046` cycles (`0.4%` of bandwidth at 100
batches/s) while simultaneously accelerating Desk, VRAM, and shared-heap GC
without adding a cross-chip read-fault surface.

---

## 2. RTL Synthesis Methodology and Measured Utilization

All logic figures below come from synthesizing the checked-in RTL with
`sv2v v0.0.13` and `Yosys 0.33` under strict per-module memory caps (`2 GiB`
virtual address limit) to prevent unbounded optimization blowups. Three
complementary measurements were run:

1. **Xilinx 7-series mapping (`synth_xilinx -family xc7`)** across all 19 LM1
   RTL blocks (including pre- and post-commit `43539a1` `lm1_control` and a
   single-multiplier `lm1_alu` variant) and 38 MegaPad RTL blocks. Wide array
   or datapath modules that exceeded `2 GiB` in Yosys's `opt_share` pass
   (`mp64_crc_isa`, `mp64_icache`, `mp64_nic`, `mp64_fp_half_lane`,
   `mp64_fp32_add_rne`, `mp64_fp32_feedback_rne`, `mp64_cluster` glue) were
   mapped with `hierarchy; proc; opt -fast; memory_collect; techmap; abc -lut 6`.
2. **Direct ASIC NAND2 gate-equivalent synthesis (`techmap; abc -g NAND`)** on
   13 representative LM1 and MegaPad modules, including all six FP units that
   account for most of MegaPad's tile-engine logic. Combinational NAND2 GE
   counts `$_NAND_` and `$_NOR_` at `1.0`, `$_NOT_` at `0.5`, `$_AND_`/`$_OR_`
   at `1.5`, and `$_XOR_`/`$_MUX_` at `2.5`; sequential flip-flops count at
   `6.0 GE/DFF`, and un-bit-blasted `DSP48E1` slices (used for 64×64
   multipliers) count at `2,000 GE/DSP` (`32 kGE` for a 16-DSP 64×64→128
   multiplier). Where a direct NAND2 measurement exists, the area model uses
   it directly instead of scaling through LUT counts.
3. **Pre-techmap LUT6 logic-depth proxy (`synth -run :fine; abc -lut 6; ltp -noff`)**
   across 14 LM1 and MegaPad modules to compare critical-path combinational
   depth relative to MegaPad's `100 MHz` clock target.

> [!NOTE]
> **Provenance boundary:** Yosys pre-route cell counts and topological LUT6
> levels measure structural RTL complexity and relative logic depth. They are
> not post-route physical timing closure or FPGA fit reports; per `PLAN.md`
> D8 (decided 2026-11-22), fitting an FPGA is not a gate.

### 2.1 Empirical ASIC NAND2 Calibration

| Module | Flow | LUTs | Direct Comb NAND2 GE | GE / LUT | DFFs |
|---|---|---:|---:|---:|---:|
| `lm1_crossbar` | `xc7` | 1,007 | 5,910 | 5.87 | 413 |
| `lm1_gc_copier` | `xc7` | 445 | 3,158 | 7.10 | 473 |
| `lm1_link` | `xc7` | 714 | 7,419 | 10.39 | 1,012 |
| `lm1_lsu` | `xc7` | 857 | 4,348 | 5.07 | 647 |
| `mp64_alu` | `xc7` | 2,210 | 8,861 | 4.01 | 0 |
| `mp64_chiplet_port` | `xc7` | 1,712 | 10,880 | 6.36 | 775 |
| `mp64_extmem` | `xc7` | 4,115 | 6,398 | 1.55 | 1,349 |
| `mp64_fp16_to_fp32` | `xc7` | 177 | 302 | 1.71 | 0 |
| `mp64_fp_divsqrt` | `xc7` | 4,510 | 15,522 | 3.44 | 374 |
| `mp64_fp16_bf16_exact_product` | `xc7` (+1 DSP) | 801 | 3,081 | 3.85 | 0 |
| `mp64_fp32_add_rne` | `fast-$lut` | 1,313 | 4,829 | 3.68 | 0 |
| `mp64_fp32_feedback_rne` | `fast-$lut` | 1,352 | 4,952 | 3.66 | 0 |
| `mp64_fp_half_lane` | `fast-$lut` | 8,842 | 12,464 | 1.41 | 0 |

Across the multiplier-free calibration blocks, the weighted mean is
`3.99 comb GE / XC7 LUT` and `1.93 comb GE / fast-$lut`. Measuring
`mp64_fp_half_lane` directly in NAND2 gates (`12,464 GE`) rather than scaling
its `8,842` unpacked `$lut` cells avoided a ~2× overestimate of MegaPad's
224 half-precision tile lanes.

### 2.2 LM1 Synthesized RTL Inventory (`lm1` @ `865fd759`)

| Block | Scope | LUTs | LUTRAM / BRAM | FFs | DSP48E1 | Est. Logic (kGE) | Notes |
|---|---|---:|---|---:|---:|---:|---|
| `lm1_control` (HEAD, w/ `43539a1`) | per tile | 10,040 | — | 4,832 | 0 | 69.1 | Includes 4-thread `parked_ctx` |
| `lm1_control` (`8500d64`, pre-`43539a1`) | *(delta ref)* | *(8,109)* | — | *(1,613)* | *(0)* | *(42.0)* | Handover delta: `+1,931` LUT, `+3,219` FF (`+27.0 kGE`) |
| `lm1_alu` (HEAD, dual mul) | per tile | 2,695 | — | 267 | 46 | 104.4 | Accidental 128×128 + 64×64 multipliers |
| `lm1_alu` (shared 64×64 signed mul) | *(8e cleanup)* | *(2,406)* | — | *(267)* | *(16)* | *(43.2)* | Saves `30` DSP48E1 (`-61.2 kGE`) per tile |
| `lm1_ic_table` (portable, 64-entry CAM) | *(HEAD ref)* | *(9,162)* | — | *(10,310)* | *(0)* | *(98.4)* | Full 64×161-bit FF CAM |
| `lm1_ic_table` (16-entry CAM) | per tile | 2,159 | — | 2,580 | 0 | 24.1 | `4×` smaller; SRAM-backed cache smaller still |
| `lm1_lsu` | per tile | 857 | — | 647 | 0 | 8.2 | Direct NAND2 (`4,348` comb GE + `647` DFF) |
| `lm1_msg_queue` | per tile | 455 | 44 LUTRAM | 48 | 0 | 2.1 | Dedicated `16 KiB` SRAM (4 × 512 × 64b) |
| `lm1_icache` | per tile | 219 | 35 LUTRAM, 2 BRAM36 | 65 | 0 | 1.3 | `8 KiB` data + tags |
| `lm1_perf_counters` | per tile | 212 | — | 576 | 0 | 4.3 | 9 × 64-bit counters |
| `lm1_regfile` | per tile | 130 | 88 LUTRAM | 0 | 0 | 0.5 | `1 KiB` (4 threads × 32 × 64b) |
| `lm1_branch` | per tile | 87 | — | 0 | 0 | 0.3 | Tag/nil/fixnum compare |
| `lm1_tmpl_table` | per tile | 68 | 88 LUTRAM | 0 | 0 | 0.3 | `2 KiB` (256 × 64b header templates) |
| `lm1_decoder` | per tile | 29 | — | 0 | 0 | 0.1 | Fixed 32-bit ISA decode |
| **Single LM1 tile (portable HEAD: 64-IC, 46-DSP)** | **per tile** | **23,954** | — | **16,745** | **46** | **288.9** | Uncleaned baseline |
| **Single LM1 tile (8e-cleaned: 16-IC, 16-DSP)** | **per tile** | **16,662** | — | **9,015** | **16** | **153.5** | **`-47%` logic** from two localized RTL fixes |
| `lm1_gc_engine_top` (scan+copy+fixup) | per cluster | 1,360 | — | 1,131 | 0 | 12.2 | Shared across all 8 tiles |
| `lm1_crossbar` (8-port SC arbiter) | per cluster | 1,007 | — | 413 | 0 | 8.4 | Direct NAND2 (`5,910` comb GE + `413` DFF) |
| `lm1_cluster` router & GC arbiter | per cluster | *(modeled)* | — | — | 0 | ~15.0 | Plus `2.25 KiB` `scan_fifo` + `32 KiB` card table SRAM |
| `lm1_link` + `lm1_link_boot` | per chiplet | 1,225 | — | 1,209 | 0 | 16.7 | Direct NAND2 on `lm1_link` (`7,419` GE + `1,012` DFF) |

**Three RTL findings directly surfaced by LM1 synthesis (for Part 8e):**

1. **Thread-handover area delta (`PLAN.md` 8e open item):** Commit `43539a1`
   (`parked_ctx[0..3]` in `lm1_control.sv`) added **`+1,931` LUTs (`+23.8%`)
   and `+3,219` FFs (`+199.6%`)**, or **`+27.0 kGE` per tile** (`+64.3%` of
   `lm1_control`). In exchange, `43539a1` lifted core utilization under
   50-cycle remote memory latency from `2%` to `81%`. Even with `parked_ctx`
   kept in flip-flops, `27 kGE` per tile is small in ASIC silicon (`~0.22 MGE`
   across 8 tiles = `<0.01 mm²` at 5 nm, `~0.15 mm²` at 28 nm), so keeping
   the handover is an easy win; packing `parked_ctx` into a tiny SRAM or
   trimming non-live fields can reclaim half those FFs later if desired.
2. **Accidental dual multiplier in `lm1_alu.sv`:** Lines 186 and 204
   instantiate both a 64×64 raw multiplier (`operand_a * operand_b`) and a
   separate unsigned **128×128** multiplier (`{{64{s}}, a} * {{64{s}}, b}`),
   consuming **`46` DSP48E1 per tile**. Multiplexing a single signed
   64×64→128 multiplier drops `lm1_alu` to **`16` DSP48E1** (`-61.2 kGE/tile`),
   and a 4-cycle radix-16 iterative multiplier inside this multi-cycle core
   would trim another `~20–25 kGE/tile`.
3. **Inline-cache CAM sizing and stale FPGA override:** The portable 64-entry
   `lm1_ic_table.sv` expands to `10,310` FFs (`98.4 kGE/tile`), whereas a
   16-entry CAM is `24.1 kGE` and a 64-entry 2-way set-associative SRAM table
   would cost `<8 kGE`. Separately, `lm1/rtl/target/xilinx7/rtl/lm1_msg_queue.sv`
   is missing the `wr_full` and `rd_empty` ports added to portable `lm1_cpu.sv`.

### 2.3 MegaPad-64 Synthesized RTL Inventory (`megapad` @ `86161ec1`)

MegaPad's standard die (`mp64_soc.v`) instantiates **4 full cores**, **4
private tile/TACC engines**, **3 microcore clusters** (12 microcores + 3
shared FPU/MUL/CRC/SHA2/tile engines), **`4.08 MiB` internal SRAM** (4 ×
`1 MiB` 512b/64b dual-port banks + caches/dicts/scratchpads/buffers), bus and
external-memory fabric, one chiplet port, peripherals, and crypto blocks.

| Subsystem | Qty | Synthesized LUTs (ea.) | FFs (ea.) | DSP48 (ea.) | Subsystem Logic (MGE) | Provenance |
|---|---:|---:|---:|---:|---:|---|
| Full core units (`alu`, `bitfield_t1`, `crc`, `sha2`, `fpu`, `mul`, `string`, `dict`, `icache_ctrl`) | 4 | 36,000 | 4,858 | 47 | **0.984** | Synthesized (`mp64_bitfield` Tier-2 cleaned; raw as-is adds `19.1k` LUTs/core = `+0.30 MGE`) |
| Private tile engines (`tacc`, 32× `fp_half_lane`, 32× `fp16_exact`, 2× `fma_unit`, 2× `divsqrt`, 33× `widen`, 16× `feedback`, 21× `fp32_add`) | 4 | 403,714 | 3,045 | 60 | **3.668** | Direct NAND2 on all 6 FP units + XC7 on `tacc` & `fma_unit` |
| Microcore clusters (`cluster_glue`, 4× ucore `alu`+`bf_t1`, shared `fpu`+`mul`+`crc`+`sha2`+`tile`) | 3 | 448,332 | 11,597 | 104 | **3.609** | Direct NAND2 + XC7 + fast `$lut` on `cluster_glue` |
| Bus, memory ctrl, `extmem`, `extmem_arb`, `tile_port_arbiter`, `chiplet_port`, `mailbox`, DMA arb | 1 | 22,542 | 9,343 | 0 | **0.140** | Direct NAND2 on `extmem` & `chiplet_port`, XC7 on rest |
| Peripherals (`uart`, `timer`, `rtc`, `trng`, 4× `disk`, `nic_ctrl`) | 1 | 14,202 | 4,887 | 0 | **0.084** | XC7 + `-nomem2reg` on `nic_ctrl` (3 KiB RX/TX in SRAM) |
| Crypto (`mp64_wots`) | 1 | 3,854 | 2,705 | 0 | **0.032** | XC7 synthesized |
| **Synthesized MegaPad subtotal** | — | — | — | **740** | **8.519** | Lower bound before un-synthesized container glues |
| Modeled allowance: 4× `cpu_glue` (`0.16`), 12× `cpu_micro_glue` (`0.30`), 7× `tile_glue` integer SIMD (`0.84`), `tacc_transfer` + `aes`/`sha3`/`ntt`/`kem` (`0.20`) | — | — | — | — | **+1.500** | Transparent allowance for modules that hit 2 GiB/timeout in `opt` |
| **MegaPad SoC Total Logic** | — | — | — | — | **~10.02 MGE** | `4.003 MiB` DP SRAM + `0.078 MiB` SP SRAM = **`4.081 MiB`** |

**MegaPad RTL note:** `mp64_bitfield.v` currently synthesizes to **`19,493`
LUTs** per full core (`371` LUTs with `ENABLE_TIER2=0`) because `BEXT`/`BDEP`
are written as 64-step unrolled combinational loops rather than a butterfly
network or multi-cycle FSM; the baseline above uses Tier-1 + clean logic so
accidental RTL bloat on MegaPad does not artificially inflate LM1's budget.
Similarly, `mp64_mul_xilinx7.v` instantiates two separate 64×64 multipliers
(signed and unsigned, `32` DSP48E1) rather than one shared 65×65 multiplier.

### 2.4 Pre-Techmap Logic-Depth Timing Comparison

| Chip | Module | Longest Path (LUT6 levels) | Architectural Clock Implication |
|---|---|---:|---|
| LM1 | `lm1_decoder` | 3 | Trivial timing margin |
| LM1 | `lm1_branch` | 6 | Trivial timing margin |
| LM1 | `lm1_gc_copier` / `scanner` / `fixup` | 7 / 8 / 9 | Short FSM paths; easily >`300 MHz` in 28 nm, >`1 GHz` in 5 nm |
| LM1 | `lm1_link` | 17 | Comparable to `mp64_extmem_arb` (`19`) |
| LM1 | `lm1_ic_table` (16-entry) | 20 | CAM priority mux; shrinks with SRAM set-associative IC |
| LM1 | `lm1_lsu` | 30 | Combinational region/card-table decode; one pipeline cut halves it |
| LM1 | `lm1_crossbar` | 32 | 8-port combinational grant + atomic path; comparable to `mp64_bus` |
| MegaPad | `mp64_extmem` | 11 | Registered PHY staging |
| MegaPad | `mp64_alu` | 12 | Single-cycle 64-bit ALU |
| MegaPad | `mp64_extmem_arb` | 19 | Weighted RR client arbiter |
| MegaPad | `mp64_chiplet_port` | 22 | 8-range parallel bounds check |
| MegaPad | `mp64_bus` | 34 | 10-master QoS bus arbiter |

LM1's longest paths (`30–32` LUT6 levels in `lm1_lsu` and `lm1_crossbar`, plus
combinational multiply in `lm1_alu` which is already flagged for 2–3 cycle
pipelining in its comments) match MegaPad's `mp64_bus` (`34` levels). LM1 can
comfortably run **at or well above MegaPad's `100 MHz` system clock** on any
ASIC node (`100–300 MHz` in 28 nm, `0.5–1.0+ GHz` in 12 nm / 5 nm); running
LM1 at `200–500 MHz` (2×–5× MegaPad's clock) readily hides its 3–6 cycle
multi-cycle instruction floor without pushing timing closure.

---

## 3. Silicon Area Budget Relative to MegaPad

To avoid anchoring D8 to a single speculative foundry node, the area model
evaluates **28 nm** (mature low-cost node), **12 nm FinFET** (mid-range
chiplet node), and **5 nm** (the node used in `lm1/spec/04-soc.md` §12.2), and
focuses on the **dimensionless ratio `LM1 / MegaPad`**, which stays stable
across nodes.

**Explicit density assumptions** (published foundry bitcell/transistor
densities with `~70%` placed logic utilization, `~35%` SRAM macro peripheral
overhead, `1.4×` dual-port 8T over single-port 6T SRAM, and `+25%` chip-level
clocking/power/pad overhead):

| Parameter | 28 nm | 12 nm | 5 nm |
|---|---:|---:|---:|
| Placed logic density (`MGE / mm²`) | 1.5 | 6.5 | 28.0 |
| Single-port 6T SRAM macro (`mm² / MiB`) | 1.85 | 0.72 | 0.24 |
| Dual-port 8T SRAM macro (`mm² / MiB`) | 2.60 | 1.00 | 0.34 |
| Die-to-die link PHY (16-lane UCIe-class, `mm²`) | 1.5 | 0.8 | 0.4 |
| External DRAM PHY (1× 32-bit LPDDR4X/5, `mm²`) | 6.0 | 3.5 | 2.0 |
| 1× HBM PHY (1024-bit, `mm²`, ref `04-soc.md` §12.2) | *(18.0)* | *(12.0)* | 10.0 |

**MegaPad-64 reference die area** (`10.02 MGE` logic + `4.003 MiB` DP SRAM +
`0.078 MiB` SP SRAM + 1× die-to-die PHY + 1× external-memory PHY):

- **28 nm:** `6.68` logic + `10.55` SRAM + `7.50` PHY × `1.25` = **`30.9 mm²`** (synth-only floor `29.7 mm²`)
- **12 nm:** `1.54` logic + `4.06` SRAM + `4.30` PHY × `1.25` = **`12.4 mm²`** (synth-only floor `12.1 mm²`)
- **5 nm:** `0.36` logic + `1.38` SRAM + `2.40` PHY × `1.25` = **`5.2 mm²`** (synth-only floor `5.1 mm²`)

**Context on the `40 mm²` freed by dropping sidekick tiles (Decision 38):**
In `lm1/spec/04-soc.md` §12.2, the old standalone 256-tile LM-1 estimated
`~460–500 mm²` at 5 nm (with `~40 mm²` for SIMD sidekick tiles and `~40 mm²`
for 4 HBM PHYs). Measured against actual synthesized RTL, MegaPad's entire die
at 5 nm is only **`~5.2 mm²`**, so the `40 mm²` freed by Decision 38 is
**`7.7×` MegaPad's entire 5 nm die** (`16×–20×` smaller than the old 256-tile
standalone spec). A chiplet die-area budget of **`0.8×–1.6×` MegaPad** sits
well inside the area freed by dropping sidekick tiles and external I/O, while
keeping the two chiplets physically balanced in one multi-chip package.

### 3.1 Iso-Area Comparison: Tile Count vs. On-Chip SRAM vs. Memory PHY

Each LM1 tile carries its configurable local SRAM plus `27 KiB` of dedicated
structures (`8 KiB` I-cache, `16 KiB` message queues, `2 KiB` template table,
`1 KiB` regfile). Each cluster carries its dual-port shared SRAM plus
`34.25 KiB` (`32 KiB` card table + `2.25 KiB` scanner FIFO).

| Candidate Configuration | Tiles | HW Thr | Total SRAM | Logic (MGE) | 28 nm (`×MP`) | 12 nm (`×MP`) | 5 nm (`×MP`) | Fits 4×1.4M Sandbox? |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Old Standalone Spec (`32×8`, 256K/2M, 4×HBM) | 256 | 1024 | 135.8 MiB | 40.92 | 500.1 (`16.2×`) | 213.5 (`17.3×`) | 101.1 (`19.5×`) | Yes (far above system scale) |
| Current RTL 1-Cluster (`1×8`, 256K/2M, shared) | 8 | 32 | 4.2 MiB | 1.28 | 14.6 (`0.47×`) | 5.8 (`0.47×`) | 2.1 (`0.40×`) | **No** (spills on 2 jobs) |
| `1×4`, 512K/tile + 4M cluster (shared) | 4 | 16 | 6.1 MiB | 0.67 | 20.4 (`0.66×`) | 8.1 (`0.65×`) | 2.9 (`0.56×`) | **No** (tight/spills) |
| `1×8`, 512K/tile + 4M cluster (shared) | 8 | 32 | 8.2 MiB | 1.28 | 25.8 (`0.83×`) | 10.1 (`0.81×`) | 3.5 (`0.68×`) | **Tight** (spills at 4 max) |
| `1×4`, 1 MiB/tile + 8M cluster (shared) | 4 | 16 | 12.1 MiB | 0.67 | 38.0 (`1.23×`) | 14.9 (`1.20×`) | 5.2 (`1.00×`) | **Yes** (comfort) |
| **`1×8`, 512K/tile + 8M cluster (shared, M1)** | **8** | **32** | **12.2 MiB** | **1.28** | **38.8 (`1.25×`)** | **15.1 (`1.22×`)** | **5.2 (`1.01×`)** | **Yes (comfort)** |
| **`1×8`, 512K/tile + 8M cluster (+LPDDR, M2)** | **8** | **32** | **12.2 MiB** | **1.28** | **46.3 (`1.50×`)** | **19.4 (`1.57×`)** | **7.7 (`1.49×`)** | **Yes (comfort)** |
| `1×8`, 1 MiB/tile + 8M cluster (shared) | 8 | 32 | 16.2 MiB | 1.28 | 48.0 (`1.55×`) | 18.7 (`1.51×`) | 6.4 (`1.24×`) | **Yes** (large nursery) |
| `1×8`, 1 MiB/tile + 8M cluster (+LPDDR) | 8 | 32 | 16.2 MiB | 1.28 | 55.5 (`1.80×`) | 23.0 (`1.86×`) | 8.9 (`1.73×`) | **Yes** (large nursery) |
| `2×8`, 512K/tile + 4M/cl (shared, NoC) | 16 | 64 | 16.5 MiB | 2.57 | 49.6 (`1.61×`) | 19.1 (`1.55×`) | 6.6 (`1.27×`) | **Yes** (adds NoC) |
| `2×8`, 512K/tile + 8M/cl (+LPDDR, NoC) | 16 | 64 | 24.5 MiB | 2.57 | 83.1 (`2.69×`) | 33.5 (`2.71×`) | 12.5 (`2.41×`) | **Yes** (adds NoC) |

**Key iso-area takeaway (answering D8 Question 1 & Question 2):**
Compare `1×4` with `1 MiB`/tile + `8 MiB` cluster (`12.1 MiB`, `1.00×–1.23×` MP)
against `1×8` with `512 KiB`/tile + `8 MiB` cluster (`12.2 MiB`, `1.01×–1.25×`
MP). Because 4 extra LM1 tiles add only `0.61 MGE` of logic (`+0.5 mm²` at
28 nm, `+0.12 mm²` at 12 nm, `+0.03 mm²` at 5 nm), **doubling the core count
from 4 tiles (16 threads) to 8 tiles (32 threads) at the same `12.2 MiB` SRAM
budget increases total die area by only `~2%`**, while preserving the exact
8-tile single-cluster crossbar RTL already verified in `lm1/rtl/cluster/`.
Conversely, moving from 1 cluster to 2 clusters (`16` tiles) adds a full
inter-cluster NoC, cross-cluster DMA, and memory-ordering surface for thread
counts Leviathan's workloads do not saturate.

**Suggested `512 KiB` per-tile and `8 MiB` cluster SRAM layout** (software-partitioned, matching `spec/04-soc.md` §4.2 & §5.2):

- **Per-tile SRAM (`512 KiB`, plus `27 KiB` dedicated I-cache / HW queues / templates / RF):**
  `256 KiB` nursery (`64 KiB`/thread, `4×` the old `64 KiB`), `128 KiB` thread
  stacks (`32 KiB`/thread, `2×` old), `96 KiB` hot data, `16 KiB` card table
  (1 B per 64 B card covers `1 MiB`), `16 KiB` runtime scratch/trap tables.
- **Cluster shared SRAM (`8 MiB` dual-port):**
  `6.25 MiB` old-gen private heap, `512 KiB` method cache, `256 KiB` interned
  symbol table, `256 KiB` work queues, `256 KiB` lent tile-work result images
  (holds up to `1,024` simultaneous 256-byte `TACC.STORE` score images), and
  `512 KiB` GC mark bitmaps (covers `32 MiB` of shared heap directly; grows
  out of old-gen up to `2 MiB` for a `128 MiB` shared heap).

---

## 4. Leviathan Workload Footprints, Touch Ratios, and Memory Traffic

All four shipped Fantasy Engine configurations (`desktop`, `everyday`,
`publishing`, `study`) provision **`384 MiB` of MegaPad external memory** at a
`100 MHz` system clock.

### 4.1 External-Memory Controller Bandwidth Envelope

MegaPad's `mp64_extmem.v` + `mp64_extmem_arb.v` currently serve one 64-bit
word per transaction (`2` controller cycles + `1` arbiter gap + PHY latency),
serializing tile 512-bit requests into 8 beats with strict priority over CPU
and chiplet clients.

| Memory / Controller Configuration | Cycles / Beat | Aggregate Bandwidth | 64×64B Score Batch I/O |
|---|---:|---:|---:|
| Current `mp64_extmem` (ideal 1-cycle PHY, 1-word beat) | 4 cyc / 8 B | `200.0 MB/s` (`25.0 Mwords/s`) | `4,096` cyc (`41 µs`) |
| Current `mp64_extmem` (21-cycle HyperRAM/SDRAM, 1-word beat) | 24 cyc / 8 B | **`33.3 MB/s`** (`4.17 Mwords/s`) | **`24,576` cyc (`246 µs`)** |
| Upgraded `mp64_extmem` (21-cycle init + 8-word 64B burst) | 31 cyc / 64 B | **`206.5 MB/s`** (`25.8 Mwords/s`) | **`3,968` cyc (`40 µs`)** |
| Dedicated LM1 1× 32-bit LPDDR4X-3200 (`50%` eff.) | independent | **`~6,400 MB/s`** | *(private heap only)* |

Desk's own background external-memory demand during active 15–30 Hz UI
rendering (`~200k–500k` cycles/frame, `~10–20%` external-memory accesses for
userland Forth dictionary/buffers) is roughly `0.2–0.5 Mwords/s` (`1.6–4.0
MB/s`): `5–12%` of the current single-beat 21-cycle controller, or `<2%` with
64-byte bursts.

### 4.2 Workload 1: Sandbox Jobs (`akashic/toolchain/image/desk.py`)

Desk's shipped `_DESK_SANDBOX_POLICY` caps the sandbox at **`4` concurrent
jobs**, `10 s` wall time, `1,000,000` VM instructions, `16,384` value ops, and
`1 MiB` copy budget. Each job has hard memory caps of `1 MiB` linear memory,
`256 KiB` output arena (`16,384` nodes), `64 KiB` input (`4,096` nodes), `64
KiB` output result, `8 KiB` data stack (`1,024` cells), and `256` call/loop
frames: **`~1.40 MiB` worst-case active footprint per job, or `~5.6 MiB` for 4
concurrent maximum-size jobs**.

- Under the old toy-scale SRAM (`256 KiB`/tile + `2 MiB` cluster), even two
  max-size jobs overflow old-gen and spill continuously across the link
  (`10–40 MB/s`), contending with Desk on the single-beat `33.3 MB/s` port.
- Under **`512 KiB`/tile + `8 MiB` cluster (`12.2 MiB` SRAM)**, all 4
  concurrent max-size jobs plus the Lisp runtime fit on-chip. Only job
  inputs/outputs (`≤128 KiB/job`) cross the link: at 4 jobs/s, `<0.5 MB/s`
  (`1.5%` of single-beat 21-cycle extmem, `0.25%` of burst extmem).

### 4.3 Workload 2: Desk Managed Data & GC Traffic

Shared managed objects **always live in MegaPad external memory** regardless
of D8 (Decisions 28 and 37), because MegaPad cores cannot read LM1 memory.
Study's shipped astronomy corpus is `772 KiB` (`22` NASA sources); an alpha
concept map is `~500–5,000` concepts (`~5k–50k` objects at ~48 B average =
`0.2–2.3 MiB`), while post-alpha Investigation scales to `200k–1M` objects
(`9–46 MiB`).

A full mark reads `~6.25` words per live object (header + 5 fields + handles)
at `~25` MegaPad clocks per single-beat link access (`chiplet-interconnect-plan.md`
§8), or `~35` clocks per 8-word burst. Crucially, an external-heap mark bitmap
takes only **1 bit per 8-byte word (`1/64` of heap size)**—just `4 KiB` for
Study alpha, `146 KiB` for a 200k-object graph, and `732 KiB` even for 1M
objects (`46 MiB`). Keeping the mark bitmap in LM1's `8 MiB` cluster SRAM
removes the `~2×` external-bitmap penalty noted in `spec/05-memory-gc.md`
§12.11 **even without dedicated LM1 DRAM**.

| Managed-Data Scale | Shared Heap | Mark Bitmap | MegaPad UI Reads | LM1 Mutator + GC (avg) | Full Mark (1w / 64B burst) | Avg ExtMem Share (1w / 64B) |
|---|---:|---:|---:|---:|---:|---:|
| Study alpha (`~5k` objects) | 0.2 MiB | 4 KiB | 36k w/s | 13k w/s | 7.8 ms / 1.4 ms | 0.3% / 0.1% |
| Study large (`~50k` objects) | 2.3 MiB | 37 KiB | 72k w/s | 73k w/s | 78.1 ms / 13.7 ms | 1.7% / 0.3% |
| Investigation (`200k` objects, 60 s GC) | 9.2 MiB | 146 KiB | 90k w/s | 266k w/s | 312.5 ms / 54.7 ms | 6.4% / 1.0% |
| Large Investigation (`1M` objects, 120 s GC) | 45.8 MiB | 732 KiB | 90k w/s | 665k w/s | 1,563 ms / 273 ms | 15.9% / 2.6% |

**Touch-ratio conclusion (addressing `chiplet-interconnect-plan.md` §10):**
In Study (alpha), MegaPad reads shared objects `1×–3×` as often as LM1. In
large post-alpha Investigation graphs, periodic GC scanning raises LM1's word
count above MegaPad's UI reads, yet average bandwidth stays at `1.0–2.6%` of a
64-byte burst controller (`6.4–15.9%` single-beat). Keeping shared objects in
MegaPad external memory remains sound, and **giving LM1's movement engines a
burst-capable path to the host link** (Part 8b) cuts full-mark latency `~5.7×`
while `mp64_extmem_arb`'s QoS bandwidth cap protects Desk frames during active
collections. Because shared objects stay in MegaPad memory under every D8
option, **dedicated LM1 DRAM does not speed up shared-heap GC**.

### 4.4 Workload 3: Borrowed Tile Work & Direct Tile-Operand Reads from LM1

Per `akashic/docs/search/scored-search.md` and `chiplet-interconnect-plan.md`
§7, scores (`256 B` per 64 candidates) already bypass MegaPad external memory
via `TACC.STORE` into LM1's lent cluster SRAM (`~39–50` cycles). Feature
inputs cross MegaPad external memory twice (written by LM1, read by the tile
engine): `~1,044` transactions (`512` writes + `512` reads + `20` queue words)
for a 64-candidate batch with 64-byte feature rows.

| Search Workload | ExtMem Tx / Batch | Single-Beat 21c (cyc / % BW) | 64B Burst 21c (cyc / % BW) | Tile Compute |
|---|---:|---:|---:|---:|
| Study link suggestions (indexed 8 B, 10 batches/s) | 148 | 3,552 cyc (`0.04%`) | 574 cyc (`0.01%`) | ~5,000 cyc |
| Daybook planner (16 B linear, 20 batches/s) | 276 | 6,624 cyc (`0.13%`) | 1,070 cyc (`0.02%`) | ~4,000 cyc |
| Daybook planner (64 B 2-layer net, 20 batches/s) | 1,044 | 25,056 cyc (`0.50%`) | 4,046 cyc (`0.08%`) | ~20,000 cyc |
| Workshop puzzle solver (64 B, 100 batches/s) | 1,044 | 25,056 cyc (`2.51%`) | 4,046 cyc (`0.40%`) | ~20,000 cyc |
| Stress: flat-out 64 B solver (2,500 batches/s, 1 tile eng.) | 1,044 | 25,056 cyc (`62.6%`) | 4,046 cyc (`10.1%`) | ~20,000 cyc |

**Verdict on letting MegaPad's tile engines read operands from LM1 memory:**
**No — it does not repay the hardware work.**

1. For Study (indexed vectors in MegaPad's `3 MiB` HBW math RAM), Daybook, and
   interactive Workshop searches (100 batches/s = `6,400` candidates/s),
   feature-row traffic is **`0.04%–2.5%`** even on today's un-upgraded
   single-beat controller.
2. Only continuous, unindexed 64-byte-row stress saturates single-beat
   `mp64_extmem` (`62.6%`), and upgrading `mp64_extmem` to 64-byte bursts
   drops that exact same stress case to **`10.1%`** (`4,046` cycles/batch vs.
   `20,000` tile compute cycles) while also accelerating Desk, VRAM, and
   shared-heap GC.
3. By contrast, adding tile-operand reads from LM1 requires a new bidirectional
   link read channel, a lent-read range checker and Port-B read path in
   `lm1_link`/`lm1_cluster`, and window-read routing with timeout quarantine in
   `mp64_tile_port_arbiter` and `mp64_chiplet_port`—while exposing MegaPad's
   stalling tile pipeline to remote chiplet read faults.

### 4.5 Physical Link Lane Sizing (`chiplet-interconnect-plan.md` §6)

Peak link demand (burst shared-heap GC + tile-work feature rows + cold spills)
is bounded by MegaPad's `206.5 MB/s` burst external memory at `100 MHz` (or up
to `~1.6 GB/s` if a future MegaPad clocks at `400–800 MHz` with DDR). A single
standard-package **UCIe-class 16-lane link at 4 GT/s** provides `8.0 GB/s` raw
(`~6.4 GB/s` effective per direction—**`31×`** MegaPad's 100 MHz burst extmem),
and even a compact **8-lane @ 4 GT/s** (`3.2 GB/s` effective) provides **`15×`**
headroom. Either fits comfortably in `<1.5 mm²` at 28 nm (`<0.4 mm²` at 5 nm).

---

## 5. D8 Options and Recommendation

The study reduces D8 to a concrete choice over three parameters (with 32 GiB /
4× HBM3E set aside on area and system-RAM proportionality—its PHYs alone are
`~7.7×` MegaPad's entire 5 nm die for `85×` Leviathan's `384 MiB` system RAM):

### Question 1 & 2: On-Chip SRAM and Tile / Cluster Topology

| Option | Topology | On-Chip SRAM | Area vs. MegaPad (M1 / M2) | Pros & Cons |
|---|---|---|---|---|
| **T1 (Recommended)** | **1 cluster × 8 tiles** (`32` HW threads) | **`512 KiB`/tile + `8 MiB` cluster** (`12.2 MiB` total) | `1.01–1.25×` (M1) / `1.49–1.57×` (M2) | Fits all 4 concurrent max sandbox jobs + runtime + mark bitmaps on-chip; matches existing 8-tile RTL crossbar with zero NoC complexity; 2× thread headroom over peak workload |
| **T2 (Generous 1-Cluster)** | 1 cluster × 8 tiles (`32` HW threads) | `1 MiB`/tile + `8 MiB` cluster (`16.2 MiB` total) | `1.24–1.55×` (M1) / `1.73–1.86×` (M2) | Doubles per-tile nursery (`512 KiB`) and hot-object space (`320 KiB`) for allocation-heavy Lisp/Uroko tasks at `+24–30%` area over T1; still zero NoC |
| **T3 (Dual-Cluster)** | 2 clusters × 8 tiles (`64` HW threads) | `512 KiB`/tile + `8 MiB`/cluster (`24.5 MiB` total) | `1.93–2.45×` (M1) / `2.41–2.71×` (M2) | Doubles concurrency and on-chip capacity, but roughly doubles die area over MegaPad and requires designing, building, and verifying an inter-cluster NoC and cross-cluster DMA in Part 8b/8e/8g |

### Question 3: Main Memory Placement

| Option | Backing Memory | Added Die Area & Package | Behavior on Leviathan Workloads |
|---|---|---|---|
| **M1 (Recommended)** | **MegaPad's external memory over the link** (no LM1 DRAM; matches `PLAN.md` 8b expectation) | `0 mm²` extra PHY; single DRAM subsystem in package | Normal sandbox (`≤5.6 MiB`), search trees, score buffers, and shared-heap mark bitmaps stay inside LM1's `12.2 MiB` on-chip SRAM. Cold private spills and shared-heap GC share MegaPad's `384 MiB` external RAM; depends on upgrading `mp64_extmem` to 64-byte bursts + giving LM1's movement engines a burst link path |
| **M2 (Private LPDDR)** | **Dedicated 1× 32-bit LPDDR4X/5 channel** (e.g. `256–512 MiB` private RAM on LM1) | `+6.0` / `+3.5` / `+2.0 mm²` (28/12/5 nm); second DRAM channel on package | Isolates large private Lisp/Uroko heaps (`>8 MiB`, e.g. heavy post-alpha symbolic reasoning) at `~6.4 GB/s` without touching Desk's `384 MiB` RAM; does **not** accelerate shared-heap managed data or borrowed tile work |

### Recommended D8 Resolution (for Maintainer Sign-Off)

1. **Adopt T1 + M1:** **1 cluster × 8 tiles (`32` hardware threads), `512 KiB`
   local SRAM per tile, `8 MiB` cluster shared SRAM (`12.2 MiB` total), backed
   by MegaPad's external memory over an 8-to-16 lane UCIe-class link** (with
   **T1 + M2** as the clean alternative if large `>8 MiB` private symbolic
   heaps are a hard requirement for post-alpha Investigation).
2. **Do not add tile-operand reads from LM1 memory.** Instead, schedule
   64-byte burst support on MegaPad's `mp64_extmem` (already wired with
   `phy_burst_len`) and give LM1's movement engines a burst-capable host-link
   path in Part 8b/8e.
3. **Carry the three synthesis cleanups into Part 8e:** fix `lm1_alu.sv`'s
   accidental 128×128 + 64×64 dual multiplier (`46`→`16` DSP48E1), replace the
   64-entry FF CAM `lm1_ic_table` with a 16-entry CAM or SRAM-backed
   2-way cache, and keep commit `43539a1`'s 4-thread handover (`+27 kGE/tile`).

---

## 6. 2026-12-30 HEAD Re-Synthesis Addendum (Post-Part 8e/8g)

Following the maintainer's selection of **T3 + M2** (2 clusters × 8 tiles, `24.5 MiB` on-chip SRAM, `512 MiB` private LPDDR4X/5) and completion of Part 8e/8g RTL (required Family 8 capabilities, `RAW_MASK` + raw stack, 2-word `HDR_EXTENDED`, 64-byte burst GC engines, 4-endpoint 3-VC NoC, `mp64_extmem` 64-byte bursts with per-beat QoS, and `mp64_chiplet_port` 64-byte `rq_buf`), all 17 changed or added RTL modules across `lm1` and `megapad` were re-synthesized with Yosys 0.33 and `sv2v v0.0.13` (using the same XC7 + direct ABC NAND2 + `ltp` LUT6 flow as § 2).

### 6.1 Two Portable-RTL Synthesis Fixes Landed on `lm1`

Initial HEAD synthesis surfaced two portable-RTL issues that were fixed and verified across the full LM-1 Verilator suite (`70/70` single-core, `16/16` differential streams, `40/40` GC, `12/12` cluster, `41/41` 2-cluster SoC, `150/150` + `159/159` + `29/29` host-link & joint chiplet benches):

1. **`lm1_icache.sv` portable SRAM inference:** Replaced the 2D async-read `data_store[0:127][0:7]` array and blocking async reset loop on `tag_store` (which previously expanded into `65,536+` flip-flops in portable Yosys) with two `lm1_sram_sp` synchronous single-port macros (`1024×64` = `8 KiB` data; `128×56` = `0.88 KiB` tags) plus a `128`-bit resettable valid mask. Portable synthesis runs in `8.4 s` at **`4.24 kGE`** (`10` LUT6 levels, `3.0` BRAM36).
2. **`lm1_control.sv` & `lm1_pkg.sv` datapath sharing:** Replaced `enum`-typed `opcode_t` casts (327 `sv2v_cast_A54E3` calls) with typed `logic` parameters and factored `lm1_control.sv` into an acyclic 4-layer datapath with 4 shared 64-bit adders, 2 shared 64-bit unsigned comparators, dedicated register-read addressing, and a centralized `raw_mask_n` write combiner. `proc_mux` dropped from `4,670` signals (`483 s`) to `2,015` signals (`74 s`), coarse optimization collapsed `18,615` cells to `2,407`, and full ABC NAND2 completed without OOM at **`136.3 kGE`** (`27` LUT6 levels).

### 6.2 Full 17-Module HEAD Delta Table

| Module | XC7 LUT | FF | DSP / BRAM | Direct NAND2 (`kGE`) | LUT6 Depth |
|---|---:|---:|---|---:|---:|
| `lm1_control` *(shared datapath)* | 21,332 | 7,647 | — | **136.3** | 27 |
| `lm1_alu` *(shared 64×64 mul)* | 2,409 | 267 | 16 DSP | **43.2** *(DSP)* / **56.5** *(bit-blasted)* | 51 |
| `lm1_lsu` | 1,244 | 647 | — | **8.2** | 26 |
| `lm1_perf_counters` | 266 | 576 | — | **7.9** | 26 |
| `lm1_icache` *(`lm1_sram_sp`)* | 783 | 256 | 3.0 BRAM | **4.2** | 10 |
| `lm1_ic_table` *(2-way `lm1_sram_sp`)* | 559 | 263 | 5 BRAM (`1.25 KiB`) | **4.1** | 19 |
| `lm1_decoder` | 36 | 0 | — | **0.2** | 3 |
| `lm1_gc_scanner` | 922 | 468 | — | **8.8** | 26 |
| `lm1_gc_copier` | 1,542 | 1,243 | — | **17.9** | 26 |
| `lm1_gc_fixup` | 1,251 | 549 | — | **12.1** | 26 |
| `lm1_gc_engine_top` *(all 3)* | 4,203 | 2,391 | — | **41.5** | 26 |
| `lm1_crossbar` | 1,024 | 398 | 5 LRAM | **8.4** | 26 |
| `lm1_noc` *(4-EP, 3-VC)* | 3,028 | 679 | — | **18.0** | 15 |
| `lm1_link` | 714 | 1,017 | — | **13.5** | 12 |
| `mp64_extmem` *(64B bursts)* | 4,673 | 1,361 | — | **16.6** | 4 |
| `mp64_extmem_arb` *(per-beat QoS)* | 813 | 61 | — | **3.1** | 9 |
| `mp64_chiplet_port` *(64B `rq_buf`)* | 2,221 | 2,337 | — | **17.5** | 14 |

### 6.3 Updated `T3 + M2` Area Totals

- **MegaPad-64:** `e2ddd644` added `+4.1 kGE` (`~10.03 MGE` total), keeping total die area at **`5.2 / 12.4 / 30.9 mm²`** (`5 / 12 / 28 nm`).
- **LM-1 per tile:** **`207.3 kGE`** (DSP-mode; `220.6 kGE` pure bit-blasted NAND2) + `512 KiB` local SRAM + `29.13 KiB` dedicated SRAM (`8 KiB` I$ data + `0.88 KiB` I$ tags + `1.25 KiB` IC table + `16 KiB` MsgQ + `2 KiB` templates + `1 KiB` regfile).
- **LM-1 per cluster extra:** **`64.9 kGE`** (`8.4` crossbar + `41.5` 64B GC engines + `15.0` router/DMA) + `8 MiB` DP SRAM + `34.25 KiB` card/FIFO.
- **LM-1 chiplet fabric:** **`49.7 kGE`** (`18.0` NoC + `13.5` host link + `3.2` boot + `15.0` LPDDR controller).
- **LM-1 `T3 + M2` total (`3.50 MGE` logic + `24.52 MiB` SRAM):**

| Node | Logic (`mm²`) | SP SRAM `8.52 MiB` | DP SRAM `16.0 MiB` | UCIe + LPDDR PHY | Active (`mm²`) | Total (`+25%`) | Ratio vs. MegaPad |
|---|---:|---:|---:|---:|---:|---:|---:|
| **5 nm** | `0.12` (`1.2%`) | `2.05` | `5.44` | `0.40 + 2.00` | `10.01` | **`~12.5 mm²`** | `2.41×` (`5.2 mm²`) |
| **12 nm** | `0.54` (`2.0%`) | `6.14` | `16.00` | `0.80 + 3.50` | `26.97` | **`~33.7 mm²`** | `2.72×` (`12.4 mm²`) |
| **28 nm** | `2.33` (`3.5%`) | `15.77` | `41.60` | `1.50 + 6.00` | `67.20` | **`~84.0 mm²`** | `2.72×` (`30.9 mm²`) |

Even with the full Family 8 capability datapath, `RAW_MASK` / raw stack, 64-byte burst GC engines, and 3-VC NoC measured at HEAD, logic remains **`1.2%–3.5%`** of LM-1's active silicon area (`+0.0` to `+0.9 mm²` across 5–28 nm relative to the earlier projection). All `lm1` specs were normalized from premature `Revision 0.2` labels back to `Revision 0.1` for the unreleased `0.1.0` baseline.
