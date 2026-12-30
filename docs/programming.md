<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Programming Fantasy Engine

Fantasy Engine exposes its full programming stack inside the running machine. MegaPad-64 executes subroutine-threaded Forth compiled by the BIOS, Uroko adds static stack-effect and kind checking with managed-data rules and dual-chip task dispatch over the same dictionary, and LM-1 runs tagged Lisp and capability-bounded sandboxes across the chiplet link.

## Forth on MegaPad-64

### BIOS and KDOS

The MegaPad-64 BIOS (`bios.asm`) provides **593** subroutine-threaded dictionary words covering 64-bit arithmetic, stack and memory operations, control flow, string handling, compilation, UART/disk/timer/NIC I/O, tile-engine control, multicore synchronization (`COREID`, `NCORES`, `IPI-SEND`, `SPIN@`/`SPIN!`, `WAKE-CORE`), and hardware cryptographic primitives (CRC, AES-256-GCM, SHA-3/SHAKE, TRNG, Field ALU, NTT, WOTS).

KDOS (`kdos.f`) loads in Bank 0 and layers described buffers, tile-accelerated kernels, pipelines, a cooperative scheduler with timer-assisted preemption, MP64FS file I/O, multicore dispatch (`CORE-RUN`, `CORE-WAIT`, `BARRIER`), and the module loader (`REQUIRE` / `PROVIDED`). Userland networking (`networking.f`) and Akashic libraries load into external memory (XMEM) so Bank 0 stays reserved for core system state.

### Module loading and arenas

Modules declare their identity with `PROVIDED <id>` and pull dependencies with `REQUIRE <path>`:

```forth
PROVIDED workshop-sliding-puzzle-demo

REQUIRE search/sliding-puzzle.f
```

`REQUIRE` pre-registers the module's `PROVIDED` ID before evaluation to break dependency cycles. If a source load throws, it rolls back every provisional ID and definition owned by that frame. On shipping configurations, modules are pre-recorded into compact `MFTOKEN1` token files (`.ft`) on the read-only system volume (`machine-system.img`). When a `.f` source file sits beside its `.ft` file (as in Workshop), the loader checks freshness against the source and falls back to source automatically when the token file is stale.

Forth buffers and structured storage use explicit caller-owned arenas (`A-XMEM ARENA-NEW`, `ALLOCATE`, `FREE`) or HBW math RAM (`HBW-ALLOT`, `HBW-BUFFER`) for tile-engine working sets.

## Uroko

Uroko (`megapad/uroko.f`) layers static stack-effect verification, cell kinds, quotations, record declarations, managed-data safety checks, and Leviathan task dispatch directly onto the BIOS Forth compiler — no second code generator or separate runtime dictionary is introduced.

### Checked definitions and kinds

`U:` defines a Forth word whose stack comment specifies both stack depth and cell kinds:

```forth
U: DOUBLE ( n: n -- r: n ) DUP + ;
U: SQUARE ( n: n -- r: n ) DUP * ;
U: CUBE-SUM ( a: n b: n -- r: n )
   DUP DUP * * SWAP DUP DUP * * + ;
```

Uroko checks every control-flow branch, loop depth, return-stack balance (including `>R`/`R>` interaction with `DO`/`?DO` frames), and kind compatibility before emitting the BIOS word. Built-in kinds span raw scalars (`cell`, `lit`, `n`, `u`, `flag`, `char`, `addr`, `xt`, `task`, `struct`, `span`, `word`, `tiles`) and LM-1 managed-data kinds (`tagged`, `ref`, `record`, `string`, `vector`, `bytes`, `list`, `handle`). Custom refinement kinds are registered with `UROKO-KIND` and checked via `UROKO-REFINES?`.

### Word values, quotations, and records

- **Word values (`W'`):** Returns a 1-based canonical word descriptor ID (`kind: word`) carrying the word's declared stack effect and flags, usable as an argument to `CALL` or `TASK`.
- **Static quotations (`{ ... }`):** Compiles an anonymous checked quotation returning a word descriptor ID invoked with `CALL`.
- **Records (`RECORD`):** Declares typed fields over LM-1 managed objects with generated accessor words and static kind enforcement.

### Managed data: windows and handles

MegaPad code interacts with LM-1's garbage-collected shared heap (`megapad/docs/managed-data.md`) under four rules that Uroko enforces statically:

1. **Reads:** Direct loads from validated references inside an active window, with tag/kind checks before use.
2. **Writes:** Mutations go exclusively through barriered store words that validate the target and log stored references; raw `!`, `C!`, or `MOVE` on managed references are rejected by Uroko (`UERR-WRITE-REF`, `UERR-STORE-REF`).
3. **Windows:** Managed references exist on Forth stacks only inside a bounded window (`OPEN` / `CLOSE` per core). While any core holds an open window, LM-1's collector neither relocates nor frees shared objects. Blocking waits inside a window and reference escapes past window close are rejected (`UERR-WAIT-IN-WIN`, `UERR-REF-DEAD`).
4. **Handles:** Objects kept across windows live in owner-scoped handle slots (`kind: handle`) that the collector updates as roots and releases automatically when the owning applet or task closes.

### Dual-chip tasks (`TASK` / `AWAIT`)

Uroko dispatches checked words as asynchronous tasks with `TASK`, `AWAIT`, `TASK-DONE?`, and `TASK-CANCEL`:

```forth
7 W' SQUARE TASK AWAIT . .
\ Output: 0 49  (status 0 = UTX-OK, result = 49)
```

Placement (`UROKO-PLACE`, `UROKO-TASK-ENGINE`) routes pure symbolic or managed-object work to LM-1 and tile-engine or host-I/O work to MegaPad-64:

