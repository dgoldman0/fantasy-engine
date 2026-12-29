# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Configurations as machines: finding them, their folders, the rebuild
rule, the server and viewer they run with, the port a forward takes and
keeps, new configurations, a build in development mode through the
workspace's Akashic image tool, and a machine whose web listener is
forwarded, built and run through the command, which serves a page to this
host from the address the command prints."""

from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from fantasy_engine import command, machines
from fantasy_engine.workspace import FANTASY_ENGINE_ROOT, workspace_root

MANIFEST = {
    "title": "Desktop",
    "storage": {"boot": "machine.img", "settings": "machine-settings.img",
                "system": "machine-system.img", "user": "machine-user.img"},
    "machine": {"ram_kib": 1024, "ext_mem_mib": 384, "vram_mib": 4,
                "full_cores": 1, "clusters": 0},
    "rich_terminal": {"policy": {"b": 2, "a": 1}, "retained_policy": {"c": 3}},
    "viewer": {"cols": 160, "rows": 48, "font_size": 16},
    "network": {"enabled": False, "local_access": False},
    "built_from": {"components": {"akashic": "a" * 40},
                   "configuration": {"sha256": "c", "folders_sha256": "d"}},
}


def _trees(root: Path, **sources) -> machines.Trees:
    return machines.Trees(root / "akashic", root / "megapad", root / "lm1",
                          sources=sources or {"akashic": "a" * 40}, development=False)


def _own(data: Path, name: str, text: str = "[configuration]\n") -> Path:
    folder = data / "configurations" / name
    folder.mkdir(parents=True)
    (folder / machines.CONFIGURATION_FILE).write_text(text)
    return folder


def test_the_catalog_holds_the_shipped_desktop_and_the_users_own(tmp_path):
    _own(tmp_path, "mine")
    names = {machine.name: machine for machine in machines.catalog(tmp_path)}
    assert not names["desktop"].own
    assert names["desktop"].configuration == machines.SHIPPED / "desktop" / "configuration.toml"
    assert names["desktop"].folder == tmp_path / "configurations" / "desktop"
    assert names["mine"].own and names["mine"].folder == tmp_path / "configurations" / "mine"
    assert machines.find("mine", tmp_path) == names["mine"]
    with pytest.raises(machines.MachineError, match="desktop, everyday, mine, publishing"):
        machines.find("absent", tmp_path)


def test_list_says_whether_each_is_built(tmp_path, capsys):
    folder = tmp_path / "configurations" / "desktop"
    folder.mkdir(parents=True)
    assert command.main(["list", "--data-dir", str(tmp_path)]) == 0
    assert "desktop  (shipped, not built)" in capsys.readouterr().out
    (folder / machines.MANIFEST_NAME).write_text(json.dumps(MANIFEST))
    assert command.main(["list", "--data-dir", str(tmp_path)]) == 0
    assert "desktop  (shipped, built)  Desktop" in capsys.readouterr().out


def test_the_server_runs_the_volumes_the_manifest_names(tmp_path):
    machine = machines.Machine("desktop", tmp_path / "c.toml", tmp_path / "desktop", own=False)
    trees = _trees(tmp_path)
    socket_path = tmp_path / "run" / "desktop.sock"
    command_line = machines.server_command(machine, trees, MANIFEST, socket_path)
    assert command_line[1:4] == [str(tmp_path / "megapad" / "megapad.py"), "--mode", "simulator"]

    def option(name):
        return command_line[command_line.index(name) + 1]

    assert option("--storage") == str(machine.folder / "machine.img")
    assert option("--user-storage") == str(machine.folder / "machine-user.img")
    assert option("--socket") == str(socket_path)
    assert (option("--ext-mem-mib"), option("--cores")) == ("384", "1")
    assert (option("--cols"), option("--rows")) == ("160", "48")
    assert option("--rich-terminal-policy") == '{"a":1,"b":2}'
    assert option("--retained-terminal-policy") == '{"c":3}'
    assert option("--chiplet") == str(tmp_path / "lm1" / "chiplet" / "build" / "lm1_chiplet.so")
    assert option("--chiplet-config") == machines.LEVIATHAN_CHIPLET_CONFIG
    assert "--nic" not in command_line and "--debug-access" not in command_line

    networked = dict(MANIFEST, network={"enabled": True, "local_access": True})
    command_line = machines.server_command(machine, trees, networked, socket_path,
                                           debug_access=True)
    assert command_line[command_line.index("--nic") + 1] == "slirp"
    assert "--local-access" in command_line and "--debug-access" in command_line
    assert "--forward" not in command_line

    # A forward reaches the server as the host port it takes and the
    # machine's port the configuration names.
    forwarded = dict(MANIFEST, network={"enabled": True, "local_access": False,
                                        "forward_port": 80})
    command_line = machines.server_command(machine, trees, forwarded, socket_path,
                                           host_port=41234)
    assert command_line[command_line.index("--forward") + 1] == "41234:80"
    assert "--local-access" not in command_line
    with pytest.raises(machines.MachineError, match="needs a host port"):
        machines.server_command(machine, trees, forwarded, socket_path)

    viewer = machines.viewer_command(trees, MANIFEST, socket_path)
    assert viewer[viewer.index("--font-size") + 1] == "16"
    assert viewer[viewer.index("--title") + 1] == "Desktop"
    assert viewer[viewer.index("--font") + 1].endswith("assets/fonts/DejaVuSansMono.ttf")


def test_a_forward_keeps_its_port_while_nothing_else_holds_it(tmp_path):
    """The first run takes a free port of 127.0.0.1, which the folder keeps
    for the user alone; later runs take the same one while it is free, so
    the machine's address stays the same, and another when something else
    listens there, which is said and kept in its place."""
    folder = _own(tmp_path, "mine")
    machine = machines.find("mine", tmp_path)
    said = []
    port = machines.forward_port(machine, log=said.append)
    record = folder / machines.FORWARD_NAME
    assert json.loads(record.read_text()) == {"host_port": port}
    assert stat.S_IMODE(record.stat().st_mode) == 0o600
    assert machines.forward_port(machine, log=said.append) == port
    assert said == []
    assert machines.web_address(port) == f"http://127.0.0.1:{port}/"
    with socket.socket() as held:
        held.bind(("127.0.0.1", port))
        held.listen(1)
        moved = machines.forward_port(machine, log=said.append)
    assert moved != port
    assert said == [f"127.0.0.1:{port} is in use, so mine's web listener moves to "
                    f"127.0.0.1:{moved}; links to its old address no longer reach it"]
    assert json.loads(record.read_text()) == {"host_port": moved}
    assert machines.forward_port(machine, log=said.append) == moved
    # A record that holds no port is taken as none.
    record.write_text("{}")
    assert 1 <= machines.forward_port(machine, log=said.append) <= 65535
    assert len(said) == 1


def test_a_build_is_stale_when_what_it_was_built_from_changed(tmp_path, monkeypatch):
    folder = _own(tmp_path, "mine")
    machine = machines.find("mine", tmp_path)
    trees = _trees(tmp_path)
    said = {"sha256": "c", "folders_sha256": "d"}
    monkeypatch.setattr(machines, "check", lambda machine, source: dict(said))
    assert machines.stale(machine, trees) == "it has not been built"
    (folder / machines.MANIFEST_NAME).write_text(json.dumps(MANIFEST))
    assert machines.stale(machine, trees) == "a volume is missing"
    for name in MANIFEST["storage"].values():
        (folder / name).write_bytes(b"")
    assert machines.stale(machine, trees) is None
    assert machines.stale(machine, _trees(tmp_path, akashic="b" * 40)) == "a component changed"
    said["sha256"] = "changed"
    assert machines.stale(machine, trees) == "its configuration changed"
    said.update(sha256="c", folders_sha256="changed")
    assert machines.stale(machine, trees) == "the files its volumes start with changed"
    # A journey runs only a build for a journey, and a person's run never one.
    said.update(folders_sha256="d")
    assert machines.stale(machine, trees, journey=True) == (
        "it was built for use, not for a journey")
    journey = dict(MANIFEST, built_from=dict(MANIFEST["built_from"], journey=True))
    (folder / machines.MANIFEST_NAME).write_text(json.dumps(journey))
    assert machines.stale(machine, trees, journey=True) is None
    assert machines.stale(machine, trees) == "it was built for a journey"


def test_a_build_for_a_journey_asks_the_image_tool_for_one(tmp_path, monkeypatch):
    """build and run --journey reach the image tool's build as --journey,
    and a build without it does not ask."""

    folder = _own(tmp_path, "mine")
    machine = machines.find("mine", tmp_path)
    calls = []

    def tool(source, *arguments, capture=False, scratch=None):
        calls.append(arguments)
        (folder / machines.MANIFEST_NAME).write_text(json.dumps(MANIFEST))
        return subprocess.CompletedProcess(arguments, 0, "", "")

    monkeypatch.setattr(machines, "_tool", tool)
    monkeypatch.setattr(machines, "trees", lambda **ignored: _trees(tmp_path))
    assert command.main(["build", "mine", "--journey", "--data-dir", str(tmp_path)]) == 0
    assert calls[-1][0] == "build" and calls[-1][-1] == "--journey"
    assert command.main(["build", "mine", "--data-dir", str(tmp_path)]) == 0
    assert "--journey" not in calls[-1]
    served = []
    monkeypatch.setattr(machines, "run", lambda *args, **options: served.append(options) or 0)
    assert command.main(["run", "mine", "--no-viewer", "--journey",
                         "--data-dir", str(tmp_path)]) == 0
    assert served[-1]["journey"] is True and served[-1]["viewer"] is False


def test_new_copies_the_file_and_the_folders_beside_it(tmp_path, monkeypatch):
    folder = _own(tmp_path, "mine", "[configuration]\ntitle = \"Mine\"\n")
    (folder / "papers").mkdir()
    (folder / "papers" / "note.txt").write_text("a note\n")
    (folder / "lessons" / "one").mkdir(parents=True)
    (folder / "lessons" / "one" / "intro.f").write_text("\\ intro\n")
    original = machines.find("mine", tmp_path)
    # Folders a configuration's volumes start with: two beside it, one of
    # them listed twice, and one elsewhere, which stays where it is.
    elsewhere = tmp_path / "elsewhere"
    monkeypatch.setattr(machines, "check", lambda machine, source: {"folders": {
        "user": [{"path": "/documents", "from": str(folder / "papers")},
                 {"path": "/study", "from": str(folder / "papers")}],
        "system": [{"path": "/lessons", "from": str(folder / "lessons")},
                   {"path": "/far", "from": str(elsewhere)}],
    }})
    copy = machines.new("copy", original, _trees(tmp_path), tmp_path)
    assert copy.own and copy.configuration.read_text() == original.configuration.read_text()
    assert (copy.folder / "papers" / "note.txt").read_text() == "a note\n"
    assert (copy.folder / "lessons" / "one" / "intro.f").read_text() == "\\ intro\n"
    assert not (copy.folder / "elsewhere").exists()
    for path in (copy.folder, copy.folder / "papers"):
        assert stat.S_IMODE(path.stat().st_mode) == 0o700
    for path in (copy.configuration, copy.folder / "papers" / "note.txt"):
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    with pytest.raises(machines.MachineError, match="already named 'copy'"):
        machines.new("copy", original, _trees(tmp_path), tmp_path)
    with pytest.raises(machines.MachineError, match="lowercase letters"):
        machines.new("My Copy", original, _trees(tmp_path), tmp_path)


def _repository(path: Path) -> Path:
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    (path / "file").write_text("one\n")
    subprocess.run(["git", "-C", str(path), "add", "file"], check=True)
    subprocess.run(["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@t",
                    "commit", "-q", "-m", "one"], check=True)
    return path


def test_development_mode_uses_the_checkouts_as_they_stand(tmp_path):
    workspace = tmp_path / "workspace"
    for name in ("akashic", "megapad", "lm1"):
        _repository(workspace / name)
    with pytest.raises(machines.MachineError, match="_megaforth_native.*_mp64_slirp.*chiplet"):
        machines.trees(workspace=workspace)
    for stem in ("_megaforth_native", "_mp64_slirp"):
        (workspace / "megapad" / f"{stem}.cpython-313-x86_64-linux-gnu.so").write_bytes(b"")
    machines.chiplet_module(workspace / "lm1").parent.mkdir(parents=True)
    machines.chiplet_module(workspace / "lm1").write_bytes(b"")
    trees = machines.trees(workspace=workspace)
    assert trees.development and trees.akashic == workspace / "akashic"
    before = trees.sources["akashic"]
    (workspace / "akashic" / "file").write_text("two\n")
    after = machines.trees(workspace=workspace).sources["akashic"]
    assert after["head"] == before["head"] and after["changes"] != before["changes"]
    (workspace / "akashic" / "new").write_text("new\n")
    assert machines.trees(workspace=workspace).sources["akashic"] != after


READER = workspace_root() / "akashic" / "toolchain" / "image" / "configuration.py"


@pytest.mark.skipif(not READER.is_file(),
                    reason="the workspace's Akashic has no configuration reader")
def test_a_build_in_development_mode_keeps_the_user_volume(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    try:
        trees = machines.trees(workspace=workspace_root())
    except machines.MachineError as error:
        pytest.skip(str(error))
    folder = _own(tmp_path, "pad", (
        "[configuration]\nformat = 1\ntitle = \"Desk with Pad\"\n"
        "[[practice.entry]]\ncomponent = \"org.akashic.pad\"\n[volumes.user]\nsize-mib = 16\n"
    ))
    machine = machines.find("pad", tmp_path)
    built = machines.build(machine, trees, log=lambda message: None)
    assert built["built_from"]["components"] == dict(trees.sources)
    assert machines.stale(machine, trees) is None
    user = folder / built["storage"]["user"]
    with user.open("r+b") as volume:
        volume.seek(-4, os.SEEK_END)
        volume.write(b"mine")
    configuration = folder / machines.CONFIGURATION_FILE
    configuration.write_text(configuration.read_text().replace("Desk with Pad", "Pad"))
    assert machines.stale(machine, trees) == "its configuration changed"
    assert machines.build(machine, trees, log=lambda message: None)["title"] == "Pad"
    assert user.read_bytes()[-4:] == b"mine"


# A Practice that serves a site: Streams opens, Desk lends it the web
# listener, and the site binding gives it the user volume's /site, which
# starts with one page.  The machine's port 80 is forwarded.
SITE_CONFIGURATION = """\
[configuration]
format = 1
title = "Site"

