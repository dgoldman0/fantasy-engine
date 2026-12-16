# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Units running at once: the memory budget, the units that run alone or
hold a resource exclusively, the order, stopping, and running again alone."""

import io
import os
import signal
import subprocess
import sys
import textwrap
import threading
import time

import pytest

from fantasy_engine.testing import runner as runner_module
from fantasy_engine.testing import suites
from fantasy_engine.testing.runner import Attempt, Runner
from fantasy_engine.testing.store import Result, Store
from fantasy_engine.testing.suites import PytestRepo

MIB = 1024  # KiB

# Each unit notes when it starts, with its TMPDIR, and when it ends, in a
# log beside the store, whose folder the recording leaves out.  The waits
# are static so that a unit's inputs never change.
UNIT = """
    import os
    import time

    def _note(text):
        with open({log!r}, "a") as out:
            out.write(text + "\\n")

    def test_{name}():
        _note("start {name} %r %s" % (time.time(), os.environ["TMPDIR"]))
        time.sleep({seconds})
        {body}
        _note("end {name} %r" % time.time())
"""


class ParallelRepo(PytestRepo):
    """A repository whose units named in HOLDING share one lock."""

    name = "par"

    def __init__(self, root, holding=()):
        super().__init__(root)
        self.holding = set(holding)

    def exclusive(self, unit):
        return "the demo lock" if unit.name in self.holding else None


@pytest.fixture
def store(tmp_path):
    store = Store(tmp_path / "store" / "records.sqlite3")
    yield store
    store.close()


@pytest.fixture
def make_repo(tmp_path):
    """make_repo({name: seconds or (seconds, body)}, holding=()) builds a
    committed repository of one unit per name."""
    log = tmp_path / "store" / "events.log"
    log.parent.mkdir(parents=True, exist_ok=True)

    def make(units, holding=()):
        root = tmp_path / "par"
        (root / "tests").mkdir(parents=True, exist_ok=True)
        for name, spec in units.items():
            seconds, body = spec if isinstance(spec, tuple) else (spec, "pass")
            (root / "tests" / ("test_%s.py" % name)).write_text(textwrap.dedent(
                UNIT.format(log=str(log), name=name, seconds=seconds, body=body)))
        git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(git + ["init", "-q"], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "units"], check=True)
        return ParallelRepo(root, {"tests/test_%s.py" % name for name in holding})

    make.log = log
    return make


def unit_id(name):
    return "par:tests/test_%s.py" % name


def run(repo, store, tmp_path, **options):
    out = io.StringIO()
    runner = Runner(store, repos=[repo], out=out, scratch=tmp_path / "scratch",
                    partial_root=tmp_path / "partial")
    summary = runner.run(repo.units(), **options)
    return summary, out.getvalue()


def events(log):
    """Each unit's start and end times and its TMPDIR, from the log."""
    spans = {}
    for line in log.read_text().splitlines():
        kind, name, when, *rest = line.split()
        span = spans.setdefault(name, {})
        span[kind] = float(when)
        if rest:
            span["tmp"] = rest[0]
    return spans


def overlap(spans, a, b):
    return spans[a]["start"] < spans[b]["end"] and spans[b]["start"] < spans[a]["end"]


def seed(store, peaks_mib):
    for name, mib in peaks_mib.items():
        store.record_peak(unit_id(name), mib * MIB, "seed")


def test_units_share_the_machine_within_the_budget(make_repo, store, tmp_path):
    repo = make_repo({"a": 1.5, "b": 1.5, "c": 1.5})
    seed(store, {"a": 100, "b": 100, "c": 100})
    summary, text = run(repo, store, tmp_path, jobs=3, memory_gib=1)
    spans = events(make_repo.log)
    assert overlap(spans, "a", "b") and overlap(spans, "b", "c") and overlap(spans, "a", "c")
    # Each unit in flight has a folder of its own.
    assert len({span["tmp"] for span in spans.values()}) == 3
    assert summary.passed == 3 and summary.alone == 0 and not summary.failed
    assert summary.wall_seconds < 4.5
    assert "Up to 3 at once within 1.0 GiB, they took" in text
    # The record now holds each unit's measured peak in place of the seed.
    peaks = store.peaks()
    assert all(0 < peaks[unit_id(name)] for name in "abc")
    assert {row[0] for row in store.db.execute("SELECT run_id FROM peaks")} != {"seed"}


def test_the_budget_keeps_heavy_units_apart(make_repo, store, tmp_path):
    repo = make_repo({"heavy1": 1.0, "heavy2": 1.0, "light": 1.0})
    seed(store, {"heavy1": 600, "heavy2": 600, "light": 100})
    summary, _ = run(repo, store, tmp_path, jobs=3, memory_gib=1)
    spans = events(make_repo.log)
    assert not overlap(spans, "heavy1", "heavy2")
    assert overlap(spans, "heavy1", "light") or overlap(spans, "heavy2", "light")
    assert summary.passed == 3


