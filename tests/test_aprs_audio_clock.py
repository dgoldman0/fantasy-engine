# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""A KDOS mailbox round trip at the private graph's actual audio cadence."""
import shutil
import sys
import time

import pytest
from fantasy_engine.workspace import workspace_root

sys.path.insert(0, str(workspace_root() / "megapad"))
sys.path.insert(0, str(workspace_root() / "akashic" / "local_testing"))
from radio_audio_endpoint import AudioEndpoint
from radio_station_endpoint import packet
from radio_bench.clocked_audio import clocked_pair


def test_two_way_clocked_device_playback_and_capture(tmp_path):
    helper = workspace_root() / "megapad" / "host_audio" / "mp64-pw-capture"
    if not helper.is_file() or not all(shutil.which(s) for s in ("pipewire", "pw-link", "pw-cat")):
        pytest.skip("the private PipeWire test needs its tools and the MegaPad capture client")
    a = AudioEndpoint(b"N0CALL", 14, rate=48000, block=480)
    b = AudioEndpoint(b"NOCALL", rate=48000, block=480)
    assert a.queue() == (1, 0)
    with clocked_pair(tmp_path, a, b, helper) as captures:
        deadline = time.monotonic() + 15
        last_status_check = 0
        while time.monotonic() < deadline:
            for station in (a, b):
                assert station.tick(20)[1] == 0
            if time.monotonic() - last_status_check > .05:
                last_status_check = time.monotonic()
                if a.call("STATUS", 1, results=5)[0] == 3:
                    break
        else:
            pytest.fail(f"no acknowledgement, device generations {a.output.generation}, {b.output.generation}")
        for receiver in captures:
            assert receiver.error is None and receiver.transport_dropped == 0
        assert (a.output.generation, b.output.generation) == (1, 1)
        assert a.call("ATTEMPT", 1, 1, results=4) == (20, 20, 2, 0)
        assert b.call("COUNTS", results=3) == (1, 0, 0)
        address, size, status = b.call("PAYLOAD", 1, results=3)
        assert status == 0 and b.g.read(address, size) == packet(b"N0CALL", b":NOCALL   :Testing{003", 14)
    a.close()
    b.close()