[[practice.entry]]
component = "org.akashic.streams"

[[practice.lend]]
service = "org.akashic.web.listener"
component = "org.akashic.streams"

[[practice.binding]]
name = "site"
label = "Website"
volume = "user"
folder = "/site"
access = "writable"
roles = ["site"]
writers = ["org.akashic.streams"]

[network]
enabled = true

[[network.forward]]
guest-port = 80

[volumes.user]
size-mib = 16

[[volumes.user.folder]]
path = "/site"
from = "site"
"""
SITE_PAGE = b"<!doctype html>\n<title>Forwarded</title>\n<p>Served through the forward.</p>\n"
ADDRESS = re.compile(r"site's web listener is at http://127\.0\.0\.1:(\d+)/$", re.M)
SERVING = re.compile(r"^Serving site on (\S+); Ctrl\+C stops it$", re.M)


def _get(port: int, host: str | None = None) -> tuple[int, bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        connection.request("GET", "/", headers={"Host": host or f"127.0.0.1:{port}"})
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def _listening_on(port: int) -> set[str]:
    """The addresses any socket of this host listens on at PORT."""

    found = set()
    for table, family in (("tcp", socket.AF_INET), ("tcp6", socket.AF_INET6)):
        for line in Path(f"/proc/net/{table}").read_text().splitlines()[1:]:
            fields = line.split()
            address, hex_port = fields[1].split(":")
            if fields[3] != "0A" or int(hex_port, 16) != port:
                continue
            raw = bytes.fromhex(address)
            raw = raw[::-1] if family == socket.AF_INET else b"".join(
                raw[i:i + 4][::-1] for i in range(0, 16, 4))
            found.add(socket.inet_ntop(family, raw))
    return found


def _screen(socket_path: str) -> str:
    """The machine's screen as text, which a server with debugging access
    answers over its socket."""

    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(20)
        client.connect(socket_path)
        client.sendall(b'{"id":1,"method":"text","params":{}}\n')
        with client.makefile("rb") as reader:
            answer = json.loads(reader.readline())
    assert answer.get("ok"), answer
    return answer["result"]["text"]


class _CommandRun:
    """`fantasy-engine run site --no-viewer --debug-access` over the
    workspace, its output in a file."""

    def __init__(self, data: Path, runtime: Path, log: Path):
        self.log = log
        with log.open("w") as stream:
            self.process = subprocess.Popen(
                [sys.executable, "-u", "-m", "fantasy_engine.command", "run", "site",
                 "--no-viewer", "--debug-access", "--workspace", str(workspace_root()),
                 "--data-dir", str(data)],
                cwd=FANTASY_ENGINE_ROOT, stdout=stream, stderr=subprocess.STDOUT,
                env={**os.environ, "XDG_RUNTIME_DIR": str(runtime)})

    def output(self) -> str:
        return self.log.read_text(errors="replace")

    def wait_for(self, pattern: re.Pattern, seconds: float) -> re.Match:
        deadline = time.monotonic() + seconds
        while (match := pattern.search(self.output())) is None:
            assert self.process.poll() is None, self.output()[-4000:]
            assert time.monotonic() < deadline, self.output()[-4000:]
            time.sleep(0.1)
        return match

    def screen_shows(self, socket_path: str, text: str, seconds: float) -> None:
        """Wait until the machine's screen shows TEXT."""

        deadline = time.monotonic() + seconds
        while text not in (screen := _screen(socket_path)):
            assert self.process.poll() is None, self.output()[-4000:]
            assert time.monotonic() < deadline, screen
            time.sleep(0.2)

    def page(self, port: int, seconds: float) -> tuple[int, bytes]:
        """The site's root page, once the machine's listener answers."""

        deadline = time.monotonic() + seconds
        while True:
            try:
                answer = _get(port)
                if answer[0] == 200:
                    return answer
            except (OSError, http.client.HTTPException):
                pass
            assert self.process.poll() is None, self.output()[-4000:]
            assert time.monotonic() < deadline, self.output()[-4000:]
            time.sleep(0.2)

    def stop(self) -> int:
        if self.process.poll() is None:
            self.process.send_signal(signal.SIGINT)
            try:
                self.process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        return self.process.returncode


