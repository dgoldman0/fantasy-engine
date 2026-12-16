# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Run test units, skipping those whose inputs haven't changed.

For each unit the runner compares the inputs that each of its passing runs
on record read with their current contents (the record keeps a pass for
each workspace that ran the unit; see ``store``).  A unit is skipped when
one of those passes matches: the same launch settings (its command, its
folder, and the environment it receives, which takes from the caller only
the variables that shape a result, while those that locate another
checkout or a pinned tool are set by the unit's repository), no program
started whose reads went unrecorded, and no input changed.  It is then
reported as unchanged since that pass's run.  Otherwise it runs, and the
report gives the reason that the most fitting pass failed to match: the
pass from the run's own workspace when there is one, else the newest.  A
full run executes every unit and checks the selection: a unit the
selection would have skipped that now gives a different result reveals an
input the recording missed.

A unit can run and test nothing: pytest collects no test from a file that
holds only a standalone driver, and the unit ends as empty.  The skip takes
that result as it takes a pass, since pytest would again find nothing while
nothing it read has changed, but every report keeps it apart from a pass.
The summary counts the units that ran nothing beside those that passed, a
skipped unit's line says when the run it relies on ran nothing, a dry run
marks each unit to run whose last run ran nothing, and a full run counts a
unit that now passes where it ran nothing, or now runs nothing where it
passed, as a missed input.

A unit can also pass no test because every test skipped, or because its
module skipped itself while pytest collected it, as when an image, library
or program it needs is missing; the unit ends as all-skipped.  What made
its tests skip is seldom anything its record holds, so the skip never takes
that result as a pass, and the unit runs again at each run until its tests
run.  Every report names it apart from the passes, and a full run counts a
unit whose tests now all skip, where the selection would have skipped it,
as a missed input.

Units run one at a time unless a run asks for more, each in a process of its
own, with throwaway files in /dev/shm, which is RAM, and a pinned
PYTHONHASHSEED.  Once a second the runner samples what each running unit
holds: the resident memory of the processes in its session or descended
from its first process, and its files in RAM.  The largest sample, and no
less than its largest process's peak, is the unit's peak, which the record
keeps (``Store.record_peak``).

A run with ``jobs`` above one keeps up to that many units running.  A unit
starts beside others only while the peaks recorded for it and for the units
in flight add up to no more than the memory budget, and while no unit in
flight holds what it needs exclusively (``Repo.exclusive``: MegaPad's units
hold its test supervisor).  A unit named in ``suites.RUN_ALONE``, one with
no recorded peak and one whose peak alone passes the budget run alone: each
starts once nothing runs, and nothing starts beside it.  Those run first,
one after another, and the rest follow, longest recorded duration first;
units that hold one resource exclusively count by the length of their whole
chain, so that it starts early.
Every unit in flight has a temporary folder of its own, which the launch key
leaves out as it leaves out TMPDIR.  Each unit is still decided just before
it starts, so a unit that runs alone has finished before any unit after it
is decided.  A unit
that fails, or ends unsettled, while another ran beside it runs again alone
at the end of the run, and that result is the one recorded.  The report
names each such unit that then passes: it cannot share the machine.

An interrupt, SIGINT or SIGTERM, ends every unit in flight.  Each keeps its
partial record, and resumes as the next paragraph describes.

A unit whose run was interrupted, as when the session running it ends,
resumes after the tests it passed.  The recorder's records and the list of
passed tests (``recorder/fe_cases.py``) live in the unit's partial folder
in RAM until a result is recorded.  The next run deselects those tests when
its launch settings are the same and nothing the interrupted attempt read
has changed since it started; otherwise the unit starts over.

An attempt that started a program other than Python resumes only when every
such program lies in a folder its repository declares (``Repo.tool_folders``):
the repository states that those programs read only their own file and the
files their arguments name.  Both are recorded when a program starts, so a
changed tool or a changed file handed to it starts the unit over.  The same
statement lets such a unit be skipped, like a unit that starts no program,
while nothing it or its programs read has changed.  A program from anywhere
else keeps the unit from resuming and from being skipped.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TextIO

from . import records
from .recorder.fe_cases import PASSED_ENV, RESUME_ENV, SKIPPED_ENV
from .store import ALL_SKIPPED, EMPTY, PASSING, Result, Store, workspace_identity
from .suites import LAUNCH_VARIABLES, Launch, Locations, Repo, Unit

RECORDER_DIR = Path(__file__).resolve().parent / "recorder"
RAM = Path("/dev/shm")

# The memory budget of a parallel run when the caller names none: the run
# holds one of the machine's two slots for heavy runs, and the other may
# hold as much again (see the workspace's AGENTS.md).
DEFAULT_MEMORY_GIB = 3.5
GIB_KIB = 1 << 20
# How often the runner samples what its running units hold, and every how
# many samples it also measures their files in RAM, a walk of each folder.
SAMPLE_SECONDS = 1.0
FILES_EVERY = 5
_PAGE_KIB = os.sysconf("SC_PAGE_SIZE") // 1024

# Variables a unit receives from the caller's environment.  Everything else
# is left out, so a run's environment is exactly what its key describes.
# LAUNCH_VARIABLES are left out too: a repository's launch sets them.
_PASSED = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LANGUAGE",
           "TERM", "TZ", "DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY",
           "XDG_RUNTIME_DIR", "XDG_SESSION_TYPE", "DBUS_SESSION_BUS_ADDRESS")
