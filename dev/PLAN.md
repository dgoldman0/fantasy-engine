<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Plan for the first release

This repository is the home of the first release of the fantasy-computing
ensemble. The release brings MegaPad, Akashic and the LM1 Lisp chiplet
together as one system that people can install and use. This plan covers the
work from now until that release ships.

This plan lives in `dev/`, which holds all of this repository's development
material: the plan, ideas still being worked out in `dev/ideas/`, and notes
for later releases. Everything outside `dev/` will document use and
function. The release is cut on a branch without `dev/`, so the release
carries none of it, while main keeps it for the next release (decision 33).

Status on 2026-11-03: release work has begun with Part 1h, test selection,
because every later part's testing goes through it. The rest of Part 1
(organization) stands as it did when the plan was locked in on 2026-10-27:
Part 1c, the LM1 split, is done, and Part 1d, the library inventory, has
its first static pass. The Chimera prototype that used to live here is kept
by the tag `archive/chimera-a499082-20261027`, and commit 54616ae removed it
from the tree.

Section 1 says what the release is. Sections 2 and 3 list the decisions
taken and the decisions still open. Section 4 records where each component
stands today. Section 5 sets out the work in eleven parts, each with its
steps, what "done" means and what it needs first. Sections 6 and 7 give the
order of the parts and the rules the work follows.

Three labels mark the status of each item. **Decided** items are settled.
**Proposed** items await approval. **Open** items are decisions still to be
made.

## 1. What the release is

- **One system** (Decided). MegaPad is the Forth machine: its native
  simulator and emulator, BIOS, KDOS and system modules. Akashic supplies the
  libraries, Desk, the applets and Practices. LM1 is a Lisp chiplet that
  works beside MegaPad as a partner device, and the two share memory.
  MegaPad handles control, I/O and number crunching, LM1's included
  (decision 38). LM1 runs the sandbox's
  jobs and manages the data Desk wants collected, with type checks, allocation
  and garbage collection in hardware, and its own software is written in
  Lisp. The combined chip is Leviathan, and the system people run is Fantasy
  Engine.
- **The LM1 chiplet is in it** (Decided). There is no release until it is,
  and it is part of Leviathan in every configuration, not an add-on.
- **Sample configurations** (Decided). A handful of ready-made boot setups,
  each a Practice built around a task or subject, together cover what the
  system does. One of them is the System Practice, a place to learn the
  system by building with its own libraries.
- **Documentation about use and function only** (Decided).
- **Open licences** (Decided). All code, RTL included, is licensed under
  Apache-2.0, and documentation under CC BY 4.0.
- **It runs on a Linux PC** (Decided, decisions 23 and 48). People run
  the native simulator on 64-bit Intel or AMD Linux, or under WSL2 on
  Windows, and watch it through the rich-terminal viewer. The `fantasy-engine`
  command drives the native simulator only for `0.1.0`; MegaPad's emulator
  stays available in MegaPad as the verification reference.
- **Hardware designs ship with it** (Decided, decision 49). MegaPad's and
  LM1's RTL are part of the release, at the same recorded commits as the
  software.

## 2. Decisions taken

All were taken on 2026-10-27, except decisions 35 and 36, taken on
2026-10-28 and revised on 2026-11-03.

1. fantasy-engine is the release repository. It sits beside `megapad/`,
   `akashic/` and `lm1/` in the workspace.
2. The Chimera prototype is retired. The annotated tag
   `archive/chimera-a499082-20261027` keeps its last state, and commit
   54616ae removed it from the tree.
3. The first release includes the LM1 chiplet. Work toward the release
   builds up here while LM1 catches up.
4. The LM1 repository becomes the chiplet only, with its own OS and desktop
   retired by archive tag. This is done (Part 1c).
5. Practices keep their name. Each sample configuration is built around one
   Practice.
6. One Practice is about the system itself, including its libraries.
7. The libraries get an inventory. Only working, current libraries ship, and
   scrap stays out.
8. Release documentation covers use and function only. Development material
   stays in `dev/`, which the release leaves out (decision 33).
9. The release filesystem is ext4, supported to a reasonable degree rather
   than completely (Part 2).
10. Three items lead the work: reasonable ext4 support (Part 2), proper
    multicore support in the simulator (Part 3) and the LM1 chiplet
    (Part 8).
11. The LM1 chiplet's model is accelerated C++, written as a module that
    MegaPad's simulator imports. MegaPad's work therefore includes importing
    chiplet modules (Parts 3d and 8d).
12. A lock file in this repository records the component commits that make
    up the release (Part 1b).
13. All code, RTL included, is licensed under Apache-2.0, and documentation
    under CC BY 4.0. Apache-2.0 adds the explicit patent grant that CC0
    withholds. MegaPad versions already published under CC0 stay CC0, and
    LM1's MIT metadata line is replaced.
14. Compliance is set up early and finished at release. Part 1g adds licence
    files, per-file licence lines and notices; Part 11 adds a provenance
    scan, third-party notices and a software bill of materials.
15. "Reasonable" ext4 means what an alpha tester needs, done well (Part 2).
16. The simulator work in Part 3: every full core, then the clusters and
    microcores, with results equal to lock-step; speculative parallel rounds;
    a general way to attach devices; and chiplet module import.
17. LM1's Python emulator stays the reference model until the C++ chiplet
    module is complete. Because it may be wrong too, the spec is the referee
    between them (Part 8d).
18. MegaPad's git history keeps `cdp1802.pdf`, a copy of RCA's 1802 manual.
    Part 1g removes it from the tree, so neither the release nor future
    checkouts include it. History is purged only if the rights holder asks,
    because a purge would change every MegaPad commit ID since February.
19. Microcores get all 32 registers, as the design implies and the emulator
    already models. The RTL microcore, which has 16 and appears to ignore the
    REX prefix's extension bit, is widened to match (Part 3e).
20. The system and its command are called Fantasy Engine, and the combined
    MegaPad and LM1 chip is Leviathan. Both names get a trademark search
    before release (Part 11).
21. Every component carries one version, 0.1.0, aligned when the release is
    prepared.
22. The use-and-function rule covers this repository only, and here
    development material, including how the release is built, lives in
    `dev/` (decision 33). The component repositories keep their development
    material.
23. The alpha runs on Linux on 64-bit Intel and AMD PCs, with prebuilt parts
    compiled for the x86-64-v2 baseline. Windows users run it under WSL2,
    and macOS comes later.
24. LM1 is part of Leviathan in every configuration, not an add-on, so no
    configuration exists only for Lisp.
25. Each sample configuration is a Practice built around a task or subject.
    It binds the material the work needs, sets what may act there and opens
    what the work calls for; it is not a preset of which applets are open.
    Sound Lab and Observatory are not configurations as they stand.
26. The sample configurations are five Practices: Everyday, Workshop, Study
    and Publishing in the alpha, and Investigation after it (Part 6). The
    set can change later.
27. LM1 first shows what it does for Desk. The sandbox's jobs run on LM1,
    where typed values are tagged words, allocation and collection happen in
    hardware, and capability mode keeps jobs apart (Part 9c). Desk's
    growing, linked data follows as managed data (decision 28, Part 9d). The
    Workshop teaches both engines through the language (decision 44). LM1's own
    software for this work, its runtime and the engines that run on its
    hardware, is written in Lisp, as KDOS is written in Forth, and programs
    that span both chips are written in the language (decision 32).
28. LM1's collector manages only data in LM1's tagged format. Forth's memory
    doesn't mark which numbers are pointers, so no collector can manage it,
    wherever LM1 sits, and Forth's own buffers stay under manual control. A
    pointer mark on every word of MegaPad's memory would lift that limit,
    but it would change MegaPad's hardware and every Forth word that stores
    a reference, so it is not adopted. Desk code that wants its data
    collected creates it as managed data instead: LM1 objects in shared
    memory, made through an Akashic library and used under the rules in
    Part 9d.
29. MegaPad and LM1 share memory. Each chip reads and writes the other's
    data where it lies, so nothing is copied between them; decision 37
    says how the memory is lent. The cost that remains is the hand-off
    when one chip asks the other to do work,
    signaling it and waiting for the answer, so work crosses as whole jobs.
    A hand-off would cost about the same on one die, and moving LM1 onto
    MegaPad's die wouldn't change the collector's limit either
    (decision 28), so LM1 stays a chiplet.
30. Leviathan gets a language of its own, named Uroko, the Japanese word for
    a scale (named 2026-11-20). It is called Uroko, not Uroko Forth
    (decided 2026-12-13): written out on paper, the core of score-guided
    search and of Study's concept map departs from Forth in meaning in 87 of
    its 104 definitions, nearly all through collected objects, while its
    syntax stays Forth's and its plain-data side is Forth itself. Its
    meaning covers both plain data and collected objects, so it
    uses both of Leviathan's engines natively without naming either
    (decision 31). Existing languages each assume one
    kind of memory. Lisp, Factor, Joy, Erlang and Pony let a collector own
    every value, stacks included, while Forth has no managed values at all.
    The nearest exceptions each miss part of it: PreScheme compiles its
    manual level ahead of time, so the two never mix at run time; Rust
    tracks lifetimes precisely but has no collected side; and HP's RPL ran
    its two levels over one collected memory on one chip. WebAssembly with
    garbage collection has decision 28's split, raw memory plus managed
    references kept there only as handles, but it is a compile target rather
    than a language people write. None treats two instruction sets as one
    program. The language is new rather than a derivative. Factor comes
    closest, but its libraries need Factor's VM, and what would change (one
    collected heap, a tagged stack, open authority) is its core, so a
    derivative would keep only its look. The compatibility that matters is
    with Akashic's Forth and with Lisp's data: the language's plain-data
    side is Forth itself, so Akashic's words are its library as they stand,
    and its lists are the lists Lisp code uses, so data passes between them
    unchanged.
31. The language names what code needs and never names a chip, and where
    code runs never changes what it means. It names plain data, objects,
    capabilities and tasks, a task being work whose result comes later. Work
    moves between engines only as whole tasks, which the program marks, so
    no call hides a hand-off. A machine description outside the program says
    which engines a machine has and what each does well, and the compiler
    and job service place each task from it: a task that calls device words
    runs where the device is, and object-heavy work goes where objects are
    cheap. On Leviathan, a word placed on MegaPad compiles to an ordinary
    Forth word that any Forth code can call, and a word placed on LM1
    compiles to LM1 code. On a machine with one engine and a software
    collector, all of it runs there.

    Words carry checked stack effects, as Factor's do, written as Forth's
    stack comments, and their kinds describe data. Plain data, such as cells
    and spans (memory the caller provides and bounds), is managed by hand.
    Objects, such as records, lists and strings, are collected. The compiler
    inserts Part 9d's windows and handles itself, while hand-written Forth
    keeps to 9d's rules by hand; whether that insertion works well is
    untested. Cells wrap at 64 bits, and integers are exact. Quotations are
    ordinary lists (decision 34). Authority reaches code as capability
    values passed to it; where that rule meets Akashic's existing words,
    which reach devices directly, is open (`dev/ideas/language.md`). Code
    that uses no plain memory and holds authority only as capabilities could
    compile to the sandbox's artifact format, while the sandbox's own source
    language stays as its documentation ratifies it.
32. Work on the language starts with the checker when release work begins.
    Its first version is small. The checker's core tracks kinds through
    stack shuffles and the return stack and needs nothing from LM1, so it is
    built first and tried on existing Akashic code, because tracking refs
    through shuffles and quotations is the part most likely to prove
    awkward; syntax waits for it. Kinds are declared inside the stack
    comment, each after its item's name and a colon, so the source stays
    plain Forth, and an item with no kind is a plain cell (decided
    2026-11-20). The compiler runs on the machine, so KDOS loads a Uroko
    module the way it loads Forth and Uroko can be typed at the prompt
    (decided 2026-11-20). Uroko's words are a MegaPad system module,
    `uroko.f`, which also declares the BIOS's and KDOS's words' kinds. The
    checker runs as each definition closes, against the words defined before
    it, as the host prototype already checks a module against its REQUIRE
    closure. MegaPad compiles each word with the BIOS's compiler, which
    already turns every Forth definition into native code as it is
    compiled, so `uroko.f` adds checking and Uroko's forms above it and no
    second code generator; the BIOS itself stays one for every
    configuration and names no chiplet. LM1
    compiles a word from its list form, in Lisp, when a task that uses it
    arrives there. The image builder runs the same module in the simulator
    during a build, as it already boots each image once to record token
    forms, so there is one compiler, written in Forth rather than in Python
    on the host. A word stays on
    MegaPad unless the checker works out its stack effect from the code all
    the way down, trusting no stack comment (decided 2026-11-20). A word
    that runs execution tokens kept in a slot qualifies once its module is
    compiled as Uroko, where the slot holds words as values and every store
    into it is compiled by Uroko or checked by a setter word; existing Forth
    reaches LM1 module by module that way (decided 2026-11-20).

    The first release takes the language as far as score-guided search needs
    it (decision 38, Part 9f), and that library is written in the language
    so that its needs build the language out (decided 2026-11-20). The
    release therefore carries placement from a machine description of two
    engines or one, with tasks as the only crossings between them; tasks on
    LM1 and from LM1 to MegaPad, each result carrying a status; the LM1
    backend and the Lisp it needs from LM1's compiler; kinds for tile arrays,
    compiled to the tile words; and words as values that carry each engine's
    compiled entry. On a machine with one engine, a task's objects live in a
    heap that lasts as long as the task, its result is copied out at the
    end, and a check confirms that nothing else escapes, so the same program
    runs on one engine and on two and the results can be compared. The
    release waits for this much of the language: by estimate 80 to 130 agent
    hours for the first version and 100 to 170 more for these additions,
    with the checker and compiler taking by rough estimate a third to a half
    longer for being written in Forth. Running lists that a program builds
    as it runs comes after the release.

    9d's window and handle rules are specified (decided 2026-11-20), so the
    object side follows: the compiler inserts the windows and handles, and
    on either engine a store that would let a task's object escape is
    refused, so a program that passes on one engine passes on two. Study's
    concept map, the release's first managed-data component, is written in
    the language. Its view on MegaPad is as well if the compiler handles a
    draft of the view's code, and otherwise it is written in Forth under
    9d's rules (decided 2026-11-20). The subset the release
    uses is frozen, so later changes to the language don't force changes to
    release code. The language stays small, Forth plus kinds, objects,
    capabilities and tasks, so that it doesn't split the library across a
    third language.
33. All of this repository's development material lives in `dev/`: this
    plan, ideas still being worked out, and notes for later releases. An
    idea is worked out in `dev/ideas/` until it is decided, then moves into
    the plan, and a dropped idea is deleted rather than kept. The release is
    cut on a release branch that removes `dev/`, and the release tag goes on
    that branch, so main keeps `dev/` for the next release. The repository
    is public, so everything in `dev/` is public once pushed, and material
    that must stay private goes elsewhere.
34. The language's quotations are ordinary lists of words and values, as in
    Joy, so programs are data. A quotation can be run, and it can be taken
    apart or built with the same words as any other list, so code that
    writes code is list work, and a quotation captures a value by holding it
    rather than through closure machinery. These are the lists Lisp code
    uses (decision 30), so Lisp code can build or read programs in the
    language. A task, being a quotation and its inputs, is an object that
    any engine can receive, and whichever engine the job service picks
    compiles it for itself (decision 31).

    A quotation can't change once it is made, so new code means a new list,
    and the compiled code cached for each list stays valid. A list holds the
    words themselves rather than their names, so a later definition can't
    silently change what an existing list does, which KDOS's
    case-insensitive names would otherwise make easy. Literal quotations are
    built once, when their word is compiled, and only quotations built while
    a program runs are allocated. Running a built list is like Forth's
    EVALUATE, so built code passes the same kind checks and authority rules
    as any other code. Whether sandboxed code may run lists it builds is
    open.
35. Sound Lab, Worlds and Observatory are not in the first release, and
    neither are audio output, with the sound synthesis libraries that feed
    it, or data graphics: the plots, waveforms and instruments of the
    rich-terminal series path, which only those applets use. Their tests
    stay in their repositories and run on request, but they leave the
    regression gate and the full runs of decision 36. The shared UIDL and
    rich-terminal modules still load the data-graphics widget, so its code
    stays in the image until the library inventory (Part 1d) settles it.
    The canonical Desktop stops loading Sound Lab as a built-in, so none of
    its code sits on the gate's image; Desk runs it, as it runs
    Observatory, outside the Desktop. Desk's launcher stays. Other journeys
    already open applets through it, an installed applet and Pad in one,
    Daybook and Streams in another, so nothing replaces Sound Lab in the
    canonical Desktop journey unless a need appears. The journey drops its
    Sound Lab stages, and the workspace AGENTS.md's description of the gate
    changes with it. A journey of Desk with one applet runs only when that
    applet, or code it loads, has changed. The transport tests behind
    Streams stay, since Streams and the internet are in the release, and
    MegaPad's system test waits for the release's final run.
36. A test runs only when something it reads has changed, in any of the
    system's repositories. The unit is a test file or a standalone journey,
    each run in a process of its own, so nothing one run holds in memory can
    reach another's result. Its key records what that process and every
    Python program it starts actually read: each file opened for reading and
    each directory listed, which takes in the sources `build_image` puts on
    a disk image, the BIOS and KDOS files the harness reads from MegaPad, and
    fixtures; each module imported, native extensions included; and the
    interpreter, arguments and environment the run starts with,
    PYTHONHASHSEED pinned among them. Files the run writes itself, such as
    its disk image, are outputs rather than inputs. Inputs are read from
    what the tools already know, never declared by hand, because a stale
    declaration silently skips a test that would have failed.

    A test whose key matches a passing run is skipped and reported as
    unchanged since that run. A run that starts a program other than Python
    always runs, because that program's reads go unrecorded; wrappers such
    as `env`, which only start another program, don't count. A wall-clock
    limit doesn't force a rerun: when nothing a test reads has changed, a
    rerun can differ only through the host's load, which says nothing about
    the code. A full run at the end of each of this plan's parts, before
    each merge and before each release, checks the selection, and any result
    it failed to predict counts as a missed input, fixed in the recording.
    One tool in this repository runs MegaPad's, Akashic's and LM1's tests
    and keeps one record of passing runs for all of them, and each
    repository's tests still run without it, with nothing skipped
    (Part 1h).
37. Chiplets attach to MegaPad through one generic interconnect, and LM1 is
    the first chiplet on it. Every chiplet meets one contract: it
    identifies itself, starts from an image MegaPad names, signals through
    MegaPad's mailbox, takes and returns work through queues in shared
    memory, and states the functions it offers and the memory it asks for.
    Software asks for a function by its class, whichever chiplet provides
    it, as decision 31 asks of the language. Memory is shared by lending:
    the chip that owns a range lends it, the borrower reaches it across the
    link, and the owner checks and orders each access. Lending applies in
    both directions in the contract, and the first build carries one, in
    which MegaPad lends its external memory. The data both chips work on is
    stored there, Desk's managed data included (decision 28), because a
    MegaPad core stalls on a slow read while LM1 switches hardware threads
    during one. A chiplet lending its own memory to MegaPad waits for a use
    that needs it. MegaPad's `docs/chiplet-interconnect-plan.md` holds the
    design, with LM1's layer for sandbox jobs, managed data and borrowed
    tile work (decision 38).
38. LM1 does its number work on MegaPad's tile engines and carries no
    numeric units of its own, so its spec drops the SIMD/tensor sidekick
    tiles, about 40 of its 500 mm² (decided 2026-11-20). LM1 asks MegaPad for
    tile work by its class over decision 37's queues, a MegaPad core other
    than Desk's runs the work, and the results go straight into memory LM1
    lends, through the tile engine's direct path. On a machine with one
    engine, the same scoring runs on MegaPad as an ordinary call. The first
    use is score-guided search (Part 9f). MegaPad's
    `docs/chiplet-interconnect-plan.md` §7 holds the design, and LM1's
    `spec/04-soc.md` §8 and `spec/05-memory-gc.md` §11 hold LM1's side.
