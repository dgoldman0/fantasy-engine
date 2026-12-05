"""Connect host test fixtures to the Akashic guest monitor and inspect its output."""

from contextlib import ExitStack, contextmanager
import sys
import time

from .packet_recording import Packet, Recording
from .guest_files import checked, mounted, operation_limit
from fantasy_engine.workspace import workspace_root


ROOTS = ("radio/clip-console.f", "radio/monitor-record.f")
MASK = (1 << 64) - 1
ARCHIVE_OPERATIONS = 30_000_000
REPLAY_OPERATIONS = 50_000_000


def open_guest():
    ws = workspace_root()
    if str(ws/"akashic") not in sys.path:
        sys.path.insert(0, str(ws/"akashic"))
    from toolchain.guest import GuestSession
    return GuestSession.open(ws/"akashic"/"akashic", ws/"megapad", ROOTS)


def field(g, rec, name):
    return g.call("@", g.call(name, rec)) & MASK


def read_observation(g, obs, ui, scratch):
    data, size = field(g, obs, "FRAME.DATA"), field(g, obs, "FRAME.LENGTH")
    sender = dest = None
    if g.call("AX25-UI-DECODE", data, size, ui) == 0:
        path = field(g, ui, "AX25.PATH")
        def address(pointer):
            n, ssid, _, err = g.call("AX25-ADDRESS@", pointer, scratch, 6, results=4)
            checked("AX25-ADDRESS@", err)
            call = g.read(scratch, n).decode("ascii")
            return f"{call}-{ssid}" if ssid else call
        sender, dest = address(path + g.call("AX25-ADDRESS-SIZE")), address(path)
    sampled = field(g, obs, "FRAME.SAMPLED?")
    return Packet(("rx", "tx")[field(g, obs, "OBS.DIRECTION")], g.read(data, size),
                  field(g, obs, "FRAME.PORT"), field(g, obs, "FRAME.SOURCE"), field(g, obs, "FRAME.ARRIVAL-NS"),
                  field(g, obs, "FRAME.SAMPLE-CLOCK") if sampled else None,
                  field(g, obs, "FRAME.SAMPLE-INDEX") if sampled else None, sender, dest)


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
        self.history_frames = history_frames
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
        return field(self.g, rec, name)

    def _packet(self, obs):
        return read_observation(self.g, obs, self.ui, self.callbuf)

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

    def transmit(self, raw, *, clock=1, first=None, lead=12, trail=3, amplitude=12000, on_block=None):
        self._put_frame(raw)
        if first is None:
            h = self.histories["tx"]
            first = self.field(h, "HISTORY.END") if self.field(h, "HISTORY.CLOCK") == clock else 0
        checked("PMON-TX-START", self.g.call("PMON-TX-START", self.payload, len(raw), lead, trail,
                                             amplitude, first, clock, self.instance))
        while True:
            block, obs, err = self.g.call("PMON-TX-NEXT", time.monotonic_ns(), self.instance, results=3)
            checked("PMON-TX-NEXT", err)
            if block and on_block:
                on_block(self.g.read(self.field(block, "SAMPLE.DATA"), self.field(block, "SAMPLE.BYTES")))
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

    def _observation(self, packet):
        if packet is None:
            return 0
        self._put_frame(packet.raw)
        obs, err = self.g.call("PMON-EXTERNAL", self.payload, len(packet.raw), int(packet.direction == "tx"),
                               packet.port, packet.source, packet.arrival_ns, self.instance, results=2)
        checked("PMON-EXTERNAL", err)
        if packet.clock is not None:
            self.g.call("FRAME-SAMPLE!", packet.sample, packet.clock, obs, results=0)
        return obs

    def clip(self, direction, clock, first, end, packet=None):
        if direction not in self.histories or not 0 <= first <= end <= MASK or not 0 <= clock <= MASK:
            raise ValueError("invalid requested clock or interval")
        with mounted(self.g, 2*min(self.history_frames, end-first)) as files:
            obs = self._observation(packet)
            with operation_limit(self.g, ARCHIVE_OPERATIONS):
                checked("PCLIP-SAVE-HISTORY", self.g.call("PCLIP-SAVE-HISTORY", *files.path("/clip"),
                        first, end, clock, int(direction == "tx"), obs, self.instance))
            return Recording.read(files.read("/clip"))

    def packet_clip(self, packet):
        with mounted(self.g, len(packet.raw)) as files:
            checked("PCLIP-SAVE-PACKET", self.g.call("PCLIP-SAVE-PACKET", *files.path("/clip"),
                                                     self._observation(packet)))
            return Recording.read(files.read("/clip"))


@contextmanager
def open_recording(g, raw):
    with mounted(g, 2*len(raw)) as files:
        files.write("/clip", raw)
        with operation_limit(g, ARCHIVE_OPERATIONS):
            clip, err = g.call("PCLIP-OPEN", *files.path("/clip"), results=2)
        checked("PCLIP-OPEN", err)
        try:
            yield files, clip
        finally:
            g.call("PCLIP-CLOSE", clip, results=0)


# The bench copies callback observations before KDOS reuses their buffers.
# The callback only collects evidence. The guest monitor owns all replay.
COLLECTOR = """
: bench-collect ( obs table -- ior )
    >R 1 CELLS R@ BBUF-SPACE 0 OVER ! >R DUP FRAME.LENGTH @ OBSERVATION-BYTES DUP ALLOCATE THROW
    DUP R> ! SWAP 2 PICK OBS.DIRECTION @ -ROT PACKET-OBSERVE NIP R> DROP ;
: bench-collect-xt ['] bench-collect ;
"""


def replay(recording, *, guest=None, block_frames=480):
    g = guest or open_guest()
    raw = recording.archive_bytes if isinstance(recording, Recording) else recording
    if g.machine.find(b"BENCH-COLLECT-XT") is None:
        g.machine.evaluate(COLLECTOR.encode(), source_name="bench observation sink", step_budget=g.call_steps)
    with open_recording(g, raw) as (_, clip):
        if not g.call("PCLIP-STREAM", clip, results=5)[2]:
            raise ValueError("the external modem supplied no sampled audio")
        with ExitStack() as buffers:
            ui = g.record("AX25-UI-SIZE")
            buffers.callback(g.call, "FREE", ui, results=0)
            scratch = g.reserve(6)
            buffers.callback(g.call, "FREE", scratch, results=0)
            table = g.record("BBUF-SIZE")
            g.call("FILL", table, g.call("BBUF-SIZE"), 0, results=0)
            try:
                with operation_limit(g, REPLAY_OPERATIONS):
                    checked("PCLIP-REPLAY", g.call("PCLIP-REPLAY", time.monotonic_ns(),
                            g.call("bench-collect-xt"), table, block_frames, clip))
                addr, size = g.call("BBUF$", table, results=2)
                return [read_observation(g, g.call("@", addr+i), ui, scratch) for i in range(0, size, 8)]
            finally:
                addr, size = g.call("BBUF$", table, results=2)
                for i in range(0, size, 8):
                    if obs := g.call("@", addr+i):
                        g.call("FREE", obs, results=0)
                g.call("BBUF-FREE", table, results=0)
                g.call("FREE", table, results=0)
