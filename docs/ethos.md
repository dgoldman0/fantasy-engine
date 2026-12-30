<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Engineering ethos

Fantasy Engine is built as one vertical system across hardware, operating system, libraries, and desktop. Owning every layer lets the design uphold a compact set of architectural commitments everywhere, rather than compensating in software for assumptions baked into commodity hardware or mainstream OS privilege models.

## Deterministic, non-speculative execution

Neither MegaPad-64 nor LM-1 relies on out-of-order execution, speculative branch prediction, data caches, or a global cache-coherence directory. Execution latency is explicit and bounded: MegaPad reads memory uncached, and LM-1 hides remote SRAM, LPDDR, and host-link latency through 4-way fine-grained multithreading over per-home sequential consistency. Removing speculative state and coherence directories removes whole classes of timing side channels and unpredictable tail latency by construction.

## Hardware-enforced hard QoS

Most systems isolate memory spaces while leaving shared bus and memory bandwidth to best-effort scheduling, allowing background jobs to starve interactive work. Fantasy Engine isolates time as well as space, enforcing bounded service directly in hardware at every shared bottleneck:

- **MegaPad-64 bus and external-memory arbiters** combine weighted turns with per-65,536-cycle bandwidth limits, charging 64-byte bursts per beat so DMA or chiplet transfers cannot crowd out interactive full cores.
- **LM-1's 4-endpoint, 3-virtual-channel NoC** enforces strict priority (`control > GC > mutator`) with bounded anti-starvation and atomic 64-byte burst locks, while host-link staging buffers decouple link stalls from MegaPad external memory.

Interactive responsiveness does not depend on software behaving politely; the fabric guarantees bounded access regardless of workload.

## Zero ambient authority

Every boundary in the stack defaults to deny and requires an explicit, narrow, revocable grant:

- **Bus masters and host link:** MegaPad's disk controller and chiplet port bridge only access memory ranges explicitly lent to them. Out-of-range or read-only accesses fault at the bridge (`FAULT_ADDR`/`FAULT_INFO`) without touching memory.
- **Compute and sandboxing:** LM-1 enforces Family 8 hardware capabilities, `RAW_MASK` anti-forgery, read-only permission propagation across loads, and User/Supervisor separation for sandboxed jobs and Uroko tasks.
- **Language layer:** Uroko checks declared stack effects and kinds statically, rejects mutable escape from read-only task inputs, and manages cross-chip references through explicit windows and handles.
- **User environment:** Desk organizes work into **Practices** instead of ambient application silos. Installing an applet or binding a file grants no authority on its own; each Practice declares what applets, scripts, and the Agent can read, mutate, or persist, and every external action requires explicit user approval.

## Fail-closed rigor

Performance never comes from dropping checks, and no subsystem muddles through corrupt, inconsistent, or unsupported state. When an invariant fails, the operation refuses and leaves existing state intact:

- **Storage:** Before its first write on a mounted `ext4` volume, Akashic's driver walks every file and metadata structure to validate exact single-owner consistency against the block bitmaps, checks hardware CRC32C metadata checksums, rejects any feature outside its exact profile, and stages every change in JBD2 ([the ext4 driver](ext4.md)).
- **Cryptography and transport:** Hardware entropy health checks, caller-owned spans, strict TLS state boundaries, key-scratch zeroing on return, and fail-closed refusal on contention or capacity limits keep partial state from leaking across boundaries.
- **Fault containment:** A double trap on LM-1 halts only the faulting thread fail-closed. It preserves the original fault cause and PC, leaving sibling threads undisturbed.

## Purpose-built heterogeneity

Instead of stretching one monolithic out-of-order core across incompatible workloads, Leviathan pairs two small, specialized architectures over shared memory:

- **MegaPad-64** handles predictable systems work, I/O, storage, display, cryptography, and 512-bit SIMD tile arithmetic.
- **LM-1** handles tagged dynamic objects, single-instruction nursery allocation, pipeline write barriers, inline-cached dispatch, 64-byte burst GC movement engines, and capability-isolated execution.

MegaPad treats LM-1 as another checked bus-mastering device on uncached memory ([MegaPad and the 1802](1802-lineage.md)). Both chips operate directly on shared lent ranges without data-copying serialization layers or coherence directories.

## Cut waste, respect real bounds

Efficiency comes from removing redundant work and replacing special cases with one general mechanism—such as `MFTOKEN1` pre-tokenized modules on the system volume, a shared signed multiplier and 2-way SRAM inline-cache table in LM-1, or a single renderer-neutral UI projection serving both rich viewers and plain terminals—while keeping every guard on the hot path.

Memory and buffers size from caller-provided storage, hardware geometry, or volume metadata rather than guessed constants. Fixed caps exist only where a wire protocol, on-disk format, or physical resource budget sets one.

## A unified, work-centered environment

Above BIOS, the operating system, standard libraries, `ext4` driver, desktop, and applets form one coherent Forth and Uroko stack sharing one dictionary and execution model. Desk centers on Practices rather than isolated applications; **Control** exposes live components, operations, services, tasks, and files in one addressable interactive session; and **Workshop** exposes the shipped library sources alongside a writable module workspace so you can inspect, edit, build, and reload code live without modifying the installed system volume.

## Real-hardware cost discipline

Every architectural and software decision is judged first by its cost on target silicon—die area, on-chip SRAM budget, bus bandwidth, and deterministic cycle counts—rather than hiding guest complexity behind host-side shortcuts. Host simulator accelerations are kept explicitly separate from guest architectural semantics so the system remains buildable as real hardware.
