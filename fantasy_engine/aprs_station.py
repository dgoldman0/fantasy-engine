"""Operate an Akashic APRS mailbox on a dedicated MegaPad disk image."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile
import time

from .workspace import workspace_root


STATES = ("queued", "unknown", "submitted", "acknowledged", "rejected", "expired",
          "received", "refused")
FILES = (b"/mail.pages", b"/mail.segment", b"/mail.a", b"/mail.b")
ROOTS = ("radio/station.f", "net/kiss.f", "utils/fs/drivers/vfs-mp64fs.f")


def checked(operation, status):
    if status:
        raise ValueError(f"{operation} returned guest status {status}")


def checked_mail(operation, status):
    if status:
        reason = {
            -24: "invalid frame or message field", 1: "no published store",
            2: "invalid mailbox argument", 3: "insufficient storage capacity",
            4: "filesystem I/O failed", 5: "corrupt stored data", 6: "mailbox busy",
            7: "station identity or live message number conflicts",
            8: "uncertain publication, reopen the image", 9: "message or attempt not found",
            10: "storage fault", 16: "read-only volume",
        }.get(status, "guest storage error")
        raise ValueError(f"{operation} failed ({status}): {reason}")


def paths():
    ws = workspace_root()
    for repo in (ws / "akashic", ws / "megapad"):
        if str(repo) not in sys.path:
            sys.path.insert(0, str(repo))
    return ws


def split_call(value):
    base, dash, suffix = value.partition("-")
    if not (1 <= len(base) <= 6 and base.isascii() and base.isalnum() and base.upper() == base):
        raise ValueError("use an uppercase AX.25 callsign of one to six characters")
    ssid = int(suffix) if dash else 0
    if dash and (not 1 <= ssid <= 15 or str(ssid) != suffix):
        raise ValueError("an explicit callsign suffix must be 1 through 15")
    return base.encode("ascii"), ssid


class ImageStation:
    """One serialized guest on an exclusively held, sector-backed station volume."""

    def __init__(self, image, call, port, remember_seconds, *, create=False):
        base, ssid = split_call(call)
        if not 0 <= port <= 15 or not 0 < remember_seconds < 1 << 63:
            raise ValueError("invalid KISS port or duplicate retention interval")
        ws = paths()
        from simulator.platform import create_address_space
        from simulator.runtime import MegaForthRuntime
        from simulator.storage import HostedStorageService
        from toolchain.guest import GuestSession

        machine = MegaForthRuntime(memory=create_address_space(external_size=32 << 20, hbw_size=1 << 20),
                                   execution_backend="native", storage=HostedStorageService(image_path=image))
        boot = (("kdos.f", (ws / "megapad" / "kdos.f").read_bytes()), ("userland", b"ENTER-USERLAND\n"))
        for name, data in boot:
            machine.evaluate(data, source_name=name, step_budget=5_000_000)
        self.g = g = GuestSession.open(ws / "akashic" / "akashic", ws / "megapad", ROOTS,
                                      booted=machine, prelude=("GUARD APRS-DISK-GUARD",))
        self.port = port
        bd, volume = g.record("/BLOCK-DEVICE"), g.record("/VOLUME")
        checked("open block device", g.call("BD-OPEN", bd))
        checked("open volume", g.call("VOL-RAW", bd, volume))
        arena, err = g.call("ARENA-NEW", 256 << 10, g.call("A-XMEM"), results=2)
        checked("allocate filesystem arena", err)
        vfs, err = g.call("VMP-NEW", arena, volume, results=2)
        checked("mount station image", err)
        self.frame_max = 4 * g.call("AX25-ADDRESS-SIZE") + 3 + g.call("AX25-UI-N1")
        self.store, self.work = g.record("PSTORE-SIZE"), g.record("PSTORE-WORK-SIZE")
        record_room = self.frame_max + g.call("PERSIST-RECORD-HEADER-SIZE") + 8
        record_buffer = g.reserve(record_room)
        checked_mail("initialize store workspace", g.call("PSTORE-WORK-INIT", record_buffer, record_room, self.work))
        names = [part for name in FILES for part in (g.put(name), len(name))]
        identity = b"Akashic APRS station mailbox".ljust(32, b" ")
        checked_mail("initialize store", g.call("PSTORE-INIT", *names, g.put(identity), self.frame_max,
                                           vfs, 0, 0, g.call("APRS-DISK-GUARD"), 0, 0, self.store))
        if create:
            checked_mail("provision store", g.call("PSTORE-PROVISION", self.store, self.work))
        status = g.call("PSTORE-OPEN", self.store, self.work)
        if not (create and status == g.call("PERSIST-S-ABSENT")):
            checked_mail("open store", status)
        self.mail, self.station = g.record("DELIVERY-SIZE"), g.record("STATION-SIZE")
        quota = image.stat().st_size
        checked_mail("open mailbox", self.call("DELIVERY-OPEN", self.store, self.work, quota, self.mail))
        path = g.reserve(14)
        for offset, label, number, high in ((0, b"APRS", 0, 1), (7, base, ssid, 0)):
            address = g.call("AX25-ADDRESS!", g.put(label), len(label), number, high, path + offset)
            checked("encode address", address)
        size = g.call("FRAME-PORT-BYTES", 1)
        self.output = g.reserve(size)
        checked("initialize frame port", g.call("FRAME-PORT-INIT", 6, 1, self.output, size))
        status = self.call("STATION-OPEN", path, 2, port, 0, self.output, remember_seconds,
                           self.mail, self.station)
        checked_mail("bind station", status)
        self.frame = g.record("FRAME-DESC-SIZE")
        self.slot, self.buffer = g.record("FRAME-DESC-SIZE"), g.reserve(self.frame_max)
        self.kiss_room = 2 * (self.frame_max + 1) + 2
        self.encoded = g.reserve(self.kiss_room)
        self.rx = g.record("KISS-RX-SIZE")
        self.read_room = self.kiss_room
        self.read_buffer = g.reserve(self.read_room)
        checked("initialize KISS", g.call("KISS-RX-INIT", g.reserve(self.frame_max), self.frame_max,
                                          self.read_buffer, self.read_room, self.rx))
        self.msg, self.ui = g.record("APRS-MESSAGE-SIZE"), g.record("AX25-UI-SIZE")

    def call(self, word, *args, results=1):
        """One bounded durable operation, including checked pages on the block device."""
        previous = self.g.call_steps
        self.g.call_steps = 10_000_000
        try:
            return self.g.call(word, *args, results=results)
        finally:
            self.g.call_steps = previous

    def queue(self, peer, text, now, ttl, retry, number=None):
        split_call(peer)
        if not (0 <= now < now + ttl < 1 << 63 and 0 < retry < 1 << 63):
            raise ValueError("expiry and retry must fit the positive guest clock range")
        word = "STATION-QUEUE" if number is not None else "STATION-QUEUE-TEXT"
        fields = [peer.encode("ascii"), text.encode("ascii")]
        if number is not None:
            fields.append(number.encode("ascii"))
        spans = []
        try:
            for data in fields:
                spans.extend((self.g.put(data), len(data)))
            ident, err = self.call(word, *spans, now, now + ttl, retry, self.station, results=2)
            checked_mail("queue message", err)
            return ident
        finally:
            for addr in spans[::2]:
                self.g.call("FREE", addr, results=0)

    def _emit(self, raw, n, sink):
        size, err = self.g.call("KISS-ENCODE", raw, n, self.port, self.encoded, self.kiss_room, results=2)
        checked("encode KISS frame", err)
        data = memoryview(self.g.read(self.encoded, size))
        while data:
            count = sink.write(data)
            if count is None or not 0 < count <= len(data):
                raise OSError("KISS sink did not accept the frame")
            data = data[count:]
        sink.flush()

    def send(self, now, sink):
        ident, attempt, raw, n, err = self.call("STATION-PREPARE", now, sink is not None,
                                                self.station, results=5)
        checked_mail("prepare transmission", err)
        if attempt:
            self._emit(raw, n, sink)
            checked_mail("record local handoff", self.call("STATION-HANDOFF", ident, attempt, now, 1, self.station))
        return ident, attempt

    def receive(self, source, sink, clock):
        g = self.g
        read_chunk = getattr(source, "read1", source.read)
        while chunk := read_chunk(self.read_room):
            g.machine.memory.write_bytes(self.read_buffer, chunk)
            offset = 0
            while offset < len(chunk):
                used = g.call("KISS-FEED", self.read_buffer + offset, len(chunk) - offset, self.rx)
                if used <= 0:
                    raise ValueError("KISS decoder made no progress")
                offset += used
                if not g.call("FRAME-BUFFER-READY?", self.rx):
                    continue
                try:
                    port = g.call("@", g.call("KISS.PORT", self.rx))
                    raw, n = g.call("FRAME-BUFFER@", self.rx, results=2)
                    stamp = time.monotonic_ns()
                    checked("received frame", g.call("FRAME-INIT", raw, n, port, 0, stamp, self.frame))
                    checked("lend output slot", g.call("STATION-OUTPUT!", self.buffer, self.frame_max,
                                                      self.slot, stamp, self.station))
                    _, err = self.call("STATION-RECEIVE", self.frame, clock(), self.station, results=2)
                    if err == -24:
                        print(f"Discarded malformed AX.25 or APRS data on KISS port {port}", file=sys.stderr)
                        continue
                    checked_mail("receive message", err)
                    frame, size, status = g.call("FRAME-TAKE", self.frame_max, self.output, results=3)
                    if status != g.call("CHAN-WOULD-BLOCK"):
                        checked("take reply", status)
                        self._emit(g.call("@", frame), size, sink)
                finally:
                    g.call("STATION-OUTPUT-CANCEL", self.station)
                    g.call("KISS-RELEASE", self.rx, results=0)

    def message(self, ident):
        g = self.g
        state, attempts, at, expires, err = self.call("DELIVERY-STATUS", ident, self.mail, results=5)
        checked_mail("read message state", err)
        raw, n, err = self.call("DELIVERY-PAYLOAD", ident, self.mail, results=3)
        checked_mail("read envelope", err)
        checked("decode AX.25", g.call("AX25-UI-DECODE", raw, n, self.ui))
        def field(word, record):
            return g.call("@", g.call(word, record))
        checked("decode APRS", g.call("APRS-MESSAGE-DECODE", field("AX25.INFO", self.ui),
                                     field("AX25.LENGTH", self.ui), self.msg))
        def span(word):
            a, n = g.call("2@", g.call(word, self.msg), results=2)
            return g.read(a, n).decode("ascii") if n else ""
        sender = field("AX25.PATH", self.ui)+g.call("AX25-ADDRESS-SIZE")
        length, ssid, _, err = g.call("AX25-ADDRESS@", sender, self.buffer, 6, results=4)
        checked("decode sender", err)
        call = g.read(self.buffer, length).decode("ascii")
        return dict(id=ident, sender=call + (f"-{ssid}" if ssid else ""), recipient=span("APRS.ADDRESS"),
                    text=span("APRS.BODY"), number=span("APRS.ID"), state=STATES[state], attempts=attempts,
                    time=at, expires=expires, frame=g.read(raw, n).hex())

    def messages(self, box):
        word = "DELIVERY-NEXT-IN" if box == "inbox" else "DELIVERY-NEXT-OUT"
        ident = 0
        while True:
            ident, err = self.call(word, ident, self.mail, results=2)
            checked_mail("read mailbox index", err)
            if not ident:
                return
            yield self.message(ident)

    def attempts(self, ident, count):
        for number in range(1, count + 1):
            start, finish, state, err = self.call("DELIVERY-ATTEMPT", ident, number, self.mail, results=4)
            checked_mail("read attempt", err)
            yield dict(number=number, started=start, finished=None if state == 1 else finish, state=STATES[state])


@contextmanager
def station_image(image, call, port=0, remember_seconds=86400):
    with Path(image).open("r+b") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield ImageStation(Path(image), call, port, remember_seconds)


def initialize(image, call, mib, port=0, remember_seconds=86400):
    paths()
    from diskutil import MAX_TOTAL_SECTORS, MP64FS, SECTOR_SIZE
    sectors = mib * (1 << 20) // SECTOR_SIZE
    if not 0 < sectors <= MAX_TOTAL_SECTORS:
        raise ValueError("image size exceeds MP64FS geometry")
    image = Path(image)
    if image.exists():
        raise FileExistsError(image)
    fs = MP64FS(total_sectors=sectors)
    fs.format()
    with tempfile.TemporaryDirectory(dir=image.parent, prefix=".aprs-") as scratch:
        fresh = Path(scratch)/"station.img"
        fresh.write_bytes(fs.img)
        ImageStation(fresh, call, port, remember_seconds, create=True)
        os.link(fresh, image)
        directory = os.open(image.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def main(argv=None, *, source=None, sink=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--call", required=True)
    parser.add_argument("--port", type=int, default=0, help="KISS logical port (0 to 15)")
    parser.add_argument("--remember", type=int, default=86400, help="incoming duplicate retention in seconds")
    parser.add_argument("--now", type=int, help="explicit UTC Unix seconds for a controlled exchange")
    sub = parser.add_subparsers(dest="operation", required=True)
    sub.add_parser("init").add_argument("--size-mib", type=int, required=True)
    queue = sub.add_parser("queue")
    queue.add_argument("peer")
    queue.add_argument("text")
    queue.add_argument("--ttl", type=int, required=True, help="lifetime in seconds")
    queue.add_argument("--retry", type=int, required=True, help="retry interval in seconds")
    queue.add_argument("--number", help="explicit APRS number (default assigns one)")
    sub.add_parser("send", help="write one due KISS frame to standard output")
    sub.add_parser("expire", help="expire due messages with the port offline")
    sub.add_parser("receive", help="read KISS from standard input and write replies to standard output")
    sub.add_parser("list").add_argument("box", choices=("inbox", "outbox"))
    sub.add_parser("show").add_argument("id", type=int)
    sub.add_parser("usage")
    args = parser.parse_args(argv)
    def clock():
        return int(time.time()) if args.now is None else args.now
    try:
        if not 0 <= clock() < 1 << 63:
            raise ValueError("time must fit nonnegative signed guest seconds")
        if args.operation == "init":
            initialize(args.image, args.call, args.size_mib, args.port, args.remember)
            return 0
        with station_image(args.image, args.call, args.port, args.remember) as station:
            if args.operation == "queue":
                print(station.queue(args.peer, args.text, clock(), args.ttl, args.retry, args.number))
            elif args.operation == "send":
                now = clock()
                output = sys.stdout.buffer if sink is None else sink
                while True:
                    ident, attempt = station.send(now, output)
                    if attempt or not ident:
                        break
            elif args.operation == "expire":
                now = clock()
                while station.send(now, None)[0]:
                    pass
            elif args.operation == "receive":
                station.receive(sys.stdin.buffer if source is None else source,
                                sys.stdout.buffer if sink is None else sink, clock)
            elif args.operation == "list":
                for row in station.messages(args.box):
                    print(json.dumps(row))
            elif args.operation == "show":
                row = station.message(args.id)
                print(json.dumps(row))
                for entry in station.attempts(args.id, row["attempts"]):
                    print(json.dumps(entry))
            else:
                values = station.call("DELIVERY-USAGE", station.mail, results=4)
                print(json.dumps(dict(zip(("pages", "segments", "root_reserve", "limit"), values))))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"aprs_station: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