@pytest.mark.skipif(not READER.is_file(),
                    reason="the workspace's Akashic has no configuration reader")
def test_a_forwarded_site_is_served_at_the_address_the_command_prints(tmp_path, request):
    """A configuration whose web listener is forwarded, built and run
    through the command in development mode, and one that sets the
    listener's settings itself refused: the command prints an address
    on 127.0.0.1, the only address that listens, and the server warns of
    it; a page of the site the Practice binds comes back from Desk's
    listener through the forward, for either name of the loopback, and a
    request naming another host is refused; Desk's first frame says the
    listener is reachable there; and the next run keeps the address."""
    try:
        trees = machines.trees(workspace=workspace_root())
    except machines.MachineError as error:
        pytest.skip(str(error))
    data = tmp_path / "data"
    # The forward is the one key that states the listener's port: a
    # configuration that sets Desk's [desk.web] itself is refused.
    own = _own(data, "own-port", (
        '[configuration]\nformat = 1\ntitle = "Own port"\n'
        '[[practice.entry]]\ncomponent = "org.akashic.streams"\n'
        '[desk.web]\nlisten-port = 80\nauthority = "127.0.0.1:8080"\n'))
    with pytest.raises(machines.MachineError, match=r"desk.web is set through \[\[network.forward\]\]"):
        machines.check(machines.find("own-port", data), trees)
    shutil.rmtree(own)
    folder = data / "configurations" / "site"
    (folder / "site").mkdir(parents=True)
    (folder / machines.CONFIGURATION_FILE).write_text(SITE_CONFIGURATION)
    (folder / "site" / "index.html").write_bytes(SITE_PAGE)
    for path in (data, data / "configurations", folder, folder / "site"):
        path.chmod(0o700)
    # A socket's path must fit in 108 bytes, which tmp_path's may not.
    runtime = Path(tempfile.mkdtemp(prefix="fe-run-"))
    request.addfinalizer(lambda: shutil.rmtree(runtime, ignore_errors=True))

    run = _CommandRun(data, runtime, tmp_path / "first.log")
    try:
        port = int(run.wait_for(ADDRESS, 900).group(1))
        socket_path = run.wait_for(SERVING, 60).group(1)
        assert json.loads((folder / machines.FORWARD_NAME).read_text()) == {"host_port": port}
        run.screen_shows(socket_path, "The web listener is reachable from outside the machine "
                                      f"at 127.0.0.1:{port}.", 300)
        assert run.page(port, 300) == (200, SITE_PAGE)
        assert _listening_on(port) == {"127.0.0.1"}
        assert _get(port, host=f"localhost:{port}") == (200, SITE_PAGE)
        assert _get(port, host="elsewhere.test")[0] == 421
        warning = (f"[shared] warning: Port 80 of the machine is reachable at "
                   f"127.0.0.1:{port}: any program on this computer")
        assert warning in run.output()
    finally:
        assert run.stop() == 130, run.output()[-4000:]
    assert _listening_on(port) == set()

    # The next run, with the first one's connections still closing on the
    # port, keeps the address, which the settings name again.
    again = _CommandRun(data, runtime, tmp_path / "second.log")
    try:
        assert int(again.wait_for(ADDRESS, 300).group(1)) == port
        assert again.page(port, 300) == (200, SITE_PAGE)
        assert "is in use" not in again.output()
    finally:
        assert again.stop() == 130, again.output()[-4000:]