def test_units_that_run_alone_go_first_and_share_with_nothing(
        make_repo, store, tmp_path, monkeypatch):
    repo = make_repo({"journey": 0.8, "unmeasured": 0.8, "c": 1.0, "d": 1.0})
    monkeypatch.setitem(suites.RUN_ALONE, unit_id("journey"),
                        "its journey takes most of its guard")
    # The journey, c and d have recorded peaks; "unmeasured" has none.
    seed(store, {"journey": 100, "c": 100, "d": 100})
    summary, text = run(repo, store, tmp_path, jobs=3, memory_gib=1)
    spans = events(make_repo.log)
    for lone in ("journey", "unmeasured"):
        assert not any(overlap(spans, lone, other) for other in spans if other != lone)
        assert spans[lone]["end"] <= min(spans["c"]["start"], spans["d"]["start"])
    assert overlap(spans, "c", "d")
    assert summary.alone == 2
    assert "%s  no passing run on record -> passed in" % unit_id("journey") in text
    assert text.count(", alone") == 2


def test_units_holding_one_resource_never_overlap(make_repo, store, tmp_path):
    repo = make_repo({"x": 1.0, "y": 1.0, "z": 2.5}, holding=("x", "y"))
    seed(store, {"x": 100, "y": 100, "z": 100})
    summary, _ = run(repo, store, tmp_path, jobs=3, memory_gib=1)
    spans = events(make_repo.log)
    assert not overlap(spans, "x", "y")
    assert overlap(spans, "x", "z") and overlap(spans, "y", "z")
    assert summary.passed == 3


def test_the_longest_recorded_units_start_first(make_repo, store, tmp_path, monkeypatch):
    repo = make_repo({"a": 0.5, "b": 0.5, "c": 0.5})
    seed(store, {"a": 100, "b": 100, "c": 100})
    # Results that are no pass give the units recorded durations alone.
    for name, seconds in (("a", 2.0), ("b", 30.0), ("c", 9.0)):
        store.record(Result(unit_id(name), "seeded", "failed", seconds, time.time(), "",
                            {"files": {}, "listings": {}, "metadata": {}, "state": [],
                             "unrecordable": []}, ""))
    started = []
    real = Runner.start

    def start(self, plan, *args, **kwargs):
        started.append(plan.unit.id)
        return real(self, plan, *args, **kwargs)

    monkeypatch.setattr(Runner, "start", start)
    run(repo, store, tmp_path, jobs=2, memory_gib=1)
    assert started == [unit_id(name) for name in ("b", "c", "a")]
    # Without --jobs the units run in their order.
    started.clear()
    run(repo, store, tmp_path, full=True)
    assert started == [unit_id(name) for name in ("a", "b", "c")]


def test_a_chain_of_units_holding_one_resource_counts_by_its_length(
        make_repo, store, tmp_path, monkeypatch):
    # x and y run one after the other, 6 s together, so they start before
    # z, whose 5 s is longer than either alone.
    repo = make_repo({"x": 0.2, "y": 0.2, "z": 0.2}, holding=("x", "y"))
    seed(store, {"x": 100, "y": 100, "z": 100})
    for name, seconds in (("x", 3.0), ("y", 3.0), ("z", 5.0)):
        store.record(Result(unit_id(name), "seeded", "failed", seconds, time.time(), "",
                            {"files": {}, "listings": {}, "metadata": {}, "state": [],
                             "unrecordable": []}, ""))
    started = []
    real = Runner.start

    def start(self, plan, *args, **kwargs):
        started.append(plan.unit.id)
        return real(self, plan, *args, **kwargs)

    monkeypatch.setattr(Runner, "start", start)
    run(repo, store, tmp_path, jobs=2, memory_gib=1)
    assert started == [unit_id(name) for name in ("x", "z", "y")]


def test_a_dry_run_names_the_units_that_would_run_alone(make_repo, store, tmp_path):
    repo = make_repo({"a": 0, "b": 0})
    seed(store, {"a": 100})
    _, text = run(repo, store, tmp_path, jobs=3, dry_run=True)
    assert "RUN?  %s  no passing run on record\n" % unit_id("a") in text
    assert ("RUN?  %s  no passing run on record; it would run alone: it has no "
            "recorded peak" % unit_id("b")) in text
    _, text = run(repo, store, tmp_path, dry_run=True)
    assert "alone" not in text


