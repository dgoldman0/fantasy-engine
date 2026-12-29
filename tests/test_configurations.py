# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""The configurations this repository ships read cleanly with the image
tool of the workspace's Akashic (python3 -m toolchain.image check), and the
sample folders beside them hold files a volume can take."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib

import pytest

from fantasy_engine import machines
from fantasy_engine.workspace import FANTASY_ENGINE_ROOT, workspace_root

SHIPPED = FANTASY_ENGINE_ROOT / "configurations"
CONFIGURATIONS = sorted(SHIPPED.glob("*/configuration.toml"))
# Library's bounds on a document it imports: its title, the file's name,
# and its text.
LIBRARY_TITLE_BYTES = 128
LIBRARY_TEXT_BYTES = 65536


def test_the_desktop_ships():
    assert FANTASY_ENGINE_ROOT / "configurations" / "desktop" / "configuration.toml" in CONFIGURATIONS


@pytest.mark.parametrize("path", CONFIGURATIONS, ids=lambda path: path.parent.name)
def test_a_shipped_configuration_reads(path):
    akashic = workspace_root() / "akashic"
    if not (akashic / "toolchain" / "image" / "configuration.py").is_file():
        pytest.skip("the workspace's Akashic has no configuration reader")
    result = subprocess.run(
        [sys.executable, "-m", "toolchain.image", "check", str(path)],
        cwd=akashic,
        env=dict(os.environ, MEGAPAD_ROOT=str(workspace_root() / "megapad")),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["title"]


def test_everyday_ships():
    assert SHIPPED / "everyday" / "configuration.toml" in CONFIGURATIONS


def test_everydays_agent_may_do_nothing_that_leaves_the_machine():
    """Everyday grants the Agent no operation that posts, refreshes, sends,
    publishes, configures, enables or deletes, and no effect beyond the
    machine, so anything that would leave it waits for the person; and each
    operation it grants on what the Practice binds is narrowed to it."""

    text = (SHIPPED / "everyday" / "configuration.toml").read_text(encoding="utf-8")
    practice = tomllib.loads(text)["practice"]
    operations = practice["operation"]
    refused = ("post", "refresh", "send", "publish", "outbox", "configure", "enable",
               "delete", "burrow")
    for row in operations:
        assert not any(word in row["operation"] for word in refused), row["operation"]
        assert set(row["effects"]) <= {"observe", "navigate", "mutate", "persist"}, row
    bindings = {binding["name"] for binding in practice["binding"]}
    assert bindings == {"documents", "calendar", "news", "science", "drafts", "bluesky"}
    feeds = [binding for binding in practice["binding"] if "feed" in binding.get("roles", [])]
    assert [binding["url"].startswith("https://") for binding in feeds] == [True, True]


def test_publishing_ships():
    assert SHIPPED / "publishing" / "configuration.toml" in CONFIGURATIONS


def test_publishings_agent_may_do_nothing_that_leaves_the_machine():
    """Publishing grants the Agent read access to drafts, templates, and the
    published site, and reviewed draft creation in Drafts, and wires the
    announce Practice script over Website's delivery feed into Drafts; neither
    may ever post, publish, or cause an external/destructive effect.  It also
    forwards the web listener on guest port 80."""

    text = (SHIPPED / "publishing" / "configuration.toml").read_text(encoding="utf-8")
    parsed = tomllib.loads(text)
    practice = parsed["practice"]
    refused = ("post", "refresh", "send", "publish", "outbox", "configure", "enable",
               "delete", "burrow")
    for row in practice["operation"]:
        assert not any(word in row["operation"] for word in refused), row["operation"]
        assert set(row["effects"]) <= {"observe", "navigate", "mutate", "persist"}, row
    agent_ops = [row["operation"] for row in practice["operation"] if row.get("presets")]
    assert "streams.delivery.query" not in agent_ops
    announce_ops = [
        row["operation"]
        for row in practice["operation"]
        if "announce" in row.get("scripts", [])
    ]
    assert announce_ops == [
        "streams.delivery.query",
        "library.document.read",
        "library.status",
        "library.document.create",
    ]
    scripts = practice["script"]
    assert len(scripts) == 1
    announce = scripts[0]
    assert announce["name"] == "announce"
    assert announce["engine"] == "native"
    assert announce["code"] == "org.akashic.script.delivery-draft"
    assert announce["trigger"] == [{
        "feed": "streams.delivery.query",
        "component": "org.akashic.streams",
        "binding": "website",
        "kinds": ["delivered"],
    }]
    residents = {row["component"]: row["roles"] for row in practice["resident"]}
    assert residents["org.akashic.practice.scripts"] == ["notice"]
    assert practice["dispatch"]["sources"] == ["org.akashic.practice.scripts"]
    assert practice["dispatch"]["handler"] == [{
        "action": "practice.script.run",
        "component": "org.akashic.practice.scripts",
    }]
    bindings = {binding["name"] for binding in practice["binding"]}
    assert bindings == {"documents", "templates", "site", "drafts", "website", "bluesky"}
    assert parsed["network"]["enabled"] is True
    assert parsed["network"]["forward"] == [{"guest-port": 80}]
    lent = {(row["service"], row["component"]) for row in practice["lend"]}
    assert ("org.akashic.web.listener", "org.akashic.streams") in lent
    assert ("org.akashic.atproto.account", "org.akashic.streams") in lent
    assert ("org.akashic.practice.scripts-view", "org.akashic.practice.scripts") in lent


def test_study_ships():
    assert SHIPPED / "study" / "configuration.toml" in CONFIGURATIONS


def test_studys_agent_may_do_nothing_that_leaves_the_machine():
    """Study grants the Agent read access to the bound astronomy corpus,
    summaries, feeds, open note, and named files in Notes and Sources (with
    selection-relative File Explorer reads withheld), and reviewed summary
    creation in Summaries alone, with Study's C8 raised budgets (16 tools,
    262,144 bytes disclosure)."""

    text = (SHIPPED / "study" / "configuration.toml").read_text(encoding="utf-8")
    parsed = tomllib.loads(text)
    practice = parsed["practice"]
    refused = ("post", "refresh", "send", "publish", "outbox", "configure", "enable",
               "delete", "burrow")
    ops = {row["operation"]: row for row in practice["operation"] if "presets" in row}
    script_ops = {row["operation"]: row for row in practice["operation"] if "scripts" in row}
    for row in practice["operation"]:
        assert not any(word in row["operation"] for word in refused), row["operation"]
        assert set(row["effects"]) <= {"observe", "navigate", "mutate", "persist"}, row
    assert "fexplorer.resource.selected" not in ops
    assert "fexplorer.preview.text" not in ops
    assert ops["fexplorer.file.text"]["scope"] == [{"key": "resource", "bindings": ["notes", "sources"]}]
    assert ops["library.document.create"]["scope"] == [{"key": "collection", "bindings": ["summaries"]}]
    for op_name in ("library.document.query", "library.document.read"):
        assert ops[op_name]["scope"] == [{
            "key": "collection",
            "bindings": ["corpus", "summaries"],
            "revision": "collection_domain_revision",
            "digest": "request_digest",
        }]
    assert script_ops["library.collection.changes"]["scripts"] == ["concepts"]
    assert script_ops["library.collection.changes"]["scope"] == [{"key": "collection", "bindings": ["corpus"]}]
    assert script_ops["library.document.read"]["scripts"] == ["concepts"]
    assert script_ops["library.document.read"]["scope"] == [{
        "key": "collection",
        "bindings": ["corpus"],
        "revision": "collection_domain_revision",
        "digest": "request_digest",
    }]
    presets = {row["selector"]: row for row in practice["preset"]}
    assert presets["practice-read"]["tools"] == 16
    assert presets["practice-read"]["disclosure"] == 262144
    assert presets["practice-assist"]["tools"] == 16
    assert presets["practice-assist"]["disclosure"] == 262144
    entries = [(row["component"], row.get("binding")) for row in practice["entry"]]
    assert entries == [
        ("org.akashic.library.applet", "corpus"),
        ("org.akashic.pad", None),
        ("org.akashic.agent", None),
    ]
    bindings = {binding["name"] for binding in practice["binding"]}
    assert bindings == {"notes", "sources", "corpus", "summaries", "news", "missions"}
    feeds = [binding for binding in practice["binding"] if "feed" in binding.get("roles", [])]
    assert [binding["url"].startswith("https://") for binding in feeds] == [True, True]
    assert parsed["network"]["enabled"] is True
    assert "forward" not in parsed["network"]


def test_a_configuration_lists_once_its_file_is_there(tmp_path):
    """A configuration's folder may hold its sample folders before its file
    is written; the command lists it only once the file is there."""

    listed = {machine.name for machine in machines.catalog(tmp_path)}
    for folder in SHIPPED.iterdir():
        if folder.is_dir():
            assert (folder.name in listed) == (folder / "configuration.toml").is_file(), folder


def test_the_sample_folders_hold_files_a_volume_can_take():
    """Each sample file has a path with no white space (which a volume's
    writer refuses), is non-empty, and is either a PDF (%PDF- header) or
    UTF-8 text; each sample draft fits Library's bounds on a title and text."""

    samples = [path for path in SHIPPED.rglob("*")
               if path.is_file() and path.name != "configuration.toml"]
    assert samples
    for path in samples:
        relative = path.relative_to(SHIPPED).as_posix()
        assert not any(character.isspace() for character in relative), relative
        data = path.read_bytes()
        assert data, relative
        assert len(path.name.encode("utf-8")) <= LIBRARY_TITLE_BYTES, relative
        if path.suffix.lower() == ".pdf":
            assert data.startswith(b"%PDF-"), relative
            assert b"%%EOF" in data[-2048:], relative
        else:
            data.decode("utf-8")
        if "sample-drafts" in path.parts:
            assert path.stat().st_size <= LIBRARY_TEXT_BYTES, relative


def test_study_corpus_has_pdfs_and_complete_licence_manifest():
    """Study's astronomy corpus holds 15 to 25 documents including 3 to 5
    PDFs, and every source document is listed with its provenance in
    LICENSES.md."""

    sources = SHIPPED / "study" / "sources"
    manifest = sources / "LICENSES.md"
    assert manifest.is_file()
    manifest_text = manifest.read_text(encoding="utf-8")
    files = sorted(path for path in sources.iterdir() if path.is_file())
    assert 15 <= len(files) <= 25
    pdfs = [path for path in files if path.suffix.lower() == ".pdf"]
    assert 3 <= len(pdfs) <= 5
    for path in files:
        if path == manifest:
            continue
        assert f"`{path.name}`" in manifest_text, path.name


def test_workshop_ships_and_protects_installed_libraries():
    """Workshop ships every Part 1d library (source + token form) and reference
    docs read-only, opens Pad/Control/Explorer/Agent, binds the modules role on
    workspace and libraries, and restricts Agent file creation to workspace."""

    workshop_cfg = SHIPPED / "workshop" / "configuration.toml"
    assert workshop_cfg in CONFIGURATIONS
    parsed = tomllib.loads(workshop_cfg.read_text(encoding="utf-8"))
    practice = parsed["practice"]
    assert parsed["control"]["session"] == "forth-uroko"
    entries = [row["component"] for row in practice["entry"]]
    assert entries == [
        "org.akashic.pad",
        "org.akashic.control",
        "org.akashic.fexplorer",
        "org.akashic.agent",
    ]
    bindings = {b["name"]: b for b in practice["binding"]}
    assert set(bindings) == {"workspace", "libraries", "docs"}
    assert bindings["workspace"]["access"] == "writable"
    assert "modules" in bindings["workspace"]["roles"]
    assert "documents" in bindings["workspace"]["roles"]
    assert bindings["libraries"]["access"] == "read-only"
    assert "modules" in bindings["libraries"]["roles"]
    assert bindings["docs"]["access"] == "read-only"

    ops = {row["operation"]: row for row in practice["operation"]}
    assert ops["pad.document.create"]["scope"] == [
        {"key": "resource", "bindings": ["workspace"]}
    ]
    assert "org.akashic.sandbox/test" in ops
    assert parsed["volumes"]["system"]["keep-source"] is True
    assert parsed["volumes"]["system"]["all-shipped-libraries"] is True
    workspace = SHIPPED / "workshop" / "workspace"
    for starter in ("README.md", "hello-uroko.f", "lm1-task-demo.f", "sliding-puzzle-demo.f"):
        assert (workspace / starter).is_file(), starter