def test_run_refuses_files_another_account_could_read(tmp_path, monkeypatch):
    folder = _own(tmp_path, "mine")
    machine = machines.find("mine", tmp_path)
    (folder / machines.MANIFEST_NAME).write_text(json.dumps(MANIFEST))
    for name in MANIFEST["storage"].values():
        (folder / name).write_bytes(b"")
    for path in (folder, *folder.iterdir()):
        path.chmod(0o700 if path.is_dir() else 0o600)
    assert machines.exposed(machine, MANIFEST) == []
    (folder / "machine-user.img").chmod(0o644)
    folder.chmod(0o755)
    found = machines.exposed(machine, MANIFEST)
    assert len(found) == 2
    assert any("machine-user.img is open to other accounts (mode 644" in line for line in found)

    def no_server(*args, **kwargs):
        raise AssertionError("an exposed machine starts no server")

    monkeypatch.setattr(machines, "stale", lambda machine, source, journey=False: None)
    monkeypatch.setattr(machines.subprocess, "Popen", no_server)
    with pytest.raises(machines.MachineError, match="must be the user's alone"):
        machines.run(machine, _trees(tmp_path), data_dir=tmp_path)


FAKE_PROGRAM = """\
import json, os, signal, socket, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import helper  # a module of the tree, whose bytecode a run must not cache
with tempfile.NamedTemporaryFile(prefix="{name}-") as temporary:
    record = {{"temporary": temporary.name, "no_bytecode": sys.dont_write_bytecode}}
with open(os.path.join(os.environ["RECORD"], "{name}.json"), "w") as stream:
    json.dump(record, stream)
if "{name}" == "server":
    path = sys.argv[sys.argv.index("--socket") + 1]
    listener = socket.socket(socket.AF_UNIX)
    listener.bind(path)
    listener.listen()
    signal.signal(signal.SIGTERM, lambda *ignored: sys.exit(0))
    while True:
        time.sleep(0.05)
"""