39. Profiling in the first release matches what MegaPad has today, and the
    second release brings a fully authentic profiler (decided 2026-11-23).
    MegaPad's emulator charges each instruction a cost from an
    architectural timing model and claims no parity with the RTL's clocks,
    and its RTL keeps performance counters. LM1 matches that: its RTL
    counts its real clocks, both of its models count cycles under one
    stated table of per-instruction costs, all three count retired
    instructions, and LM1 counts the events MegaPad's performance counters
    count where LM1 has them. LM1's chiplet module also writes a
    per-function profile in the form of MegaPad's per-word screen profile,
    from a symbol table LM1's compiler emits, ready before LM1's sandbox
    engine and search library are tuned. The second release gives both
    chips timing models calibrated against the RTL, with a test that holds
    each model to the RTL's clocks on the bench programs within a stated
    margin. A calibrated model waits for that release because LM1's core
    changes its timing in Part 8e, when its threads start switching on
    memory waits. LM1's side of the first release's profiling was built on
    2026-11-23: its cycle counter, cost table, event counters and
    per-function profile.
40. The first release has no accounts on the machine, and its
    documentation says so (decided 2026-11-24). Anyone who holds a
    configuration's image files can read what they hold, so the
    getting-started guide tells users to keep those files as safe as any
    file that holds passwords, and the command makes them readable only by
    the user's own host account (Part 4e). Every native applet, installed
    ones included, runs with the machine's full authority. Desk says so
    when an applet is installed, and code the user doesn't trust runs in
    the sandbox. Sign-ins keep their secrets out of the images' plain
    files: the Agent's provider key lives only in memory, and an account's
    tokens, Bluesky's among them, are sealed under a passphrase the user
    gives once per boot, when they're first needed. Secure connections
    verify servers against a standard set of web root certificates, so
    feeds from any site work. Keeping applets apart from one another waits
    for a later release.
41. The first release's Agent works with at least the two leading AI
    providers, OpenAI and Anthropic (decided 2026-11-25). The user picks the
    provider in the Agent's settings and gives its API key, which lives only
    in memory (decision 40). Signing in with a ChatGPT account, as Codex
    does, waits for a later release (decided 2026-12-08).
42. The rich terminal offers a choice of looks by the second release at the
    latest (decided 2026-12-04). Beside the look it has today, a person
    selects a print look, drawn for a touch, colour e-paper panel, or a
    console look, drawn for a lit panel. The terminal alone draws a look, so
    the same applets, the same session and the complete CELL fallback serve
    all three. MegaPad's `docs/rich-terminal/TERMINAL-LOOKS.md` holds the
    two designs, their mockups, and what each needs from the terminal's
    contract and from Desk's layout. Host-only Console and Print look
    renderers, `CHROME`, `LAYOUT_METRICS` negotiation, and semantic view
    migrations landed ahead of schedule across MegaPad `86161ec1` and
    Akashic `c476b2bda` (2026-12-16 to 2026-12-28).
43. A Practice changes what applets do in its activity through its policy,
    never by changing an applet (decided 2026-12-12). Where the Desk
    ecosystem contract states a default, such as the Agent's durable text
    first entering Library, a Practice may choose otherwise by granting a
    reviewed operation an applet publishes. A Practice may also add scripts.
    Each runs as a component of its own or in the sandbox, acts only through
    operations that applets publish, and holds only what the Practice's
    policy grants it, so the Practice never owns the workflow. An applet
    changes only to publish an operation such a choice or script needs, as a
    general operation that any Practice may grant or withhold. The contract's
    section 5.1 holds the rule; item 5f designs the scripts.
44. The first release leaves the Lisp console out, and the Workshop is built
    around the language instead (decided 2026-12-12). A learner types Forth
    or Uroko at the Workshop's console, loads modules from the workspace,
    and watches Uroko's tasks run on MegaPad or on LM1 wherever the compiler
    places them, so one language shows both engines at work. Uroko's
    plain-data side is Akashic's Forth, and its compiler runs on the machine
    (decision 32), so the console needs no second language. LM1's own
    software stays written in Lisp. The Lisp console (Part 9e) waits for a
    later release.
45. LM1's product scale as a Leviathan chiplet (D8, decided 2026-12-28,
    grounded in [d8-sizing-study.md](d8-sizing-study.md)): `2` clusters ×
    `8` tiles (`16` tiles, `64` hardware threads at `4` threads per tile),
    `512 KiB` local SRAM per tile and `8 MiB` dual-port shared SRAM per
    cluster (`24.5 MiB` total on-chip SRAM), `512 MiB` private main memory
    over one 32-bit LPDDR4X/5 channel, a 4-endpoint, 3-virtual-channel NoC
    connecting Cluster 0, Cluster 1, the LPDDR controller, and the MegaPad
    host link, and an 8-to-16 lane UCIe-class host link (`16` lanes at
    `4 GT/s` standard). MegaPad's external-memory controller upgrades to
    64-byte bursts (`mp64_extmem`), LM1's movement engines gain a 64-byte
    burst path across the NoC and host link to reach both private LPDDR and
    MegaPad's shared heap, and MegaPad's tile engines keep reading feature
    operands from MegaPad's own external memory rather than adding direct
    tile reads across the chiplet link. Sizing for two clusters, private
    main memory, and a real inter-cluster NoC builds the general architecture
    once so additional downstream Leviathan consumers can attach without
    redesigning the fabric or memory isolation later.
46. Control is the Desk applet for observing and directing work on the
    running machine (decided 2026-12-29). Console becomes one view within
    Control. Workshop keeps its Forth and Uroko session and the module
    workflow of decision 44. The first increment also covers Activity,
    basic inspection and service interaction (Part 7a). A person can use
    those views without writing a program. Desk keeps its shell, lifecycle
    and approval duties. Each service owns its state and actions, and the
    active Practice governs access.
47. Control presents one interactive session (2026-12-29, Part 7b).
    This replaces the division into views in decision 46. Components,
    operations, services, files, tasks and requests appear as results a
    person can select or name in a command. Both routes use the same
    operations. A configuration can add languages to the session. Control
    offers operations to its peers and calls theirs through Desk, which
    retains its responsibilities under decision 46.
48. The `fantasy-engine` command runs the native simulator only for `0.1.0`
    (2026-12-30, ratifying Part 4 choice C16). Users run configurations on
    64-bit Intel or AMD Linux (or WSL2 on Windows) through the native
    simulator and the rich-terminal viewer. MegaPad's emulator remains in
    the MegaPad repository as the reference backend for BIOS, ext4, and
    multicore verification; adding `--backend emulator` to `fantasy-engine`
    waits until the Desktop runs cleanly on the emulator.
49. MegaPad's and LM1's hardware designs (RTL) ship with `0.1.0` at the
    same recorded commits as the software (2026-12-30). Both repositories'
    RTL trees carry Apache-2.0 REUSE headers and pass their Verilator
    verification benches, upholding the project commitment that the machine
    can be inspected from Desk down to the circuits.
50. MegaPad-64's 1802-lineage Family `0x9` Port I/O (`OUT 1`–`7`, `INP 1`–`7`)
    upgrades to native 64-bit width with single-arbitration bus-snooping for
    `0.1.0` (decided 2026-12-30). Keeping Port I/O constrained to 8 bits
    across two separate bus arbitrations after the rest of MegaPad evolved to
    64-bit registers, 64-bit MMIO accelerators (`TRNG_RAND64`, `TRNG_SEED`,
    `SHA3_DOUT`, `SHA3_STATE_DATA`, `mp64_chiplet_port`), and 64-bit Forth
    stack cells had left it unused in live software. Bare 1-byte `OUT`/`INP`
    now transfer 64-bit qwords (`OUT`: `M64(R(X)) → port[n]; R(X) += 8`,
    directly popping Forth's downward `R14` data stack; `INP`: in-place
    `M64(R(X)) ← port[n]`), while `F7` (`EXT.IO8`) selects 8-bit byte mode
    (`OUT.B`/`INP.B`). `mp64_bus` chains the paired memory and remapped-MMIO
    phases under a single arbiter grant with atomic leg-1 fault abort, and
    the 16-byte Port I/O Bridge CSR (`0x880`–`0x88F`) unifies on a 7-bit
    per-port enable mask (`BRIDGE_CTRL` at `0x88E`) across RTL, emulator,
    and hosted simulator. Live BIOS adopts it directly in `RANDOM`,
    `SEED-RNG`, `KEM-LOAD`, and `KEM-STORE`.

## 3. Open decisions

None. All open architecture decisions (D1 through D8) are settled in section 2
above; D8 was resolved on 2026-12-28 as decision 45.

## 4. Where things stand

These facts come from read-only surveys of each repository on 2026-10-27,
updated for the work done since.

### MegaPad (`megapad/`, 915 tracked files)

- Several entry points run the machine: `megapad.py` (emulator, simulator
  or hybrid mode), `cli.py`, `session_viewer.py` and `session_ctl.py`.
  `diskutil.py` makes and inspects disk images, and `make build` builds both
  native extensions.
- The native simulator needs `_megaforth_native`, and the emulator needs
  `_mp64_accel`. Both build with pybind11 and C++17. There is no
  requirements file and no package metadata. The README asks for Python
  3.12, `docs/getting-started.md` says 3.8 or later, and the extensions in
  the tree are built for 3.13.
- The hosted simulator supports exactly one full core, by contract
  (`docs/simulator-contract.md`). It hard-codes its device windows
  (`OneCorePlatformMMIO` in `simulator/platform.py`), and hybrid routines get
  no MMIO. The emulator runs several full cores in lock-step on one host
  thread, and new devices attach to it easily.
- About a third of the 61 top-level files are benchmarks or one-off scripts.
  Four are temporary import aliases: `megapad64.py`, `system.py`,
  `devices.py` and `accel_wrapper.py`.
- MP64FS holds at most 128 entries, counting files, directories and links
  together, and at most 32 MiB, with names of up to 23 characters. The
  Desktop image is already 32 MiB. An August record (`FILESYSTEM_HANDOFF.md`
  in the workspace root) found about 2.6 MiB of it free.
- The rich-terminal viewer and compositor live here, in
  `session_viewer.py` and `rich_terminal/`.
- Networking has loopback, UDP and TAP backends (`nic_backends.py`). The
  UDP backend only links emulator instances. Reaching real servers takes the
  TAP device `mp64tap0`, whose one-time setup needs `sudo`, plus forwarding
  rules for internet access.
- The MMIO map appears to have room above +0xC20, and port-bridge ports 4, 5
  and 7 are unassigned.
- Its 326 test files run only through Makefile targets such as
  `make test-sequential`, which build the accelerator first;
  `tests/conftest.py` stops a bare `pytest` run.
- Its docs specify the chiplet link, the interconnect with LM1 as its first
  chiplet, and managed data, and its emulator and simulator model MegaPad's
  side of the link and a test chiplet (Parts 3d and 8c). On 2026-12-30
  (`e2ddd644`), `mp64_extmem.v`, `mp64_extmem_arb.v`, `mp64_chiplet_port.v`,
  and `mp64_soc.v` added 64-byte (8-word) external-memory bursts across both
  MegaPad's 512-bit tile port and the chiplet path with per-beat hard-QoS
  `bw_cnt` and `weight_remain` charging and link-decoupled 64-byte staging
  (closing decision 45).
- `uroko.f` implements Uroko Slices 1–4 plus the soundness/exception pass on
  the machine (`c52ee213`, `004602de`, `e45a38ad`, `60043ca9`, `8733afad`,
  2026-12-28 to 2026-12-29): the kind/refinement registry (`UROKO-KIND`,
  parametric `list`/`handle`, 2-cell `tiles` span subtype, strictly separate
  `UK-XT` vs. portable `UK-WORD` / `W'`), live `EFFECT` parser for all 44
  BIOS/KDOS declarations plus 35 managed-data §14, waiting, and 26 tile
  words, fail-closed capacity guards (`UERR-LIMIT`), the v0.1.0 Word-Value
  Descriptor Registry (`UROKO-WORD?`/`FLAGS`/`XT`/`XTH`/`BODY`), `{ ... }`
  static quotations + `CALL`, `RECORD` over live `chiplet.f` `OBJ-SHAPE`/
  `OBJ-RECORD` (with standalone arena fallback), managed-data Rules 1–8 and
  `UERR-R-IN-DO`, exception-safe `_U-SAFE-RUN` automatic MegaPad lowering
  (`/H` wrappers, handle-backed `VARIABLE`, wait-splitting, `OBJ-POLL`
  re-rooting, surviving live LM-1 moving GC), `TASK`/`AWAIT`/`TASK-CANCEL`
  with static `UERR-TASK-RO` input enforcement and one-engine `UTX-ESCAPE`
  refusal, machine-description placement (`UROKO-MACHINE!`/`UROKO-PLACE`),
  and on-machine stack-to-LM-1 Lisp S-expression lowering (`UROKO-EMIT-LISP`,
  `UROKO-EMIT-CLOSURE`, verified 16/16 bit-for-bit against LM-1's compiler
  and C++ chiplet in `tests/test_lm1_uroko_lowering.py`). On 2026-12-29
  (`1e8df640`, Part 9a), `chiplet.f` gained `_OP-LEND`/`_OP-ASK`, Class 3
  async Leviathan task dispatch (`LTASK-*`), and Class 4 borrowed tile work
  (`TILE-SVC-*` with `TACC-RELAY` into the port window), and `uroko.f` wired
  `TASK`/`AWAIT`/`TASK-DONE?`/`TASK-CANCEL` directly onto LM-1's live booted
  21.6 KiB Lisp runtime (`tests/test_lm1_live_runtime.py`, 2/2: 16/16
  1-engine vs. live 2-engine parity, concurrent tasks, `TASK-CANCEL`,
  Family 8 `EXEC-CODE` + trap recovery, and combined Class 1 + Class 3
  shared-heap cons reads surviving `2 OBJ-COLLECT`). Wave 3 (2026-12-29,
  `a7f0181a`, `c0325904`, `b41edf88`) added `--chiplet-config` to
  `simulator/server.py`, bounded stdout capture (`OUT-CAPTURE-START`/`END`),
  the on-machine `MFTOKEN1` token builder (`TOKEN-REC-START`/`END` in BIOS
  and simulator + two-pass KDOS `TOKEN-RECORD-SOURCE`, verified for 3-way
  byte-for-byte parity across emulator, simulator, and host `TokenRecorder`
  in `tests/simulator/test_on_machine_token_builder.py`), and
  `UROKO-TASK-STATS` engine telemetry in `uroko.f`.

### Akashic (`akashic/`, 840 library files across 36 groups)

- The applets are Desk, Pad, File Explorer, Daybook (including its
  score-guided day planner), Grid, Agent, Streams, Library, Concept Map
  (`org.akashic.conceptmap`), and Control (`org.akashic.control`),
  plus Sound Lab, Observatory, Worlds, and Folio Watch outside `0.1.0`. The
  canonical Desktop opens Pad, Explorer, Daybook, Grid, and Agent, and
  offers Streams as a built-in. Workshop opens Pad, Control, File Explorer,
  and Agent. Study opens Library, Pad, and Agent and offers Concept Map
  beside Explorer, Streams, Grid, and Daybook.
- Only the test harness builds images: `local_testing/akashic_tui.py`
  (37,370 lines, 160 profiles). A profile's roots expand to their REQUIRE
  closure. The default build puts each module, in token form, on the ext4
  system volume. The linked source build (`--linked`) packs large closures
  into chunk files of up to 120 KiB on the MP64FS boot volume.
- The canonical profiles are test setups. The Agent uses a scripted
  provider, and Streams reads recorded fixtures.
- The runtime keeps one Practice head per system. A head holds identity,
  bound resources, grants, a manifest, a schema, an export root and
  policies. `docs/runtime/practice.md` specifies entry lenses, which say what
  a Practice opens, but they aren't built; an image's autoexec decides what
  opens. Development images enroll a blank Practice, which the harness README
  calls "not secure Practice enrollment".
- The filesystem bindings are MP64FS (read and write), FAT (read-only) and
  ext4 (read and write, within what Part 2 covers). The BIOS boots KDOS
  from an MP64FS boot volume, and the Desktop then mounts its ext4 system
  volume, read-only, and its ext4 user volume.
- The 543 test files all live in `local_testing/`. The harness reads
  `bios.asm` and `kdos.f` from the MegaPad checkout beside it, and some
  tests start `megapad.py` as a separate process.

### LM1 (`lm1/`, 215 tracked files)

- It holds a spec (`spec/00` to `spec/07`), RTL (28 SystemVerilog files), an
  FPGA target, the accelerated C++ chiplet module (`chiplet/`), an assembler,
  and a Lisp compiler. Its own OS and desktop were archived on 2026-10-27
  (Part 1c), and its pure-Python reference emulator (`execute.py`, `core.py`,
  `memory.py`) was retired on 2026-12-28 behind annotated tag
  `archive/lm1-python-emulator-3343e99-20261228` (`c65cab0`).
- The spec (`spec/00` to `spec/07`, Revision 0.2, `3343e99`, 2026-12-28)
  describes the Leviathan `T3 + M2` chiplet settled by decision 45: 2 clusters
  × 8 tiles (16 tiles / 64 hardware threads), 512 KiB/tile local SRAM and
  8 MiB/cluster dual-port shared SRAM (24.5 MiB total on-chip SRAM), 512 MiB
  private 1× 32-bit LPDDR4X/5, a 4-endpoint 3-VC hard-QoS NoC, an 8-to-16 lane
  UCIe-class MegaPad host link with 64-byte bursts on `mp64_extmem` and LM1
  movement engines, required capability mode (Family 8), uniform
  `RAW_MASK[31:0]` with a hardware-bounded untraced raw stack, 2-word extended
  object headers, and `CTL.RD`/`CTL.WR` hardware controls. Part 8e Slices 1–3
  plus the corrective pass (`c65cab0`, `92eba4b`, `600cb6a`, `616596a`,
  2026-12-28 to 2026-12-29) brought the RTL, C++ chiplet module, and
  assembler up to Revision 0.2 across the core ISA (`CTL.RD`/`CTL.WR`,
  privilege mode, uniform `RAW_MASK[31:0]`, `FIX.TAG`/`FIX.UNTAG`/`MOV`,
  bounds-checked raw stack, Family 8 required capabilities across all loads,
  stores, calls, jumps, and atomics, 2-word `HDR_EXTENDED` headers,
  `POLL.ENGINE`/`AWAIT.ENGINE`), Rev 0.2 movement engines (all 4 mandatory
  rules + 64-byte bursts), the 4-endpoint 3-VC hard-QoS NoC (`lm1_noc.sv`),
  and the `T3 + M2` 2-cluster chiplet top-level (`lm1_chiplet_top.sv`), while
  fixing raw-integer GC safety in `collector.cpp` and restoring `lm1 run
  --trace`.
