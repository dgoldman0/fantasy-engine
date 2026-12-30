<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Fantasy Engine

Fantasy Engine is a self-contained computer designed from the hardware architecture up: two cooperating processors packaged as **Leviathan** (**MegaPad-64** and **LM-1**), a Forth BIOS and operating system (**KDOS**), the **Akashic** standard library, the **Desk** desktop environment, and **Uroko**, a statically checked systems and task language bridging both chips. Version `0.1.0` runs in MegaPad's hosted simulator alongside LM-1's C++ chiplet model on 64-bit x86 Linux and Windows (WSL2/WSLg), presented through a rich-terminal viewer window or a plain text terminal.

## Stack at a glance

| Layer | Role |
|---|---|
| **MegaPad-64** | 64-bit Forth-oriented SoC (up to 4 full cores, 3×4 micro-clusters, 512-bit SIMD tile engine, hardware crypto and CRC32C, uncached memory, hard-QoS arbiters). Drives display, storage, networking, OS, and dense math. |
| **LM-1** | 16-tile (64-thread) dynamic-object processor chiplet (`24.5 MiB` on-chip SRAM, `512 MiB` private LPDDR4X/5, 3-VC hard-QoS NoC, 64-byte burst GC engines, required Family 8 hardware capabilities). Runs capability-isolated sandboxes, managed object graphs, and Lisp/Uroko tasks over shared lent memory. |
| **KDOS & BIOS** | 593-word subroutine-threaded Forth BIOS, KDOS kernel, block/volume layer, cooperative scheduler, and loadable TCP/TLS 1.3 stack. |
| **Akashic & Desk** | 697 shipped Forth modules across 26 groups, `ext4`/JBD2 storage driver, tiling desktop (`Desk`), four visual appearances, and shipped applets (`Pad`, `File Explorer`, `Daybook`, `Grid`, `Streams`, `Library`, `Concept Map`, `Control`, `Agent`). |
| **Practices** | Capability-scoped work environments (`desktop`, `everyday`, `workshop`, `study`, `publishing`) that bind files, feeds, scripts, and explicit, revocable permissions separately from installed applets. |
| **Uroko** | Checked stack effects, kinds, managed-data windows/handles, and cross-chip `TASK`/`AWAIT` offload built directly on BIOS Forth and LM-1's on-chip Lisp runtime. |

## Quickstart

Fantasy Engine requires 64-bit x86-64 (`x86-64-v2`) Linux or Windows under WSL2/WSLg, Python 3.13+, `git`, `make`, a C++17 compiler (GCC 11+ or Clang 12+), `pkg-config` with `libslirp` and `GLib` headers, and `e2fsprogs` 1.47.0 or later.

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) (supplies CPython 3.13 if your host Python is older):

   ```sh
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. Install native build dependencies (Ubuntu 24.04 / Debian 12):

   ```sh
   sudo apt install git build-essential pkg-config libslirp-dev libglib2.0-dev e2fsprogs
   ```

   For script and symbol fallback in the viewer, install `fonts-noto-core`, `fonts-noto-cjk`, and `fonts-noto-color-emoji`.

3. Clone and install the `fantasy-engine` CLI:

   ```sh
   git clone https://github.com/dgoldman0/fantasy-engine.git
   cd fantasy-engine
   uv tool install --python 3.13 --editable .
   ```

4. Check host prerequisites and run a configuration:

   ```sh
   fantasy-engine doctor
   fantasy-engine list
   fantasy-engine run everyday
   ```

The first `run` fetches the locked component commits from [components.toml](components.toml), compiles MegaPad's native extensions and LM-1's chiplet library, builds the machine's volumes, and opens the viewer window. Closing the viewer shuts the machine down and preserves its `ext4` user volume.

## Documentation

### Use it
- [Getting started](docs/getting-started.md) — installation, running configurations, host-side `ext4` backups, keyring and image security, and troubleshooting.
- [Desk, Practices, and applets](docs/desk-and-practices.md) — tiling desktop, the five shipped configurations, capability and approval boundaries, Agent presets, and every shipped applet.
- [Configurations and CLI](docs/configurations.md) — `configuration.toml` schema, custom machines, port forwarding, and full `fantasy-engine` CLI reference.

### Build on it
- [Programming Fantasy Engine](docs/programming.md) — Forth, Uroko, KDOS, `Control` interactive sessions, Workshop `Pad` → `Control` `MFTOKEN1` builds, and LM-1 tasks, sandboxing, and managed data.
- [Shipped library reference](docs/libraries.md) — inventory of the 697 shipped Akashic library modules by layer.

### Architecture and design
- [Engineering ethos](docs/ethos.md) — deterministic non-speculative execution, hardware-enforced hard QoS, zero ambient authority, fail-closed rigor, and real-hardware cost discipline.
- [System architecture](docs/architecture.md) — Leviathan (`MegaPad-64` + `LM-1`), host-link lent memory, unified 48-bit addressing, managed-data holds, hard QoS, APT-1 rich terminal, and volume layout.
- [MegaPad and the 1802](docs/1802-lineage.md) — how RCA CDP1802 bus-mastering and uncached memory shaped MegaPad's I/O and LM-1's shared-memory link.
- [The ext4 driver](docs/ext4.md) — Akashic's Forth `ext4`/JBD2 driver, mount-time block-ownership validation, exact feature profile, and crash semantics.

## Component repositories

Each layer is developed in its own public repository and pinned in [components.toml](components.toml):

- [MegaPad-64](https://github.com/dgoldman0/megapad) — processor architecture, RTL, BIOS, KDOS, Uroko, emulator, and hosted simulator.
- [Akashic](https://github.com/dgoldman0/akashic) — Forth standard libraries, `ext4` driver, Practices runtime, Desk, applets, and image toolchain.
- [LM-1](https://github.com/dgoldman0/lisp-machine-LM1) — dynamic-object processor specification, RTL, C++ chiplet module, assembler, Lisp compiler, and bootable chiplet runtime.

## License and community

Code and hardware designs are licensed under **Apache-2.0**; documentation is licensed under **CC BY 4.0** (REUSE 3.3 compliant). Discussion takes place in the Tinkerers Guild channel on the [Barayin-Adamah Discord server](https://discord.gg/AnrXxhs3b2).
