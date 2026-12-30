<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Configurations & CLI

Every Fantasy Engine machine is defined by a single strict-schema TOML file (`configuration.toml`) and managed through the `fantasy-engine` command.

## Configuration schema

The image tool (`akashic/toolchain/image/configuration.py`) rejects unknown tables, unknown keys, and type mismatches on every non-Practice table so typos fail at build time. The `[practice]` tables are passed verbatim to the guest's `practice-enroll.f` during build, which validates every row and aborts the build with the exact table, row, and key on any error.

### `[configuration]`

Required header describing the machine:

```toml
[configuration]
format = 1
title = "Everyday"
description = "Daily workspace with notes, calendar, news feeds, and Bluesky."
```

- `format` (integer, required): Must be `1`.
- `title` (string, required): Display title used in `list` output and the viewer window title bar.
- `description` (string, optional): Short summary carried into the session manifest.

### `[practice]`

Defines the Practice enrolled on the user volume. At least one `[[practice.entry]]` is required, and no component ID may appear twice across `entry` and `offer`:

- `[[practice.entry]]` (`component`): Applet opened in a tile at boot and listed in the launcher.
- `[[practice.offer]]` (`component`): Applet offered in the launcher without opening at boot.
- `[[practice.script]]` (`code`, plus policy fields): Native Practice script resolved against the shipped script catalog (`org.akashic.script.delivery-draft`, `org.akashic.script.study-concepts`, and devtools test scripts).
- Additional `[practice]` tables (`agent`, `[[practice.resident]]`, `[[practice.binding]]`, `[[practice.preset]]`, `[[practice.grant]]`, `[[practice.operation]]`, `[[practice.lending]]`, `[[practice.publisher]]`, `[[practice.schedule]]`) are validated directly by the guest enrollment engine (`akashic/docs/runtime/practice-enroll.md`).

Shipped applet component IDs:

- `org.akashic.pad`
- `org.akashic.fexplorer`
- `org.akashic.daybook`
- `org.akashic.grid`
- `org.akashic.streams`
- `org.akashic.library.applet`
- `org.akashic.conceptmap`
- `org.akashic.control`
- `org.akashic.agent`

### `[control]`

Optional table enabling Workshop's interactive Forth and Uroko session inside Control:

```toml
[control]
session = "forth-uroko"
```

Requires `org.akashic.control` in `practice.entry` or `practice.offer`. Loads `uroko.f` and `tui/applets/control/forth.f` at boot. Grant Control read access to places with role `modules` to load code, and write access to a workspace place to build `.ft` token files.

### `[agent]`

Required whenever `org.akashic.agent` is an entry or offer; forbidden otherwise:

```toml
[agent]
providers = ["anthropic", "openai"]
```

Valid provider names: `"anthropic"` (Messages API), `"openai"` (Responses API), and `"scripted"` (offline deterministic provider). When multiple providers are listed, the Agent exposes a Provider selector in the listed order and stores separate settings per provider.

### `[machine]`

Hardware sizing for MegaPad-64:

```toml
[machine]
memory-mib = 384
cores = 2
```

- `memory-mib` (integer, default `384`): External RAM in MiB.
- `cores` (integer, `1`–`4`, default `1`): Active MegaPad-64 full cores.

Every machine launched via `fantasy-engine run` also attaches the LM-1 chiplet (`lm1_chiplet.so`) in Leviathan multi-class mode (`runtime=1,mem=512K,heap_block=0x10000,region_bytes=0x400`).

### `[volumes.user]` and `[volumes.system]`

Controls volume sizing, source inclusion, and initial host-to-guest folder seeding:

```toml
[volumes.user]
size-mib = 64

[[volumes.user.folder]]
path = "/documents"
from = "akashic:assets/samples/desktop"

[volumes.system]
keep-source = false
all-shipped-libraries = false
```

- `[volumes.user] size-mib` (integer, default `64`, minimum `16`): Size of `machine-user.img` in MiB.
- `[[volumes.user.folder]]` / `[[volumes.system.folder]]`: Copies a host directory (`from`) recursively into `path` inside the target volume. Plain `from` paths resolve relative to `configuration.toml`; `akashic:` and `megapad:` prefixes resolve inside those component trees. User-volume folders copy once when `machine-user.img` is first created; system-volume folders copy on every rebuild. Paths may not contain whitespace, duplicate another folder entry, or target the Practice records place.
- `[volumes.system] keep-source` (boolean, default `false`): Keeps `.f` source modules alongside `.ft` token modules on the read-only system volume.
- `[volumes.system] all-shipped-libraries` (boolean, default `false`): Populates the system volume with all 697 shipped Akashic library modules regardless of whether the configuration's applets load them at boot.

### `[viewer]`

Default geometry for `session_viewer.py` (stored in the session manifest; changing these does not require rebuilding volume contents beyond manifest regeneration):

```toml
[viewer]
cols = 160
rows = 48
font-size = 16
```

Defaults: `cols = 160`, `rows = 48`, `font-size = 16`.

### `[network]` and `[[network.forward]]`

Controls the user-mode `slirp` NIC:

```toml
[network]
enabled = true
local-access = false

[[network.forward]]
guest-port = 80
```