def test_a_run_writes_nothing_outside_the_configurations_folder(tmp_path, monkeypatch, request):
    trees = _trees(tmp_path / "trees")
    trees.megapad.mkdir(parents=True)
    (trees.megapad / "helper.py").write_text("VALUE = 1\n")
    (trees.megapad / "megapad.py").write_text(FAKE_PROGRAM.format(name="server"))
    (trees.megapad / "session_viewer.py").write_text(FAKE_PROGRAM.format(name="viewer"))
    folder = _own(tmp_path / "data", "mine")
    machine = machines.find("mine", tmp_path / "data")
    (folder / machines.MANIFEST_NAME).write_text(json.dumps(MANIFEST))
    for name in MANIFEST["storage"].values():
        (folder / name).write_bytes(b"")
    for path in (folder, *folder.iterdir()):
        path.chmod(0o700 if path.is_dir() else 0o600)
    record = tmp_path / "record"
    record.mkdir()
    monkeypatch.setenv("RECORD", str(record))
    # A socket's path must fit in 108 bytes, which tmp_path's may not.
    runtime = Path(tempfile.mkdtemp(prefix="fe-run-"))
    request.addfinalizer(lambda: shutil.rmtree(runtime, ignore_errors=True))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime))
    monkeypatch.delenv("PYTHONDONTWRITEBYTECODE", raising=False)
    monkeypatch.setattr(machines, "stale", lambda machine, source, journey=False: None)
    monkeypatch.setattr(machines, "host_time_zone", lambda: "EST5EDT,M3.2.0,M11.1.0")
    tools = []

    def tool(source, *arguments, capture=False, scratch=None):
        tools.append((arguments, scratch))
        return subprocess.CompletedProcess(arguments, 0, "", "")

    monkeypatch.setattr(machines, "_tool", tool)

    assert machines.run(machine, trees, data_dir=tmp_path / "data",
                        log=lambda message: None) == 0
    assert tools == [(("settings", str(machine.configuration), str(folder / machines.IMAGE_NAME),
                       "--time-zone", "EST5EDT,M3.2.0,M11.1.0"),
                      folder / machines.SCRATCH_NAME)]
    for name in ("server", "viewer"):
        seen = json.loads((record / f"{name}.json").read_text())
        assert Path(seen["temporary"]).parent == folder / machines.SCRATCH_NAME, name
        assert seen["no_bytecode"], name
    assert not (trees.megapad / "__pycache__").exists()
    assert not (folder / machines.SCRATCH_NAME).exists()


