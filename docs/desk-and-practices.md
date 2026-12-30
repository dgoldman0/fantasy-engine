<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Desk & Practices

Desk is the tiled workspace shell of Fantasy Engine. A Practice is the authority boundary wrapped around it: it defines which applets launch or appear on the launcher, which places and resources each component may access, which automated scripts may run, and what the Agent may propose or do.

## Desk workspace

Desk tiles visible applets dynamically across the usable screen above a one-row taskbar.

- **Dynamic tiling:** With `N` visible tiles, Desk computes a balanced grid (`cols = ceil(sqrt(N))` in vertical-preference mode, `rows = ceil(sqrt(N))` in horizontal-preference mode) separated by 1-cell dividers.
- **Full-frame mode:** Expands the focused applet to the full workspace while peers continue ticking in the background. Switching focus transfers full-frame expansion to the newly focused applet.
- **Launcher and taskbar:** The taskbar lists live slots at the left and the Practice's offered applets (plus pinned catalog entries) in the hotbar: `<Label>` available, `[Label]` running, `(Label)` disabled, and `!Label!` quarantined or failed. Closing an applet frees its live slot while keeping its cached descriptor ready for relaunch.
- **Unified CELL and rich rendering:** Every applet renders through the ordinary UIDL-TUI draw lifecycle. The same code serves the mandatory CELL fallback and the rich semantic projection without applet-specific renderer branches.

### Keyboard shortcuts

All Desk shell shortcuts use the `Alt` modifier (plus `Ctrl+Space` for the quick prompt):