- All 54 LM-1 C++ test batches (updated 2026-12-30 in `95b98f1`) run
  directly on the accelerated C++ chiplet module (including single-core,
  cluster, shared-memory, link, profile, 960 seeded self-consistency/save-
  restore streams, Rev 0.2 link/boot CTL + host-link routing tests, signed
  62-bit fixnum compiler tests, and live boot tests of the 92,704-byte
  multi-class LM-1 Lisp runtime image serving Classes 1–4). Verilator simulates
  70 single-core RTL tests (plus standalone `lm1_ic_table` unit bench), 16
  Verilator-vs-C++ differential randomized streams (exact 32-GPR + `INSTRET`
  match), 40 Rev 0.2 GC movement-engine tests, 41 2-cluster NoC/
  `lm1_chiplet_top` tests, 12 cluster shared-memory/messaging tests, and
  150 + 159 + 29 host-link and joint MegaPad-RTL-to-`lm1_chiplet_top` tests;
  the FPGA flow stops at synthesis, and portable `rtl/core/` incorporates both
  D8 tile-logic cleanups (`00a9bba`: shared 64×64 multiplier at `16` DSP48E1 +
  64-entry 2-way `lm1_sram_sp` IC table at `4.03 kGE` + `1.25 KiB` SRAM,
  `-53.9%` tile logic vs. `288.9 kGE` baseline) plus Supervisor
  `CTL_ICACHE_FLUSH` (`0x0E`) and fail-closed double-trap halt (`95b98f1`).

### Recent work elsewhere

The frames-follow-change plan (Akashic
`docs/rich-terminal/FRAMES-FOLLOW-CHANGE.md`) finished on 2026-11-01 and
landed on both components' main branches. Its worktrees and the components'
other local branches were retired the same day.

A study of the emulator's and the simulator's host speed on 2026-11-10 found
neither near its limit, and its quick fixes and the simulator's engine work
landed the same day. None of it changes what the machine does or costs. The
record is in MegaPad's `docs/performance/host-speed-study-2026-11-10.md`,
and what the study left open is in `ideas/engine-speed.md`.

## 5. Parts

### Part 1. Organization

Goal: everything has one clear place, and we know what ships.

**1a. This repository's layout** (Proposed).

```
fantasy-engine/
  dev/               development material, left out of the release (decision 33)
    PLAN.md          this plan
    ideas/           ideas still being worked out
  README.md          the front door: what the system is, how to install and run it
  docs/              user documentation only
  configurations/    one folder per sample configuration
  fantasy_engine/    the package behind the fantasy-engine command
  <lock file>        component repositories and commits (Part 1b)
  tests/             release checks
```

`README.md` arrived early, on 2026-11-05. It says what the system is and what
it stands for, for readers who aren't engineers, and it ends with where the
work stands. With the first configuration that runs (Part 4), how to install
and run it replaces that ending and `docs/` arrives, so from then on nothing
outside `dev/` describes plans. Nothing in this repository copies component
source.

**1b. The lock file** (Decided). A small file here, `components.toml`, names
each component's repository and commit. The build takes exactly those
commits, with `git archive` from the checkouts in the workspace or from a
fetch of the recorded commit when they're absent, so a dirty or switched
checkout can't leak into a build. Moving a component forward is a one-line
commit here, and the file's history records which combination passed which
checks. Since pushes are made by hand, the command warns when a recorded
commit isn't on its component's remote yet. The lock file is built as
Part 4's first stage, since Part 4's done-when names recorded commits
(decided 2026-11-24). Done when one command assembles every component at
its recorded commit from a fresh checkout.

**1c. Split LM1 into the chiplet.** Done on 2026-10-27, LM1 commit 0afe4af.
The tag `archive/lm1-os-desktop-e19aebd-20261027` keeps the removed work: the
BIOS, the VFS, the display model, the Crystal desktop with its toolkit, fonts
and icons, the font compiler, the BIOS, OS and desktop design notes,
`BUILD-PLAN.md`, `ideas.md`, and their tests. Test phase 7 kept its
block-device and `JR` tests. The console, block I/O, byte-memory and debug
traps stay until the MegaPad link carries the chiplet's I/O. The GC and
runtime-setup traps stay as stand-ins for hardware controls that Part 8b
defines. The SoC spec's chiplet revision is Part 8b.

**1d. Library inventory** (Decided; criteria Proposed). A library ships when
it loads on the current system, its tests pass, and either something that
ships uses it or it is useful and documented on its own. Each library gets
one status: ships, needs work (with the gap named), or out.

A first, static pass ran on 2026-10-27 against Akashic main 95a06427. It
read the REQUIRE closures of all 160 harness profiles and looked for each
module's path in the test files. Appendix A has the counts by group. In
short:

- 317 of the 697 files load in the canonical Desktop, 346 in some applet and
  420 in some profile.
- 277 files load in no profile. 188 of those are named in tests, and 89 are
  named nowhere.
- The 89 include eight AT Protocol OAuth variants, 18 audio synthesis,
  effects and sequencing modules, nine concurrency primitives, 18 math
  modules, 11 render modules, the three font modules, both CBOR modules, and
  ten tui files. Among the tui files are the `scroll.f` and `split.f` drafts,
  which are known not to work.

The static pass only shows where to look:

- A library outside every profile can still be a real feature. The Agent's
  OpenAI and Codex providers and Streams' AT Protocol connectors sit outside
  the canonical Desktop, which uses a scripted provider and fixtures.
- The blockchain code, including its contract VM, belongs to a planned later
  phase of the chain. It is not scrap, however quiet it looks.

Next steps:

1. Load each group's modules on the current system and run its tests, one
   group at a time, within the workspace's resource rules. The full rich
   test set peaks near 9.2 GiB in one process, so it runs in pieces.
2. Record each library's status in Appendix A.
3. Each library that is out gets a decision: Akashic finishes it, retires
   it by archive tag, or keeps it outside the release.

Done when every library has a status and every library that is out has a
decision.

Progress (2026-11-09). Akashic's test files were repaired so that each
judges its library. Of the 63 suites run through the test tool, 43 pass and
twenty fail on what their libraries do; the four audio suites cannot load
their modules yet. The record, with each failing library and the SPHINCS+
library's repair, is in Akashic's
`local_testing/evidence/library-tests-20261109.md`.

Done on 2026-12-16 (Akashic 0d93c392b). All six remaining release-suite
failures were fixed on 2026-12-11 (`known-failures-20261211.md`). Every
non-audio unreferenced module (all 21 across `dom`, `math`, `render`, and
`tui/widgets`) was load-checked on the current simulator and loaded cleanly
with zero stack delta. `tui/widgets/scroll.f` had already been repaired and
passes `test_scroll_widget.py`. The broken, unfinished `tui/widgets/split.f`
draft (`SPL-RECOMPUTE` stack-imbalance bug) was archive-tagged at
`archive/tui-split-draft-a193b2871-20261216` and removed along with its doc,
bringing the library to 825 modules across 35 groups and dropping Uroko's
not-inferred count from 1,147 to 1,146. Appendix A records the full status
and `out` decision for every group.

**1e. Retire the old working copies** (Done 2026-12-16). Older copies of LM1
and of this repository outside the workspace held nothing the workspace lacked
once commits were pushed and archived. Audited and removed on 2026-12-16 with
explicit user approval: `/home/kir/Documents/scrap/fantasy-engine` (clean,
HEAD `a499082`, archived at `archive/chimera-a499082-20261027`) and
`/home/kir/Documents/scrap/list-machine` (HEAD `e19aebd`, archived at
`archive/lm1-os-desktop-e19aebd-20261027`, with one untracked file
`tools/mem_hierarchy_sim.py`).

**1f. Component fixes the release depends on** (Decided; done 2026-12-16).
MegaPad's four temporary root import aliases (`megapad64.py`, `system.py`,
`devices.py`, `accel_wrapper.py`) were removed after migrating all callers
across MegaPad (96 files), Akashic (92 files plus `test_vfs_replace.py`),
and Fantasy Engine (2 files) to `emulator.*`. The stale checked-in
`megapad/bios.rom` (already listed in `.gitignore`) was removed from git
tracking in favour of building it from `bios.asm` via `make bios.rom`
(`asm.py bios.asm bios.rom`). Python `>=3.13` (CPython 3.13) is now stated
uniformly across all four repositories, including `lm1/emu/pyproject.toml`.

**1g. Licences and notices** (Decided; done 2026-12-16).

1. Each repository gets the Apache-2.0 and CC BY 4.0 texts, following the
   REUSE specification: an SPDX licence and copyright line in every file
   that can carry one, and a `REUSE.toml` entry for files that can't, such
   as fonts, images and binary fixtures. `reuse lint` runs with each
   repository's tests.
2. `cdp1802.pdf`, RCA's 1802 manual, leaves MegaPad's tree, and the README
   links to a public copy instead. Its history stays (decision 18).
3. The generated Unicode tables carry the Unicode licence notice, and their
   generators write it: MegaPad's `rich_terminal/text_data.py` and Akashic's
   `akashic/text/unicode-tables.f`.
4. Roboto's Apache-2.0 text and DejaVu's Bitstream Vera licence sit beside
   the fonts.
5. Third-party material that is already recorded stays as it is: the CC0
   AT Protocol test vectors, with their source commit, and the
   public-domain photo.
6. MegaPad's README states that earlier versions remain CC0, and LM1's MIT
   metadata line is replaced.

Done on 2026-12-16: all four repositories carry `LICENSES/`, `REUSE.toml`,
per-file SPDX headers across first-party source (`Apache-2.0`) and
documentation (`CC-BY-4.0`) files, and `test_reuse` (`lm1:reuse` in LM1)
wired into their test suites; `megapad/cdp1802.pdf` is removed from the tree
with a public link to RCA MPM-201B in `megapad/README.md`; both Unicode table
generators emit `Apache-2.0 AND Unicode-3.0` with the Unicode copyright and
permission notice; `Roboto-LICENSE.txt` and `DejaVu-LICENSE.txt` sit beside
the fonts in `akashic/assets/fonts/`; `megapad/README.md` preserves CC0 for
earlier versions and `lm1/emu/pyproject.toml` replaces `MIT` with
`Apache-2.0`. `reuse lint` passes across all four repositories with zero
errors (116/116 in Fantasy Engine, 295/295 in LM1, 1,051/1,051 in MegaPad,
and 18,236/18,236 in Akashic).

**1h. Test selection** (Decided). Decision 36's selection is built first
among the release's parts, since every later part's testing goes through
it. The tool lives in this repository, as the first piece of the
`fantasy_engine/` package in Part 1a's layout.

1. Check whether `build_image` gives identical output for identical inputs,
   and look for anything else a run depends on that the recording can't
   see, such as a guest clock that follows the host's.
2. Record what each run reads. An audit hook, installed through
   `sitecustomize` in every Python process the run starts, notes each file
   opened, each directory listed, each module imported and each program
   started.
3. Run each test file and journey in a process of its own, compute its key,
   keep the keys and results of passing runs, and skip the tests whose keys
   match. Every skipped test is reported with the run it relies on and that
   run's component commits, so evidence notes cite what actually ran.
4. Drive each repository's tests through its own entry point: MegaPad's
   through its Makefile targets, Akashic's with the MegaPad checkout on the
   path, and LM1's through its emulator harness. Decision 35's tests form a
   set of their own that runs on request.
5. Let the record fill as units run in ordinary work. The selection can
   judge a unit only after its first run through the tool, so until then a
   slice's tests are found as before, by searching for the tests that read
   the files it changes. The first full run came at the end of Part 2, on
   2026-11-22, as decision 36 asks at the end of each part. A measurement
   of how many tests a typical slice skips follows it. The measurement
   also shows whether the 37,000-line harness file, which about 180 test
   files import and about one Akashic commit in seven has touched since
   October, reruns too much to stay whole.
6. Change Section 7's working rules and the workspace AGENTS.md so that the
   end of each slice runs the release's tests through the selection.

Done when every repository's tests run through the tool, a slice's run
skips the tests whose inputs the slice didn't change, and a full run finds
no result the selection failed to predict.

Progress on 2026-11-03. Step 1 is done. Built three times, twice with
PYTHONHASHSEED 0 and once with another seed, the pad, daybook, desktop and
rich desktop images held the same files, contents and layout every time.
Only MP64FS's per-entry time stamps differed, and no guest code reads them:
KDOS defines `DE.MTIME`, and nothing calls it. The guest clock is the one
input found that the recording can't see. Emulator runs from the harness
start it at zero or at the fixed sample date, but runs through the
simulator server, the physical journeys' path, start it at the host's
current time and tie its uptime to the host's monotonic clock, and Daybook,
the Agent's dispatch, mandates and Streams read it. Proposed: test runs
through the server pass a fixed start time, so their dates become a setting
the key records.

Steps 2 and 3 are built in `fantasy_engine.testing` (commit 43ab1a9), and
step 4 covers every test file of MegaPad, Akashic and this repository and
every LM1 batch: 323, 544, 2 and 39 units. Decision 35's 35 units form the
`outside` set, MegaPad's system test the `final` set that the release's
final run adds, and the remaining 872 units the `release` set that runs
with each change. Step 6 is done: Section 7 and the workspace AGENTS.md now
send tests through the selection. The standalone journeys aren't units yet:
the physical driver runs `git` to bind its evidence to the trees, and a unit
that starts a program other than Python always runs, so the journeys need a
way to keep that binding out of their keys. The tool builds MegaPad's
accelerator once per run and turns pytest's cache off, which brings a MegaPad
unit from about 4.5 MB of writes to about 0.2 MB.

A unit that starts programs other than Python resumes as well, when its
repository names the folders those programs come from and vouches that each
reads only its own file and the files its arguments name (Decided,
2026-11-10). Akashic names the folder of its pinned e2fsprogs.

A known limit, found on 2026-11-11 and left: the tool leaves every file in
the folder of its record file out of a unit's inputs. A record file kept in
a folder that also holds the trees under test therefore lets a unit be
skipped although its inputs changed. The default record file, under
`~/.cache`, has a folder of its own and is not affected.

Since 2026-12-11 the tool can run up to three units at once (commit
651ab92). It starts a unit beside others only while their recorded peaks
stay within a memory budget, keeps alone the units that cannot share the
machine, and records each unit's measured peak. A release set took 2 h
36 min this way, against 5.1 h one unit at a time, and every result matched
the record.

### Part 2. Storage: ext4

One of the three leading items (Decided): reasonable ext4 support, not
necessarily complete.

Done on 2026-11-22. Since 2026-11-21 the canonical Desktop boots by default
from an ext4 system volume, with the user volume beside it, and Akashic's
`local_testing/test_user_volume_killed.py` passes both recoveries after a
cut at every flush. On 2026-11-22 the four ext4 test files passed whole on
the emulator, the release's reference, at Akashic 1065cb64 and MegaPad
d8016c43.

Goal: a configuration's image holds the shipped libraries as ordinary files
on ext4, with room to grow.

When this part began, MP64FS held 128 entries and 32 MiB, the Desktop image
already filled 32 MiB, and modules were packed into chunk files. Akashic's
ext4 binding read ext4, and its staged write mode was a preview limited to
1 KiB blocks and 256-byte inodes. The image builder and the boot path
handled MP64FS only. MegaPad's storage controller takes 32-bit sector
numbers, and `docs/block-volume-contract.md` adds MBR and GPT volumes.
Frames-follow-change part 4 added a read-only settings volume on a second
storage controller, which landed on both main branches on 2026-11-01.

"Reasonable" means what an alpha tester needs, done well (Decided):

- **It never damages data.** Everything it does is correct and survives a
  crash. Akashic's writer already journals each change, and `e2fsck` on the
  host checks the result.
- **It refuses cleanly.** Anything it can't do fails with an error, using
  ext4's own feature flags.
- **It covers everyday use.** That means saving new files and saving over
  old ones, growing and shrinking files of realistic size, renaming,
  deleting, and making and removing folders of a few hundred entries.

Images are standard ext4, which host tools (e2fsprogs) can build and check.
Akashic's writer already creates, deletes and renames files and folders,
makes links, truncates, and grows files, each only in bounded cases. For the
alpha it closes the gaps those cases leave (Decided, 2026-11-04). The first
is general allocation, meaning growing and shrinking files beyond them. The
second is renaming over an existing file, which is the usual safe way to
save. The third is folders, since the standard names renaming and folders of
a few hundred entries. Today, making a folder or a link, or renaming into a
full directory block, fails; a folder can be removed only while it has never
grown past one block; a folder cannot be renamed within its parent, nor moved
unless it is empty; and in an indexed folder the first name in each block
cannot be deleted. The writer keeps 1 KiB blocks, which are legal ext4 and
fine at these sizes. Symlinks, extended attributes, permissions, quotas,
encryption and online resizing wait.

Each family of operations closes its gaps through one general routine, and
the bounded cases it replaces are deleted rather than kept beside it
(Decided, 2026-11-04). That means one extent tree of any depth, one block
allocator, and one directory insert that create, mkdir, link and rename
share. Code and tests that already pass get reworked, and the writer ends
with less code and no gaps between cases.

Each step-2 slice ends with its own tests plus one or two tests of every
other ext4 operation, and the whole ext4 suite runs once, when the step is
done (Decided, 2026-11-04). The suite is one selection unit of 797 cases and
about five hours, and every change to the driver reruns all of it, so a full
run per slice would add about 30 hours of waiting across the step.

Each transaction the writer makes today scans every other file's block map,
to prove that no other file owns a block the transaction allocates, rewrites
or frees, so even a small save costs more as the volume holds more files. The
writer instead proves once per mount, at its first write, that the block
bitmaps match what the files and the fixed metadata hold, with each block
owned once, and every transaction after that checks only its own changes
(Decided, 2026-11-04). Freeing a block needs its bit set and the file's old
map holding it once, allocating needs its bit clear, and the file's new map
must differ from its old one by exactly the blocks allocated and freed. That
last check is new: without it, a block mapped by mistake was caught only
when a later transaction's scan reached it. Nothing else writes a mounted
volume, so the proof and these checks answer everything the scan asked: the
guarantee is unchanged, and each save costs only what it touches. Production
ext4 trusts its bitmaps instead and leaves the cross-file check to fsck; the
device has no fsck, and that check is part of the writer's guarantee. The
writer refuses every write to a volume whose bitmaps and files disagree
anywhere, where the scan refused only a write that touched the mismatch. The
proof's working memory is one bit per block and one block of scratch, sized
from the volume and kept for the mount beside its other workspaces, because
every transaction's check reuses it while mount cleanup's journal writer
occupies the end of the mount arena (revised 2026-11-05).

Every configuration boots with three volumes (Decided, 2026-11-05).

- **System volume, ext4, read-only.** KDOS, the system modules, and Akashic's
  libraries and applets as plain files.
- **Settings volume, read-only.** Changed only from the host, as
  frames-follow-change part 4 built it.
- **User volume, ext4, writable.** Documents, Practice records and a
  learner's own modules. The Practice head files, which the runtime writes,
  move here.

A read-only system volume keeps the installed libraries safe (Part 7), and
resetting a system means replacing one file. The BIOS keeps loading KDOS
from a small MP64FS boot volume (Decided, 2026-11-04), because teaching the
BIOS ext4 would bloat it. The boot volume therefore also holds whatever KDOS
loads before it can mount ext4.

Applets see the volumes as places (Decided, 2026-11-11). A place is a
folder of a volume, with a name and with what may be done there. File
Explorer and Pad list the places they are given, and files copy from one
volume to another. A Practice sets which places its applets see and whether
they may write there (Part 5b), and the software handles several volumes
even where a configuration shows one.

Three decisions shape the places (2026-11-15).

- **Opening a file names its volume** (Decided). The VFS library's setting
  for a current volume goes, so that no code can depend on which volume
  happens to be selected.
- **The user volume holds two places** (Decided for now): the user's
  documents, and the applets' records. A Practice can then show File
  Explorer the documents alone. The split is held loosely and may change
  if it feels wrong in use.
- **An unavailable place does not block what can still work** (Decided).
  At boot the machine stops with a message only when the place its shipped
  files are read from is missing. When the place for its records is
  missing it starts in recovery, with every place read-only and each store
  saying why, so that the fault can be found and fixed from inside. It
  never falls back to another volume.