_PASSED_PREFIXES = ("LC_", "MP64_", "MEGAPAD_", "MEGAFORTH_", "AKASHIC_", "LM1_")
# Variables that locate the display or programs rather than shape a result.
# PATH stays out because the programs it finds are keyed by their own paths.
_UNKEYED = frozenset(("PATH", "TERM", "DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY",
                      "XDG_RUNTIME_DIR", "XDG_SESSION_TYPE",
                      "DBUS_SESSION_BUS_ADDRESS", "TMPDIR",
                      "FE_TESTSEL_RECORD_DIR", PASSED_ENV, RESUME_ENV,
                      SKIPPED_ENV))
_KEYED_PROGRAMS = ("python3", "python", "make")


def _listed(path: Path) -> bool:
    try:
        return bool(path.read_text(encoding="utf-8").split())
    except OSError:
        return False


def passed_no_test(passed: Path, skipped: Path) -> bool:
    """Whether a pytest unit that ended cleanly passed no test because its
    tests, or its module, skipped: fe_cases lists each passed test in
    PASSED and each skip in SKIPPED.  The passes of an interrupted attempt
    stay on PASSED, so a resumed unit counts them."""
    return not _listed(passed) and _listed(skipped)


def _base_environment() -> dict[str, str]:
    env = {name: os.environ[name] for name in _PASSED if name in os.environ}
    for name, value in os.environ.items():
        if name.startswith(_PASSED_PREFIXES) and name not in LAUNCH_VARIABLES:
            env[name] = value
    return env


def _interrupt(signum, frame) -> None:
    """SIGTERM stops a run as SIGINT does."""
    raise KeyboardInterrupt


def _process_table() -> dict[int, tuple[int, int, int]]:
    """Each process's parent, session and resident pages, from /proc."""
    table: dict[int, tuple[int, int, int]] = {}
    try:
        entries = os.scandir("/proc")
    except OSError:
        return table
    with entries:
        for entry in entries:
            if not entry.name.isdigit():
                continue
            try:
                with open("/proc/%s/stat" % entry.name, "rb") as handle:
                    data = handle.read()
                # The fields after the command's name, which may hold spaces.
                fields = data[data.rindex(b")") + 2:].split()
                table[int(entry.name)] = (int(fields[1]), int(fields[3]), int(fields[21]))
            except (OSError, ValueError, IndexError):
                continue
    return table


def _folder_kib(path: Path) -> int:
    """The space the files under PATH take, in KiB; in /dev/shm, memory."""
    total, folders = 0, [str(path)]
    while folders:
        try:
            with os.scandir(folders.pop()) as entries:
                for entry in entries:
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        folders.append(entry.path)
                    else:
                        total += info.st_blocks * 512
        except OSError:
            continue
    return total // 1024


_versions: dict[str, str] = {}


def _program_identity(program: str | None) -> str:
    if program is None:
        return "absent"
    real = os.path.realpath(program)
    if real not in _versions:
        try:
            info = os.stat(real)
            _versions[real] = "%s:%d:%d" % (real, info.st_size, info.st_mtime_ns)
        except OSError:
            _versions[real] = real
    return _versions[real]


