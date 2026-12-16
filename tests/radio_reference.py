# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Offline Dire Wolf executable discovery, WAV transport and hex-frame readback."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import wave

import pytest


class Reference:
    def __init__(self, directory):
        self.directory = directory
        root = os.environ.get("AKASHIC_DIREWOLF_ROOT")
        self.env = dict(os.environ)
        if root:
            usr = Path(root) / "usr"
            self.env["LD_LIBRARY_PATH"] = os.pathsep.join(str(p) for p in (usr/"lib").glob("*-linux-gnu"))
        self.tools = {}
        for name in ("gen_packets", "atest", "direwolf"):
            path = str(usr/"bin"/name) if root else shutil.which(name)
            if not path or not os.access(path, os.X_OK):
                if root:
                    pytest.fail(f"missing {name} under AKASHIC_DIREWOLF_ROOT")
                pytest.skip("Dire Wolf reference tools are required")
            self.tools[name] = path

    def run(self, name, args, *, data=None):
        result = subprocess.run([self.tools[name], *map(str, args)], input=data, env=self.env,
                                cwd=self.directory, capture_output=True, timeout=120)
        output = (result.stdout+result.stderr).decode("utf-8", "replace")
        assert result.returncode == 0, output
        return re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", output)

    def generate(self, lines, rate, offset=0):
        path = self.directory/"generated.wav"
        self.run("gen_packets", ["-b", 1200, "-m", 1200+offset, "-s", 2200+offset,
                                 "-r", rate, "-a", 30, "-o", path, "-"],
                 data="\n".join(lines).encode())
        with wave.open(str(path), "rb") as stream:
            assert (stream.getframerate(), stream.getsampwidth(), stream.getnchannels()) == (rate, 2, 1)
            return stream.readframes(stream.getnframes())

    def decode(self, pcm, rate, count):
        path = self.directory/"received.wav"
        with wave.open(str(path), "wb") as stream:
            stream.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            stream.writeframes(pcm)
        output = self.run("atest", ["-B", 1200, "-F", 0, "-h", "-L", count, "-G", count, path])
        frames = []
        for line in output.splitlines():
            match = re.match(r"^\s*([0-9a-f]+): (.{48})  ", line)
            if match:
                offset = int(match[1], 16)
                if offset == 0:
                    frames.append(bytearray())
                assert offset == len(frames[-1]), line
                frames[-1].extend(bytes.fromhex(match[2]))
        assert len(frames) == count, output
        return [bytes(frame) for frame in frames]
