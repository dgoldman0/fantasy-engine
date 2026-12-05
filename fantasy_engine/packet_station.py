"""A headless two-way station using the public Akashic modem, frame port and histories."""

from contextlib import ExitStack
import sys
import time

from .packet_recording import Levels, Packet, Recording, Span
from .workspace import workspace_root


ROOTS = ("audio/input.f", "signal/afsk1200-rx.f", "signal/afsk1200-tx.f",
         "signal/sample-history.f", "signal/levels.f", "net/ax25-ui.f", "net/packet-observe.f")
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
        history_room = g.call("HISTORY-BYTES", history_frames)
        corr_room = g.call("AFSK-RX-RING-BYTES", rate)
        if not history_room or not corr_room:
            raise ValueError("unsupported retention or modem sample rate")
        if frame_room is None:
            # Four addresses, control, extended PID and the profile's information field.
            frame_room = 4*g.call("AX25-ADDRESS-SIZE") + 3 + g.call("AX25-UI-N1")
        if frame_room <= 0 or not g.call("OBSERVATION-BYTES", frame_room):
            raise ValueError("invalid frame capacity")
        self.rate, self.block_frames, self.frame_room = rate, block_frames, frame_room
        self.port, self.source = port, source
        try:
            self._allocate(history_frames, history_room, corr_room)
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

    def _allocate(self, history_frames, history_room, corr_room):
        g = self.g
        def reserve(size):
            address = g.reserve(size)
            self._storage.callback(g.call, "FREE", address, results=0)
            return address
        def record(word):
            return reserve(g.call(word))
        self.pcm = reserve(2*self.block_frames)
        self.block = record("SAMPLE-BLOCK-SIZE")
        self.streams, self.histories = {}, {}
        for direction in ("tx", "rx"):
            self.streams[direction] = record("SAMPLE-STREAM-SIZE")
            checked("AUDIO-IN-INIT", g.call("AUDIO-IN-INIT", self.streams[direction]))
            h = self.histories[direction] = reserve(history_room)
            checked("HISTORY-INIT", g.call("HISTORY-INIT", history_frames, h, history_room))
        self.rx, self.tx = record("AFSK-RX-SIZE"), record("AFSK-TX-SIZE")
        checked("AFSK-RX-INIT", g.call("AFSK-RX-INIT", reserve(self.frame_room), self.frame_room,
                                       reserve(corr_room), corr_room, self.rate, self.rx))
        self.payload = reserve(self.frame_room)
        self.desc = record("FRAME-DESC-SIZE")
        self.obs_room = g.call("OBSERVATION-BYTES", self.frame_room)
        self.obs = reserve(self.obs_room)
        queue_room = g.call("FRAME-PORT-BYTES", 1)
        self.queue = reserve(queue_room)
        checked("FRAME-PORT-INIT", g.call("FRAME-PORT-INIT", 6, 1, self.queue, queue_room))
        self.ui, self.callbuf = record("AX25-UI-SIZE"), reserve(6)
        self.meter = record("S16-METER-SIZE")

    def field(self, rec, name):
        return self.g.call("@", self.g.call(name, rec)) & MASK

    def _publish(self, direction, frames, first, clock):
        if not 0 <= clock <= MASK or not 0 <= first <= MASK - frames:
            raise ValueError("sample interval outside the source clock")
        g, stream = self.g, self.streams[direction]
        if self.field(stream, "SAMPLE.CLOCK") != clock or self.field(stream, "SAMPLE.RATE") == 0:
            checked("SAMPLE-INIT", g.call("SAMPLE-INIT", 16, 1, 0, self.rate, clock, stream))
        checked("SAMPLE-PUBLISH", g.call("SAMPLE-PUBLISH", self.pcm, 2*frames, first, stream, self.block))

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

    def _observe(self, data, size, direction, port, source, arrival_ns, clock=None, sample=None):
        g = self.g
        checked("FRAME-INIT", g.call("FRAME-INIT", data, size, port, source, arrival_ns, self.desc))
        if sample is not None:
            g.call("FRAME-SAMPLE!", sample, clock, self.desc, results=0)
        checked("FRAME-OFFER", g.call("FRAME-OFFER", self.desc, self.queue))
        frame, n, status = g.call("FRAME-TAKE", self.frame_room, self.queue, results=3)
        checked("FRAME-TAKE", status)
        _, status = g.call("PACKET-OBSERVE", frame, int(direction == "tx"), self.obs, self.obs_room, results=2)
        checked("PACKET-OBSERVE", status)
        data = self.field(self.obs, "FRAME.DATA")
        sender, dest = self._addresses(data, n)
        sampled = self.field(self.obs, "FRAME.SAMPLED?")
        return Packet(("rx", "tx")[self.field(self.obs, "OBS.DIRECTION")], g.read(data, n),
                      self.field(self.obs, "FRAME.PORT"), self.field(self.obs, "FRAME.SOURCE"),
                      self.field(self.obs, "FRAME.ARRIVAL-NS"),
                      self.field(self.obs, "FRAME.SAMPLE-CLOCK") if sampled else None,
                      self.field(self.obs, "FRAME.SAMPLE-INDEX") if sampled else None, sender, dest)

    def _put_frame(self, raw):
        if len(raw) > self.frame_room:
            raise ValueError("frame exceeds the station's packet buffer")
        self.g.machine.memory.write_bytes(self.payload, raw)

    def observe_external(self, raw, direction, *, port, source, arrival_ns):
        """Observe frame bytes from a modem that has supplied no sample timestamp."""
        if direction not in self.histories or any(not 0 <= v <= MASK for v in (port, source, arrival_ns)):
            raise ValueError("invalid external packet metadata")
        self._put_frame(raw)
        return self._observe(self.payload, len(raw), direction, port, source, arrival_ns)

    def transmit(self, raw, *, clock=1, first=None, lead=12, trail=3, amplitude=12000):
        g = self.g
        self._put_frame(raw)
        stream = self.streams["tx"]
        if first is None:
            first = self.field(stream, "SAMPLE.NEXT") if self.field(stream, "SAMPLE.CLOCK") == clock else 0
        checked("AFSK-TX-START", g.call("AFSK-TX-START", self.payload, len(raw), lead, trail, self.rate,
                                        amplitude, self.tx))
        cursor = first
        while True:
            n = g.call("AFSK-TX-READ", self.pcm, self.block_frames, self.tx)
            if n:
                self._publish("tx", n, cursor, clock)
                checked("HISTORY-PUSH", g.call("HISTORY-PUSH", self.block, self.histories["tx"]))
                cursor += n
            if n < self.block_frames:
                break
        return self._observe(self.payload, len(raw), "tx", self.port, self.source,
                             time.monotonic_ns(), clock, cursor-1)

    def _receive_block(self):
        g = self.g
        if self.field(self.block, "SAMPLE.RATE") != self.rate:
            raise ValueError("input sample rate differs from the configured modem")
        checked("HISTORY-PUSH", g.call("HISTORY-PUSH", self.block, self.histories["rx"]))
        frames = self.field(self.block, "SAMPLE.FRAMES")
        first = self.field(self.block, "SAMPLE.FIRST")
        clock = self.field(self.block, "SAMPLE.CLOCK")
        events = []
        offset = 0
        while offset < frames:
            n, status = g.call("AFSK-RX-BLOCK", self.block, offset, self.rx, results=2)
            checked("AFSK-RX-BLOCK", status)
            if not n:
                raise RuntimeError("receiver made no progress on a released buffer")
            offset += n
            if g.call("FRAME-BUFFER-READY?", self.rx):
                data, size = g.call("FRAME-BUFFER@", self.rx, results=2)
                try:
                    events.append(self._observe(data, size, "rx", self.port, self.source,
                                                time.monotonic_ns(), clock, first+offset-1))
                finally:
                    g.call("HDLC-RELEASE", self.rx, results=0)
        return events

    def receive_pcm(self, pcm, first, clock=1):
        if len(pcm) % 2:
            raise ValueError("incomplete PCM16 sample")
        events = []
        for start in range(0, len(pcm), 2*self.block_frames):
            block = pcm[start:start+2*self.block_frames]
            self.g.machine.memory.write_bytes(self.pcm, block)
            self._publish("rx", len(block)//2, first+start//2, clock)
            events.extend(self._receive_block())
        return events

    def receive_device(self):
        """Take one capture block. None means empty; an empty list means serviced."""
        status = self.g.call("AUDIO-IN-READ", self.pcm, 2*self.block_frames, self.streams["rx"], self.block)
        if status == 1:
            return None
        checked("AUDIO-IN-READ", status)
        return self._receive_block()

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