- `UROKO-EMIT-LISP` and `UROKO-EMIT-CLOSURE` lower eligible Uroko definitions into Lisp S-expressions for execution on LM-1 (`CLASS_TASK = 3`).
- `UROKO-TASK-STATS` and `UROKO-TASK-INFO` report task counts, target engine (`UENG-MEGAPAD` vs. `UENG-LM1`), status codes (`UTX-OK`, `UTX-CANCELLED`, `UTX-ESCAPE`, `UTX-FAILED`), and issue serials.

## The Workshop workflow

The shipped `workshop` configuration boots Desk with **Pad**, **Control** (with `[control] session = "forth-uroko"`), **File Explorer**, and **Agent**, exposing three places:

- **Workspace** (`/workshop`, writable, roles `documents` and `modules`): Your `.f` sources and compiled `.ft` token files.
- **Libraries** (`/` on `machine-system.img`, read-only, role `modules`): All 697 shipped Akashic library modules in both `.f` source and `.ft` token form.
- **Reference** (`/docs` on `machine-system.img`, read-only, role `reference`): Akashic library reference documentation.

### Edit, build, load, and run

1. Open `/workshop/hello-uroko.f` in Pad (`Alt+1`). After editing, save the file and choose **Build → Inspect Saved File** (`Ctrl+E`). Desk switches focus to Control (`Alt+2`) and selects `vfs://workspace/hello-uroko.f`.
2. Press `Ctrl+B` (or run `:build`) to compile `hello-uroko.f` into `hello-uroko.ft` in the same writable place.
3. Press `Ctrl+O` (or run `:load`) to load the module into the live session. If the source changed after the last build, Control automatically loads the newer source.
4. Type Forth or Uroko expressions directly at Control's prompt (prefix with `:forth` or `:uroko` if needed):

   ```forth
   7 W' SQUARE TASK AWAIT . .
   ```

5. Press `Ctrl+T` to inspect the task in place, or `Ctrl+W` (`:watch`) to track a pending task or live component (polled every 500 ms).

### Control system commands

Control operates as both a live Desk system inspector and (in Workshop) a language console. Results that can be reused receive stable session references (`#12`):

| Command | Shortcut | Action |
|---|---|---|
| `:list` | `Ctrl+Y` | List running components, session tasks, and services |
| `:components`, `:tasks`, `:services` | `Ctrl+G` (browser) | Inspect components, tasks, or services |
| `:call <op> [args \| #ref \| JSON]` | `Enter` on op row | Invoke a typed component operation through Desk policy |
| `:inspect [#ref]` | `Ctrl+R` | Re-read a result or expand a map/list one level |
| `:file vfs://<place>/<path>` | `Ctrl+S` | Resolve and check access to a path under Control's grants |
| `:build [#ref \| /path.f]` | `Ctrl+B` | Compile a `.f` source into a `.ft` token file |
| `:load [#ref \| /path.f]` | `Ctrl+O` | Load a module from a bound `modules` place |
| `:open [#ref]` / `:reveal [#ref]` | `Ctrl+D` / `Ctrl+F` | Open a file in Pad or reveal it in File Explorer |
| `:watch [#ref]` / `:unwatch [#ref]` | `Ctrl+W` | Follow or stop following a component or pending task |
| `:cancel [#ref]` | `Ctrl+K` | Request cancellation of a pending task or operation |
| `:help` / `:clear` | `Ctrl+L` | Show command summary or clear finished history |

### Included starter modules

Workshop seeds `/workshop` with three runnable examples:

- **`hello-uroko.f`:** Defines `DOUBLE` and `SQUARE` with `U:` and runs them through `TASK` / `AWAIT`.
- **`lm1-task-demo.f`:** Defines `TRIANGLE` and `CUBE-SUM` for placement on LM-1 (`10 W' TRIANGLE TASK AWAIT . .`).
- **`sliding-puzzle-demo.f`:** Imports `REQUIRE search/sliding-puzzle.f` from the read-only system libraries and solves a 3×3 8-puzzle via `SSEARCH-BEST-FIRST` using MegaPad's tile-engine linear scorer (`SOLVE-8PUZZLE . .`).

## LM-1 runtime and Lisp execution

When `fantasy-engine run` boots a Leviathan machine, LM-1 loads its bootable multi-class runtime (`lm1-runtime.bin`, fitting within `512 KiB` of tile-0 local SRAM) and serves four queue-pair classes over the host chiplet link:

- **Class 1 (`CLASS_MANAGED`):** Shared-heap object allocation, handle table management, and cooperative stop-the-world holds synchronized with MegaPad window words.
- **Class 2 (`CLASS_SANDBOX`):** Hardware-isolated sandbox VM with dedicated 64 KiB guest linear memory and Family 8 capability bounds (`RAW_MASK`), used for untrusted modules.
- **Class 3 (`CLASS_TASK`):** `EVAL_LISP` and capability-confined `EXEC_CODE` execution for lowered Uroko closures and Lisp tasks (`LTASK-EVAL-LISP`, `LTASK-SUBMIT-LISP`, `LTASK-EXEC-CODE`, `LTASK-AWAIT`).
- **Class 4 (`CLASS_TILE`):** Borrowed tile work allowing LM-1 to request 64-byte-aligned MegaPad SIMD tile operations over a lent result buffer.

From MegaPad Forth, `chiplet.f` exposes the low-level `LTASK-*` and `OBJ-*` words underneath Uroko's higher-level `TASK` and managed-record abstractions. For LM-1's ISA, tagged word encoding, and compiler/assembler tooling, see the [LM-1 specification](https://github.com/dgoldman0/lisp-machine-LM1/tree/main/spec).