RECORDING_SERVER = """\
import json, os, signal, socket, sys, time
with open(os.path.join(os.environ["RECORD"], "server.json"), "w") as stream:
    json.dump(sys.argv[1:], stream)
path = sys.argv[sys.argv.index("--socket") + 1]
if os.path.exists(path):
    os.unlink(path)  # the last run's, as MegaPad's server replaces it
listener = socket.socket(socket.AF_UNIX)
listener.bind(path)
listener.listen()
signal.signal(signal.SIGTERM, lambda *ignored: sys.exit(0))
while True:
    time.sleep(0.05)
"""


def test_a_run_that_forwards_writes_the_address_and_prints_it(tmp_path, monkeypatch, request):
    """Before the machine starts, a run that forwards a port takes its host
    port, has the image tool write the address into the settings volume
    and starts the server forwarding it; once the server serves, it says
    where the web listener is."""
    trees = _trees(tmp_path / "trees")
    trees.megapad.mkdir(parents=True)
    (trees.megapad / "megapad.py").write_text(RECORDING_SERVER)
    (trees.megapad / "session_viewer.py").write_text("")
    folder = _own(tmp_path / "data", "mine")
    machine = machines.find("mine", tmp_path / "data")
    built = dict(MANIFEST, network={"enabled": True, "local_access": False, "forward_port": 80})
    (folder / machines.MANIFEST_NAME).write_text(json.dumps(built))
    for name in MANIFEST["storage"].values():
        (folder / name).write_bytes(b"")
    for path in (folder, *folder.iterdir()):
        path.chmod(0o700 if path.is_dir() else 0o600)
    record = tmp_path / "record"
    record.mkdir()
    monkeypatch.setenv("RECORD", str(record))
    runtime = Path(tempfile.mkdtemp(prefix="fe-run-"))
    request.addfinalizer(lambda: shutil.rmtree(runtime, ignore_errors=True))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime))
    monkeypatch.setattr(machines, "stale", lambda machine, source, journey=False: None)
    monkeypatch.setattr(machines, "host_time_zone", lambda: "EST5EDT,M3.2.0,M11.1.0")
    tools = []

    def tool(source, *arguments, capture=False, scratch=None):
        tools.append(arguments)
        return subprocess.CompletedProcess(arguments, 0, "", "")

    monkeypatch.setattr(machines, "_tool", tool)
    said = []
    assert machines.run(machine, trees, data_dir=tmp_path / "data", log=said.append) == 0
    port = json.loads((folder / machines.FORWARD_NAME).read_text())["host_port"]
    assert tools == [("settings", str(machine.configuration), str(folder / machines.IMAGE_NAME),
                      "--host-port", str(port), "--time-zone", "EST5EDT,M3.2.0,M11.1.0")]
    served = json.loads((record / "server.json").read_text())
    assert served[served.index("--forward") + 1] == f"{port}:80"
    assert said == [f"mine's web listener is at http://127.0.0.1:{port}/"]
    # The next run keeps the address.
    assert machines.run(machine, trees, data_dir=tmp_path / "data", log=said.append) == 0
    served = json.loads((record / "server.json").read_text())
    assert served[served.index("--forward") + 1] == f"{port}:80"
    # The image tool's refusal stops the run before the machine starts.
    monkeypatch.setattr(machines, "_tool", lambda source, *arguments, capture=False, scratch=None:
                        subprocess.CompletedProcess(arguments, 1, "", "error: no room\n"))
    (record / "server.json").unlink()
    with pytest.raises(machines.MachineError, match="could not write mine's settings: no room"):
        machines.run(machine, trees, data_dir=tmp_path / "data", log=said.append)
    assert not (record / "server.json").exists()


