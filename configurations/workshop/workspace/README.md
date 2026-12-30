<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Workshop

Workshop is the System Practice for learning MegaPad, LM-1, Forth, Uroko, and
the Akashic libraries from inside the running machine.

## Try the terminal

Focus Control with Alt+2. Type `6 7 * .` beside **Run** and press Enter.
The terminal shows `42`. Press Up to edit the calculation and Down to
return to your draft. Type `:help` to see the system commands, or open
**Command guide** in the System browser. Tab completes a command or an
operation name after `:call `.

## Places

- **Workspace** (`/workshop`, writable, roles `documents` and `modules`): your
  own Forth and Uroko source modules (`.f`) and on-machine compiled token files
  (`.ft`). Pad opens and saves here. Control loads and compiles modules here.
- **Libraries** (`/` on the read-only system volume, role `modules`): every
  shipped Akashic library in both `.f` source and `.ft` token form. Open any
  source in Pad or Explorer to study it, or `REQUIRE` it from your modules.
  Nothing inside the system can modify the installed libraries.
- **Reference** (`/docs` on the read-only system volume): Akashic's library
  reference documentation.

## Send a saved file to Control

Open `hello-uroko.f` in Pad. The module defines two Uroko words, `DOUBLE`
and `SQUARE`. If you edit it, save it first. Choose **Build → Inspect Saved
File** in Pad (`Ctrl+E`). Desk moves the focus to Control, which shows
the file's size and selects `vfs://workspace/hello-uroko.f`. The place
name tells you which copy you are about to use.

You can also open **Get file from Pad** in Control's System browser.

1. Choose **Build** (`Ctrl+B`). The machine compiles the source into
   `hello-uroko.ft` beside it. Control shows the new file and keeps the
   original source selected.
2. Choose **Load** (`Ctrl+O`) to load the module. Control checks whether the compiled
   file matches the source. If you changed the source after the build,
   Control loads the newer source.
3. Type `7 W' SQUARE TASK AWAIT . .` beside **Run** and press Enter.
   In the output `0 49`, zero means success and 49 is seven squared.
   The task shows whether LM-1 or MegaPad ran it.
4. Choose **Inspect task** to see the issue number and status in place.
   You can also press `Ctrl+T` and then Enter.

## Work with earlier results

Click **Pad** under **Running**. The row above the command line shows
how many operations Pad offers. Choose **Show operations** to list them.
Selecting **Workspace** instead shows your access and offers **Check path**.
You can browse while writing a command. Press `Ctrl+E` to resume your draft.

Press `Ctrl+G` to browse the system or `F6` to browse results. Use the
arrow keys to select an item, then press Enter. You can also double-click
an item. On an operation, `Ctrl+R` shows what it does and `Enter`
calls it or asks for its arguments. Desk checks the request. If you
prefer to type, `:call pad.document.active` asks Pad for its active file.
On the returned file, `Ctrl+F` reveals it in File Explorer and `Ctrl+D`
opens it in its editor.

If a file has the reference `#12`,
`:inspect #12` checks it again and `:build #12` compiles that copy.
To read its contents in Control, enter `:call fexplorer.file.text #12`.
File Explorer returns the lines of text. Use the number on your own
screen. A command without a number, such as
`:load`, uses your selection. You can also enter a module path directly,
as in `:load /sliding-puzzle-demo.f`.

| To do this | Keys | Command |
| --- | --- | --- |
| List the running system | Ctrl+Y | `:list` |
| Find a place and check a path | Ctrl+S, select a place, Enter | `:file vfs://workspace/hello-uroko.f` |
| Watch a component or a pending task | Ctrl+W | `:watch` |
| Stop watching | Ctrl+W again | `:unwatch` |
| Request cancellation of pending work | Ctrl+K | `:cancel` |
| Clear the history once requests finish | Ctrl+L | `:clear` |

**Watching** marks a watch. Watching leaves a task's answer
for the program to collect. Uroko can reuse a finished task's slot.
The issue number distinguishes the original task from its successor,
so cancelling an old result cannot stop a new task. Type `:help` for
the command list.

## Starter Modules

- `hello-uroko.f` — typed Uroko words (`U:`) executed via `TASK` / `AWAIT`.
- `lm1-task-demo.f` — arithmetic Uroko words placed on LM-1 (`TRIANGLE`,
  `CUBE-SUM`).
- `sliding-puzzle-demo.f` — loads the read-only shipped `search/sliding-puzzle.f`
  library and solves an 8-puzzle using MegaPad's tile-engine linear scorer.