How Akashic's ext4 driver and save routine serve the user volume, what a
write to it costs, and the driver work still open are recorded in Akashic's
`local_testing/evidence/user-volume-20261115.md`.

Each volume has a storage unit of its own (Decided, 2026-11-10). The boot
volume stays on unit 0, where the BIOS reads it, and the settings volume on
unit 1; two more units hold the system and user volumes. Each volume is then
one image file, the BIOS boots as it does now, and no partition table comes
between the BIOS and the boot volume. A device can map its units onto
partitions of one medium inside the storage controller.

KDOS's loader finds and reads a module through a hook, and Akashic plugs its
VFS into that hook once the system volume is mounted (Decided, 2026-11-10).
KDOS keeps one loader and one list of loaded modules, with the rollback after
a failed load that it has today, and learns nothing about ext4. Today `REQUIRE`
reads only KDOS's own MP64FS, and it reads a whole file before the file's
`PROVIDED` line can show that the module is already loaded. The Desktop's
linked chunks hide that, since the linker removes their `REQUIRE` lines; with
plain files every repeated `REQUIRE` would read its file again. Through the
hook the loader learns which file a name resolves to and skips one it has
already loaded without reading it.

The ext4 driver itself loads from the boot volume on every boot, before any
module can come from ext4. Its 22 modules are 1.39 MB of source, and loading
the driver from source has taken about 1.22 billion guest steps, at least 12 s
at the SoC's 100 MHz clock. Step 3 measures what the boot then costs.

A compiled build of the modules takes a token form (Decided, 2026-11-11):
Forth with its names resolved and its text split, which the simulator, the
emulator and a device each compile in their own way from one file. The loader
keeps taking plain source files. Token files are built on the host when an
image is built, and before the release the System Practice builds them on
the machine as well (Part 7). A volume carries token files without their
source; the System Practice's system volume carries the source beside them
(both Decided, 2026-11-11). A token file is tied to the BIOS and KDOS it was
built for and, where its source sits beside it, to that source. A volume
built for another BIOS or KDOS is refused, and in the System Practice an
edited module loads from source until its token file is built again; no
other module is affected (Decided, 2026-11-11). Whether the modules that use
an edited one should also count as stale is left to the design of the System
Practice's build (Part 7). Machine-code images run only on the emulator
and a device, so loading them in hybrid mode stays later MegaPad work, planned
in its `docs/hybrid-native-dictionary-plan.md`.

Steps:

1. Settle the boot path. Done: a small MP64FS boot volume.
2. Close the writer's alpha gaps: general allocation, renaming over an
   existing file, and folders. Prove block ownership once per mount rather
   than on every write. Done on 2026-11-10, when the whole ext4 unit
   passed. The record of this step is in Akashic's
   `local_testing/evidence/ext4-writer-20261104.md`.
3. Teach KDOS to load modules from ext4 volumes. Done: the loader's hook,
   Akashic's module source, storage units for the system and user volumes,
   the Desktop's boot from the system volume, the cut in the loader's cost
   per line, the compiled token form of the modules, and the simulator's
   native replay and recording of token files. The default boot stayed
   the linked source build until the full Desktop journey passed in the
   shipping form with the user volume (Decided, 2026-11-18), and the
   shipping form became the default on 2026-11-21 (Akashic f82c89ab). The
   image builder keeps the linked source build as `--linked`. Measured on
   the host on 2026-11-18, the shipping form adds 7 to 9 seconds to each
   Desktop build, while the boot to Desk's first frame takes about 7
   seconds in either form and the user volume adds about 1.
   The record of this step is in MegaPad's
   `docs/module-loading-and-storage-units-2026-11-11.md`,
   `docs/performance/loader-line-cost-2026-11-11.md`,
   `docs/token-modules-proposal-2026-11-11.md` and
   `docs/simulator-native-evaluator.md`, and in Akashic's
   `local_testing/evidence/system-volume-boot-20261110.md` and
   `local_testing/evidence/token-equivalence-20261111.md`.
4. Build ext4 images on the host. Done: the harness builds the system and
   user volumes with e2fsprogs at a pinned version, and the host's
   `e2fsck` checks each one it builds.

Done when the canonical Desktop boots from an ext4 system volume that holds
its modules as individual files, a user volume takes everyday writes and
passes the host's `e2fsck`, also after a run killed mid-write, and the
physical journey passes. A killed run passes in two ways (Decided,
2026-11-11): the machine's own next mount recovers the volume and the
host's check is clean, and the host's tools recover the killed image
themselves, as standard ext4 promises whoever moves the medium to a PC.

### Part 3. The simulator: multicore and chiplet modules

One of the three leading items. Steps 3a to 3d are decided, and MegaPad's
`docs/multicore-simulator-plan.md` stages the work (accepted 2026-11-22).

Goal: the native simulator runs MegaPad as the multicore machine it is, and
loads chiplets such as LM1 as modules.

Today, the hosted simulator runs one to four full cores and zero to three
four-core microcore clusters (up to 16 cores), which take turns in rounds
under its own scheduler. The emulator runs several full cores and clusters
in lock-step on one host thread. MegaPad's `docs/parallel-multicore-simulation-plan.md`
and `docs/microcore-kernels-plan.md` record directions accepted on
2026-10-27:

- each core runs a round on its own host thread, and the round commits only
  when no core touched memory another core wrote, falling back to lock-step
  otherwise;
- microcores run kernel words;
- Desk's screen path stays on one core, and extra cores take background
  work.

The same documents name two hardware gaps. The RTL microcore has 16
registers where microcores are specified with 32, and boot sets up no
microcore stacks.

- **3a. Multicore model.** The simulator models every full core, and then
  the clusters and their microcores. Its cores take turns under a round
  scheduler of its own, so host scheduling never picks a winner. Because
  the simulator runs Forth semantically rather than MP64 instructions, it
  cannot reproduce the emulator's interleaving of cores that race, and
  matching the emulator's lock-step means three things (Decided
  2026-11-22): a run's results depend only on its inputs; every run is an
  interleaving the architecture allows; and wherever a program's
  synchronization fixes the outcome, the results equal the emulator's on
  one, two and four full cores. Its contract (`docs/simulator-contract.md`)
  moves from one core to the full topology, and the BIOS's cooperative task
  slots, the scheduler that contract names as its target, are built as
  well. Boot gives each full core its stacks from its core ID. Done in the
  BIOS on 2026-11-22 (MegaPad 4ea4bc91); before, only the emulator's
  host-side boot did it. Done for full cores on 2026-11-23 (MegaPad
  7e015eaa): one to four full cores take turns in rounds of 65,536 steps, a
  test compares KDOS's multicore words on the emulator and the simulator on
  one, two and four cores, and the BIOS's three task slots run on core 0.
  The clusters and their microcores are also done (2026-12-16, Stage 7):
  `HostedCluster` models the 1 KiB scratchpad, latched bit-8 hardware barrier,
  cluster MPU, and arbitrated cluster CRC / SHA-256 engines; `MegaForthRuntime`
  admits 1–4 full cores with 0–3 clusters and enforces the `KERNEL: ... ;KERNEL`
  compile gate, direct full-core `-21` trap, and microcore fault-to-result-code
  recovery; `tests/test_microcore_differential.py` verifies 3-way bit-for-bit
  parity across the BIOS emulator, Python simulator, and Native simulator on
  1-cluster (8-core) and 3-cluster (16-core) machines.
- **3b. Parallel speed.** Speculative rounds land as a separately reviewed
  optimization, with one-, two- and four-lane differential evidence, as the
  parallel simulation plan requires. They serve the simulator first
  (Decided 2026-11-22). Done on 2026-12-16 in two stages:
  - Stage 8a, native turns (MegaPad `31662d47`): full-core and microcore
    worker turns stay resident in C++ `CoreSlot`s across quantum yields,
    busy spinlocks (`SPIN@`/`SPIN!`), and `IDL` sleeps, and pure-C++ MMIO
    devices (`SysInfo` reads, `HostedMailbox`, `SpinlockBank`,
    `ChipletWindowDevice`) run natively through `PlatformTable::try_native_read`
    / `try_native_write` while Python-backed devices, `CLUSTER_EN` writes,
    and faults decline cleanly to Python (`tests/simulator/test_native_turns.py`).
  - Stage 8b, speculative parallel rounds (MegaPad `b78f00fe`): over dense
    guest memory, `NativeProgram` runs 1-, 2-, or 4-lane GIL-released
    speculative rounds using private 4 KiB copy-on-write `SpecPage` shadows,
    direct `SpecDirectPath` stack windows, and ascending-order commit with
    byte-exact merges and sequential rollback on read-after-write conflicts
    or opaque remainders (`simulator/accel/parallel_rounds.h`,
    `tests/simulator/test_parallel_rounds.py` covering 0/1/2/4 lanes on
    disjoint 4-core and 12-microcore workloads, forced conflicts, sub-cell
    merges, seeded generated multicore programs, and all 13 Stage 3 KDOS
    multicore cases bit-for-bit against sequential Python). Simulator-only
    speedup measured alone on dense guest memory reaches 2.04x on 4 full
    cores (~104.1M steps, 1,587/1,587 full commits, 0 rollbacks) and 3.02x
    on 12 microcores (~156.0M steps, 0.64 ns/step, 2,388/2,388 full commits,
    0 rollbacks) on 4 lanes; 1-core and 4-core canonical physical Desktop
    journeys pass in shipping form, and the full 1,096-unit closing sweep
    passes (`20261216-063045.348-f9ff` + `20261216-093751.008-7b21`, 0 failed).
- **3c. Attaching devices.** A general way to attach devices replaces the
  hard-coded windows, so new hardware doesn't need simulator surgery. Done
  on 2026-11-22 (MegaPad d8016c43): a device claims its windows in one
  native table, which refuses overlapping windows and tells the device
  which core made each access. The emulator and the simulator share one C++
  model of the mailbox and the spinlocks (MegaPad f317327b).