def launch_key(argv: list[str], cwd: Path, env: dict[str, str], python: str,
               locations: Locations | None = None) -> str:
    """The digest of what a unit's launch decides.  With LOCATIONS, a path
    inside a repository counts by its repository, so every checkout of the
    same repositories launches a unit the same way."""
    named = locations.names if locations is not None else (lambda value: value)
    keyed_env = {k: named(v) for k, v in env.items() if k not in _UNKEYED}
    programs = {name: _program_identity(shutil.which(name, path=env.get("PATH")))
                for name in _KEYED_PROGRAMS}
    programs["interpreter"] = _program_identity(python)
    programs["interpreter-version"] = sys.version
    folder = named(os.path.abspath(cwd)) if locations is not None else str(cwd)
    text = json.dumps({"argv": [named(arg) for arg in argv], "cwd": folder,
                       "env": keyed_env, "programs": programs}, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def repository_heads(repos: list[Repo]) -> dict[str, str]:
    heads = {}
    for repo in repos:
        try:
            head = subprocess.run(["git", "-C", str(repo.root), "rev-parse", "--short=8", "HEAD"],
                                  check=True, capture_output=True, text=True).stdout.strip()
            dirty = subprocess.run(["git", "-C", str(repo.root), "status", "--porcelain",
                                    "--untracked-files=no"],
                                   check=True, capture_output=True, text=True).stdout.strip()
            heads[repo.name] = head + ("+changes" if dirty else "")
        except (OSError, subprocess.CalledProcessError):
            heads[repo.name] = "unknown"
    return heads


@dataclass
class Decision:
    """Whether a unit can be skipped, and why it runs if not."""

    skip: bool
    reason: str
    previous: Result | None = None


def decide(unit: Unit, key: str, store: Store,
           locations: Locations | None = None,
           workspace: str | None = None) -> Decision:
    """Skip UNIT when a pass on record matches its launch KEY and current
    inputs.  The pass WORKSPACE recorded comes first, then the newest; when
    none matches, the first of them gives the reason the unit runs."""
    passes = store.passes(unit.id)
    if not passes:
        return Decision(False, "no passing run on record")
    passes.sort(key=lambda result: workspace is None or result.workspace != workspace)
    first: Decision | None = None
    for previous in passes:
        unrecordable = previous.inputs.get("unrecordable") or []
        if previous.launch_key != key:
            decision = Decision(False, "its launch settings changed", previous)
        elif unrecordable:
            decision = Decision(False, "it starts %s" % unrecordable[0], previous)
        else:
            changed = store.changes(previous.inputs, limit=1, locations=locations)
            if not changed:
                return Decision(True, "unchanged", previous)
            decision = Decision(False, "changed: %s" % changed[0], previous)
        first = first or decision
    return first


@dataclass
class Summary:
    ran: int = 0
    passed: int = 0
    empty: list[str] = field(default_factory=list)  # ran, and ran nothing
    all_skipped: list[str] = field(default_factory=list)  # ran, and every test skipped
    failed: list[str] = field(default_factory=list)
    skipped: int = 0
    skipped_empty: int = 0  # skipped on a run in which they ran nothing
    last_empty: int = 0     # a dry run's units to run whose last run ran nothing
    last_all_skipped: int = 0  # those whose tests all skipped at their last run
    skipped_seconds: float = 0.0
    ran_seconds: float = 0.0
    missed: list[str] = field(default_factory=list)
    unsettled: list[str] = field(default_factory=list)
    # How the run shared the machine: the units it let run at once, their
    # memory budget, its wall time, the most its running units held at
    # once, and how many ran alone.
    jobs: int = 1
    budget_kib: int = 0
    wall_seconds: float = 0.0
    held_kib: int = 0
    alone: int = 0
    # Units that failed, or ended unsettled, beside others and ran again
    # alone: those that then passed, and the time of their first attempts.
    passed_alone: list[str] = field(default_factory=list)
    beside_seconds: float = 0.0


@dataclass
class Plan:
    """A unit that is to run: how it launches, and why it runs."""

    unit: Unit
    launch: Launch
    env: dict[str, str]
    key: str
    decision: Decision
    resumed: int  # the passed tests of an interrupted attempt it resumes after
    tool_folders: list[Path]
    partial: Path


@dataclass
class Attempt:
    """One run of a unit's process, and what the runner learned of it."""

    plan: Plan
    place: int  # which of the run's places it holds, and so its folder
    tmp: Path
    log_path: Path
    process: subprocess.Popen
    started_ns: int  # the unit's start: its interrupted attempt's, if resumed
    attempt_ns: int  # this process's start
    resumed: int
    deadline: float | None
    alone: bool
    # The attempt beside other units that this one repeats alone.
    first: "Attempt | None" = None
    beside: set[str] = field(default_factory=set)  # units that ran meanwhile
    timed_out: bool = False
    samples: int = 0
    held_kib: int = 0  # at the latest sample
    files_kib: int = 0
    peak_kib: int = 0
    # Set when the process has ended, and when its records are read.
    ended_ns: int = 0
    status: int = 0
    max_rss_kib: int = 0
    duration: float = 0.0
    outcome: str = ""
    note: str = ""
    inputs: records.Inputs | None = None
    unrecordable: list[str] = field(default_factory=list)


class Runner:
    def __init__(self, store: Store, *, repos: list[Repo], out: TextIO = sys.stdout,
                 python: str = sys.executable, scratch: Path | None = None,
                 timeout: float | None = None, partial_root: Path | None = None):
        self.store = store
        self.repos = repos
        self.locations = Locations(repos)
        # The repositories' folders, which keep their own passes in the record.
        self.workspace = workspace_identity({repo.name: str(repo.root) for repo in repos})
        self.out = out
        self.python = python
        # Short names: pytest's temporary folders, and any Unix sockets in
        # them, sit below TMPDIR, and socket paths are limited to 108 bytes.
        self.scratch = Path(scratch) if scratch is not None else RAM / ("fet-%d" % os.getpid())
        self.timeout = timeout
        # Interrupted units' partial attempts outlive the run, one folder per
        # record, so that two records never resume each other's units.
        if partial_root is None:
            tag = hashlib.sha256(str(store.path).encode()).hexdigest()[:12]
            partial_root = RAM / "fe-test-partial" / tag
        self.partial_root = Path(partial_root)
        self.heads: dict[str, str] = {}
        self.next_sample = 0.0
        self.held_kib = 0  # the most the running units held at one sample

    def say(self, text: str) -> None:
        print(text, file=self.out, flush=True)

    def describe_previous(self, result: Result) -> str:
        info = self.store.run_info(result.run_id) or {}
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(result.finished))
        heads = ", ".join("%s %s" % item for item in sorted(info.get("heads", {}).items()))
        return "%s (%s; %s)" % (result.run_id, when, heads)

    def unchanged(self, previous: Result) -> str:
        """Why a unit is skipped: the run it relies on, and whether the
        unit ran nothing there."""
        text = "unchanged since %s" % self.describe_previous(previous)
        if previous.ran_nothing:
            text += ", in which it ran nothing"
        return text

    def last_ran_nothing(self, unit: Unit) -> bool:
        last = self.store.latest(unit.id)
        return last is not None and last.ran_nothing

    def last_all_skipped(self, unit: Unit) -> bool:
        last = self.store.latest(unit.id)
        return last is not None and last.all_skipped

    def run(self, units: list[Unit], *, full: bool = False, dry_run: bool = False,
            jobs: int = 1, memory_gib: float = DEFAULT_MEMORY_GIB) -> Summary:
        """Run or skip each of UNITS, up to JOBS at once while the peaks
        recorded for those running add up to no more than MEMORY_GIB."""
        if jobs < 1:
            raise ValueError("a run needs at least one job")
        summary = Summary(jobs=jobs, budget_kib=int(memory_gib * GIB_KIB))
        began = time.monotonic()
        now = time.time()
        run_id = "%s.%03d-%04x" % (time.strftime("%Y%m%d-%H%M%S", time.localtime(now)),
                                   int(now * 1000) % 1000, os.getpid() & 0xFFFF)
        self.heads = repository_heads(self.repos)
        mode = "full" if full else "select"
        if not dry_run:
            self.store.begin_run(run_id, mode, self.heads, self.workspace)
            self.prune_logs(keep=5)
        self.say("%s run %s over %d units; %s" % (
            "Dry" if dry_run else mode.capitalize(), run_id, len(units),
            ", ".join("%s %s" % item for item in sorted(self.heads.items()))))
        if jobs > 1 and not dry_run:
            self.say("Up to %d units run at once, while the peaks recorded for them "
                     "add up to %.1f GiB or less." % (jobs, memory_gib))
        for repo in dict.fromkeys(unit.repo for unit in units):
            for note in repo.notes(os.environ):
                self.say("note: %s" % note)
        try:
            terminate = signal.signal(signal.SIGTERM, _interrupt)
        except ValueError:  # a thread other than the main one cannot
            terminate = None
        try:
            if not dry_run:
                # A build can change what units read, so it comes before any
                # decision; a dry run builds nothing.
                for repo in dict.fromkeys(unit.repo for unit in units):
                    repo.prepare(_base_environment())
            self.schedule(units, run_id, full=full, dry_run=dry_run, summary=summary)
        finally:
            if terminate is not None:
                signal.signal(signal.SIGTERM, terminate)
            if not dry_run:
                self.store.finish_run(run_id)
            shutil.rmtree(self.scratch, ignore_errors=True)
            logs = self.logs_root / run_id
            if logs.is_dir() and not any(logs.iterdir()):
                logs.rmdir()
        summary.wall_seconds = time.monotonic() - began
        summary.held_kib = self.held_kib
        self.report(summary, dry_run=dry_run)
        return summary

    def alone_reason(self, unit: Unit, peaks: dict[str, int], budget_kib: int) -> str | None:
        """Why UNIT runs alone in a parallel run, or None when it may share."""
        if unit.alone:
            return unit.alone
        peak = peaks.get(unit.id)
        if peak is None:
            return "it has no recorded peak"
        if peak > budget_kib:
            return "its recorded peak, %d MiB, is above the budget" % (peak // 1024)
        return None

    def order(self, units: list[Unit], peaks: dict[str, int],
              budget_kib: int) -> list[tuple[Unit, Attempt | None]]:
        """The queue of a parallel run: the units that run alone first, in
        their order, then the rest, the longest recorded duration first, so
        that no long unit is left to end the run.

        Units that hold the same resource exclusively run one after another,
        a chain as long as their durations together, so each counts by its
        chain's length: a long chain of short units, such as MegaPad's,
        starts early and runs beside the rest instead of ending the run in
        one place while the others stand idle."""
        durations = self.store.latest_durations()
        alone = [unit for unit in units if self.alone_reason(unit, peaks, budget_kib)]
        shared = [unit for unit in units if not self.alone_reason(unit, peaks, budget_kib)]
        chains: dict[str, float] = {}
        for unit in shared:
            resource = unit.repo.exclusive(unit)
            if resource is not None:
                chains[resource] = chains.get(resource, 0.0) + durations.get(unit.id, 0.0)

        def length(unit: Unit) -> tuple[float, float]:
            own = durations.get(unit.id, 0.0)
            resource = unit.repo.exclusive(unit)
            return (chains[resource] if resource is not None else own, own)

        shared.sort(key=length, reverse=True)
        return [(unit, None) for unit in alone + shared]

    def pick(self, queue: list[tuple[Unit, Attempt | None]], running: list[Attempt],
             peaks: dict[str, int], budget_kib: int) -> tuple[Unit, Attempt | None] | None:
        """The first entry of QUEUE that may start beside RUNNING, or None.

        On an empty machine the first entry starts, whatever it is.  Beside
        others, a unit starts only when no unit in flight runs alone, it may
        share itself, its peak fits the budget with what the units in
        flight hold, the larger of their recorded peaks and their latest
        samples, and no unit in flight holds what it holds exclusively.  A
        unit running again alone waits for an empty machine."""
        if not running:
            return queue[0]
        if any(attempt.alone for attempt in running):
            return None
        held = sum(max(peaks.get(attempt.plan.unit.id, 0), attempt.held_kib)
                   for attempt in running)
        taken = {attempt.plan.unit.repo.exclusive(attempt.plan.unit) for attempt in running}
        for entry in queue:
            unit, first = entry
            if first is not None or self.alone_reason(unit, peaks, budget_kib):
                continue
            if held + peaks[unit.id] > budget_kib:
                continue
            resource = unit.repo.exclusive(unit)
            if resource is not None and resource in taken:
                continue
            return entry
        return None

    def schedule(self, units: list[Unit], run_id: str, *, full: bool, dry_run: bool,
                 summary: Summary) -> None:
        """Run UNITS, up to SUMMARY.jobs at once.  One job runs them in their
        order, as does a dry run, which starts nothing."""
        jobs, budget = summary.jobs, summary.budget_kib
        parallel = jobs > 1 and not dry_run
        peaks = self.store.peaks()
        if parallel:
            queue = self.order(units, peaks, budget)
        else:
            queue = [(unit, None) for unit in units]
        running: list[Attempt] = []
        places = list(range(jobs))
        self.next_sample, self.held_kib = 0.0, 0
        try:
            while queue or running:
                while len(running) < jobs and queue:
                    entry = self.pick(queue, running, peaks, budget)
                    if entry is None:
                        break
                    queue.remove(entry)
                    unit, first = entry
                    if first is None:
                        plan = self.plan(unit, full=full, dry_run=dry_run, summary=summary,
                                         peaks=peaks if jobs > 1 else None, budget_kib=budget)
                        if plan is None:
                            continue
                    else:
                        plan = first.plan
                    alone = parallel and (first is not None or bool(
                        self.alone_reason(unit, peaks, budget)))
                    attempt = self.start(plan, run_id, places.pop(0), alone=alone, first=first)
                    running.append(attempt)
                    for other in running[:-1]:
                        other.beside.add(unit.id)
                        attempt.beside.add(other.plan.unit.id)
                if not running:
                    continue
                for attempt in self.wait(running):
                    running.remove(attempt)
                    places.append(attempt.place)
                    places.sort()
                    self.conclude(attempt)
                    if (attempt.beside and attempt.first is None
                            and attempt.outcome in ("failed", "unsettled")):
                        # Another unit may have caused it: the unit runs
                        # again alone before its result counts.
                        beside = attempt.log_path.with_suffix(".beside.log")
                        attempt.log_path.replace(beside)
                        attempt.log_path = beside
                        shutil.rmtree(attempt.tmp, ignore_errors=True)
                        self.say("note: %s %s in %.1f s beside %d other units (log %s); "
                                 "it runs again alone" % (
                                     attempt.plan.unit.id, attempt.outcome, attempt.duration,
                                     len(attempt.beside), beside))
                        queue.append((attempt.plan.unit, attempt))
                        continue
                    self.finish(attempt, run_id, full=full, summary=summary, peaks=peaks)
        except KeyboardInterrupt:
            self.stop(running)
            raise

    @property
    def logs_root(self) -> Path:
        return self.scratch.parent / "fe-test-logs"

    def prune_logs(self, keep: int) -> None:
        """Failed units' logs stay in RAM for the last few runs only."""
        if not self.logs_root.is_dir():
            return
        runs = sorted(p for p in self.logs_root.iterdir() if p.is_dir())
        for old in runs[:-keep] if len(runs) > keep else []:
            shutil.rmtree(old, ignore_errors=True)

    def environment(self, launch, tmp: Path, record: Path) -> dict[str, str]:
        env = _base_environment()
        env.update(launch.env)
        env["PYTHONHASHSEED"] = "0"
        env["PYTHONPATH"] = os.pathsep.join(
            [str(RECORDER_DIR)] + [str(path) for path in launch.pythonpath])
        env["TMPDIR"] = str(tmp)
        env["FE_TESTSEL_RECORD_DIR"] = str(record)
        return env

    def partial(self, unit: Unit) -> Path:
        return self.partial_root / hashlib.sha256(unit.id.encode()).hexdigest()[:16]

    def resumable(self, partial: Path, unit: Unit, key: str,
                  tool_folders: list[Path] | tuple[Path, ...] = (),
                  cwd: Path | None = None) -> int:
        """How many tests an interrupted attempt of UNIT passed, when it can
        resume: same launch key, same checkout, every read recorded, and
        nothing it read changed after it stopped.  0 when there is nothing
        to resume.  The attempt's reads name its own checkout's files, so an
        attempt in another checkout, which launches with the same key, is
        no evidence about this one's: CWD, the unit's folder, tells them
        apart.

        A program the attempt started counts as read in full when it lies
        in one of TOOL_FOLDERS, the folders the unit's repository declares;
        its file is then checked like any other input, as the files its
        arguments named already are.  A program from elsewhere leaves reads
        unrecorded.

        The attempt's own writes, such as a new __pycache__ folder, came
        before it stopped, and a change while it ran makes its result
        unsettled when the unit finishes.  A read of a path that does not
        exist counts as unchanged while the folder that would hold it does.
        """
        try:
            meta = json.loads((partial / "meta.json").read_text())
            passed = set((partial / "passed").read_text().split())
        except (OSError, ValueError):
            return 0
        if meta.get("unit") != unit.id or meta.get("key") != key or not passed:
            return 0
        if cwd is not None and meta.get("cwd") != os.path.abspath(cwd):
            return 0
        seen = records.load(partial / "records")
        tools, unrecorded = seen.started_tools(tool_folders)
        if unrecorded or seen.errors:
            return 0
        written = [partial / "passed", *(partial / "records").glob("*.jsonl")]
        stopped_ns = max(os.stat(path).st_mtime_ns for path in written)
        excluded = (partial, Path(meta["tmp"]), self.store.path.parent)
        inputs = seen.inputs(excluded)
        for name in (inputs.files + inputs.listings + inputs.import_listings
                     + inputs.metadata_listings + list(inputs.lookups)
                     + list(inputs.collections) + tools):
            path = Path(name)
            while not path.exists() and path != path.parent:
                path = path.parent
            try:
                if os.stat(path).st_ctime_ns > stopped_ns:
                    return 0
            except OSError:
                return 0
        return len(passed)

    @staticmethod
    def stop_orphan(partial: Path) -> None:
        """End a unit an interrupted run left running, so that it never runs
        twice at once.  Units run in sessions of their own, which outlive
        the run that started them."""
        try:
            pid = int((partial / "pid").read_text())
            environ = Path("/proc/%d/environ" % pid).read_bytes()
        except (OSError, ValueError):
            return
        if ("%s=%s" % (PASSED_ENV, partial / "passed")).encode() not in environ:
            return  # the number now belongs to another program
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            return
        while Path("/proc/%d" % pid).exists():
            time.sleep(0.05)

    def plan(self, unit: Unit, *, full: bool, dry_run: bool, summary: Summary,
             peaks: dict[str, int] | None = None, budget_kib: int = 0) -> Plan | None:
        """Decide UNIT: report a skip, or in a dry run what would run, and
        return None; otherwise return how it runs.  PEAKS, given when units
        may run at once, let a dry run say which would run alone."""
        launch = unit.repo.launch(unit, self.python)
        partial = self.partial(unit)
        record, passed = partial / "records", partial / "passed"
        skipped = partial / "skipped"
        # The folder each unit gets when it starts (``start``) sets TMPDIR,
        # which the key leaves out.
        env = self.environment(launch, self.scratch / "t", record)
        env[PASSED_ENV] = str(passed)
        env[SKIPPED_ENV] = str(skipped)
        key = launch_key(launch.argv, launch.cwd, env, self.python, self.locations)
        if not dry_run:
            self.stop_orphan(partial)
        tool_folders = unit.repo.tool_folders(env)
        decision = decide(unit, key, self.store, self.locations, self.workspace)
        if decision.skip and not full:
            if not dry_run:
                shutil.rmtree(partial, ignore_errors=True)
            summary.skipped += 1
            summary.skipped_seconds += decision.previous.duration
            if decision.previous.ran_nothing:
                summary.skipped_empty += 1
            self.say("SKIP  %s  %s" % (unit.id, self.unchanged(decision.previous)))
            return None
        resumed = 0 if full else self.resumable(partial, unit, key, tool_folders,
                                                launch.cwd)
        if dry_run:
            note = "; resumes after %d passed tests" % resumed if resumed else ""
            summary.ran += 1
            last = self.store.latest(unit.id)
            if last is not None and last.ran_nothing:
                summary.last_empty += 1
                note += "; it ran nothing at its last run"
            elif last is not None and last.all_skipped:
                summary.last_all_skipped += 1
                note += "; all its tests skipped at its last run"
            if peaks is not None:
                alone = self.alone_reason(unit, peaks, budget_kib)
                if alone:
                    note += "; it would run alone: %s" % alone
            self.say("RUN?  %s  %s%s" % (unit.id, decision.reason, note))
            return None
        return Plan(unit, launch, env, key, decision, resumed, list(tool_folders), partial)

    def start(self, plan: Plan, run_id: str, place: int, *, alone: bool,
              first: Attempt | None = None) -> Attempt:
        """Start PLAN's unit in PLACE.  A unit that runs again alone after
        FIRST, its attempt beside other units, starts over."""
        unit, launch, partial = plan.unit, plan.launch, plan.partial
        record, passed = partial / "records", partial / "passed"
        # Each place has a folder of its own, since tests name fixed files
        # in theirs.
        tmp = self.scratch / ("t" if place == 0 else "t%d" % place)
        env = dict(plan.env)
        env["TMPDIR"] = str(tmp)
        resumed = plan.resumed if first is None else 0
        if resumed:
            started_ns = json.loads((partial / "meta.json").read_text())["started_ns"]
            env[RESUME_ENV] = str(passed)
        else:
            shutil.rmtree(partial, ignore_errors=True)
            record.mkdir(parents=True)
            started_ns = time.time_ns()
            (partial / "meta.json").write_text(json.dumps({
                "unit": unit.id, "key": plan.key, "started_ns": started_ns,
                "tmp": str(tmp), "cwd": os.path.abspath(launch.cwd)}))
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        logs = self.logs_root / run_id
        logs.mkdir(parents=True, exist_ok=True)
        log_path = logs / (unit.id.replace("/", "_").replace(":", "__") + ".log")
        attempt_ns = time.time_ns()
        with open(log_path, "wb") as log:
            process = subprocess.Popen(
                launch.argv, cwd=launch.cwd, env=env, stdin=subprocess.DEVNULL,
                stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
            )
        (partial / "pid").write_text(str(process.pid))
        deadline = None if self.timeout is None else time.monotonic() + self.timeout
        return Attempt(plan, place, tmp, log_path, process, started_ns, attempt_ns,
                       resumed, deadline, alone, first)

    def wait(self, running: list[Attempt]) -> list[Attempt]:
        """Wait until one or more of RUNNING end, and return those.  Meanwhile
        sample what they hold, and end any that passes its deadline."""
        while True:
            now = time.monotonic()
            ended = []
            for attempt in running:
                pid, status, usage = os.wait4(attempt.process.pid, os.WNOHANG)
                if not pid:
                    if attempt.deadline is not None and now > attempt.deadline \
                            and not attempt.timed_out:
                        attempt.timed_out = True
                        try:
                            os.killpg(attempt.process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    continue
                attempt.ended_ns = time.time_ns()
                attempt.status = status
                attempt.max_rss_kib = usage.ru_maxrss
                attempt.process.returncode = os.waitstatus_to_exitcode(status)
                # Anything the unit left running in its session goes with it.
                try:
                    os.killpg(attempt.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                ended.append(attempt)
            if ended:
                return ended
            if now >= self.next_sample:
                self.sample(running)
                self.next_sample = now + SAMPLE_SECONDS
            time.sleep(0.05)

    def sample(self, running: list[Attempt]) -> None:
        """Measure what each of RUNNING holds: the resident memory of the
        processes in its session or descended from its first process, and,
        every few samples, the files in its folder in RAM."""
        table = _process_table()
        children: dict[int, list[int]] = {}
        for pid, (parent, _, _) in table.items():
            children.setdefault(parent, []).append(pid)
        together = 0
        for attempt in running:
            root = attempt.process.pid
            members = {pid for pid, (_, session, _) in table.items() if session == root}
            descendants, seen = [root], set()
            while descendants:
                pid = descendants.pop()
                if pid in seen:
                    continue
                seen.add(pid)
                if pid in table:
                    members.add(pid)
                descendants.extend(children.get(pid, ()))
            resident = sum(table[pid][2] for pid in members) * _PAGE_KIB
            if attempt.samples % FILES_EVERY == 0:
                attempt.files_kib = _folder_kib(attempt.tmp)
            attempt.samples += 1
            attempt.held_kib = resident + attempt.files_kib
            attempt.peak_kib = max(attempt.peak_kib, attempt.held_kib)
            together += attempt.held_kib
        self.held_kib = max(self.held_kib, together)

    def conclude(self, attempt: Attempt) -> None:
        """Read what ATTEMPT's ended process did: its inputs, its outcome
        and its peak."""
        plan, unit, partial = attempt.plan, attempt.plan.unit, attempt.plan.partial
        record, passed = partial / "records", partial / "passed"
        skipped = partial / "skipped"
        attempt.duration = (attempt.ended_ns - attempt.attempt_ns) / 1e9
        attempt.peak_kib = max(attempt.peak_kib, attempt.max_rss_kib)
        seen = records.load(record)
        excluded = (attempt.tmp, partial, self.store.path.parent, attempt.log_path.parent)
        inputs = seen.inputs(excluded)
        # The declared tools the unit started are inputs by their files, as
        # the files their arguments named already are, so they leave nothing
        # unrecorded.  A program from anywhere else does.
        tools, unrecordable = seen.started_tools(plan.tool_folders)
        inputs.files = sorted(set(inputs.files) | set(tools)
                              | {str(p) for p in plan.launch.launcher_inputs})
        if seen.errors:
            unrecordable.append("a recorder error (%s)" % seen.errors[0])
        if not seen.processes:
            unrecordable.append("no recorded Python process")
        moved = self.changed_during(inputs, attempt.started_ns)

        outcome = unit.repo.outcome(os.waitstatus_to_exitcode(attempt.status))
        if attempt.resumed and outcome == EMPTY:
            outcome = "passed"  # its interrupted attempt passed every test
        if outcome in PASSING and passed_no_test(passed, skipped):
            outcome = ALL_SKIPPED
        note = "" if not moved else "inputs changed while it ran: %s" % moved[0]
        if moved and outcome in PASSING:
            outcome = "unsettled"
        attempt.inputs, attempt.unrecordable = inputs, unrecordable
        attempt.outcome, attempt.note = outcome, note

    def finish(self, attempt: Attempt, run_id: str, *, full: bool, summary: Summary,
               peaks: dict[str, int]) -> None:
        """Record ATTEMPT's result and peak, and report them."""
        plan, unit, decision = attempt.plan, attempt.plan.unit, attempt.plan.decision
        outcome, duration, log_path = attempt.outcome, attempt.duration, attempt.log_path
        described = self.store.describe(attempt.inputs, attempt.unrecordable, self.locations)
        if outcome == "unsettled":
            summary.unsettled.append(unit.id)
        peak = attempt.peak_kib
        if attempt.timed_out:
            # Stopped early, it may not have reached its usual peak.
            peak = max(peak, peaks.get(unit.id, 0))
        self.store.record(Result(unit.id, run_id, outcome, duration, time.time(),
                                 plan.key, described, attempt.note), peak_kib=peak)
        peaks[unit.id] = peak
        shutil.rmtree(plan.partial, ignore_errors=True)
        # Its files in RAM go now rather than when its place is next used.
        shutil.rmtree(attempt.tmp, ignore_errors=True)
        summary.ran += 1
        summary.ran_seconds += duration
        measured = "peak %d MiB" % (attempt.peak_kib // 1024)
        detail = "%s in %.1f s, %s" % (outcome, duration, measured)
        if attempt.resumed:
            detail += ", resumed after %d passed tests" % attempt.resumed
        if attempt.alone:
            summary.alone += 1
            detail += ", alone"
        if outcome in PASSING:
            if outcome == EMPTY:
                summary.empty.append(unit.id)
                detail += "; it ran nothing"
            else:
                summary.passed += 1
            log_path.unlink(missing_ok=True)
            # A passing result its record did not predict is as much a
            # missed input as a failure: tests that appeared, or vanished,
            # while nothing the unit read changed.
            if full and decision.skip and outcome != decision.previous.outcome:
                summary.missed.append(unit.id)
                detail += ("; MISSED INPUT: the selection would have skipped it "
                           "as %s" % self.unchanged(decision.previous))
        elif outcome == ALL_SKIPPED:
            summary.all_skipped.append(unit.id)
            detail += "; all its tests skipped"
            log_path.unlink(missing_ok=True)
            # Its record predicted a pass: what made the tests skip is
            # something the recording missed.
            if full and decision.skip:
                summary.missed.append(unit.id)
                detail += ("; MISSED INPUT: the selection would have skipped it "
                           "as %s" % self.unchanged(decision.previous))
        elif outcome == "failed":
            summary.failed.append(unit.id)
            detail = "FAILED (exit %d) in %.1f s, %s; log %s" % (
                os.waitstatus_to_exitcode(attempt.status), duration, measured, log_path)
            if attempt.resumed:
                detail += "; resumed after %d passed tests" % attempt.resumed
            if attempt.alone:
                detail += "; alone"
            if full and decision.skip:
                summary.missed.append(unit.id)
                detail += "; MISSED INPUT: the selection would have skipped it"
        else:
            detail += "; %s" % attempt.note
        first = attempt.first
        if first is not None:
            summary.beside_seconds += first.duration
            if outcome in PASSING:
                summary.passed_alone.append(unit.id)
            detail += "; beside other units it had %s in %.1f s (log %s)" % (
                first.outcome, first.duration, first.log_path)
        self.say("RUN   %s  %s -> %s" % (unit.id, decision.reason, detail))

    def stop(self, running: list[Attempt]) -> None:
        """End every unit in RUNNING.  Each keeps its partial folder, so it
        can resume after its passed tests at the next run."""
        for attempt in running:
            try:
                os.killpg(attempt.process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        for attempt in running:
            try:
                os.wait4(attempt.process.pid, 0)
            except ChildProcessError:
                pass
            attempt.process.returncode = -signal.SIGKILL
            self.say("STOP  %s  interrupted; its partial record stays for the next run"
                     % attempt.plan.unit.id)

    @staticmethod
    def changed_during(inputs: records.Inputs, started_ns: int) -> list[str]:
        moved = []
        for path in inputs.files:
            try:
                if os.stat(path).st_ctime_ns > started_ns:
                    moved.append(path)
            except OSError:
                continue
        return moved

    def report(self, summary: Summary, *, dry_run: bool) -> None:
        work = " (about %.0f s of recorded work)" % summary.skipped_seconds
        if summary.skipped_empty:
            work += (", %d of which ran nothing in the run they rely on"
                     % summary.skipped_empty)
        if dry_run:
            would_run = "%d units" % summary.ran
            marks = []
            if summary.last_empty:
                marks.append("%d of which ran nothing at their last run"
                             % summary.last_empty)
            if summary.last_all_skipped:
                marks.append("%d of which skipped all their tests at their last run"
                             % summary.last_all_skipped)
            if marks:
                would_run += ", %s," % ", ".join(marks)
            self.say("Would run %s and skip %d%s." % (would_run, summary.skipped, work))
            return
        counts = ["%d passed" % summary.passed]
        if summary.empty:
            counts.append("%d ran nothing" % len(summary.empty))
        if summary.all_skipped:
            counts.append("%d skipped all their tests" % len(summary.all_skipped))
        counts.append("%d failed" % len(summary.failed))
        if summary.unsettled:
            counts.append("%d unsettled" % len(summary.unsettled))
        self.say("Ran %d units in %.0f s: %s. Skipped %d unchanged units%s." % (
            summary.ran, summary.ran_seconds, ", ".join(counts), summary.skipped, work))
        if summary.jobs > 1:
            # The time above is the units' own, each counted in full.
            shared = ("Up to %d at once within %.1f GiB, they took %.0f s of wall time; "
                      "the units running together held at most %.1f GiB, and %d ran alone"
                      % (summary.jobs, summary.budget_kib / GIB_KIB, summary.wall_seconds,
                         summary.held_kib / GIB_KIB, summary.alone))
            if summary.beside_seconds:
                shared += (", after %.0f s of attempts that failed beside others"
                           % summary.beside_seconds)
            self.say(shared + ".")
        for unit in summary.failed:
            self.say("  failed: %s" % unit)
        for unit in summary.all_skipped:
            self.say("  skipped all its tests: %s" % unit)
        for unit in summary.passed_alone:
            self.say("  failed beside other units and passed alone: %s" % unit)
        for unit in summary.missed:
            self.say("  MISSED INPUT: %s gave a result its key did not predict" % unit)


class Lock:
    """Only one selection run at a time, however many sessions are open."""

    def __init__(self, path: Path = RAM / "fe-test.lock"):
        self.path = path
        self.handle = None

    def __enter__(self) -> "Lock":
        self.handle = open(self.path, "w")
        try:
            fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.handle.close()
            raise SystemExit("Another test-selection run holds %s; wait for it." % self.path)
        return self

    def __exit__(self, *exc) -> None:
        fcntl.flock(self.handle, fcntl.LOCK_UN)
        self.handle.close()
