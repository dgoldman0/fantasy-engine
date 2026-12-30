<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Getting started

`fantasy-engine` builds and runs each configuration as a self-contained virtual machine on Leviathan (MegaPad-64 paired with the LM-1 chiplet). A configuration is a single TOML file specifying the Practice, applets, memory, cores, storage volumes, viewer geometry, network switches, and Desk settings.

## Host requirements

Fantasy Engine runs on Linux (`x86-64-v2` or newer) and on Windows under WSL2 with WSLg for the viewer window. Building from source requires:

- **Python 3.13** (`uv` manages an isolated 3.13 runtime without root access)
- **Build toolchain:** `git`, `make`, a C++17 compiler, `pkg-config`, `libslirp` headers, and `GLib 2.0` headers
- **`e2fsprogs >= 1.47.0`** (`mkfs.ext4`, `e2fsck`, `debugfs`, `dumpe2fs`, `tune2fs`)
- **Optional fallback fonts:** `fontconfig` and Noto font families for scripts outside the bundled monospace font

## Installing

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. Install system packages (Ubuntu 24.04 / Debian 12):

   ```bash
   sudo apt install git build-essential pkg-config libslirp-dev libglib2.0-dev e2fsprogs
   ```

   For broader Unicode coverage in the viewer, add:

   ```bash
   sudo apt install fontconfig fonts-noto-core fonts-noto-cjk fonts-noto-color-emoji
   ```

3. Clone the repository and install the CLI tool in editable mode:

   ```bash
   git clone https://github.com/dgoldman0/fantasy-engine.git
   cd fantasy-engine
   uv tool install --python 3.13 --editable .
   ```

4. Check host prerequisites:

   ```bash
   fantasy-engine doctor
   ```

`doctor` reports one line per check: `ok`, `missing` (with the package or fix), or `advice` (optional improvements such as fallback fonts). It exits nonzero while any required dependency is missing.

## Running a configuration

List the available configurations and whether each has been built:

```bash
fantasy-engine list
```

The `0.1.0` release ships five configurations:

```text
desktop     (shipped, not built)
everyday    (shipped, not built)
publishing  (shipped, not built)
study       (shipped, not built)
workshop    (shipped, not built)
```

Start one with `run`:

```bash
fantasy-engine run everyday
```

The first run clones `megapad`, `akashic`, and `lm1` at the commits pinned in `components.toml` into `~/.cache/fantasy-engine/` and compiles their native extensions (`_megaforth_native`, `_mp64_slirp`, and `lm1_chiplet.so`). That assembly takes roughly a minute and is reused across configurations and subsequent runs.

`run` then builds the configuration's disk volumes (about ten seconds), boots the simulator server with the LM-1 chiplet attached, and opens the viewer window. Closing the viewer stops the machine and flushes its volumes to disk.

To pre-assemble components without building a machine, run `fantasy-engine prepare`. To build volumes without booting, run `fantasy-engine build NAME`.

## Volume layout and persistence

Each configuration stores its state in one private directory:

```text
~/.local/share/fantasy-engine/configurations/<name>/
├── machine.img           # Boot volume (MP64FS, rebuilt on change)
├── machine-settings.img  # Desk settings volume (MP64FS, rebuilt on change)
├── machine-system.img    # Read-only ext4 system volume (token modules, rebuilt on change)
├── machine-user.img      # Read-write JBD2 ext4 user volume (created once, preserved)
├── machine-session.json  # Session manifest consumed by server and viewer
├── built-from.json       # Recorded component commits and mode
├── forward.json          # Persisted localhost port (when [[network.forward]] is set)
└── machine.lock          # Advisory run/build lock
```

`machine-user.img` holds your documents, Practice records, applet stores, and keyring. It is created on the first build and preserved across rebuilds. Rebuilds triggered by updated component commits, configuration changes, or seed-folder updates replace only the boot, settings, and system volumes and update the Practice enrollment in place without touching user data.

Use `--data-dir DIR` and `--cache-dir DIR` to relocate the configuration and component trees.

### Host-side inspection and backup

Because `machine-user.img` is standard `ext4`, standard Linux tools inspect and check it offline while the machine is stopped:

```bash
e2fsck -n ~/.local/share/fantasy-engine/configurations/everyday/machine-user.img
debugfs -R "ls -l /documents" ~/.local/share/fantasy-engine/configurations/everyday/machine-user.img
```

Always shut the machine down before copying or inspecting `machine-user.img`. Copying the configuration directory backs up the entire machine, including its keyring as sealed at that point in time.

## Creating your own configuration

Copy any shipped or existing configuration under a new name:

```bash
fantasy-engine new mine everyday
```

`new` prints the path to `~/.local/share/fantasy-engine/configurations/mine/configuration.toml`. Edit that file and launch it with `fantasy-engine run mine`. Each configuration gets its own isolated `machine-user.img` on first build.

