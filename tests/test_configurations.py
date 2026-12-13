"""The configurations this repository ships read cleanly with the image
tool of the workspace's Akashic (python3 -m toolchain.image check), and the
sample folders beside them hold files a volume can take."""

from __future__ import annotations

import json
import os
import subprocess
import sys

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


def test_a_configuration_lists_once_its_file_is_there(tmp_path):
    """A configuration's folder may hold its sample folders before its file
    is written; the command lists it only once the file is there."""

    listed = {machine.name for machine in machines.catalog(tmp_path)}
    for folder in SHIPPED.iterdir():
        if folder.is_dir():
            assert (folder.name in listed) == (folder / "configuration.toml").is_file(), folder


def test_the_sample_folders_hold_files_a_volume_can_take():
    """Each sample file is UTF-8 text whose path holds no white space, which
    a volume's writer refuses, and each sample draft, which Library imports
    as a document, fits Library's bounds on a title and a text."""

    samples = [path for path in SHIPPED.rglob("*")
               if path.is_file() and path.name != "configuration.toml"]
    assert samples
    for path in samples:
        relative = path.relative_to(SHIPPED).as_posix()
        assert not any(character.isspace() for character in relative), relative
        path.read_bytes().decode("utf-8")
        if "sample-drafts" in path.parts:
            assert len(path.name.encode("utf-8")) <= LIBRARY_TITLE_BYTES, relative
            assert path.stat().st_size <= LIBRARY_TEXT_BYTES, relative