- `enabled` (boolean, default `false`): Enables outbound internet access through `slirp`.
- `local-access` (boolean, default `false`, requires `enabled = true`): Allows the guest to reach the host loopback and local network. Desk warns on every boot while enabled.
- `[[network.forward]] guest-port` (integer `1`–`65535`, at most one entry, requires `enabled = true`): Exposes Desk's web listener on `127.0.0.1:<host-port>` chosen at runtime and persisted in `forward.json`. Both `fantasy-engine` and Desk warn on every boot while forwarding is active.

### `[desk.*]` and `[user-volume]`

Overrides values in Desk's read-only settings file (`system.toml` on `machine-settings.img`). Keys must match the schema and types of `akashic/akashic/tui/applets/desk/system.toml`:

| Table & Key | Type | Default | Effect |
|---|---|---|---|
| `[desk.rich-terminal] safe-mode` | bool | `false` | Rebuilds every frame in full with all integrity checks |
| `[desk.rich-terminal] full-refresh-quiet-ms` | int | `1000` | Quiet period before a full-capture verification sweep |
| `[desk.rich-terminal] full-refresh-interval-ms` | int | `5000` | Maximum interval between verification sweeps |
| `[desk.library] pack-size-bytes` | int | `0` | Library pack cutoff in bytes (`0` = automatic) |
| `[desk.volumes] settle-quiet-ms` | int | `2000` | Idle period before Desk flushes dirty volumes home |
| `[desk.clock] time-zone` | string | `""` | POSIX TZ rule string (e.g. `EST5EDT,M3.2.0,M11.1.0`); empty seeds from host local time zone on every `run` |
| `[user-volume] safe-mode` | bool | `false` | Forces immediate sync and diagnostic invariants on every `ext4` mutation |

`[desk.network]` and `[desk.web]` are managed exclusively through `[network]` and `[[network.forward]]` and cannot be set directly in `[desk.*]`.

## Session manifest

Each build writes `machine-session.json` alongside `machine.img`. It records the four volume filenames (`boot`, `settings`, `system`, `user`), hardware sizing (`ram_kib`, `ext_mem_mib`, `vram_mib`, `full_cores`), backend (`simulator`), rich-terminal policies, viewer geometry, title and description, network switches (`enabled`, `local_access`, `forward_port`), and `built_from` (component commits or workspace dirty digests, configuration SHA-256, seed-folder digest, and journey flag). `fantasy-engine run` checks `built_from` before booting and rebuilds automatically whenever inputs change.

## CLI reference

```text
fantasy-engine list     [--data-dir DIR]
fantasy-engine build    NAME [--journey] [SOURCE-OPTIONS] [--data-dir DIR]
fantasy-engine run      NAME [--no-viewer] [--debug-access] [--journey] [SOURCE-OPTIONS] [--data-dir DIR]
fantasy-engine new      NAME FROM [SOURCE-OPTIONS] [--data-dir DIR]
fantasy-engine doctor   [SOURCE-OPTIONS]
fantasy-engine prepare  [--components FILE] [--cache-dir DIR]
```

### Subcommands

- **`list`**: Prints all shipped and user-created configurations with their status (`built` or `not built`) and title.
- **`build NAME`**: Assembles components if needed and builds `machine.img`, `machine-settings.img`, `machine-system.img`, `machine-session.json`, and (on first build only) `machine-user.img`.
- **`run NAME`**: Rebuilds automatically if stale, refreshes Desk's settings volume with the current host time zone and any forwarded localhost port, starts MegaPad's simulator with the LM-1 chiplet, and attaches the viewer. Stops the server when the viewer closes.
- **`new NAME FROM`**: Copies configuration `FROM` into `<data-dir>/configurations/<NAME>/configuration.toml` (names match `[a-z0-9][a-z0-9-]{0,62}`) for customization.
- **`doctor`**: Checks host platform (`Linux x86-64-v2`), Python 3.13, `git`, `make`, C++17 compiler, `pkg-config` + `libslirp` + `GLib`, `e2fsprogs >= 1.47.0`, and optional fallback fonts.
- **`prepare`**: Clones/updates the component commits pinned in `components.toml` into the cache and compiles their native libraries without building a machine image.

### Common options

- **`--no-viewer`** (`run`): Starts the simulator server and prints the Unix socket path without opening the GUI window; runs until interrupted (`Ctrl+C`).
- **`--debug-access`** (`run`): Enables memory inspection and execution control over the session socket (development only; disables crash-dump protection).
- **`--journey`** (`build`, `run`): Builds with the Agent's `scripted` provider and recorded network fixtures for deterministic offline testing. A subsequent normal `run` automatically rebuilds for real use.
- **`--workspace DIR`**: Development mode. Uses live `megapad`, `akashic`, and `lm1` checkouts under `DIR` (native parts must already be built) instead of cached lockfile commits.
- **`--components FILE`**: Path to an alternate `components.toml` lockfile.
- **`--cache-dir DIR`**: Override component cache directory (default `~/.cache/fantasy-engine`).
- **`--data-dir DIR`**: Override configuration data directory (default `$XDG_DATA_HOME/fantasy-engine` or `~/.local/share/fantasy-engine`).