| Shortcut | Action |
|---|---|
| `Alt+1` … `Alt+9` | Focus tile slot by ID |
| `Alt+Tab` | Cycle focus to next visible slot |
| `Alt+F` | Toggle full-frame mode on focused slot |
| `Alt+L` | Toggle vertical/horizontal tiling preference |
| `Alt+M` / `Alt+R` | Minimize focused slot / restore last minimized |
| `Alt+W` | Close focused slot |
| `Alt+H` | Open the catalog launcher (`Up`/`Down`, `Enter`, `Esc`) |
| `Ctrl+Space`, `Alt+A` | Open the quick prompt (routed to the Practice's prompt resident) |
| `Alt+K` | Open Keyring (setup, unlock, lock, change passphrase, start over) |
| `Alt+B` | Open Bluesky account management (sign in, check session, sign out) |
| `Alt+T` | Open Practice scripts (approve, disable, run now, stop) |
| `Alt+P` | Open scheduled-run permissions |
| `Alt+S` | Open sandbox module inspector |
| `Alt+Q` | Shut Desk down (prompts if scheduled work is in flight) |

### Viewer appearances

Because styling and layout negotiation belong to the host viewer rather than the guest applets, the shared-session viewer supports four appearances selectable with `session_viewer.py --appearance NAME`:

| Appearance | List rows | Visual style |
|---|---|---|
| `reference` | 1 row | Default dark surfaces, pale blue headers and tab rules, compact lists |
| `flowing` | 2 rows | Rounded controls, mint focus accent, extra vertical spacing |
| `print` | 2 rows | Paper-and-ink palette (`#E7E7E2` / `#191919`), blue selection, zero shadows or animation (designed for colour e-paper) |
| `console` | 2 rows | Blue-black ground (`#06090F`), per-pane colour rails, spaced capitals, capsule controls |

When running a server with `fantasy-engine run NAME --no-viewer`, you can attach `megapad/session_viewer.py --socket <path> --appearance print` directly to test any look against the same live guest session.

## Practices and capability authority

A Practice is enrolled into the user volume by the guest's own `practice-enroll.f` code during build and anchored by a dual-slot SHA3-256 head pinning three immutable records:

- **Manifest:** Entry lenses (opened in tiles at boot), offered lenses (available in the launcher), and background residents (headless services such as the Library store or script runner).
- **Bindings:** Named places (`user` or `system` volume directories) and realized domain resources (such as a Daybook calendar, a Library collection, a Streams feed source, or a Bluesky publishing target), each bound with explicit roles and access ceilings (`read`, `write`).
- **Policy:** Per-component grants, cross-component operation routing rules, Agent presets, lending rules (for example, lending Desk's web listener to a static site publisher), and Practice scripts.

### No ambient authority

Focus, selection, and discovery confer no mutation rights. A consequential cross-component request must name its exact domain owner, stable locator, expected revision, and complete operands, and Desk evaluates it against the Practice policy before dispatch:

- **Agent presets:** The Agent operates under selectable presets defined by the Practice — typically `chat-only` (no machine access), `practice-read` (read-only access to explicitly bound places and domain queries), and `practice-assist` (adds specific write or action proposals such as setting a reminder or writing a draft).
- **Review before commit:** Mutating Agent actions and external publications (posting to Bluesky, building and publishing a web post) open a review surface showing the exact payload, target, and destination; nothing commits until explicitly approved.
- **Practice scripts:** Automated scripts (`[[practice.script]]`) declare a code ID, version, budgets, and permitted operations. New or modified scripts require explicit user approval in `Alt+T` before execution.
- **Untrusted code isolation:** Native applets and scripts run as trusted Forth/Uroko code on MegaPad-64; untrusted guest modules run inside the LM-1 sandbox under hardware-enforced capabilities and memory bounds.
- **Recovery mode:** If a user volume's Practice head is missing or damaged, Desk boots into read-only recovery without the Agent rather than guessing or silently bypassing policy.

## Shipped configurations

Fantasy Engine `0.1.0` ships five configurations, all configured with `384 MiB` external memory, a `64 MiB` user volume, a `160×48` viewer, and outbound networking enabled (with local host access disabled):

| Configuration | Cores | Opened in Tiles | Offered on Launcher | Focus |
|---|---|---|---|---|
| `desktop` | 1 | Pad, File Explorer, Daybook, Grid, Agent | Streams | General baseline desktop with sample documents and `chat-only` / `practice-read` / `practice-assist` presets |
| `everyday` | 2 | Pad, File Explorer, Daybook, Streams, Agent | Grid, Library | Daily workflow: documents, sample calendar, two news feeds (world & science), drafts collection, and Bluesky posting |
| `publishing` | 1 | Pad, Streams, File Explorer, Library, Agent | — | Static web publishing + Bluesky: editable HTML templates, Markdown-to-HTML + Atom/JSON feed build, live local preview over forwarded guest port 80, and `announce` draft script |
| `study` | 2 | Library, Pad, Agent | File Explorer, Streams, Grid, Daybook, Concept Map | Research workspace seeded with a public-domain NASA astronomy corpus, source/summary collections, `concepts` extraction script, and Concept Map graph exploration |
| `workshop` | 2 | Pad, Control, File Explorer, Agent | — | On-machine development: Control with `forth-uroko` session, writable `/workshop` with starter modules, read-only access to all 697 shipped Akashic libraries (`.f` + `.ft`) and `/docs` |

## Shipped applets

Nine applets ship in `0.1.0`:

- **Pad (`org.akashic.pad`):** Text and Markdown editor with gap-buffer backing, UTF-8 / grapheme handling, character-limit checking for social drafts, static-site Markdown publishing hooks, and **Build → Inspect Saved File** (`Ctrl+E`) integration with Control.
- **File Explorer (`org.akashic.fexplorer`):** Place-scoped directory browser and file inspector over `ext4` volumes, with safe file operations gated by Practice grants and resource locators (`vfs://<place>/<path>`).
- **Daybook (`org.akashic.daybook`):** Calendar, agenda, and reminders backed by persistent stores, including a score-guided schedule planner that leverages MegaPad's tile engine.
- **Grid (`org.akashic.grid`):** Spreadsheet with formula evaluation, cell formatting, and CSV/structured data handling.
- **Streams (`org.akashic.streams`):** RSS, Atom, and JSON Feed reader plus Bluesky (AT Protocol) timeline and composer client. Fetches occur only on explicit refresh; outbound posts route through a confirmation surface.
- **Library (`org.akashic.library.applet`):** Structured document, notes, and PDF collection manager backed by a headless resident store (`org.akashic.library`) with full-text indexing, lineage tracking, and content packing.
- **Concept Map (`org.akashic.conceptmap`):** Knowledge-graph explorer backed by LM-1 managed data, supporting node/edge curation and score-guided link suggestions over Study corpora.
- **Control (`org.akashic.control`):** Live system inspector and command console. Lists running components, tasks, services, and bound places; invokes typed cross-component operations (`:call`); inspects and watches live resources (`:inspect`, `:watch`, `:cancel`); and, when `[control] session = "forth-uroko"` is enabled (as in `workshop`), runs an interactive Forth/Uroko interpreter with `:build` and `:load`.
- **Agent (`org.akashic.agent`):** Multi-provider LLM client (`anthropic`, `openai`, and offline `scripted`) constrained by Practice presets, in-memory API keys, and explicit user approval for every state-changing proposal.
