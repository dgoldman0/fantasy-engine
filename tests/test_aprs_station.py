"""Two headless APRS stations exchange real AX.25 frames through the guest mailboxes."""
import sys

from fantasy_engine.packet_station import PacketMonitor, ROOTS as MONITOR_ROOTS
from fantasy_engine.workspace import workspace_root

sys.path.insert(0, str(workspace_root()/"akashic" / "local_testing"))
from radio_mail_volume import MailVolume


class Endpoint(MailVolume):
    def __init__(self, call, ssid=0, *, audio=False, **kwargs):
        roots = ("radio/station.f", "net/kiss.f") + (MONITOR_ROOTS if audio else ())
        super().__init__(roots=roots, **kwargs)
        g = self.g
        self.call_name, self.ssid = call, ssid
        self.path = g.reserve(14)
        for offset, name, number, high in [(0, b"APRS", 0, 1), (7, call, ssid, 0)]:
            assert g.call("AX25-ADDRESS!", *self.span(name), number, high, self.path + offset) == 0
        size = g.call("FRAME-PORT-BYTES", 2)
        self.queue = g.reserve(size)
        assert g.call("FRAME-PORT-INIT", 6, 2, self.queue, size) == 0
        self.st = g.record("STATION-SIZE")
        assert self.durable_call("STATION-OPEN", self.path, 2, 3, 7, self.queue, 600, self.d, self.st) == 0

    def station(self, name, *args, results=1):
        return self.durable_call("STATION-"+name, *args, self.st, results=results)

    def arm(self, room=None):
        g = self.g
        size = g.call("STATION-FRAME-MAX") if room is None else room
        assert self.station("OUTPUT!", g.reserve(size), size, g.record("FRAME-DESC-SIZE"), 54321) == 0

    def take(self):
        g = self.g
        frame, n, status = g.call("FRAME-TAKE", 300, self.queue, results=3)
        if status == 1:
            return None
        assert status == 0
        assert g.call("@", g.call("FRAME.PORT", frame)) == 3
        return g.read(g.call("@", frame), n)

    def receive(self, raw, now, *, port=3):
        g = self.g
        desc = g.record("FRAME-DESC-SIZE")
        assert g.call("FRAME-INIT", *self.span(raw), port, 8, 12345, desc) == 0
        result = self.station("RECEIVE", desc, now, results=2)
        assert g.read(g.call("@", desc), len(raw)) == raw
        return result

    def queue_text(self, peer=b"NOCALL", text=b"Testing", number=b"003", *, now=10, expires=200):
        return self.station("QUEUE", *self.span(peer), *self.span(text), *self.span(number),
                            now, expires, 30, results=2)

    def kiss(self, raw):
        g = self.g
        data, n = self.span(raw)
        size = g.call("KISS-WIRE-BYTES", data, n, 3)
        out = g.reserve(size)
        assert g.call("KISS-ENCODE", data, n, 3, out, size, results=2) == (size, 0)
        return g.read(out, size)

    def unkiss(self, wire):
        g = self.g
        rx = g.record("KISS-RX-SIZE")
        assert g.call("KISS-RX-INIT", g.reserve(300), 300, g.reserve(8), 8, rx) == 0
        assert g.call("KISS-FEED", *self.span(wire), rx) == len(wire)
        assert g.call("FRAME-BUFFER-READY?", rx)
        assert g.call("@", g.call("KISS.PORT", rx)) == 3
        return g.read(*g.call("FRAME-BUFFER@", rx, results=2))


def ax25_call(name, ssid=0, *, last=False, high=False):
    return bytes(c << 1 for c in name.ljust(6, b" ")) + bytes([96 | ssid << 1 | last | high << 7])


def packet(peer, info, ssid=0):
    return ax25_call(b"APRS", high=True) + ax25_call(peer, ssid, last=True) + b"\x03\xf0" + info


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


def test_storage_pressure_offline_expiry_and_unaddressed_frames():
    a, b = Endpoint(b"N0CALL", 14), Endpoint(b"NOCALL", limit=12*1024)
    assert a.queue_text(b"NOCALL", b"longer lived", b"A", expires=300) == (1, 0)
    assert a.queue_text(number=b"B", expires=15) == (2, 0)
    assert a.station("SERVICE", 16, results=3) == (2, 0, 0)
    assert a.call("STATUS", 2, results=5) == (5, 0, 16, 15, 0)
    a.arm()
    assert a.station("SERVICE", 20, results=3) == (1, 1, 0)
    request = a.take()
    b.arm()
    assert b.receive(request, 20) == (0, 3)
    assert b.take() is None and b.call("COUNTS", results=3) == (0, 0, 0)
    for raw in [packet(b"OTHER", b"!4903.50N/07201.75W-"), packet(b"OTHER", b":SOMEONE  :x{1")]:
        assert b.receive(raw, 21) == (0, 0)
    assert b.receive(request, 21, port=4) == (0, 0)
    assert b.take() is None