def test_a_unit_that_fails_beside_others_runs_again_alone(make_repo, store, tmp_path):
    busy = tmp_path / "store" / "busy"
    # "fragile" fails while "busy" runs; os.path.exists raises no audit
    # event, so the marker is no input of either.
    repo = make_repo({
        "busy": (0, "open(%r, 'w').close(); time.sleep(2.0); os.remove(%r)"
                 % (str(busy), str(busy))),
        "fragile": (0.6, "assert not os.path.exists(%r)" % str(busy)),
    })
    seed(store, {"busy": 100, "fragile": 100})
    summary, text = run(repo, store, tmp_path, jobs=2, memory_gib=1)
    assert summary.passed_alone == [unit_id("fragile")]
    assert not summary.failed and summary.passed == 2
    assert "note: %s failed in" % unit_id("fragile") in text
    assert "it runs again alone" in text
    line = next(line for line in text.splitlines()
                if line.startswith("RUN   %s" % unit_id("fragile")))
    assert "passed in" in line and ", alone" in line
    assert "beside other units it had failed in" in line
    assert "failed beside other units and passed alone: %s" % unit_id("fragile") in text
    # Only the result alone is recorded; the first attempt's log stays.
    assert store.latest(unit_id("fragile")).outcome == "passed"
    assert list((tmp_path / "fe-test-logs").rglob("*test_fragile.py.beside.log"))


@pytest.mark.parametrize("signum", [signal.SIGINT, signal.SIGTERM])
def test_an_interrupt_stops_every_unit_in_flight_and_keeps_their_partial_records(
        make_repo, store, tmp_path, signum):
    markers = {name: tmp_path / "store" / ("%s-waits" % name) for name in ("p", "q")}
    repo = make_repo({"p": 0, "q": 0})
    # Each unit passes a first test, then waits in a second.
    for name, marker in markers.items():
        path = repo.root / "tests" / ("test_%s.py" % name)
        path.write_text(path.read_text() + textwrap.dedent("""
            def test_{name}_waits():
                open({marker!r}, "w").close()
                time.sleep(60)
        """).format(name=name, marker=str(marker)))
    git = ["git", "-C", str(repo.root), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(git + ["commit", "-q", "-am", "waits"], check=True)
    seed(store, {"p": 100, "q": 100})

    def interrupt():
        deadline = time.monotonic() + 60
        while not all(marker.exists() for marker in markers.values()):
            if time.monotonic() > deadline:
                break
            time.sleep(0.05)
        os.kill(os.getpid(), signum)

    out = io.StringIO()
    runner = Runner(store, repos=[repo], out=out, scratch=tmp_path / "scratch",
                    partial_root=tmp_path / "partial")
    signaller = threading.Thread(target=interrupt)
    signaller.start()
    try:
        with pytest.raises(KeyboardInterrupt):
            runner.run(repo.units(), jobs=2, memory_gib=1)
    finally:
        signaller.join()
    text = out.getvalue()
    assert text.count("STOP  ") == 2
    for unit in repo.units():
        partial = runner.partial(unit)
        pid = int((partial / "pid").read_text())
        assert not os.path.exists("/proc/%d" % pid)
        passed = (partial / "passed").read_text().split()
        assert passed == ["%s::test_%s" % (unit.name, unit.name[len("tests/test_"):-3])]
    # Each resumes after the test it passed.
    _, text = run(repo, store, tmp_path, jobs=2, memory_gib=1, dry_run=True)
    assert text.count("resumes after 1 passed tests") == 2


def test_the_sample_counts_every_process_of_the_unit_and_its_files(tmp_path, store):
    """A unit's processes, whether in its session or started into a session
    of their own, and its files in RAM all count toward what it holds."""
    holder = ("import subprocess, sys, time\n"
              "block = b'x' * (48 << 20)\n"
              "child = subprocess.Popen([sys.executable, '-c', "
              "\"import time; block = b'y' * (48 << 20); time.sleep(30)\"], "
              "start_new_session=True)\n"
              "time.sleep(30)\n")
    tmp = tmp_path / "unit-tmp"
    tmp.mkdir()
    with open(tmp / "image", "wb") as image:
        for _ in range(32):
            image.write(b"z" * (1 << 20))
    process = subprocess.Popen([sys.executable, "-c", holder], start_new_session=True)
    try:
        attempt = Attempt(None, 0, tmp, tmp / "log", process, 0, 0, 0, None, False)
        runner = Runner(store, repos=[], out=io.StringIO(), scratch=tmp_path / "scratch",
                        partial_root=tmp_path / "partial")
        deadline = time.monotonic() + 20
        while attempt.held_kib < (48 + 48 + 32) * MIB and time.monotonic() < deadline:
            runner.sample([attempt])
            time.sleep(0.2)
        assert attempt.held_kib >= (48 + 48 + 32) * MIB
        assert attempt.peak_kib >= attempt.held_kib and runner.held_kib >= attempt.held_kib
    finally:
        table = runner_module._process_table()
        for pid, (parent, session, _) in table.items():
            if parent == process.pid:
                os.kill(pid, signal.SIGKILL)
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