def _tzif_v2(footer: str) -> bytes:
    header = b"TZif2" + bytes(39)
    return header + header + b"\n" + footer.encode("ascii") + b"\n"


def test_host_time_zone_reads_tz_and_localtime_and_falls_back(tmp_path):
    """host_time_zone reads TZ (empty, direct POSIX TZ, or zoneinfo file),
    then /etc/localtime's TZif v2+ footer, and falls back cleanly to a fixed
    offset POSIX TZ string when no TZif rule is present."""
    tzdir = tmp_path / "zoneinfo"
    (tzdir / "America").mkdir(parents=True)
    (tzdir / "America" / "New_York").write_bytes(_tzif_v2("EST5EDT,M3.2.0,M11.1.0"))
    (tzdir / "UTC").write_bytes(_tzif_v2("UTC0"))
    localtime = tmp_path / "localtime"
    localtime.write_bytes(_tzif_v2("CET-1CEST,M3.5.0,M10.5.0/3"))

    # TZ unset reads /etc/localtime footer.
    assert machines.host_time_zone(
        environ={}, localtime=localtime, tzpath=(tzdir,)
    ) == "CET-1CEST,M3.5.0,M10.5.0/3"
    # TZ="" means UTC0.
    assert machines.host_time_zone(
        environ={"TZ": ""}, localtime=localtime, tzpath=(tzdir,)
    ) == "UTC0"
    # Direct POSIX TZ passes through unchanged.
    assert machines.host_time_zone(
        environ={"TZ": "<+0530>-5:30"}, localtime=localtime, tzpath=(tzdir,)
    ) == "<+0530>-5:30"
    # Colon-prefixed and bare IANA names look up TZif footers.
    assert machines.host_time_zone(
        environ={"TZ": ":America/New_York"}, localtime=localtime, tzpath=(tzdir,)
    ) == "EST5EDT,M3.2.0,M11.1.0"
    assert machines.host_time_zone(
        environ={"TZ": "America/New_York"}, localtime=localtime, tzpath=(tzdir,)
    ) == "EST5EDT,M3.2.0,M11.1.0"
    assert machines.host_time_zone(
        environ={"TZ": "UTC"}, localtime=localtime, tzpath=(tzdir,)
    ) == "UTC0"
    # TZif v1 or missing localtime falls back to a valid fixed-offset POSIX TZ.
    v1 = tmp_path / "v1"
    v1.write_bytes(b"TZif\x00" + bytes(39))
    fallback = machines.host_time_zone(environ={}, localtime=v1, tzpath=())
    assert machines._is_posix_tz(fallback)
    missing = machines.host_time_zone(environ={}, localtime=tmp_path / "missing", tzpath=())
    assert machines._is_posix_tz(missing)

    # Fixed-offset formatting covers UTC, west, east, half-hours, and seconds.
    assert machines._fixed_offset_tz(0) == "UTC0"
    assert machines._fixed_offset_tz(-5 * 3600) == "<-05>5"
    assert machines._fixed_offset_tz(9 * 3600) == "<+09>-9"
    assert machines._fixed_offset_tz(5 * 3600 + 30 * 60) == "<+0530>-5:30"
    assert machines._fixed_offset_tz(-(30 * 60)) == "<-0030>0:30"
    assert machines._fixed_offset_tz(3 * 3600 + 15 * 60 + 7) == "<+031507>-3:15:07"
    for secs in (0, -5 * 3600, 9 * 3600, 5 * 3600 + 30 * 60, -1800, 3 * 3600 + 907):
        assert machines._is_posix_tz(machines._fixed_offset_tz(secs))