def test_auto_number_rejection_and_unnumbered_delivery():
    a, b = Endpoint(b"N0CALL", 1), Endpoint(b"NOCALL")
    assert a.queue_text(number=b"00002") == (1, 0)
    assert a.station("QUEUE-TEXT", *a.span(b"NOCALL"), *a.span(b"next"), 10, 200, 30, results=2) == (2, 0)
    data, n, err = a.call("PAYLOAD", 2, results=3)
    assert err == 0 and a.g.read(data, n) == packet(b"N0CALL", b":NOCALL   :next{00003", 1)
    assert a.call("NEXT-OUT", 1, results=2) == (2, 0)
    assert a.call("NEXT-OUT", 2, results=2) == (0, 0)
    assert a.call("NEXT-IN", 0, results=2) == (0, 0)
    a.arm()
    assert a.station("SERVICE", 10, results=3) == (1, 1, 0)
    a.take()
    assert a.receive(packet(b"NOCALL", b":N0CALL-1 :rej00002"), 11) == (1, 0)
    assert a.call("STATUS", 1, results=5) == (4, 1, 11, 200, 0)
    b.arm()
    raw = packet(b"N0CALL", b":NOCALL   :Testing", 1)
    assert b.receive(raw, 12) == (1, 0)
    assert b.receive(raw, 13) == (2, 0)
    assert b.take() is None
    assert b.call("NEXT-IN", 0, results=2) == (1, 0)
    assert b.call("NEXT-IN", 1, results=2) == (2, 0)
    assert b.call("NEXT-IN", 2, results=2) == (0, 0)
    assert b.receive(packet(b"N0CALL", b":NOCALL   :bad{123456", 1), 14) == (0, -24)
    assert b.call("COUNTS", results=3) == (2, 0, 0)


def test_duplicate_via_different_repeater_and_occupied_output():
    a, b = Endpoint(b"N0CALL", 1), Endpoint(b"NOCALL")
    raw = packet(b"N0CALL", b":NOCALL   :via either path{a1", 1)
    assert b.receive(raw, 5) == (1, 1)  # committed, no output slot yet
    repeated = raw[:7] + ax25_call(b"N0CALL", 1) + ax25_call(b"WIDE1", 1, last=True, high=True) + raw[14:]
    b.arm()
    assert b.receive(repeated, 40) == (1, 0)
    assert b.take() == packet(b"NOCALL", b":N0CALL-1 :acka1")
    assert b.call("COUNTS", results=3) == (1, 0, 0)
    stored, n, status = b.call("PAYLOAD", 1, results=3)
    assert status == 0 and b.g.read(stored, n) == raw
    b.arm()
    assert b.receive(repeated.replace(b"either", b"other!"), 71) == (0, 7)
    assert b.take() is None
    assert a.queue_text(b"NOCALL", b"short output", b"1") == (1, 0)
    a.arm(room=4)
    assert a.station("SERVICE", 10, results=3) == (1, 1, 3)
    assert a.call("ATTEMPT", 1, 1, results=4) == (10, 10, 7, 0)
    assert a.take() is None and a.station("OUTPUT-CANCEL") != 0


def test_native_audio_and_monitor_observations_carry_both_messages():
    a, b = Endpoint(b"N0CALL", 14, audio=True), Endpoint(b"NOCALL", audio=True)
    with PacketMonitor(a.g, 48000, 48000, port=3) as left, PacketMonitor(b.g, 48000, 48000, port=3) as right:
        def cross(sender, modem, receiver, receiving_modem, now):
            raw = sender.take()
            tx = modem.transmit(raw, clock=7)
            clip = modem.clip("tx", 7, 0, tx.sample+1, tx)
            pcm = b"".join(span.pcm for span in clip.spans)
            frames = receiving_modem.receive_pcm(pcm, 0, 7)
            assert [frame.raw for frame in frames] == [raw]
            # The monitor's retained observation begins with the ordinary guest frame descriptor.
            assert receiver.station("RECEIVE", receiving_modem.obs, now, results=2) == (1, 0)
            return raw
        assert a.queue_text() == (1, 0)
        a.arm()
        b.arm()
        assert a.station("SERVICE", 20, results=3) == (1, 1, 0)
        assert cross(a, left, b, right, 20) == packet(b"N0CALL", b":NOCALL   :Testing{003", 14)
        assert cross(b, right, a, left, 21) == packet(b"NOCALL", b":N0CALL-14:ack003")
        assert a.call("STATUS", 1, results=5) == (3, 1, 21, 200, 0)
        assert b.call("COUNTS", results=3) == (1, 0, 0)


def test_receiver_fault_after_publication_withholds_ack_until_retry():
    b = Endpoint(b"NOCALL")
    b.arm()
    raw = packet(b"N0CALL", b":NOCALL   :Testing{003", 14)
    b.g.call("!", b.g.call("PERSIST-FAULT-ROOT-PUBLISHED"), b.g.call("MAIL-FAULT-POINT"), results=0)
    assert b.receive(raw, 10) == (0, b.g.call("PERSIST-S-FAULT"))
    assert b.take() is None
    b = Endpoint(b"NOCALL", files=b.files())
    assert b.call("COUNTS", results=3) == (1, 0, 0)
    b.arm()
    assert b.receive(raw, 40) == (1, 0)
    assert b.take() == packet(b"NOCALL", b":N0CALL-14:ack003")
    assert b.call("COUNTS", results=3) == (1, 0, 0)


def test_refused_rebind_preserves_the_station_and_armed_output():
    a = Endpoint(b"N0CALL", 14)
    a.arm()
    route = a.g.put(ax25_call(b"APRS", high=True) + ax25_call(b"OTHER", last=True))
    assert a.station("OPEN", route, 2, 9, 0, a.queue, 600, a.d) == 7
    assert a.queue_text() == (1, 0)
    assert a.station("SERVICE", 10, results=3) == (1, 1, 0)
    assert a.take() == packet(b"N0CALL", b":NOCALL   :Testing{003", 14)
