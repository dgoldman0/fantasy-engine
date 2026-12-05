"""Connect host test fixtures to the Akashic guest monitor and inspect its output."""

from contextlib import ExitStack
import sys
import time

from .packet_recording import Levels, Packet, Recording, Span
from fantasy_engine.workspace import workspace_root


ROOTS = ("radio/packet-monitor.f", "signal/levels.f", "net/ax25-ui.f")
MASK = (1 << 64) - 1
SPAN_KINDS = ("data", "gap", "expired", "pending", "other-clock")


def open_guest():
    ws = workspace_root()
    if str(ws/"akashic") not in sys.path:
        sys.path.insert(0, str(ws/"akashic"))
    from toolchain.guest import GuestSession
    return GuestSession.open(ws/"akashic"/"akashic", ws/"megapad", ROOTS)


def checked(word, status):
    if status != 0:
        raise ValueError(f"{word} returned guest status {status}")


class PacketMonitor:
    """One serialized station. All enduring sample storage is caller-sized guest RAM."""

    def __init__(self, guest, rate, history_frames, *, block_frames=480, frame_room=None,
                 port=0, source=0):
        g = guest
        self._guest = guest
        self._storage = ExitStack()
        if rate <= 0 or block_frames <= 0 or any(not 0 <= value <= MASK for value in (port, source)):
            raise ValueError("invalid station geometry or provenance")
        if frame_room is None:
            frame_room = g.call("AX25-UI-MAX-BYTES")
        if frame_room <= 0 or not g.call("OBSERVATION-BYTES", frame_room):
            raise ValueError("invalid frame capacity")
        self.rate, self.block_frames, self.frame_room = rate, block_frames, frame_room
        self.port, self.source = port, source
        try:
            self.instance, err = g.call("PMON-NEW", rate, frame_room, history_frames, block_frames, results=2)
            checked("PMON-NEW", err)
            self._storage.callback(g.call, "PMON-FREE", self.instance, results=0)
            g.call("PMON-ORIGIN!", port, source, self.instance, results=0)
            self.histories = {d: g.call(word, self.instance) for d, word in
                              (("rx", "PMON-RX-HISTORY"), ("tx", "PMON-TX-HISTORY"))}
            self.pcm = self._reserve(2*block_frames)
            self.payload = self._reserve(frame_room)
            self.ui = self._reserve(g.call("AX25-UI-SIZE"))
            self.callbuf = self._reserve(6)
            self.meter = self._reserve(g.call("S16-METER-SIZE"))
        except BaseException:
            self.close()
            raise

    @property
    def g(self):
        if self._guest is None:
            raise RuntimeError("packet monitor is closed")
        return self._guest

    def __enter__(self):
        return self

    def close(self):
        self._storage.close()
        self._guest = None

    def __exit__(self, *exc):
        self.close()

    def _reserve(self, size):
        address = self.g.reserve(size)
        self._storage.callback(self.g.call, "FREE", address, results=0)
        return address

    def field(self, rec, name):
        return self.g.call("@", self.g.call(name, rec)) & MASK

    def _addresses(self, data, size):
        g = self.g
        if g.call("AX25-UI-DECODE", data, size, self.ui):
            return None, None
        path = self.field(self.ui, "AX25.PATH")
        def name(pointer):
            n, ssid, _, status = g.call("AX25-ADDRESS@", pointer, self.callbuf, 6, results=4)
            checked("AX25-ADDRESS@", status)
            call = g.read(self.callbuf, n).decode("ascii")
            return f"{call}-{ssid}" if ssid else call
        return name(path + g.call("AX25-ADDRESS-SIZE")), name(path)

    def _packet(self, obs):
        g = self.g
        data, n = self.field(obs, "FRAME.DATA"), self.field(obs, "FRAME.LENGTH")
        sender, dest = self._addresses(data, n)
        sampled = self.field(obs, "FRAME.SAMPLED?")
        return Packet(("rx", "tx")[self.field(obs, "OBS.DIRECTION")], g.read(data, n),
                      self.field(obs, "FRAME.PORT"), self.field(obs, "FRAME.SOURCE"),
                      self.field(obs, "FRAME.ARRIVAL-NS"),
                      self.field(obs, "FRAME.SAMPLE-CLOCK") if sampled else None,
                      self.field(obs, "FRAME.SAMPLE-INDEX") if sampled else None, sender, dest)

    def _put_frame(self, raw):
        if len(raw) > self.frame_room:
            raise ValueError("frame exceeds the station's packet buffer")
        self.g.machine.memory.write_bytes(self.payload, raw)

    def observe_external(self, raw, direction, *, port, source, arrival_ns):
        """Observe frame bytes from a modem that has supplied no sample timestamp."""
        if direction not in self.histories or any(not 0 <= v <= MASK for v in (port, source, arrival_ns)):
            raise ValueError("invalid external packet metadata")
        self._put_frame(raw)
        obs, err = self.g.call("PMON-EXTERNAL", self.payload, len(raw), int(direction == "tx"),
                               port, source, arrival_ns, self.instance, results=2)
        checked("PMON-EXTERNAL", err)
        return self._packet(obs)

    def transmit(self, raw, *, clock=1, first=None, lead=12, trail=3, amplitude=12000):
        self._put_frame(raw)
        if first is None:
            h = self.histories["tx"]
            first = self.field(h, "HISTORY.END") if self.field(h, "HISTORY.CLOCK") == clock else 0
        checked("PMON-TX-START", self.g.call("PMON-TX-START", self.payload, len(raw), lead, trail,
                                             amplitude, first, clock, self.instance))
        while True:
            _, obs, err = self.g.call("PMON-TX-NEXT", time.monotonic_ns(), self.instance, results=3)
            checked("PMON-TX-NEXT", err)
            if obs:
                return self._packet(obs)

    def _events(self, observe=None):
        while True:
            obs, err = self.g.call("PMON-RX-NEXT", time.monotonic_ns(), self.instance, results=2)
            checked("PMON-RX-NEXT", err)
            if not obs:
                return
            if observe is not None:
                observe(obs)
            yield self._packet(obs)

    def receive_pcm(self, pcm, first, clock=1, *, observe=None):
        if len(pcm) % 2:
            raise ValueError("incomplete PCM16 sample")
        events = []
        for start in range(0, len(pcm), 2*self.block_frames):
            block = pcm[start:start+2*self.block_frames]
            self.g.machine.memory.write_bytes(self.pcm, block)
            checked("PMON-FEED", self.g.call("PMON-FEED", self.pcm, len(block), first+start//2,
                                            clock, self.instance))
            events.extend(self._events(observe))
        return events

    def receive_device(self):
        status = self.g.call("PMON-CAPTURE", self.instance)
        if status == 1:
            return None
        checked("PMON-CAPTURE", status)
        return list(self._events())

    def captured_blocks(self, capture, timeout):
        """Wait for inputs on an independently clocked capture until the wall-time limit."""
        if timeout <= 0:
            raise ValueError("capture timeout must be positive")
        device = self.g.machine.memory.mmio.audio_input
        deadline = time.monotonic() + timeout
        while (remaining := deadline - time.monotonic()) > 0:
            if capture.error:
                raise capture.error
            if not capture.started.wait(min(remaining, 0.25)):
                continue
            if device.wait(min(max(0, deadline-time.monotonic()), 0.25)):
                events = self.receive_device()
                if events is not None:
                    yield device.last, events
        raise TimeoutError("timed input did not complete before the capture deadline")

    def clip(self, direction, clock, first, end, packet=None):
        if direction not in self.histories or not 0 <= first <= end <= MASK or not 0 <= clock <= MASK:
            raise ValueError("invalid requested clock or interval")
        g, h = self.g, self.histories[direction]
        g.call("S16-METER-RESET", self.meter, results=0)
        start, stop = (self.field(h, key) for key in ("HISTORY.FIRST", "HISTORY.END"))
        active = self.field(h, "HISTORY.CLOCK") == clock
        parts = []
        cursor = first
        while cursor < end:
            limit = min(end-cursor, MASK//2)
            if active and start <= cursor < stop:
                limit = min(limit, self.block_frames)
            address, n, status = g.call("HISTORY-SPAN", cursor, limit, clock, h, results=3)
            if not 0 <= status < len(SPAN_KINDS) or not 0 < n <= limit:
                raise RuntimeError(f"invalid history span at {cursor} ({status}, {n})")
            kind = SPAN_KINDS[status]
            if not parts or parts[-1][2] != kind:
                parts.append([cursor, 0, kind, bytearray()])
            parts[-1][1] += n
            if kind == "data":
                checked("S16-METER-ADD", g.call("S16-METER-ADD", address, n, self.meter))
                parts[-1][3].extend(g.read(address, n*2))
            cursor += n
        def exact(field):
            addr = g.call(field, self.meter)
            return g.call("@", addr) + (g.call("@", addr+8) << 32)
        levels = Levels(*(self.field(self.meter, k) for k in ("S16.COUNT", "S16.PEAK", "S16.RAILS")),
                        exact("S16.SUM"), exact("S16.SUMSQ"))
        spans = tuple(Span(a, n, k, bytes(data)) for a, n, k, data in parts)
        return Recording(direction, clock, self.rate, first, end, spans, levels, packet, self.port, self.source)


def replay(recording, *, guest=None, block_frames=480):
    if recording.clock is None:
        raise ValueError("the external modem supplied no sampled audio")
    frames = []
    with PacketMonitor(guest or open_guest(), recording.rate, block_frames, block_frames=block_frames) as monitor:
        for span in recording.spans:
            if span.kind == "data":
                frames.extend(monitor.receive_pcm(span.pcm, span.first, recording.clock))
    return frames
