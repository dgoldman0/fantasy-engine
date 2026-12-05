"""Two headless APRS stations exchange real AX.25 frames through the guest mailboxes."""
import sys

from radio_bench.packet_station import PacketMonitor, ROOTS as MONITOR_ROOTS
from fantasy_engine.workspace import workspace_root

sys.path.insert(0, str(workspace_root()/"akashic" / "local_testing"))
from radio_station_endpoint import Endpoint, packet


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


def test_native_audio_and_monitor_observations_carry_both_messages():
    a, b = Endpoint(b"N0CALL", 14, roots=MONITOR_ROOTS), Endpoint(b"NOCALL", roots=MONITOR_ROOTS)
    with PacketMonitor(a.g, 48000, 48000, port=3) as left, PacketMonitor(b.g, 48000, 48000, port=3) as right:
        def cross(sender, modem, receiver, receiving_modem, now):
            raw = sender.take()
            tx = modem.transmit(raw, clock=7)
            clip = modem.clip("tx", 7, 0, tx.sample+1, tx)
            pcm = b"".join(span.pcm for span in clip.spans)
            receipts = []
            def deliver(observation):
                receipts.append(receiver.station("RECEIVE", observation, now, results=2))
            frames = receiving_modem.receive_pcm(pcm, 0, 7, observe=deliver)
            assert [frame.raw for frame in frames] == [raw]
            assert receipts == [(1, 0)]
            return raw
        assert a.queue_text() == (1, 0)
        a.arm()
        b.arm()
        assert a.station("SERVICE", 20, results=3) == (1, 1, 0)
        assert cross(a, left, b, right, 20) == packet(b"N0CALL", b":NOCALL   :Testing{003", 14)
        assert cross(b, right, a, left, 21) == packet(b"NOCALL", b":N0CALL-14:ack003")
        assert a.call("STATUS", 1, results=5) == (3, 1, 21, 200, 0)
        assert b.call("COUNTS", results=3) == (1, 0, 0)
