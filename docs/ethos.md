<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Engineering ethos

Fantasy Engine is built as one vertical system across hardware, operating system, libraries, and desktop. Owning every layer lets the architecture enforce one compact set of invariants from silicon to shell.

## Deterministic, non-speculative execution

MegaPad-64 and LM-1 execute strictly in order with explicit, bounded latency: MegaPad reads memory uncached, and LM-1 hides remote SRAM, LPDDR, and host-link latency through 4-way fine-grained multithreading over per-home sequential consistency. Omitting out-of-order speculation, data caches, and coherence directories keeps timing deterministic and removes whole classes of speculative side channels by construction.

## Hardware-enforced hard QoS

Fantasy Engine isolates time as well as space, enforcing bounded service directly in hardware at every shared bottleneck:

- **MegaPad-64 bus and external-memory arbiters** combine weighted turns with per-65,536-cycle bandwidth limits, charging 64-byte bursts per beat so interactive full cores retain guaranteed service alongside DMA and chiplet traffic.
- **LM-1's 4-endpoint, 3-virtual-channel NoC** enforces strict priority (`control > GC > mutator`) with bounded anti-starvation and atomic 64-byte burst locks, while host-link staging buffers decouple link stalls from MegaPad external memory.

The fabric guarantees bounded interactive access in hardware across every workload.

## Zero ambient authority

Every boundary in the stack defaults to deny and requires an explicit, narrow, revocable grant:

- **Bus masters and host link:** MegaPad's disk controller and chiplet port bridge access only memory ranges explicitly lent to them. Out-of-range or read-only accesses fault at the bridge (`FAULT_ADDR`/`FAULT_INFO`), leaving memory untouched.
- **Compute and sandboxing:** LM-1 enforces Family 8 hardware capabilities, `RAW_MASK` anti-forgery, read-only permission propagation across loads, and User/Supervisor separation for sandboxed jobs and Uroko tasks.
- **Language layer:** Uroko checks declared stack effects and kinds statically, rejects mutable escape from read-only task inputs, and manages cross-chip references through explicit windows and handles.
- **User environment:** Desk organizes work into **Practices**, each declaring the exact files, feeds, applets, scripts, and Agent actions permitted for that work. Every grant is explicit and revocable, and every external action requires user approval.

## Fail-closed rigor

Every check stays on the active path. When an invariant fails, the operation refuses and leaves existing state intact:

- **Storage:** Before its first write on a mounted `ext4` volume, Akashic's driver walks every file and metadata structure to validate exact single-owner consistency against the block bitmaps, checks hardware CRC32C metadata checksums, rejects any feature outside its exact profile, and stages every change in JBD2 ([the ext4 driver](ext4.md)).
- **Cryptography and transport:** Hardware entropy health checks, caller-owned spans, strict TLS state boundaries, key-scratch zeroing on return, and fail-closed refusal on contention or capacity limits keep partial state from leaking across boundaries.
- **Fault containment:** A double trap on LM-1 halts only the faulting thread fail-closed. It preserves the original fault cause and PC, leaving sibling threads undisturbed.

## Purpose-built heterogeneity

Leviathan pairs two small, specialized architectures over shared memory:

- **MegaPad-64** handles predictable systems work, I/O, storage, display, cryptography, and 512-bit SIMD tile arithmetic.
- **LM-1** handles tagged dynamic objects, single-instruction nursery allocation, pipeline write barriers, inline-cached dispatch, 64-byte burst GC movement engines, and capability-isolated execution.

MegaPad treats LM-1 as another checked bus-mastering device on uncached memory ([MegaPad and the 1802](1802-lineage.md)). Both chips operate directly on shared lent memory at native physical addresses.

## Cut waste, respect real bounds

Efficiency comes from removing redundant work and unifying overlapping paths into one general mechanism—such as `MFTOKEN1` pre-tokenized modules on the system volume, a shared signed multiplier and 2-way SRAM inline-cache table in LM-1, or a single renderer-neutral UI projection serving both rich viewers and plain terminals—while keeping every guard on the hot path.

Memory and buffers size directly from caller-provided storage, hardware geometry, or volume metadata. Fixed caps exist only where a wire protocol, on-disk format, or physical resource budget sets one.

## A unified, work-centered environment

Above BIOS, the operating system, standard libraries, `ext4` driver, desktop, and applets form one coherent Forth and Uroko stack sharing one dictionary and execution model. Desk centers on Practices; **Control** exposes live components, operations, services, tasks, and files in one addressable interactive session; and **Workshop** pairs read-only shipped library sources with a writable module workspace for live editing, building, and reloading.

## Real-hardware cost discipline

Every architectural and software decision is judged first by its cost on target silicon—die area, on-chip SRAM budget, bus bandwidth, and deterministic cycle counts. Host simulator accelerations stay strictly separate from guest architectural semantics so the full system remains buildable as real hardware.