- **3d. Chiplet modules** (Decided). The simulator imports a chiplet's model
  as a C++ module through a defined interface. The interface covers link
  endpoints, shared memory windows, interrupts, reset, and the module's place
  in the simulator's rounds. Decided 2026-11-11: the interface is plain C,
  a module is built in or loaded at run time, which costs about a nanosecond
  per link operation, the emulator loads the same modules, and the interface
  carries save and restore of a module's state. Done: the interface
  (MegaPad's `shared/accel/chiplet_module.h`), MegaPad's side of the link as
  one C++ model in the emulator and the simulator, and a test chiplet that
  both run. In the simulator a chiplet steps at the end of each of 3a's
  rounds and, while every core sleeps, in visits of at most 4,096 steps, the
  emulator's bound (2026-11-23).
- **3e. Microcore gaps.** Before microcore simulation is built, the RTL
  microcore widens to 32 registers and decodes the REX prefix's extension
  bits as the full core does, and boot gives microcores their stacks. A test
  runs R16 to R31 on a microcore in both the RTL and the emulator. Done on
  2026-12-11 apart from the stacks (MegaPad 061e237b): both cores decode REX
  through one shared function, and two R16-R31 programs leave the same
  registers, flags and memory on the RTL microcore, alone and in a cluster,
  and on the emulator's. The stacks come with the kernel contract of 3g, as
  MegaPad's `docs/multicore-simulator-plan.md` decision 6 has it, since
  their size follows the kernels' spill area. The work found five places
  where the RTL and the emulator disagreed (that plan's findings 20 to 24).
  Four were settled on 2026-12-12 (MegaPad 778937a3), each by a rule now
  written in the ISA reference: how the integer operations set flags,
  SKIP passing a whole prefixed instruction, a fetch fault inside an
  instruction restarting it, and SHA.DIN and SHA.DOUT on the RTL. The
  fifth, a microcore's interrupt table base (Finding 23), plus the 4 KiB
  per-microcore boot stack/spill zones, latched bit-8 hardware barrier,
  byte/half/word cluster scratchpad lanes, and cluster MPU parity closed on
  2026-12-16 alongside 3g (MegaPad e4ecc439).
- **3f. The tile engine's accumulator** (Decided 2026-11-20). The simulator
  implements the full-width TACC family with the emulator's results, and
  `TACC.STORE`'s route into a chiplet's window, since borrowed tile work
  (decision 38) runs on it. Done for one core on 2026-11-20 (MegaPad
  4b07a41c and 39e8628b), and since 2026-11-23 each full core has its own
  tile engine and accumulator.
- **3g. Microcore kernels** (Decided 2026-11-22). Done on 2026-12-16
  (MegaPad e4ecc439, Akashic 4df682d29). MegaPad's
  `docs/microcore-kernel-contract.md` specifies the frozen contract: 4 KiB
  disjoint per-microcore stack/spill zones below the full-core zones,
  register-held data stack (`R20..R27`) with bounded spill/refill, BIOS JIT
  microcore compiler (`KERNEL:` / `;KERNEL` / `KERNEL?`) with compile-time
  admitted-vocabulary checks and self-protecting `"KRNLMP64"` header, host
  dispatch and completion words (`KERNEL-RUN`, `KERNEL-WAIT`, `KERNEL-STATUS`,
  `KERNEL-RESULT@`), cluster CRC and SHA-256 kernel primitives (`KRN-CRC-*`,
  `KRN-SHA256-*`), and fault-to-result-code recovery (`-9`, `-10`, `-21`,
  `-22`, `-23`). Akashic's `par.f` caps `PAR-USE-ALL` at `N-FULL` so ordinary
  Forth combinators never dispatch to microcores. Verified across 4-core RTL
  cluster benches (`tb_cluster` 259/259, `tb_cpu_micro` 166/166) and
  `tests/test_microcore_kernels.py` (including 4-core and 12-core parallel
  CRC-32C, SHA-256, and read-only pattern scans).

Done when:

- Desk runs on the multicore simulator, with background work on extra
  cores;
- differential tests agree with the emulator;
- a test chiplet module loads and exchanges messages over its link;
- the canonical Desktop journey passes.

Done on 2026-12-16 (MegaPad `b78f00fe`, Akashic `4df682d29`): all steps 3a
through 3g are complete, including hosted microcore clusters (Stage 7) and
resident native turns plus speculative parallel rounds (Stages 8a and 8b).

As the workspace rules require, results here are reported as simulator
improvements, separate from device performance.

### Part 4. Building and running configurations

Goal: one command lists, builds and runs any configuration.

Today, only the test harness builds images. A Desktop session takes
`akashic_tui.py serve` plus MegaPad's `session_viewer.py`, and the canonical
profiles are test setups.

Part 4 begins with Part 1b's lock file, since its done-when names recorded
commits (decided 2026-11-24). `dev/part4-plan.md` stages the work.

- **4a.** In Akashic, move image building (closure, linking, layout and
  validation) out of the test harness into a supported tool, and make the
  harness use it. The tool builds every volume the harness builds today,
  the ext4 system and user volumes among them. This repository calls that
  tool at the recorded commit and doesn't copy it.
- **4b.** A configuration format: one TOML file per configuration, matching
  Desk's own TOML settings. It names the Practice, the machine's memory
  and cores (every configuration runs on the whole of Leviathan, LM1
  included), the volumes and their
  sizes, and any extra resources.
- **4c.** The `fantasy-engine` command, with `list`, `build NAME`, `run NAME`
  and `new NAME FROM`, which starts a configuration of your own from an
  existing one. `run` builds when needed, starts the simulator and opens the
  viewer.
- **4d.** Host setup: one documented way to install the dependencies and
  build the native extensions. Networking works without administrator
  rights, through a user-mode network built into the simulator (decided
  2026-11-24).
- **4e.** Privacy on the host (decision 40). The command creates each
  configuration's images and files readable only by the user's own host
  account, keeps debugging access to a running session off unless the
  user turns it on, and writes no secret into a log, profile or snapshot.
  The machine reaches the internet but not the user's own computer or
  local network, unless the configuration's settings allow it, and then
  the command and Desk warn of the danger at every start.

Done when, on a clean Linux machine and following `README.md`, `run` boots
the canonical Desktop configuration from recorded commits, and the physical
journey passes through the command.

Done on 2026-12-14 (fantasy-engine 9ba75e7, Akashic c94eff303). On a clean
Ubuntu 26.04.1 machine set up as `README.md` says, `run desktop` built and
booted the canonical Desktop from the lock file's commits, and the physical
Desktop journey passed through the command, headless under cage, in 94
seconds.

### Part 5. Practices open configurations

Goal: a configuration's Practice decides what opens and what it can reach.

- **5a. Entry lenses.** A Practice declares the applets that form its entry
  and what each opens with, and Desk realizes them when the Practice
  activates. `docs/runtime/practice.md` already splits the roles this way:
  the Practice owns the declaration, and Desk owns layout, focus and
  activation order. Done on 2026-12-11 (Akashic ba5d37b6a): the
  description's `[[practice.entry]]` and `[[practice.offer]]` rows name
  components, enrollment writes them as the manifest's lenses, Desk opens
  the entry lenses after the residents and offers the rest on its launcher,
  and the image's boot opens nothing itself. What an entry lens opens with
  comes from 5b's bindings.
- **5b. Bindings** for each configuration's resources: documents, sample
  files and library roots. Decided on 2026-12-10 as seven slices, B1 to
  B7. B1 to B3 done on 2026-12-12 (Akashic c8e63a18d, fantasy-engine
  8e49358): a Practice's description binds places, enrollment writes them
  as the Practice's binding record, and the Practice's list of readers and
  writers decides who reaches each bound place, while the boot's own
  places keep their grants by need. Desk lends every component a view of
  the bindings, and an entry lens opens on the binding its manifest row
  names. The app catalog no longer has an autostart flag, since the
  Practice's entry lenses decide what opens. B4 and B5 done on 2026-12-12
  (Akashic 661a4a036, fantasy-engine d6ff8c5): when a Practice is enrolled,
  the owner of each bound resource creates it, Daybook's calendar document
  and sample day first, never over a document that exists; a configuration
  seeds folders with starting files; and the Practice's policy narrows each
  operation to what it binds, so the Agent sees reduced tools and every
  call's operands are checked against the scope. A lens receives its row's
  binding however it opens, from the launcher too, and offered lenses may
  name one. B6 and B7 done on 2026-12-12 (Akashic 9ee9a0a94), which
  completes 5b: Library and Streams realize what a Practice binds, a feed's
  binding carries its URL, Library keeps a resident so its owner is present
  while its lens is closed, Streams' queries take a list of sources and its
  event references name their source, and Library is an applet a
  configuration can compose, with a journey of its own. The image build
  also frees each boot it runs in its own process, which had kept 400 to
  500 MiB of the host's memory.
- **5c. Proper enrollment.** Release images enroll their Practice properly
  instead of the blank development Practice. Done on 2026-12-11 to
  2026-12-13 (Akashic 75a756862, a8f357a92, c7e50b7d8, cda138d55): the
  image tool runs a guest enrollment boot (`runtime/practice-enroll.f`)
  that validates each configuration's Practice description, realizes its
  bound resources, writes its manifest, bindings and policy records, and
  unmounts the user volume cleanly. Every shipped configuration (`desktop`,
  `everyday`, `publishing`) enrolls its own Practice rather than the
  development Practice.
- **5d. One Practice per image** fits today's single-head runtime. The
  multiple-Practice catalog (Gate 13A in `DESK_ECOSYSTEM_CONTRACT.md`) stays
  deferred unless a configuration needs several Practices.
- **5e. Desk without applet code** (Decided). Desk's own code is written for
  particular applets in three places, and each moves out. Done across
  2026-12-10 to 2026-12-11 (Akashic 8f516ceed, 98cc520e9, e4c8759f6,
  5fa4902c0, 2c77f5770, 8abca05a9, 7a275a0a6, 62969c169, a007988ea):
  Daybook's document and reminders and the Agent's runtime and dispatcher
  run as residents in their own packages; Desk's service registry grows on
  demand and lends services and publishes owners strictly as the Practice's
  policy declares; run authority and tool scopes compile from the
  Practice's policy rather than a closed table in Desk; Desk's installed
  apps, tiles, taskbar labels and app catalog grow from need with no fixed
  32-applet cap; and `akashic/tui/applets/desk/*` names no applet (the
  image composition root `tui/desk-apt1.f` passes `[desk.library]
  pack-size-bytes` from `desk-system-settings.f`).
- **5f. Practice scripts** (Decided 2026-12-12, decision 43). A Practice
  can add scripts that act for its activity, and holds only the authority
  it grants them. A script is a step function: given what started it, its
  own state and its last call's result, it names the next operation or
  says it is done, and a runner that Desk hosts as a resident makes every
  call as the Agent's gateway makes a tool call, within the Practice's
  scopes. The Practice's policy declares each script, its triggers and the
  rows that name it. Owners publish change feeds that start scripts, such
  as a capture entering a Library collection. The person approves each
  script once, through the broker that approves Daybook's automations, and
  any change to its code, triggers, rows or budgets asks again. Desk shows
  scripts with a screen, notices and a way to stop each. The first scripts
  are native Forth, and each passes Uroko's checker with every word's stack
  effect worked out from its code; they move to Uroko when its first
  version lands, and scripts a person writes run in the sandbox once Uroko
  compiles to the sandbox's format. By estimate 70 to 110 agent hours in
  seven slices, after Part 6's groundwork; no configuration's journey
  needs a script. The first two slices were done on 2026-12-13 (Akashic
  2dee61a33 and 1791d1a8e). A Practice's policy declares its scripts, their
  triggers and the rows that name them; enrollment refuses a script whose
  code no shipped module registers, or one without its budgets; and the
  image tool ships each script from a catalog whose every script passes
  Uroko's checker. The Agent's delegated calls take one path in interop,
  which the script runner will use for its own calls, and a capability
  facet can mark a change that commits within a permission the person
  approved. The third slice was done the same day (Akashic 3b1984e99): the
  permission a person grants a script binds exactly the script the policy
  holds, with its rows, triggers and budgets, and Desk compiles each run's
  authority and each watch's from that script's own rows. Each owner now
  states the largest result of every operation it publishes, and a
  Practice's row can only narrow it; a run's own committed change moves its
  view of the resource the change named, so the run's next call sees it.
  The fourth slice, the runner, was done on 2026-12-14 (Akashic 2e4a113fe
  and aaee634b0). It follows each approved script's triggers and makes the
  script's calls through the path the Agent's calls take, under the
  authority Desk compiles from the script's rows, and a revoked permission
  reaches it at its next tick. Desk shows a Practice's scripts on Alt+T,
  marks its status `[Practice: script]` when a script needs the person, and
  stops a run from that screen. A configuration without scripts, as every
  shipped one is today, holds no runner. The fifth slice was done on
  2026-12-14 (Akashic 188f6bfb5). Change feeds follow one contract, which
  the runner checks every answer against. Library keeps each collection's
  membership changes and publishes them as `library.collection.changes`,
  and a request that waits for a change is held by Library's resident or
  its lens until a change commits. Enrollment refuses a Practice with
  scripts that does not lend the runner its view of them, and the
  mechanism's own journey runs a Practice's script on Library's feed in
  three linked Desk runs. The sixth slice was done on 2026-12-15 (Akashic
  418063f4b, fantasy-engine 873f06a): Streams keeps a durable per-connector
  finished-delivery log (`delivery-log.f`, atomic `vfs-replace.f` with
  CRC32C envelopes) and publishes `streams.delivery.query` under the
  `change-feed.v1` contract without loading destination later roots; the
  native script `org.akashic.script.delivery-draft` passes Uroko's strict
  checker and writes grapheme-bounded Bluesky announcement drafts with
  exact-version lineage into Drafts; and Publishing enrolls it as
  `announce` and runs it end to end in its physical journey. For the seventh
  slice, the native pure script `org.akashic.script.study-concepts` v1
  (`akashic/scripts/study-concepts.f`, 32/32 inferred, 0 checker findings,
  0 decision-32 `module_problems`) landed on 2026-12-29 (Akashic
  `45936b005`, verified in `local_testing/test_concept_map.py`) watching
  `library.collection.changes` to emit structured concept proposals with
  exact revision provenance without mutating the corpus; enrolling it in
  Study's Practice and wiring Study's concept-map Desk applet journey remain.

Done when each configuration's applets open from its Practice, no applet is
queued by autoexec text, and Desk's code names no applet.

Done on 2026-12-15 (Akashic 418063f4b, fantasy-engine 873f06a; `5f` slice 7
native script landed in Akashic `45936b005`, Study Practice enrollment and
applet journey remain). Every shipped configuration enrolls its
own Practice, opens its entry lenses from its manifest with zero autoexec
applet queuing, and runs on a Desk whose modules name no applet.

### Part 6. The sample configurations

Each configuration is a Practice built around a task or subject
(decision 25). It binds the material the work needs, sets what the Agent,
scheduled actions and sandboxed tools may do there, and opens what the work
calls for. LM1 is part of the machine in all of them. It runs their
sandboxed tools, holds managed data where their work builds it up, and runs
the language's tasks that the compiler places there.

The set (decision 26). The names are working names, and the set can change.

- **Everyday.** Daily computing, the internet included: writing, documents
  and PDFs, files, plans and reminders, with a planner that fits open tasks
  into the day through score-guided search (Part 9f), tables, Bluesky and
  news feeds, and an Agent with a real AI provider. It binds the user's
  documents, calendar and feeds. The Agent may read, draft and set
  reminders; anything it would post or send waits for the user's approval.
- **Workshop** (the System Practice, Part 7). Learning the machine by
  building with it, in Forth and in Uroko, the language built on it, whose
  tasks run on MegaPad or LM1 wherever the compiler places them
  (decision 44). It holds the shipped library sources read-only, a writable
  workspace, a console for Forth and Uroko, the reference docs, and the
  sandbox for trying modules safely. Among its examples, a sliding-tile
  puzzle solver shows both engines at work in one program (Part 9f). The
  Agent explains code and helps write modules.
- **Study.** A Practice around one subject: a corpus of documents and PDFs,
  feeds that follow the subject, notes and tables, and a growing map of the
  subject's concepts. The map is new work, kept on LM1 as managed data, and
  it suggests links between concepts through score-guided search (Part 9f).
  The Agent summarizes with citations to the bound sources. It ships with
  one sample subject, whose material must be freely licensed.
- **Publishing.** Writing for the web: drafts in Pad, a small website served
  by the machine's own web server, a feed of the posts, and posting to
  Bluesky. The feed writer is new work, since Akashic's feed code only reads
  today. The Agent drafts, and nothing goes out without approval.
- **Investigation** (after the alpha). The Detective Box idea as a
  Practice: evidence kept tamper-evident with hashes from MegaPad's SHA-3
  hardware, a timeline, a graph of people, things and events, and findings
  that link back to their evidence. The graph lives on LM1 as managed data,
  and Lisp reasons over it. The Agent may propose links but never changes
  evidence. It needs new parts, an evidence store and the graph, so it is
  the largest.

Sound Lab, Worlds and Observatory don't ship in the first release
(decision 35).

For each configuration:

1. Design its Practice, covering what it binds, what may act there and
   what opens, and write its configuration file.
2. Check the real providers and connectors it uses, which the test profiles
   never exercise. The Agent needs a provider key, and Streams fetches live
   feeds.
3. Script a journey through its main tasks, and run it narrowly, with Desk
   and that configuration's applets. The canonical Desktop journey stays the
   regression gate.
4. Document it (Part 10).

The first step's design was decided on 2026-12-12 for the first four
configurations. Everyday ships beside the Desktop configuration, which
stays the regression gate's. The Agent's new text becomes Library documents
in Everyday, Study and Publishing. In the Workshop it may also create a new
module file through a reviewed Pad operation that never overwrites a file,
a choice the Workshop's policy makes under decision 43. Study's concept map
is a task applet of its own. Library imports a PDF's text, with its page
labels, for Study's corpus. Publishing's website is a static site that a
Streams connector writes when the person publishes, served over a listener
Desk hosts and reachable only from the person's own computer. Study's
sample subject is astronomy, from freely licensed and public-domain
material whose licences are confirmed at the source before it is committed.
The configurations need nothing outside the machine beyond the person's own
AI provider key, their own Bluesky account and public feeds. Part 6's own
work comes to fifteen slices, by estimate 107 to 181 agent hours and
fourteen closing runs. The shared groundwork, its first four slices, was
done on 2026-12-13 (Akashic 28b03b2ab, fantasy-engine 684bb88). Library is
among the image tool's applets, and a configuration can be built through
the command for a journey. The Agent reads a named file's text, a PDF's
included, and sets reminders in a bound calendar. Library documents are
created into a collection with their lineage, and Library opens on a
collection and answers its operations while its lens is closed. Desk routes
each request to open a resource by the resource it names, so several
applets can open resources side by side. Everyday's file and journey were
done the same day (Akashic bd65c39b8, fantasy-engine 8c8ec99): Everyday
ships beside the Desktop with its documents, calendar, two public news
feeds and drafts bound, and its journey runs through the command with the
scripted provider and recorded networks. Library's PDF import and Pad's
new-file operation were done next (Akashic 241f25ab6 and 4286375d4). A PDF
in a Practice's seed becomes a Library capture of its text, whose origin is
the PDF file, with a line at each page's start that names the page's label.
Pad writes a new file in a bound place after the person reviews its name
and text, and never writes over a file; no shipped configuration grants
that yet, and the Workshop's file is to grant it. Publishing's feed writers
and the site's listener were done on 2026-12-14 (Akashic 5c0b73443 and
a196fa1f3). Akashic writes Atom and JSON Feed from the model its readers
read, and its readers read every feed it writes back exactly. Desk hosts a
web listener when its system settings name a port, and lends it only to
the components a Practice's lending rows name. Streams serves the place
bound as the site over it, read-only: static files only, refusing any path
that leaves the place and any method that would change it. The Agent's
citations were done the same day (Akashic fe5582f61). The Agent cites only
what its run read: each exact read reaches the model as a numbered source, a
reply's `[N]` or `[N, p. LABEL]` resolves against those reads alone, and a
sources card shows the person each citation's title, revision and page.
Library's reads within a collection now see its captures too, so a PDF's
pages can be cited. A summary the Agent saves into a collection carries the
revisions it cites as its lineage, which the person reviews before the one
commit, and content citing a source the run never read is refused. Study's
journey is the first to show citations end to end. The forwarded port the
listener needs from Part 4 was done the same day (MegaPad 639d5183, Akashic
30dd7d1cb, fantasy-engine f17d566). A configuration names its web listener's
port in the machine with `[[network.forward]]`, and `run` forwards a port of
the computer's 127.0.0.1 to it. The command keeps that port while nothing
else takes it, so a site's address and its feeds' links stay the same,
writes Desk's listen-port and authority into the settings before boot, and
prints the address. MegaPad's server and Desk warn at every start that any
program on the computer can reach the machine there. Configurations no
longer set `[desk.web]` themselves. No shipped configuration forwards a port
yet, so Publishing's journey is the listener's first run end to end.
Posting to Bluesky from Pad was done on 2026-12-14 (Akashic 830fb77de,
fantasy-engine 2fe1526). A draft that Library keeps opens in Pad from
Streams' Drafts, Desk's review shows the exact text that would leave the
machine, and on Send Streams posts it through its outbox with the account's
session. Library records the delivery against the version sent. Everyday
binds the Bluesky destination, and its journey posts end to end. Since
2026-12-15 (Akashic fbd010fe1) the posting path loads the first time a
person sends a post or reads a delivery: Streams declares it a later root,
as Desk does its account part, and the shipped images boot 43 fewer modules.
Publishing's static-site destination, configuration and journey (P6.7 and
P6.9, with 5f slice 6) were done on 2026-12-15 (Akashic 59ec55cb0,
a9b00d7bd, 418063f4b; fantasy-engine 981ae69, 873f06a). Streams' website
destination (`site-destination.f` + later root `site-publish.f`) renders
CommonMark Markdown into static HTML pages, an Atom 1.0 `feed.xml` and a
JSON Feed 1.1 `feed.json` written atomically into the bound `site` place
with a home-place manifest, served over Desk's forwarded web listener on
`127.0.0.1`. Publishing ships with `documents`, `templates`, `site`,
`drafts`, `website`, `bluesky`, and the `announce` Practice script; its
physical journey through `fantasy-engine` verifies approval of `announce`,
publishing to the website, live host HTTP checks of `/`, the rendered post
HTML, `/feed.xml` and `/feed.json`, automatic creation of the grapheme-bounded
Bluesky announcement draft with exact-version lineage, and posting it to
Bluesky through Desk's review.

Study's freely licensed astronomy corpus, configuration, multi-resource
scope helper, and physical journey (P6.12 and P6.13) were done on
2026-12-15/16 (Akashic b96c3417d, dd48ccecb, e92c49cdd, a193b2871;
fantasy-engine 80bba6e, 77d7f14). Study ships 22 U.S. Government
public-domain sources under `17 U.S.C. § 105` (`configurations/study/sources/`,
with `LICENSES.md` provenance and SHA-256 inventory): NASA NSSDCA planetary
fact sheets and CSV metrics, NASA HEASARC *Imagine the Universe!* primers,
and four born-digital NASA NTRS PDFs verified directly through
`PDF-DOC-READER` with zero leaks. `CFENTRY-SCOPE-UNFILLED-RESOURCES` in
`capability-facet.f` and `tool-gateway.f` expose exact canonical URIs when
an operation spans multiple bound collections (`corpus` and `summaries`).
Study's 55-milestone physical journey through `fantasy-engine` passes end to
end, covering Library's imported corpus, Pad's notes, File Explorer's PDF
preview, Streams' astronomy feeds, C7 withheld tools, out-of-scope refusal,
single-turn dual-source synthesis citing `[1]` and `[2, p. 2]` with exact
lineage into `Summaries`, and clean `e2fsck`.