def test_a_configuration_another_command_holds_is_refused(tmp_path, capsys):
    _own(tmp_path, "mine")
    machine = machines.find("mine", tmp_path)
    with machines.in_use(machine):
        for subcommand in ("build", "run"):
            assert command.main([subcommand, "mine", "--data-dir", str(tmp_path)]) == 1
            assert "mine is in use" in capsys.readouterr().err
    assert stat.S_IMODE((machine.folder / machines.LOCK_NAME).stat().st_mode) == 0o600
    with machines.in_use(machine):
        pass


def test_the_commands_lines_reach_a_pipe_as_it_prints_them(tmp_path, monkeypatch):
    """A driver reads where a machine serves from the command's output while
    the command runs, so each line must leave the buffer when printed."""

    import io

    written = io.BytesIO()
    monkeypatch.setattr(command.sys, "stdout", io.TextIOWrapper(written, encoding="utf-8"))
    assert command.main(["list", "--data-dir", str(tmp_path)]) == 0
    assert b"desktop  (shipped, not built)" in written.getvalue()


def test_the_command_creates_files_for_the_user_alone(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setitem(command._COMMANDS, "list",
                        lambda args: seen.append(os.umask(0o077)) or 0)
    previous = os.umask(0o022)
    try:
        assert command.main(["list", "--data-dir", str(tmp_path)]) == 0
        assert seen == [0o077]
        assert os.umask(0o022) == 0o022
    finally:
        os.umask(previous)
