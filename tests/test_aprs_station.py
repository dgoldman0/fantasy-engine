# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Two headless APRS stations exchange real AX.25 frames through the guest mailboxes."""
import sys

from fantasy_engine.workspace import workspace_root

sys.path.insert(0, str(workspace_root()/"akashic" / "local_testing"))
from radio_station_endpoint import Endpoint, packet
from radio_audio_endpoint import AudioEndpoint, Playback


def test_lost_ack_restart_and_two_attempts():
    a, b = Endpoint(b"N0CALL", 14), Endpoint(b"NOCALL")
    assert a.queue_text() == (1, 0)
    assert a.station("SERVICE", 10, results=3) == (0, 0, 0)
    assert a.call("STATUS", 1, results=5) == (0, 0, 10, 200, 0)
    a.arm()
    identity, attempt, ptr, n, rc = a.station("PREPARE", 20, 1, results=5)
    assert (identity, attempt, rc) == (1, 1, 0)
    assert a.station("OFFER", ptr, n) == 0
    request = a.take()
    assert request == packet(b"N0CALL", b":NOCALL   :Testing{003", 14)
    b.arm()
    assert b.receive(b.unkiss(a.kiss(request)), 20) == (1, 0)
    lost = b.take()
    assert lost == packet(b"NOCALL", b":N0CALL-14:ack003")
    # The first frame reached the modem. Its sender lost power before recording the handoff.
    a = Endpoint(b"N0CALL", 14, files=a.files())
    b = Endpoint(b"NOCALL", files=b.files())
    assert a.call("ATTEMPT", 1, 1, results=4) == (20, 0, 1, 0)
    a.arm()
    assert a.station("SERVICE", 49, results=3) == (0, 0, 0)
    assert a.station("SERVICE", 50, results=3) == (1, 2, 0)
    retry = a.take()
    assert retry == request
    b.arm()
    assert b.receive(b.unkiss(a.kiss(retry)), 50) == (1, 0)
    ack = b.take()
    assert ack == lost
    assert a.receive(packet(b"OTHER", b":N0CALL-14:ack003"), 50) == (0, 0)
    assert a.receive(a.unkiss(b.kiss(ack)), 51) == (1, 0)
    assert a.call("STATUS", 1, results=5) == (3, 2, 51, 200, 0)
    assert a.call("ATTEMPT", 1, 2, results=4) == (50, 50, 2, 0)
    assert b.call("COUNTS", results=3) == (1, 0, 0)
    assert a.call("COUNTS", results=3) == (0, 1, 0)
    a.arm()
    assert a.station("SERVICE", 99, results=3) == (0, 0, 0) and a.take() is None


def test_two_guest_audio_devices_deliver_text_and_acknowledgement():
    a, b = AudioEndpoint(b"N0CALL", 14), AudioEndpoint(b"NOCALL")
    left, right = Playback(a), Playback(b)
    assert a.queue() == (1, 0)

    def transfer(source, destination, now):
        # Only the two device connectors cross the guest boundary.
        pcm, = source.frames
        for first in range(0, len(pcm), 2*destination.block):
            destination.offer(pcm[first:first+2*destination.block])
            assert destination.tick(now)[1] == 0
        source.busy = False

    def wait_for_output(station, output, now):
        for _ in range(400):
            assert station.tick(now)[1] == 0
            if output.frames:
                return
        raise AssertionError("no completed guest audio write")

    wait_for_output(a, left, 20)
    transfer(left, b, 20)
    wait_for_output(b, right, 21)
    transfer(right, a, 21)
    assert a.call("STATUS", 1, results=5) == (3, 1, 21, 200, 0)
    assert b.call("COUNTS", results=3) == (1, 0, 0)
    addr, size, status = b.call("PAYLOAD", 1, results=3)
    assert status == 0 and b.g.read(addr, size) == packet(b"N0CALL", b":NOCALL   :Testing{003", 14)
    a.close()
    b.close()
