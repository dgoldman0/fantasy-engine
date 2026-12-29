# Workshop

Workshop is the System Practice for learning MegaPad, LM-1, Forth, Uroko, and
the Akashic libraries from inside the running machine.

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

## Using Control

Workshop opens Control in its Console view. The **View** menu also lets you
inspect activity and check files through the services Desk makes available.

- Use `Ctrl+Y` for **Activity**. Select a component or a task with the
  arrow keys and press `Enter` to inspect it. A task shows the word it runs,
  the engine, and its state. `Ctrl+K` cancels an inspected pending task.
  `Ctrl+R` reads the current state again.
- Use `Ctrl+S` for **Services**. Select `workspace`, press `Enter` and type
  `/hello-uroko.f`. Press `Enter` to see the file size. Paths start in the
  folder you selected, including when you check a read-only library.
- Use `Ctrl+G` to return to the same **Console** and its transcript.

### Running code in Console

- Press `Enter` or `Ctrl+E` to evaluate a Forth or Uroko expression.
- Press `Ctrl+B` (or run `:build /hello-uroko.f`) to compile a workspace `.f`
  module into an on-machine `MFTOKEN1` `.ft` token file.
- Press `Ctrl+O` (or run `:load /hello-uroko.f`) to load a workspace module
  from its `.ft` token form (automatically falling back to source if you edit
  the `.f` file without rebuilding) or to load a shipped library such as
  `search/sliding-puzzle.f`.
- When you run a Uroko `TASK` and `AWAIT` its result, Console reports whether
  it ran on **LM-1** (`[Engine: LM-1]`) or **MegaPad**
  (`[Engine: MegaPad]`).

Activity shows the tasks Uroko still holds for this session. A pending
task may be waiting for `AWAIT` to run it on MegaPad or for the session
to collect its result from LM-1. Inspecting it leaves that result alone.
Uroko reuses finished task slots, so earlier results can remain in the
transcript after the task has left Activity.

## Starter Modules

- `hello-uroko.f` — typed Uroko words (`U:`) executed via `TASK` / `AWAIT`.
- `lm1-task-demo.f` — arithmetic Uroko words placed on LM-1 (`TRIANGLE`,
  `CUBE-SUM`).
- `sliding-puzzle-demo.f` — loads the read-only shipped `search/sliding-puzzle.f`
  library and solves an 8-puzzle using MegaPad's tile-engine linear scorer.