Live HTTPS feed verification (Part 6.2) ran over real MegaPad slirp + KDOS
TLS 1.3 + `web-roots.mpta` + `http-resource.f` + `RSS-FEED-DECODE` across
all four shipped feeds of Everyday and Study. The check exposed that
P-384 ECDSA chains (BBC World News via GlobalSign E46 and NASA News Releases
via Let's Encrypt YE1) took 19–27 s per signature on the native simulator
because `FMUL-RAW` and `FMUL-ADD-RAW` exited into Python on every Montgomery
CIOS step, exceeding `KDOSTLS-PREP-TIMEOUT-MS` (15 s) and remote handshake
timeouts. Executing `FMUL-RAW` and `FMUL-ADD-RAW` natively in MegaPad's
`semantic_executor.cpp` (MegaPad e38cec57) cut `ECDSA-P384-VERIFY` from
18.923 s to 0.156 s (121x), after which all four shipped feeds passed live:
`everyday:news` (BBC, 2.67 s, HTTP 200, 31 items), `everyday:science`
(NASA, 4.20 s, HTTP 200, 10 items), `study:news` (ESO, 2.54 s, HTTP 200,
10 items), and `study:missions` (ESA, 2.69 s with 301 redirect, HTTP 200,
15 items). Live Anthropic verification (`anthropic-live` over `slirp` on
Akashic `8a1df9aa9` + MegaPad `b78f00fe`) passed on 2026-12-16: 11 checks in
28.48 s (`425,706,878` steps, tool turn 600 bytes + follow-up 1,148 bytes with
1 thinking block of 892-byte signature, credential zeroed in-guest, 0 prefix or
exact key matches across logs and captures). The interactive shipping-Desktop
DHCP live check for Anthropic and OpenAI (including OpenAI's first live run)
remains for manual verification in the viewer when desired.

Done when each of the first four runs from the command and passes its
journey. Investigation follows the same steps after the alpha. All four
shipped configurations (`everyday`, `publishing`, `study`, and `workshop`)
now ship under `configurations/` and pass their live physical journeys
through `fantasy-engine`, including Study's enrolled `study-concepts`
Practice script and Concept Map offer (`fantasy-engine 4da4a79`, Akashic
`7c643549e`, `4924d0d54`) and Workshop's read-only shipped libraries,
reference docs, and workspace-scoped `pad.document.create` policy
(`fantasy-engine 81d8cc5..75f5dbd`, Akashic `d6e038254..9d6e8435e`).

### Part 7. The System Practice

Done on 2026-12-29 (MegaPad `c0325904`, `b41edf88`; Akashic `d6e038254`,
`147763231..9d6e8435e`; `fantasy-engine 81d8cc5..75f5dbd`).

The original Workshop build is the baseline for Part 7a. Its Console
applet became a view in Control, then the command line of the unified
session in Part 7b. Part 7c gives that session a visible terminal and
a browser for the running system.

- every library Part 1d marks as shipping (`toolchain/image/shipped.py`,
  693 `.f` sources with 663 recorded `.ft` token forms beside them) plus
  Akashic's `/docs` library reference, bound read-only from the system
  volume (`[volumes.system] keep-source = true`,
  `all-shipped-libraries = true`, `[[volumes.system.folder]] path = "/docs"`),
  while other configurations keep only the modules they load;
- a writable `/workshop` area on the user volume (`workspace`, roles
  `documents` and `modules`) seeded with `README.md`, `hello-uroko.f`,
  `lm1-task-demo.f`, and `sliding-puzzle-demo.f`, plus read-only bindings
  for `libraries` (role `modules`) and `docs` (role `reference`);
- Pad, Console, File Explorer, and Agent (with `pad.document.create`
  narrowed strictly to `workspace` per decision 43, and
  `org.akashic.sandbox/test` offloaded to LM-1);
- Workshop Console (`org.akashic.console`,
  `akashic/tui/applets/console/console.{uidl,f}`): ordinary UIDL and
  canonical widgets (`LST-LOG` transcript, `PRM` prompt, status bar) with
  zero renderer-specific APIs, synchronous evaluation bracketed in BIOS
  `OUT-CAPTURE-START`/`END` (zero stray UART bytes), strict Practice
  `modules`-role lookup via `org.akashic.practice.bindings` (`PBND-ROLE-NEXT`
  / `PLSET-FIND` / `PLACE-OPEN`, never reading generic `documents`), `.ft`
  preference with stale-source fallback, read-only system-library `REQUIRE`
  delegation, and live `[Engine: LM-1]` vs. `[Engine: MegaPad]` reporting
  via late-bound `UROKO-TASK-STATS` (`local_testing/test_console_applet.py`,
  4/4, run `20261229-143323.464-b609`);
- on-machine `MFTOKEN1` token building (`OUT-CAPTURE-START`/`END` and
  `TOKEN-REC-START`/`END` in `bios.asm` and `simulator/`, plus KDOS
  `TOKEN-RECORD-SOURCE` in `kdos.f` §13b and atomic `PLACE-VREPL!` writes in
  Console), matching host `TokenRecorder` byte-for-byte across real BIOS
  emulator and hosted simulator (`tests/simulator/test_on_machine_token_builder.py`,
  run `20261229-140925.377-7671`).

Verified end to end by Workshop's live physical journey through
`fantasy-engine` (`local_testing/rich_terminal_workshop_journey.py`, 31
stages, 61 frames, 1m 39s): File Explorer browses `Workspace`, `Libraries`
(`search/`, `cbor/`), and `Reference` (`/docs`); Pad authors and saves a
new Uroko module (`/pad-task.f` defining `U: CUBE`); Console compiles
`/pad-task.ft` on-machine, loads it from token form, and runs
`5 W' CUBE TASK AWAIT . .` live on LM-1 (`0 125`, `[Engine: LM-1]`);
Console refuses to build a token file on read-only `Libraries`
(`Workspace is read-only`); Console loads `/sliding-puzzle-demo.f`
(`REQUIRE search/sliding-puzzle.f`) and solves the 8-puzzle (`-1 4`); and
`e2fsck` passes the replayed user volume.

#### Part 7a. Control's first implementation

**First increment complete, 2026-12-29** (decision 46). The Workshop
journey above is the baseline for these three requirements.

1. **Separate the session from the applet.** Replace the Console applet
   with Control. Keep the prompt, transcript and navigation in the
   applet. The first session provider handles Forth and Uroko evaluation,
   module lookup, token building and loading, and engine reporting. Use
   the Practice's `modules` bindings for workspace and library access.
2. **Show activity and inspect a selection.** Show what is active and
   which engine handles a task when the runtime reports it. Let a person
   select an item to see its identity, state and available details, then
   return without losing the transcript. Distinguish pending work,
   completion, cancellation and failure using the owner's reports.
3. **Interact with services.** Show the services Control can reach,
   what each offers and the result of an operation. Support a real action
   through the owning service from the interface. Recheck access and
   selection before acting. A closed or replaced instance must never
   receive an action meant for its predecessor. Keep permission changes
   and approvals in Desk.

**Implementation.** Akashic `9a1b76829` supplies
`org.akashic.control`. Control opens in Activity by default. Workshop
sets `session = "forth-uroko"` under `[control]` in `fantasy-engine 524bf66`
and opens in Console. The session provider in
`akashic/tui/applets/control/forth.f` handles the language, module files
and task reports. MegaPad `807f4d97` gives each issue of a task a serial
that survives slot reuse and reset. Reading the task's state and actual
dispatch engine leaves its result for the program to collect.

Activity lists live component instances and the tasks the runtime still
holds from this session. Inspection checks an instance's identity and
generation before reading its state and declared capabilities. A pending
task can be cancelled only while its issue serial still matches. Services
offers the registry's live list and path lookup in the places Desk lends
Control. It checks the grant again on submission. The person can refresh
these views and return to the same transcript.

**Acceptance.** The focused checks covered Control with and without its
session and services, all four task outcomes, cancellation after slot
reuse, a closed component and a withdrawn file grant. The closing run
`20261229-171812.529-67b8` passed six units and reused the image tool
pass from `20261229-171226.917-58b7`. The Uroko simulator suite passed
in `20261229-171313.963-5ac4` after a correction to the new test's
word lookup. The emulator, live LM1, lowering and managed data units
passed in `20261229-170537.379-463f`. These runs used the working trees
based on Akashic `9d6e8435`, MegaPad `b41edf88`, LM1 `440c1b3b` and
`fantasy-engine d4289df1`.

The physical journeys used Akashic `84252c594` (including `741765727`,
which checks Control's task and status separately from the Console menu),
MegaPad `807f4d97`, LM1 `440c1b3b` and `fantasy-engine 524bf66`. Workshop
passed all 38 milestones through the command. Pad saved the module,
Control built and loaded it, and Activity showed `CUBE` complete on LM1.
Services found the 138-byte `/pad-task.ft` in the workspace. Returning to
Console preserved `0 125` and its engine attribution. The read-only build
refusal and puzzle result `-1 4` followed. A separate read of the user
volume confirmed Pad's source and the token file's size and `MFTOKEN1`
header. The canonical Desktop passed all 55 milestones. Both journeys
used the shipping token form, passed the initial and final CELL checks
and passed `e2fsck` after journal replay.

Decision 39 still governs profiling. A full debugger, general machine
administration and additional interpreters are outside this increment.

#### Part 7b. One Control session

**Complete, 2026-12-29** (decision 47).

The interaction starts with a question about the running system or
with a resource another component supplies. Results stay in the same
history as the commands and the language output. Selecting an earlier
result must still refer to the same instance, grant or task issue.
Watching work leaves the prompt available and the result with its owner.
Desk routes calls, applies policy and focuses the destination of a
navigation request. Receiving a file never runs it.

**Implementation.** Akashic `ce57371f6` and `7975b96c9` give each
result a number within the session. Opening a component lists its
operations. Inspection shows the arguments and effects. A call can
take the number of a file returned by an earlier call. Replies retain
files, lists and maps as values. Watches follow components and the
session's pending tasks. The registry and granted places offer component
listing and path lookup. The optional Workshop provider runs Forth and
Uroko in the same dictionary.

Pad sends a saved file through Desk's `resource.inspect` intent.
Control offers `control.resource.inspect` to receive it and
`control.resource.selected` to report its selection. Building and
loading are local actions on a source in a place bound for modules.
The Workshop guide in `fantasy-engine dc050032` follows the file from
Pad through a task and a request to File Explorer.

**Physical acceptance.** Workshop passed 41 milestones through the
command with Akashic `7975b96c9` and `fantasy-engine dc050032`. Control
listed all four applets. Pad sent the saved source once. Control built
and loaded it by selection, then showed the result `0 125` alongside
the completed `CUBE` task on LM-1. Control requested Pad's active file,
revealed it in File Explorer and used its result number to request the
text. Both lines appeared. Control also refused a build in the read-only
library and ran the puzzle example to `-1 4`. A separate read from the
user volume matched all 57 source bytes and confirmed the 138-byte
token file began with `MFTOKEN1`.

Akashic `aa716d94b` adds the Workshop configuration to the command
driver's test. With that checkout the single-applet Pad journey passed
24 milestones and the canonical Desktop passed 55. All three
journeys ran on the native simulator in the shipping token form, checked
the initial and final CELL frames and passed `e2fsck` after journal
replay. All three used MegaPad `807f4d97`. Workshop also used LM1
`440c1b3b`.

Closing run `20261229-180149.383-e281` passed four units and reused
13 passes with matching inputs. Akashic's acceptance record in
`local_testing/evidence/control-workshop-20261229.md` identifies each
source run and the checks for grants, request completion and task identity.

#### Part 7c. Control's terminal and system browser

**Complete, 2026-12-29** (decision 47).

Control shows an editable command line from the first frame. The
system browser lists running components and granted places alongside
recent work. A person can start with a command, open a component to
find an operation or ask Pad for its saved file. While the browser has
focus, the action row describes the selected item and offers its next
action. Returning to the command line or history restores the actions
for the selected terminal result. Inspecting a task expands it in place.

Akashic `48776f54c` introduced the UIDL layout, sectioned browser,
result cards and growing input field. Akashic `e91bec8f2` separates
the text and value of each result. Akashic `786942d1f` updates actions
before paint, so a file reply can replace the controls for an earlier
task immediately. Akashic `49eed6cb5` follows registry membership and
place revisions and preserves the browser selection by identity. The
Workshop guide in Fantasy Engine `770b74fe` starts with a calculation
and follows a module from Pad to a running task.

On those last two revisions, Workshop passed 45 physical milestones.
Typing `6 7 * .` immediately after focus and clicking **Run** returned
`42`. Building a saved source preserved its reference. The compiled
module produced `0 125` on LM-1. Control completed a Pad operation
name, recalled the command, requested the file's text by reference and
retrieved the file again through the browser. The canonical Desktop
passed 55 milestones. Both used the native simulator, checked
initial and final CELL frames and passed the user filesystem check
after journal replay.

Targeted run `20261229-185034.983-668f` passed four units and reused
nine passes with matching inputs. Akashic's acceptance record in
`local_testing/evidence/control-terminal-20261229.md` identifies the
source runs, the inspected frames and the limits of the checks.

On 2026-12-30, Akashic `a99f88504` and MegaPad `c8d1b809a` kept the
Workshop desktop in rich mode while each Control menu was open. Control
uses ordinary pane headings and keeps engine status in the footer. The
viewer reserves space between menu text and shortcuts. At the shipped
160 columns by 48 rows, selecting Pad and Workspace preserved a command
draft, its history and the selected result. The Workshop journey passed
58 milestones and the standard Desktop passed 55. Akashic's record in
`local_testing/evidence/control-menus-20261230.md` gives the tested
revisions, screen comparisons and remaining scrollbar difference.

With Akashic `54aea3c87` and MegaPad `7b50b0138`, Desk publishes
Control's toolbar actions as independent rich buttons. Workshop activated Run,
Build and Show operations through their displayed targets. All three
menus left the exposed scrollbars and divider unchanged. The reference
viewer also gives selected cards brighter links and shows the focused
command field beside Run. The final Workshop and Desktop journeys
passed 58 and 55 milestones respectively. Akashic's
`local_testing/evidence/control-buttons-20261230.md` records the checks
and the inspected frames.

### Part 8. The LM1 chiplet

One of the three leading items (Decided). It runs alongside Parts 2 to 7.

- **8a. Repair the emulator's failing tests.** Done on 2026-11-22, LM1
  commit b4292c6. The emulator's collector itself, not only its tests,
  still used the `CARD_SIZE` that 6a40bd2 replaced, so every collection
  failed. With it repaired, the write barrier follows the spec, so a
  collection keeps every young object an old one refers to, and the
  chiplet module in 8d starts from a green reference.
- **8b. Product-scale design.** Done on 2026-12-28, LM1 commit `3343e99`
  (Revision 0.2 across `spec/00-overview.md` through `spec/07-encoding.md`,
  implementing decision 45 `T3 + M2`):
  - **Topology, memory and die budget:** 2 clusters × 8 tiles (16 tiles /
    64 hardware threads), 512 KiB/tile local SRAM + 8 MiB/cluster dual-port
    shared SRAM (24.5 MiB total SRAM, fixing the earlier §3.1 and §12.1
    contradictions), 512 MiB dedicated 1× 32-bit LPDDR4X/5 private cold heap
    behind a 4 GiB aperture, and a disjoint 48-bit address map unifying lent
    MegaPad memory, local/cluster aliases, global tile/cluster SRAM, and
    LPDDR. No SIMD/tensor sidekick tiles (dropped 2026-11-20, decision 38).
  - **Link, NoC and movement engines:** Removed PCIe, NVMe, 100 GbE, UART and
    display engine; replaced them with the 8-to-16 lane UCIe-class MegaPad
    host link, 7-stage boot over the link, sideband BIST (decision 37), a
    4-endpoint 3-VC hard-QoS NoC (`EP0`–`EP3`) with an explicit release list of
    cross-cluster features, and 64-byte burst paths for movement engines with
    all four shared-heap rules (out-of-header marks, raw-word layout skipping,
    unmarked ref writes, and home-acknowledged completion).
  - **Architecture, security and controls:** Promoted Family 8 capabilities
    to REQUIRED (`PERM_R`/`W`/`X`/`STORE_REF`/`SEAL`, read-only propagation,
    user-mode immediate anti-forgery); added uniform 32-bit `RAW_MASK[31:0]`
    with a hardware-bounded untraced raw stack (`rsp`, `PUSH.RAW`/`POP.RAW`/
    `LDR.RAW`/`STR.RAW`/`ADJ.RSP`, `FIX.TAG`/`FIX.UNTAG`/`MOV`) for full
    wrapping 64-bit integers; defined 2-word extended object headers
    (`hdr-sub = 11111`, 48-bit `extended_size`) for objects past 65,535
    fields; replaced runtime/GC setup traps with `CTL.RD`/`CTL.WR` hardware
    control registers (`0x00`–`0x1D`); aligned `spec/05-memory-gc.md` §6
    (per-home sequential consistency across both clusters, LPDDR and lent
    MegaPad memory) and §12 (managed-data roots, write replay, mark bitmaps);
    and settled the March microarchitecture question in `spec/03-core.md`
    §4.4 (hard QoS adopted; single-thread 1-IPC rule not adopted, keeping the
    compact `~153.5 kGE`/tile multi-cycle FGMT core; BIST owned by LM1 per
    decision 37).

  As with MegaPad, the RTL describes the chip we want. Fitting the FPGA is
  not a gate.
- **8c. The link.** One spec covers the interconnect of decision 37 in two
  layers. The chiplet contract covers identity, reset, loading and starting
  programs, doorbells and mailboxes, interrupts, work queues, lent memory,
  errors and test access. LM1's layer covers handing jobs over and results
  back, and MegaPad's side of managed data (handles, writes and the windows
  in Part 9d). Decided: the spec is kept on MegaPad's side, in MegaPad's
  docs beside the design, because the interconnect belongs to MegaPad and to
  Leviathan as a whole, and `lm1/` keeps LM1's side of the RTL (Part 8e).
  Done: the hardware link (ports, registers, channels and sideband), in
  MegaPad's `docs/chiplet-link.md`, with System Info's word for the ports,
  and the queues and offers through which the chips exchange work: rings of
  64-byte entries in lent memory, each count written by one chip, found
  through a control block whose address the port hands the chiplet at
  release. LM1's layer for managed data is in MegaPad's
  `docs/managed-data.md` (decided 2026-11-20). To do: the software at both
  ends of the queues, and LM1's layer for jobs and tile work.
- **8d. The chiplet module** (Decided). LM1's model is written in
  accelerated C++ as a chiplet module that MegaPad's simulator imports
  through Part 3d's interface, and it is built from `lm1/`. The Python
  emulator stays the reference model until the module is complete. It may be
  wrong too, so the spec is the referee: when the two disagree, check the
  spec, fix whichever is wrong, and add a test. Decided 2026-11-20: managed
  data's collector side, which counts handles as roots, replays MegaPad's
  logged writes and waits for open windows, is built first in this module,
  and the Python emulator does not implement it. Its collector keeps the
  write order recovery relies on from the start: a moved object is copied
  in full before anything points to it, it moves only into space free when
  the hold began, a word records the hold's progress, marks stay out of
  object headers, and shapes keep fixed IDs (Part 9d). The module is built
  in three stages (accepted 2026-11-22): the core model, checked against
  the Python reference and the RTL testbench's programs; the module with
  LM1's end of the link; and managed data, with MegaPad's side of it built
  beside the module and the 27 conformance tests run through both. Until
  LM1's Lisp runtime serves the shared heap, the module stands in for it
  natively, and it models the moving work as the movement engines of 8b.
  LM1's `design/chiplet-module.md` holds the plan and its decisions. Stage
  1, the core model, is done (2026-11-22, LM1 64fc5c7): it agrees with the
  Python emulator on every test program, and the emulator was first
  corrected where it departed from the spec. Stage 2, the module with LM1's
  end of the link, is done the same day (LM1 21614ef): MegaPad's emulator
  and simulator attach it, boot an LM1 image from MegaPad's memory,
  exchange doorbells with it, store into the memory it lends, and save and
  restore it. Stage 3, managed data, is done too (LM1 2b6835e with MegaPad
  1612d501, on both mains since 2026-11-23). The module's stand-in for LM1's
  runtime serves the shared heap, MegaPad's side is its `chiplet.f` system
  module, and the 27 conformance tests pass in the emulator. Since
  2026-11-23 they pass in the simulator too, the six that need a second
  MegaPad core on two of its full cores.
- **8e. RTL.** Bring the chiplet up to the Revision 0.2 spec, and simulate its
  tiles, clusters and GC engines. Add MegaPad's side of the link to its SoC.
  Done so far:
  - MegaPad's side is in its SoC, its mailbox reaches the small cores as well
    as the full ones, and LM1 has a link endpoint and a boot fetch that pass
    a bench joined to MegaPad's RTL. Its cluster has a write port through
    which the boot fetch loads the image and MegaPad's tile engines store
    results into memory LM1 lends (decision 38), and a bench joins the
    endpoint, the fetch and a two-tile cluster to MegaPad's RTL.
  - **Slice 1 (2026-12-28, LM1 `c65cab0`):** Revision 0.2 core ISA foundation
    implemented in lockstep across SystemVerilog RTL (`lm1_pkg.sv`,
    `lm1_decoder.sv`, `lm1_control.sv`), the C++ chiplet module, and the
    assembler: `CTL.RD`/`CTL.WR` (`0x00`..`0x0D`), per-thread privilege mode
    with `TRAP_PRIVILEGE` (`0x62`) and trap/ERET save-restore, uniform
    `RAW_MASK[31:0]` with User-mode immediate anti-forgery and consumer traps,
    `FIX.TAG`/`FIX.UNTAG`/`MOV` (`000111`), and bounds-checked raw stack ops
    (`PUSH.RAW`/`POP.RAW`/`LDR.RAW`/`STR.RAW`/`ADJ.RSP`,
    `TRAP_STACK_UNDERFLOW` `0x71`), verified by 59/59 single-core Verilator
    tests (`58_ctl_priv`, `59_raw_mask_conv`, `60_raw_stack`), 12/12 cluster
    tests, and 150/150 + 158/158 link tests.
  - **Slice 2 (2026-12-28, LM1 `92eba4b`):** Revision 0.2 Family 8 required
    capabilities (`OP_CAP` `010101`: `MKCAP`, `CHKCAP`, `NARROW`, `SEAL`,
    `UNSEAL`; `HDR_CAP_DESC` write immutability; zero-allocation transitive
    RO propagation across `LD`/`CHKCAP`/`NARROW`/`SEAL`; User-mode bounded
    raw loads/stores) and 2-word extended object headers (`HDR_EXTENDED` in
    `ALLOCV` up to $2^{48} - 2$, `+16` payload shift in `LD`/`ST`/`ST.WB`,
    64-bit `CTR_ALLOC_BYTES`, and C++ `collector.cpp` metadata-preserving
    forwarding and extended-header scanning), verified by 62/62 single-core
    Verilator tests (`61_capabilities`, `62_cap_ro_and_raw`,
    `63_extended_header`), 12/12 cluster tests, 150/150 + 158/158 link tests,
    and 372/372 C++ chiplet tests.
  - **Corrective pass (2026-12-29, LM1 `600cb6a`):** Fixed `collector.cpp`
    raw-integer safety (`RAW_MASK` GPR filtering, `[rsp_base, rsp_limit)`
    exclusion, header-aware old-gen dirty-card scanning), closed capability
    and `HDR_CAP_DESC` immutability gaps on `CALL.REG`, `JR`, `CAS.TAGGED`,
    and `FAA` in lockstep across RTL and C++ (`64_cap_calls_atomics`),
    restored `lm1 run --trace`, and added `tb/run_diff_streams.py` (16/16
    Verilator-vs-C++ randomized streams matching all 32 GPRs + `INSTRET`).
  - **Slice 3 (2026-12-29, LM1 `616596a`):** Rev 0.2 movement engines
    (`lm1_gc_scanner.sv`, `lm1_gc_copier.sv`, `lm1_gc_fixup.sv`,
    `lm1_gc_engine_top.sv` enforcing all 4 rules: `HDR_EXTENDED`
    copy-then-flip, layout-aware raw skipping, `[63:51]` shared-heap masking,
    and home-acknowledged `mem_wr_ack` + 64B bursts), `POLL.ENGINE` /
    `AWAIT.ENGINE` wired in RTL/C++/assembler, 4-endpoint 3-VC hard-QoS NoC
    (`rtl/noc/lm1_noc.sv`, `VC2 > VC1 > VC0` with bounded anti-starvation),
    and `T3 + M2` 2-cluster chiplet top-level (`rtl/soc/lm1_chiplet_top.sv` +
    updated `lm1_cluster.sv`), verified by 40/40 GC bench (`tb/gc/`), 36/36
    2-cluster NoC/SoC bench (`tb/soc/`), 63/63 single-core, 16/16 diff
    streams, 12/12 cluster, 150/150 + 158/158 link, and 379/379 C++ chiplet
    tests.
  - **D8 area cleanups landed in portable RTL (2026-12-29, LM1 `00a9bba`):**
    Replaced the accidental 64×64 + 128×128 dual multiplier in `lm1_alu.sv`
    with one shared signed 64×64→128 multiplier (Yosys `xc7`: `46`→`16`
    `DSP48E1`, `-61.2 kGE`/tile) and replaced the 64-entry flip-flop CAM in
    `lm1_ic_table.sv` (`98.4 kGE`, `10,310` FFs) with a 64-entry 2-way
    set-associative `lm1_sram_sp` table (32 sets × 2 ways, `1.25 KiB` SRAM,
    per-set 1-bit LRU, 1-cycle sync lookup matching `lm1_control`'s
    `S_HDR_WAIT`→`S_IC_DISPATCH` and fixing `CALL.IC` hits in RTL; direct
    ASIC NAND2: `4.03 kGE`, `263` FFs, `-94.4 kGE`/tile; combined single-tile
    logic `288.9`→`133.3 kGE`, `-53.9%`). Also removed the obsolete
    `xilinx7` CAM override and added missing `wr_full`/`rd_empty` ports to
    `rtl/target/xilinx7/rtl/lm1_msg_queue.sv` (`sv2v` + Yosys `lm1_cluster`
    hierarchy check clean). Verified by `tb/test_ic_table.sv`, 64/64
    single-core RTL tests (`65_ic_sram_and_mul`), 16/16 Verilator-vs-C++ diff
    streams, 12/12 cluster, 36/36 2-cluster NoC/SoC, 150/150 link RTL tests,
    and `lm1:chiplet_rtl` + `lm1:reuse` (`20261229-122851.458-9ce7`).
  - **Part 8e completed (2026-12-30, MegaPad `e2ddd644`, LM1 `95b98f1` and
    `b33beb6`):** MegaPad added 64-byte (8-word) external-memory bursts on
    both the 512-bit tile port and the chiplet path (`mp64_extmem.v`,
    `mp64_extmem_arb.v`, `mp64_chiplet_port.v`, `mp64_soc.v`) with per-beat
    hard-QoS `bw_cnt`/`weight_remain` charging and link-decoupled 64-byte
    staging (10/10 Icarus Verilog RTL benches + `megapad:tests/test_reuse.py`).
    LM1 added Supervisor-only `CTL_ICACHE_FLUSH` (`0x0E`, portable + `xilinx7`
    128-bit resettable FF valid mask, wired into `runtime/boot.s` for
    `TASK_OP_EXEC_CODE`) and fail-closed double-trap halt (halting only the
    faulting thread while preserving original `trap_pc`/`trap_cause`/
    `saved_priv_mode`, with Supervisor `CTL_PRIV_MODE` writes clearing
    `in_trap` for runtime task unwind), closed every remaining item in
    `docs/test_gap_ideas.md`, and added the joint MegaPad-RTL-to-
    `lm1_chiplet_top` bench `tb/link/lm1_megapad_chiplet_top_tb.sv` wired into
    `tb/link/run_link_tests.sh` (verifying 64-byte boot and GC bursts,
    `TACC.STORE` into lent Cluster 0 and Cluster 1 SRAM, bidirectional
    `mp64_mailbox` doorbells, cross-cluster EP0/EP1→EP3 MegaPad lent memory
    access, `FAULT_ADDR`/`FAULT_INFO` capture on refused read-only writes,
    EP2 LPDDR concurrency, and clean stop/reset).

  Two earlier cluster requirements are also done (decided 2026-11-22):

  - The cluster's shared memory keeps 8b's memory model. A core waits for
    the crossbar's grant, the crossbar carries byte enables, so a byte,
    halfword or 32-bit store leaves the rest of its word intact, each
    response returns to the request it answers, and `CAS.TAGGED` and `FAA`
    run as single atomic requests. Done on 2026-12-11 (LM1 8500d64).
  - A thread that waits on memory gives the core to another ready thread,
    as `spec/03-core.md` §4.2 promises. Done on 2026-12-11 for the
    cluster's shared memory (LM1 43539a1). A bench runs four threads at
    latencies of 4 and 50 cycles, and the core is busy in 92% and 81% of
    the cycles a thread waits, against 20% and 2% without the hand-over. A
    wait on the tile's own memory, answered the next cycle, still holds the
    core. What the hand-over costs in area is not yet synthesized.
- **8f. Toolchain.** Done on 2026-12-29 (LM1 `bd1a7b3`, with earlier Rev 0.2
  `asm.py`/`decode.py` updates in `c65cab0`, `92eba4b`, and `616596a`).
  `compiler.py` now lowers negative and full 62-bit signed fixnum literals
  cleanly (`phase14_stage9`, 6/6) alongside low-level runtime builtins; the
  C++ chiplet module implements Rev 0.2 link/boot `CTL` registers
  (`0x10..0x15`, `0x18..0x1B`), private tile SRAM aliasing, host-link routing
  for MegaPad lent addresses below 4 GiB, and `runtime=1` + `boot_len > 0`
  coexistence (`runtime_ctl`, 3/3); and `runtime/boot.s` + `runtime/eval.lisp`
  + `runtime/sandbox.lisp` + `emu/lm1/runtime_image.py` (extended on
  2026-12-29 in LM1 `00769ec`) build the deterministic 92,680-byte bootable
  multi-class LM-1 Lisp runtime image serving Class 1 managed-data handoff,
  Class 2 Part 9c sandbox execution (`SBXREQ01`/`SBXRES01`, all 55 scalar and
  16 typed-value opcodes), Class 3 tasks (`TASK_OP_EVAL_LISP` on-chip
  S-expression reader & evaluator, Family 8 `MKCAP PERM_X` User-mode
  `TASK_OP_EXEC_CODE` with trap recovery, `TASK_OP_PING`, `OP_CANCEL`), and
  Class 4 borrowed tile work (`ASK(4)`/`LEND(4)`, `CTL_LEND` 10 KiB SRAM
  buffer at `0x35000`, `(tile-score)`/`(tile-get-i32)` builtins;
  `runtime_image` 6/6, `runtime_tiles` 3/3, `runtime_sandbox` 4/4, live
  MegaPad boot in `megapad/tests/test_lm1_live_runtime.py` 2/2 and
  `akashic/local_testing/test_leviathan_live_e2e.py` 3/3).
- **8g. Verification.** Done on 2026-12-30 (LM1 `95b98f1`, `b33beb6`). Link
  conformance tests are shared by the chiplet module and both RTL sides. The
  pure-Python reference emulator (`execute.py`, `core.py`, `memory.py`) was
  retired on 2026-12-28 (`c65cab0`, preserved at
  `archive/lm1-python-emulator-3343e99-20261228`), so all LM1 unit, RTL-bench,
  cluster, timing, and stream tests run directly on the accelerated C++
  chiplet module and Verilator RTL. Verilator coverage includes 70/70
  single-core RTL tests (`66_queue_full` through `71_double_trap_halt`),
  16/16 Verilator-vs-C++ differential randomized streams
  (`tb/run_diff_streams.py`), 40/40 GC movement-engine tests (`tb/gc/`),
  12/12 cluster memory-model/messaging tests (`tb/cluster/`), 41/41 2-cluster
  NoC/SoC tests (`tb/soc/`, including `FENCE.GC` busy stall, `SYS_SCAN_*`
  FIFO drain, halted tile clock gating with external `SEND` wake, and
  multi-thread double-trap isolation), and 150/150 `lm1_link_tb` + 159/159
  `lm1_megapad_link_tb` (64-byte bursts) + 29/29 joint
  `lm1_megapad_chiplet_top_tb` tests (`tb/link/`). All items in
  `docs/test_gap_ideas.md` are closed, managed data's 27 conformance tests
  (`docs/managed-data.md` §15) run on the chiplet module, and live MegaPad/
  Akashic runtime tests (`test_lm1_live_runtime.py`,
  `test_leviathan_live_e2e.py`) pass against the rebuilt 92,704-byte runtime
  image.

Done when the simulator loads the chiplet module, MegaPad boots the chiplet
over the link and runs Lisp work sent from KDOS, and both RTL sides pass the
same link tests.

### Part 9. LM1 in the system software

Needs Part 5 and Parts 3d, 8c and 8d; 9f also needs Parts 3a and 3f and the
language as decision 32 has it.

LM1 first shows what it does for Desk (decision 27): the sandbox's jobs run
on it, its collector manages the data Desk wants collected, and its searches
have MegaPad's tile engines score their candidates (decision 38). LM1's own
software is written in Lisp, and programs that span both chips are written
in the language (decision 32), which the Workshop teaches (decision 44).

- **9a.** MegaPad gets a system module for the chiplet, following
  `networking.f` and `rich-terminal.f`. MegaPad owns it, and system
  composition loads it at boot, since every configuration runs on
  Leviathan. Decided 2026-11-11: there is one BIOS, with two layers of
  words. The module's general chiplet words serve any chiplet and name
  none, and a Leviathan vocabulary above them names functions by their
  class, as decision 31 asks. A first list of the general words is in
  MegaPad's `docs/chiplet-interconnect-plan.md`, and managed data's words
  are in its `docs/managed-data.md`. The module also carries MegaPad's own
  managed-data engine, which serves machines without LM1 and takes the
  shared heap over when LM1 fails (Part 9d). Built so far (2026-11-23):
  `chiplet.f` holds the general words, managed data's words, and MegaPad's
  own engine as far as taking the heap over when LM1 fails. Expanded on
  2026-12-29 (MegaPad `1e8df640` and `ab75dddf`): `chiplet.f` now also
  implements `_OP-LEND` (3) and `_OP-ASK` (4), Class 2 async sandbox offload
  (`LSBOX-*`, 8 concurrent in-flight slots over 64 KiB lent working memory,
  `tests/test_chiplet_sandbox.py` 5/5), Class 3 async Leviathan task
  execution (`LTASK-*`, 16 concurrent in-flight slots), Class 4 borrowed tile
  work (`TILE-SVC-*` with `TACC-RELAY` window delivery and
  `TILE-SVC-RUN-LOCAL`), and chained port reset/failure hooks (documented in
  `docs/chiplet-link.md` §8, loaded in userland via `ENTER-USERLAND` like
  `networking.f` and `rich-terminal.f`, 0 checker findings), while `uroko.f`
  wires `TASK`/`AWAIT`/`TASK-DONE?`/`TASK-CANCEL` directly onto live LM-1
  Class 3 tasks with one-engine fallback parity. Completed on 2026-12-29
  (LM1 `440c1b3`, MegaPad `a7f0181a`, Akashic `54d44273a`, `fantasy-engine
  2e6bf3c`): Desk boot composition stages `chiplet.f` and `lm1-runtime.bin`
  automatically (plus `uroko.f` when `console.f` is composed), boots LM-1
  on port 0 when present while degrading cleanly without a chiplet, and
  `desk.f` polls `CHIPLET-TILE-POLL` and `CHIPLET-OBJ-POLL` in its tick
  loop.
- **9b.** Akashic gets a library that hands work to the chiplet through that
  module's public interface. As with `rich-terminal.f`, Akashic doesn't
  REQUIRE a path into MegaPad or copy the module. Built on 2026-12-29
  (Akashic `208e45508` and `45936b005`): `akashic/runtime/chiplet-bridge.f`
  (50/50 inferred, 0 checker findings) dynamically binds `chiplet.f`'s public
  ABI across Classes 1–4 (`OBJ-*`, `LSBOX-*`, `LTASK-*`, `TILE-SVC-*`) via
  `FIND` in `CHIPLET-BIND!`, degrades cleanly to `CHIPLET-E-ABSENT` when
  absent, provides owner-scoped handle and tile-scorer cleanup
  (`CHIPLET-OWNER-RELEASE`) with caller-bounded scorer storage and local
  group-framed fallback, and passes `local_testing/test_chiplet_bridge.py`
  (6/6), `local_testing/test_sandbox_chiplet.py` (8/8),
  `megapad/tests/test_lm1_live_runtime.py` (2/2), and
  `local_testing/test_leviathan_live_e2e.py` (3/3).
- **9c. The sandbox on LM1.** LM1 gets an engine that runs verified sandbox
  plans with the same results, limits and budgets as the MegaPad engine. The
  job service lends runnable jobs to LM1 the way it lends them to worker
  cores, so applets use the sandbox as before. In October 2026, Akashic's
  sandbox benchmark (`local_testing/sandbox-vm-bench.f`) measured one
  typed-value read at about 29,000 MegaPad cycles, almost all of it spent
  checking the value's handle in `value.f`. On LM1, typed values are tagged
  words, and capability mode keeps references from being forged and each
  job apart from the others, so the hardware does that checking. The
  MegaPad engine stays the reference until LM1's engine passes the same
  sandbox tests. Core engine, transport, and live cross-chip parity built on
  2026-12-29 (LM1 `00769ec`, MegaPad `ab75dddf`, Akashic `45936b005`):
  `lm1/runtime/sandbox.lisp` executes all 55 scalar and 16 typed-value
  opcodes over the frozen `SBXREQ01`/`SBXRES01` Class 2 protocol (`lm1:runtime_sandbox`, 4/4);
  `megapad/chiplet.f` serves `LSBOX-*` (`tests/test_chiplet_sandbox.py`, 5/5);
  and `akashic/runtime/sandbox-chiplet.f` (20/20 inferred, 0 findings) packs
  and validates verified plans (`SBOX-CHIP-RUN-TYPED`, `SBOX-CHIP-RUN-SCALAR`,
  `SBOX-CHIP-DISPATCH-TYPED` with seamless local `sandbox-host.f` fallback;
  `local_testing/test_sandbox_chiplet.py`, 8/8). Live two-chip runs in
  `local_testing/test_leviathan_live_e2e.py` (`test_live_sandbox_parity_megapad_vm_vs_lm1_chiplet`)
  recover bit-for-bit parity with MegaPad's reference `sandbox/vm.f` across
  typed MAP+loop+helper plans, divide-by-zero traps, explicit aborts,
  instruction exhaustion, and scalar linear-memory plans on class, detail,
  aux, usage counters, and canonical `value-codec.md` output bytes
  (`fantasy_engine.testing` run `20261229-100711.457-6bbe`). Completed on
  2026-12-29 (Akashic `54d44273a`): `sandbox-job-service.f` offloads
  verified runnable jobs to LM-1 via `SBOX-CHIP-DISPATCH-TYPED` with
  automatic fallback to local MegaPad execution when no chiplet is attached,
  and `local_testing/test_sandbox_lm1_conformance.py` recovers bit-for-bit
  parity with MegaPad's reference `sandbox/vm.f` across 70/70 golden
  conformance cases and 8 sweeps (`fantasy_engine.testing` run
  `20261229-162110.193-da0e`).
- **9d. Managed data.** Through the library in 9b, Desk code creates LM1
  objects in shared memory, and LM1's collector frees whatever nothing uses.
  Forth code works with these objects under four rules:
  1. It reads them directly.
  2. It writes them only through the library's words, which keep the
     collector's records.
  3. It works with them only inside short windows, and inside one it can
     follow references freely. The collector waits for open windows to
     close before it moves or frees shared objects, and code inside a
     window waits for nothing but new space for objects.
  4. Anything it keeps past a window, it keeps as a handle. The collector
     treats handles as in use and updates them when objects move. Each
     handle belongs to an owner Desk already tracks, such as an applet, a job
     or a document. All of an owner's handles are released when the owner
     closes, as the job service already discards a closing owner's jobs.

  Forth code therefore never frees managed objects one at a time or sizes
  them in advance, while its own buffers, such as screen frames, stay as
  they are. Study's concept map is the first user, and Investigation's graph
  follows after the alpha. Feeds, records and documents move over as applets
  need them. The rules are specified precisely enough for a checker to
  enforce them (decided 2026-11-20): MegaPad's `docs/managed-data.md` gives
  MegaPad's side and the link's, LM1's `spec/05-memory-gc.md` §12 gives the
  collector's, and `dev/ideas/language.md` gives Uroko's kinds and checks.
  The concept map is written in the language (decision 32). On a machine
  without LM1, MegaPad's own engine serves the same words and never frees
  an object.

  When LM1 fails, the state recorded at the failure decides what is kept,
  as elsewhere in the system (decided 2026-11-20). Where the records show
  the shared heap sound, MegaPad's never-free engine takes it over at once
  and every handle stays valid; where they don't, or can't tell, the heap
  is lost and saved documents remain. The release builds this in two
  stages, about 34 to 67 agent hours by estimate with three fixes the rules
  need anyway: records and write-order rules that keep the heap's state
  readable, and MegaPad's engine adopting the heap. A restarted LM1 taking
  the heap back joins the release if Part 8d's collector lands early, and
  is otherwise the first work after it; recovering from a failure in the
  middle of moving objects comes later. MegaPad's `docs/managed-data.md`
  and LM1's `spec/05-memory-gc.md` §12 hold the design, each part marked
  with the stage that builds it. Built so far (2026-11-23): MegaPad's
  managed-data words in `chiplet.f` and LM1's side in its chiplet module
  (Part 8d's stage 3), the three fixes, and both of the release's stages:
  the records and their write order, and MegaPad's engine adopting the heap
  whenever the records show it sound. A restarted LM1 taking the heap back
  is not built. Added on 2026-12-29 (Akashic `208e45508` and `45936b005`):
  the 9b bridge (`akashic/runtime/chiplet-bridge.f`) and Study's core
  concept-map library (`akashic/knowledge/concept-map.f`, 41/41 inferred,
  0 findings; `local_testing/test_concept_map.py`, 9/9) acquire live LM-1
  managed-data handles inside short `CHIPLET-OBJ-OPEN`/`CLOSE` windows,
  survive full moving GC (`2 OBJ-COLLECT`), and release every handle on
  `CMAP-CLOSE` / `CHIPLET-OWNER-RELEASE` (verified live in
  `local_testing/test_leviathan_live_e2e.py`). Completed on 2026-12-29
  (Akashic `7c643549e`, `4924d0d54`; `fantasy-engine 4da4a79`): Study's
  Concept Map Desk applet (`org.akashic.conceptmap`,
  `akashic/tui/applets/conceptmap/conceptmap.{uidl,f}`) runs through
  ordinary UIDL and canonical widgets over live LM-1 handles surviving
  moving GC, releases every handle and registered tile scorer on applet
  shutdown (`local_testing/test_conceptmap_applet.py`, run
  `20261229-162110.193-da0e`), and is offered beside the enrolled
  `org.akashic.script.study-concepts` Practice script in Study's
  configuration and live physical journey.
- **9e. The Lisp console** waits for a later release (decision 44).
- **9f. Score-guided search** (Decided 2026-11-20). Akashic gets a library,
  written in the language, through which a program explores a tree of
  options while a scorer rates each candidate: ranking, beam search and
  batched best-first search, with a linear scorer, a two-layer 8-bit network
  and vector similarity, and room for a program's own kernels. On Leviathan
  the search runs on LM1 and its scorers on MegaPad's tile engines
  (decision 38); on one engine all of it runs on MegaPad with the same
  result. Scorers start from hand-set weights over named features and learn
  on the machine from the user's own choices. Its first users are Study's
  link suggestions and Daybook's day planner, and a sliding-tile puzzle
  solver among the Workshop's examples tests it end to end. Akashic's
  `docs/search/scored-search.md` holds the design. Core library and puzzle
  solver built on 2026-12-29 (Akashic `208e45508`):
  `akashic/search/scored-search.f` (109/109 inferred, 0 checker findings)
  implements caller-bounded search workspaces, all three MegaPad hardware
  tile-engine scoring kernels (`SSEARCH-KERNEL-LINEAR`,
  `SSEARCH-KERNEL-NET2`, `SSEARCH-KERNEL-SIMILAR`, verified bit-for-bit
  against Python references), deterministic on-machine weight learning
  (`SSEARCH-LEARN-STEP`), and deterministic `SSEARCH-RANK`, `SSEARCH-BEAM`,
  and `SSEARCH-BEST-FIRST` with path extraction; `akashic/search/
  sliding-puzzle.f` (24/24 inferred, 0 findings) solves the 3×3 sliding-tile
  puzzle through `CHIPLET-SCORER-REGISTER` (`local_testing/
  test_scored_search.py`, 25/25). Extended on 2026-12-29 (LM1 `00769ec`,
  Akashic `45936b005`): live two-engine borrowed tile work runs end to end
  across both chips (`lm1:runtime_tiles` 3/3 and
  `local_testing/test_leviathan_live_e2e.py`
  `test_live_two_engine_borrowed_tile_search_8puzzle_parity`, where LM-1's
  Lisp best-first 8-puzzle search calls `(tile-score)` over `TILE-SVC` +
  `TACC-RELAY` into LM-1 SRAM `0x35000` using MegaPad's registered
  `SSEARCH-KERNEL-LINEAR` and matches MegaPad's 1-engine
  `PUZZLE-SOLVE-BEST-FIRST` optimal depths 4 and 6), and Study's
  `akashic/knowledge/concept-map.f` wires `SSEARCH-KERNEL-SIMILAR`,
  `SSEARCH-RANK`, and `CMAP-FEEDBACK` (`SSEARCH-LEARN-MARGIN-STEP`) for
  score-guided link suggestions (`local_testing/test_concept_map.py`, 9/9;
  live E2E 3/3; `fantasy_engine.testing` run `20261229-100711.457-6bbe`).
  Completed on 2026-12-29 (Akashic `38a5e4554`, `7c643549e`, `92311c557`,
  `4924d0d54`; `fantasy-engine 81d8cc5..75f5dbd`): Daybook's caller-bounded
  score-guided day planner (`akashic/tui/applets/daybook/planner.f` + `Plan`
  menu/`F5` in `daybook.{uidl,f}`) plans open tasks over `SSEARCH-BEAM` +
  `SSEARCH-KERNEL-LINEAR` on 6 named features, supports alternative plans
  and margin-step preference learning, applies schedules idempotently, and
  releases its scorer and workspace on shutdown
  (`local_testing/test_daybook_planner.py`, 6/6, run
  `20261229-162110.193-da0e`); Study's Concept Map applet presents
  score-guided link suggestions over `CMAP-SUGGEST`; Workshop's
  `sliding-puzzle-demo.f` passes live in Workshop's physical journey; and
  the canonical Desktop (shipping + `--linked`), Study, and Workshop
  physical journeys all pass.

Done when, through Desk's normal path:

- an applet's sandbox job runs on LM1 and returns the MegaPad engine's
  result;
- managed data keeps the objects Forth holds through collections, and
  closing an applet releases every handle it held;
- in the Workshop, a journey types Uroko at the console and runs a module
  written in Pad whose task the compiler places on LM1;
- an applet's search runs on LM1 with its candidates scored on MegaPad's
  tile engines, and the same program placed entirely on MegaPad returns the
  same result.

### Part 10. Documentation

The documents are written fresh for users. Component docs are sources of
facts, but they aren't copied as they stand, since many mix reference
material with plans and status.

The planned set:

- getting started: install, run a configuration, make your own, and keep
  its image files safe, since the machine has no accounts (decision 40);
- Desk and its applets;
- what protects the user's accounts: the passphrase, what an installed
  applet can reach, and the sandbox for code the user doesn't trust
  (decision 40);
- Practices, and what each sample configuration's Practice does;
- programming the machine: Forth, Uroko, KDOS and the libraries;
- the LM1 chiplet: the sandbox on LM1 and managed data;
- what sets the machine apart: the traits unique to its design and what
  each makes possible, such as devices that work directly on memory inside
  checked ranges and cores that read memory uncached, which together let a
  chiplet share memory simply;
- hardware reference: MegaPad, LM1 and the link;
- library reference, covering shipped libraries only (from Part 1d).

Some facts conflict between component documents. Settle each at its source
while writing:

- the Python version;
- the BIOS word count (481, 540 or 550);
- the Desktop's memory (320 or 384 MiB);
- the missing `rtl/README.md`.

The component repositories keep their own development docs (decision 22).

Done when every shipped feature is documented by use and function, and no
document talks about plans, phases, evidence or history.

*Completed 2026-12-30.* `fantasy-engine/README.md` and the three focused tracks
in `fantasy-engine/docs/` (`getting-started.md`, `desk-and-practices.md`,
`configurations.md`; `programming.md`, `libraries.md`; `ethos.md`,
`architecture.md`, `1802-lineage.md`, `ext4.md`) are written in direct
peer-to-peer technical prose with all four source conflicts settled (CPython
3.13, 593 BIOS words, 384 MiB memory, `megapad/rtl/README.md` added). MegaPad's
`README.md` and `docs/BIOS-DICTIONARY.md` and LM-1's `README.md` were brought
into sync with the shipped Revision 0.2 Leviathan `T3 + M2` system.

### Part 11. Qualification and release

Needs every other part.

1. Package what people download: prebuilt images, the command, and native
   extensions built for the x86-64-v2 baseline instead of `-march=native`
   (decision 23).
2. Generate the notices from the lock file's commits: a third-party notices
   file and an SPDX software bill of materials. pybind11's BSD licence ships
   with the native extensions, which compile it in. Any bundled Python
   package brings its licence; pygame, under LGPL-2.1, stays a separate
   package users can replace. e2fsprogs, under the GPL, is not bundled; the
   command uses the copy on the user's machine.
3. Run a ScanCode scan of every repository at its recorded commit. It must
   find no unattributed copied code and no stray licence texts, and its
   result is recorded.
4. Settle what lies beyond licences. Check the release's names against
   existing trademarks (decision 20), and confirm the export position of the
   encryption code (open source, standard algorithms). The docs say that the
   Agent's and Streams' outside services run under their own terms, with the
   user's own keys.
5. Run the final checks: every configuration's journey, the canonical
   Desktop journey, the sandbox tests on both engines, LM1's emulator and
   RTL tests, and the link conformance tests. Each heavy run goes alone,
   under the workspace rules.
6. Tag every component with the release version, 0.1.0 (decision 21), and record the
   commits.
7. Write release notes about function.
8. Cut a release branch that removes `dev/`, and tag this repository on that
   branch (decision 33).

This is standard practice for an open alpha. Before anything commercial,
or before a chip is made, a lawyer reviews the licensing.

## 6. Order

- Part 1 comes first, and within it Part 1h (Decided), since every later
  part's testing goes through its selection. Part 1c is done, and 1b, 1d and
  1g proceed. Part 1g touches every repository; in `megapad/` and `akashic/`
  it goes on branches of its own.
- Three parts lead (Decided): Part 2 (ext4), Part 3 (the simulator) and
  Part 8 (the LM1 chiplet). They proceed side by side, mostly in different
  repositories: Part 2 in Akashic and MegaPad, Part 3 in MegaPad, and Part 8
  in `lm1/`, with the link's spec (8c) in MegaPad. Part 2 was done on
  2026-11-22.
- Parts 4 and 5 can proceed alongside them. With Part 2 done, Part 4's
  image builder starts from the ext4 volumes the harness builds.
- The language (decision 32) starts with the checker, begun on 2026-11-20,
  and proceeds alongside the three leading parts (Uroko Slices 1–4 plus the
  soundness pass in `megapad/uroko.f` landed on 2026-12-28 to 2026-12-29,
  `c52ee213`, `004602de`, `e45a38ad`, `60043ca9`, and `8733afad`, adding the
  on-machine kind/word registry with strict `UK-WORD`/`UK-XT` split and
  fail-closed `UERR-LIMIT`, `{ ... }`/`W'`/`CALL`, `RECORD` over live
  `chiplet.f` `OBJ-SHAPE`, exception-safe `_U-SAFE-RUN` auto window/handle/
  poll lowering, `TASK`/`AWAIT` with `UERR-TASK-RO` and one-engine
  `UTX-ESCAPE`, machine-description placement, and on-machine
  `UROKO-EMIT-LISP` verified 16/16 against LM-1's compiler and C++ chiplet;
  live LM-1 `TASK`/`AWAIT`/`TASK-CANCEL` dispatch over LM-1's booted
  runtime, Akashic's `chiplet-bridge.f`, `scored-search.f`, and
  `sliding-puzzle.f` landed on 2026-12-29 in LM1 `bd1a7b3`, MegaPad
  `1e8df640`, and Akashic `208e45508`; Wave 2 added the Class 2 LM-1 sandbox
  engine (`SBXREQ01`/`SBXRES01`), MegaPad `LSBOX-*`, Akashic
  `sandbox-chiplet.f`, live two-engine borrowed tile work (`ASK(4)`/`LEND(4)`
  + `TACC-RELAY`), Study's `knowledge/concept-map.f` and
  `scripts/study-concepts.f`, and the all-4-classes live Leviathan E2E suite
  on 2026-12-29 in LM1 `00769ec`, MegaPad `ab75dddf`, and Akashic
  `45936b005`, verified in `fantasy_engine.testing` run
  `20261229-100711.457-6bbe`, 30/30 targeted units). Wave 3 landed on
  2026-12-29 (LM1 `440c1b3`, MegaPad `a7f0181a..b41edf88`, Akashic
  `54d44273a..9d6e8435e`, `fantasy-engine 2e6bf3c..75f5dbd`), completing
  Parts 7 and 9a–9f: Leviathan Desk boot composition and `sandbox-job-service.f`
  LM-1 offload (70/70 golden sandbox conformance cases + 8 sweeps bit-for-bit
  parity), Study's Concept Map Desk applet and `study-concepts` enrollment,
  Daybook's score-guided day planner, MegaPad bounded `OUT-CAPTURE` and
  on-machine `MFTOKEN1` token building (3-way byte-for-byte parity),
  Workshop Console (`org.akashic.console`, respecting the Practice `modules`
  binding role), `configurations/workshop/` with all Part 1d shipped
  libraries (663 `.ft` beside 693 `.f`) and `/docs`, and live physical
  journeys for Workshop, Study, and canonical Desktop (shipping +
  `--linked`), verified with 14/14 targeted closing units (`runs
  20261229-162110.193-da0e`, `20261229-162629.160-e79c`, and
  `20261229-162857.359-ef15`). Part 7a moved that session into Control
  and verified Activity, inspection and service interaction. Part 7b
  unified them in one session and verified calls in both directions
  through Desk. Part 7c verified first use, selection, command editing
  and applet interaction in the terminal and system browser. Part 10
  covers user documentation and Part 11 covers qualification and release.
- Part 6 needs Parts 4 and 5. Part 7 needs Parts 1d, 2 and 5 and the
  language's first version. Part 9 needs
  Part 5 and Parts 3d, 8c and 8d, and 9f also needs Parts 3a and 3f and the
  language.
- Within Part 9, the sandbox (9c) comes first, since it needs only jobs
  handed over and results handed back. Managed data (9d), whose handle and
  window rules are now specified, follows LM1's chiplet module (8d), which
  builds the collector's side first, and Study's concept map waits for it. Score-guided search (9f) follows the link software of 9a
  and 9c and the language's LM1 backend, and Study's link suggestions follow
  the concept map.
- Part 10 grows with every part and is finished before Part 11.
- Each part starts on approval.

## 7. Working rules

The workspace `AGENTS.md` governs this work. In short:

- Commit each coherent slice once it is green, with an informative message
  that presents each decision and its reasons as the project's own, without
  quoting or narrating anyone. Commits carry the maintainer's authorship, and
  an assistant is credited only by a Co-Authored-By trailer. Never amend a
  commit; add a new one. The maintainer pushes.
- Make each round of changes to MegaPad, Akashic or LM1 on a branch of its
  own, in a worktree under `/dev/shm`, and merge it fast-forward into the
  component's main once it is green. The main checkouts are not edited. Notes
  for this plan go straight onto this repository's master.
- Test narrowly while working: unit and focused tests, then Desk with only
  the applets a change touches. Tests run through the selection (Part 1h):
  at a slice's end, the units already on record run with the tests the
  slice's changes reach, and each is skipped when nothing it reads has
  changed. The physical Desktop journey is the regression gate. It runs
  once, at the end of a slice that touches the rich path, the simulator or
  Desk.
- Run heavy tests one at a time, within the 900-second and 3.5 GiB guards,
  and send throwaway output to `/dev/shm`.
- Retire old work with an annotated `archive/` tag, then remove it. Don't
  leave legacy paths behind.
- Keep fixed limits only for interfaces and formats, sized for production.
  Size resources from need.
- The real device comes first. Say plainly when a change helps only the
  simulator.
- Update this plan when a decision is taken. Work out ideas in `dev/ideas/`,
  move each into the plan once it is decided, and delete dropped ideas
  rather than keeping them.

## Appendix A. Library inventory (Part 1d, completed 2026-12-16)

Taken against Akashic main `0d93c392b` (825 `.f` files across 35 groups,
after retiring the broken `tui/widgets/split.f` draft at archive tag
`archive/tui-split-draft-a193b2871-20261216`):

- "Desktop" counts files in the Desktop configuration's REQUIRE + later-root
  closure (410 boot + 69 later = 479).
- "Shipped" counts the union across all four shipped configurations
  (`desktop`, `everyday`, `publishing`, `study`: 437 boot + 69 later = 506).
- "Status & decision" marks each group `ships`, `ships (subset)`, or `out`,
  with an explicit decision for every `out` library.

| Group | Files | Desktop | Shipped | Status & decision |
|---|---:|---:|---:|---|
| atproto | 39 | 33 | 33 | **ships** — 33 in shipped configs (Bluesky); remaining 6 OAuth/client modules pass `test_at_oauth_*` |
| audio | 36 | 0 | 0 | **out** — keep outside `0.1.0` (decision 35); 20 synthesis/FX files carry stale `REQUIRE` paths and 4 suites stay in `--set outside` |
| cbor | 2 | 0 | 0 | **ships** — standalone codec, loads cleanly and passes `test_cbor` |
| concurrency | 13 | 4 | 4 | **ships** — 4 in shipped configs; remaining 9 primitives pass `test_conc_map`, `test_critical`, `test_cvar`, `test_future`, `test_rwlock`, `test_scope`, `test_concurrency_integration` |
| consensus | 1 | 0 | 0 | **out** — keep outside `0.1.0` (deferred blockchain phase); passes `test_consensus` / `test_consensus_5b` |
| css | 2 | 1 | 1 | **ships** — 1 in shipped configs; both pass `test_css` |
| dom | 3 | 0 | 0 | **out** — keep outside `0.1.0` (deferred HTML/DOM renderer); all 3 load cleanly (`dom.f`/`event.f` pass tests, `html5.f` loads with 0 stack delta) |
| font | 3 | 0 | 0 | **ships** — standalone TrueType/rasterizer font stack, passes `test_font` |
| game | 13 | 0 | 0 | **out** — keep outside `0.1.0` (deferred game/Folio Watch subsystem); all 13 pass `test_game_*` / `test_ecs_suite` |
| interop | 50 | 42 | 43 | **ships** — 43 in shipped configs; remaining 7 MCP/interop helpers pass `test_mcp_*` / `test_interop_*` |
| javascript | 21 | 0 | 0 | **out** — keep outside `0.1.0` (deferred JavaScript engine); all 21 pass `test_javascript_engine` |
| knowledge | 1 | 0 | 0 | **out** — keep outside `0.1.0` (deferred taxonomy subsystem); passes `test_taxonomy` |
| liraq | 7 | 5 | 5 | **ships** — 5 in shipped configs; remaining 2 pass `test_lel` / `test_profile` |
| markup | 6 | 4 | 4 | **ships** — 4 in shipped configs (XML/HTML/Markdown); all 6 pass `test_markup*` |
| math | 50 | 19 | 19 | **ships (subset)** — 42 shipped/tested (crypto, FFT, FP32/64, BigInt, STARK, CRC); 8 unreferenced FP16 graphics/DSP/stats helpers (`filter`, `fp-convert`, `interp`, `mat2d`, `rect`, `regression`, `timeseries`, `vec2`) load cleanly and stay outside `0.1.0` |
| media | 9 | 7 | 7 | **ships** — 7 in shipped configs (PNG/QOI/document/picture); all 9 pass tests |
| net | 55 | 23 | 23 | **ships (subset)** — 54 shipped/tested (KDOS TLS, HTTP, listener, web-roots, DNS, WebSocket, RPC); `ax25-port.f` stays outside `0.1.0` with packet radio (`--set outside`) |
| node | 1 | 0 | 0 | **out** — keep outside `0.1.0` (deferred blockchain node); passes `test_node` |
| numeric | 11 | 0 | 0 | **ships** — standalone arbitrary-precision numeric library; all 11 pass `test_numeric*` |
| pdf | 17 | 17 | 17 | **ships** — all 17 ship in all four configurations |
| persistence | 11 | 8 | 11 | **ships** — all 11 ship across the four configurations |
| radio | 16 | 0 | 0 | **out** — keep outside `0.1.0` (packet radio / APRS, `--set outside`); all 16 pass their outside suites |
| render | 16 | 3 | 3 | **ships (subset)** — 3 core surface/color/canvas modules ship; 13 HTML-to-BMP (`box`, `composite`, `dom2bmp`, `layout`, `line`, `paint`, etc.) and audio visualization (`meter`, `spectrum`, `waveform`) modules load cleanly and stay outside `0.1.0` (decision 35) |
| runtime | 34 | 28 | 32 | **ships** — 32 ship across the four configurations; all 34 pass tests |
| sandbox | 13 | 13 | 13 | **ships** — all 13 ship in all four configurations |
| scripts | 4 | 0 | 1 | **ships** — `delivery-draft.f` ships in Publishing; all 4 pass Practice script suites |
| security | 28 | 24 | 24 | **ships** — 24 ship in all four configurations (keyring, PBKDF2, OAuth2, trust); all 28 pass tests |
| signal | 8 | 0 | 0 | **out** — keep outside `0.1.0` (DSP/modem signal library for packet radio/audio, `--set outside`); all 8 pass |
| sml | 2 | 0 | 0 | **out** — keep outside `0.1.0` (deferred SML markup experiment); passes `test_sml*` |
| store | 10 | 0 | 0 | **out** — keep outside `0.1.0` (deferred blockchain store/SMT/contract-VM); all 10 pass `test_block`, `test_state`, `test_smt`, `test_contract_vm`, `test_witness`, `test_tx`, `test_mempool` |
| syndication | 8 | 8 | 8 | **ships** — all 8 ship in all four configurations (RSS/Atom/JSON Feed readers & writers) |
| text | 15 | 14 | 14 | **ships** — 14 ship in all four configurations (UTF-8, grapheme, line-break, Unicode tables); all 15 pass |
| tui | 240 | 177 | 195 | **ships (subset)** — 195 ship across the four configurations; `widgets/scroll.f` repaired and ships (`test_scroll_widget`); broken `widgets/split.f` retired by archive tag `archive/tui-split-draft-a193b2871-20261216`; remaining 45 (Sound Lab, Observatory, Worlds, Folio Watch, data-graphics widgets/planners per decision 35, and superseded `widgets/status.f` / `widgets/toast.f`) stay outside `0.1.0` |
| utils | 67 | 43 | 43 | **ships (subset)** — 66 shipped/tested (ext4 VFS, places, TOML/JSON/YAML, datetime, POSIX TZ, inflate, later-root, `vfs-fat.f`, etc.); prototype `itc.f` (superseded by `sandbox/`) stays outside `0.1.0` |
| web | 13 | 6 | 6 | **ships** — 6 ship in all four configurations (HTTP listener, routing, media types); remaining 7 server/router/middleware/template modules pass release suites |
| **All** | **825** | **479** | **506** | **Every group assigned a status; every `out` library has an explicit decision (keep outside `0.1.0` or retired by archive tag).** |