See [Configurations & CLI](configurations.md) for the full TOML schema and [Desk & Practices](desk-and-practices.md) for the shipped environments and authority model.

## Security, keyring, and network boundaries

### Host isolation and file permissions

The guest OS has no internal user accounts and stores documents and applet records unencrypted on `machine-user.img`. Anyone with read access to the configuration directory can read those files; anyone with write access can alter what the guest boots, including the passphrase prompt.

`fantasy-engine` creates configuration and runtime directories with mode `0700` and volume files with mode `0600`. `run` refuses to start if group or world permissions are open. The simulator server listens on a Unix domain socket inside `$XDG_RUNTIME_DIR/fantasy-engine/` (falling back to `<data-dir>/run/`) and accepts connections only from the same UID. Keep backups private and out of shared or synced folders.

### Keyring and passphrases

Saved external account credentials (such as Bluesky session tokens) are sealed in Desk's keyring (`/keyring.bin`) under a root key derived from a passphrase you choose. Agent provider API keys are kept in guest memory only and re-entered after reboot.

- The first time an applet needs to seal a credential, Desk prompts for a passphrase (minimum 8 characters, entered twice).
- On subsequent boots, Desk prompts when a sealed credential is first needed (`Esc` defers the prompt until requested again). Key derivation intentionally takes several seconds on the guest; progress is shown while unlocking.
- Press `Alt+K` at any time to open the Keyring screen to initialize, unlock, lock, change the passphrase (preserving sealed credentials), or reset the keyring.
- There is no recovery backdoor or key escrow. Because an offline attacker on a host CPU can test passphrases much faster than the guest derives them, choose a high-entropy passphrase (four or more random words). If lost, **Start over** resets the keyring without touching documents or applet records; saved accounts must be signed in again.

### Networking, local access, and port forwarding

Networking is off unless `[network] enabled = true`. Even when enabled, the user-mode `slirp` stack blocks connections to the host loopback and local subnet unless `local-access = true` is explicitly set; when `local-access` is enabled, both `fantasy-engine` and Desk display a warning on every boot.

Inbound access from the host requires an explicit `[[network.forward]]` entry (as in `publishing`):

```toml
[network]
enabled = true

[[network.forward]]
guest-port = 80
```

At launch, `run` binds a free port on `127.0.0.1` (remembered in `forward.json` across runs while available), writes the authority into Desk's settings volume, and prints the URL (e.g., `http://127.0.0.1:41234/`). Because any local host user can reach `127.0.0.1:PORT`, both the CLI and Desk warn on every boot while forwarding is active.

### Debug access and host swap

- Without `--debug-access`, the server keeps its memory out of crash dumps and rejects debug inspection over the socket. Passing `fantasy-engine run NAME --debug-access` allows any process running as your host user to inspect guest memory (including unlocked keys) and pause, step, or reset the machine; use it only during development.
- Guest memory lives in the simulator process's virtual address space. On a host with unencrypted disk swap, live guest secrets can be paged to disk; use encrypted swap or disable swap where confidentiality matters.

## Troubleshooting

- **WSL2 viewer fails to open:** Check that WSLg is active (`echo "$DISPLAY"` and `echo "$WAYLAND_DISPLAY"`), and update WSL (`wsl --update`) if graphical windows fail to appear.
- **`e2fsprogs` version check fails:** Older distributions (such as Ubuntu 22.04) ship `e2fsprogs` 1.46.x. `fantasy-engine` requires `e2fsprogs >= 1.47.0` for consistent `mkfs.ext4` directory population and `orphan_file` handling. Install a `1.47+` build or point `AKASHIC_E2FSPROGS_TOOL_DIR` at a directory containing `1.47+` binaries.
- **`x86-64-v2` CPU flag missing:** Native extensions compile with `-march=x86-64-v2` (`CMPXCHG16B`, `LAHF/SAHF`, `POPCNT`, `SSE3`–`SSE4.2`). In a VM, set the guest CPU model to `host` or `x86-64-v2` rather than a legacy `qemu64` baseline.
- **Missing glyphs in CJK or emoji text:** Install `fontconfig`, `fonts-noto-core`, `fonts-noto-cjk`, and `fonts-noto-color-emoji` and re-run `fantasy-engine doctor`.
- **Network timeout behind a corporate proxy or strict firewall:** The `slirp` NIC uses host TCP/UDP sockets directly and respects host routing; check outbound connectivity from the host shell and check that `[network] enabled = true` is set in `configuration.toml`.
- **Configuration locked (`is in use`):** Only one `build` or `run` command may hold a configuration's `machine.lock` at a time. Close any running viewer or `--no-viewer` server for that configuration before rebuilding.
