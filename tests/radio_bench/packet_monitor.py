"""Drive host WAV files, PipeWire ports and evidence archives for radio qualification."""

import argparse
from contextlib import ExitStack, contextmanager
from pathlib import Path
import sys
import time
import wave
import zipfile

from .packet_recording import save_archive_bytes
from .guest_files import checked, mounted, operation_limit
from .packet_station import ARCHIVE_OPERATIONS, PacketMonitor, open_guest, open_recording, replay


@contextmanager
def watch_output(monitor, files, before, after, *, first_path=None):
    g = monitor.g
    watch, err = g.call("PWATCH-NEW", *files.path("/"), before, after, monitor.instance, results=2)
    checked("PWATCH-NEW", err)
    try:
        if first_path is not None:
            checked("PWATCH-FIRST!", g.call("PWATCH-FIRST!", *files.path(first_path)[:2], watch))
        yield watch
    finally:
        g.call("PWATCH-FREE", watch, results=0)


def copy_published(files, directory):
    # This private VFS root contains only the archives KDOS just published.
    g = files.g
    g.machine.drain_uart_output()
    g.call("VFS-DIR", files.volume, results=0)
    listing = g.machine.drain_uart_output().decode().splitlines()
    for line in listing:
        name, _size = line.split()
        destination = directory / name
        archive = "/" + name
        save_archive_bytes(destination, files.read(archive))
        checked("VFS-RM", g.call("VFS-RM", *files.path(archive)))
        print(destination)


def _receive(args):
    # The bench plays an external WAV into the capture device a block at a time.
    # On a mounted KDOS disk PWATCH-FILE serves the same recorder directly.
    g = open_guest()
    with wave.open(str(args.wav), "rb") as wav, ExitStack() as resources:
        rate = wav.getframerate()
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getcomptype() != "NONE":
            raise ValueError("the capture device needs mono signed PCM16")
        history = args.history if args.history is not None else 3*rate
        before = args.before if args.before is not None else 11*rate//4
        after = args.after if args.after is not None else rate//20
        monitor = resources.enter_context(PacketMonitor(g, rate, history))
        files = resources.enter_context(mounted(g, 4*history))
        watch = resources.enter_context(watch_output(monitor, files, before, after))
        device = g.machine.memory.mmio.audio_input
        clock = device.attach(rate, 1, monitor.block_frames)
        resources.callback(device.detach, clock)
        if args.window:
            checked("PWATCH-RANGE", g.call("PWATCH-RANGE", *args.window, clock, watch))
        args.directory.mkdir(exist_ok=True)
        copied = 0
        first = 0
        while pcm := wav.readframes(monitor.block_frames):
            if not device.offer(clock, first, pcm, time.monotonic_ns()):
                raise OSError("the virtual input refused a WAV block")
            first += len(pcm)//2
            with operation_limit(g, ARCHIVE_OPERATIONS):
                taken, err = g.call("PWATCH-CAPTURE", time.monotonic_ns(), watch, results=2)
            checked("PWATCH-CAPTURE", err)
            if not taken:
                raise OSError("the guest could not take the offered WAV block")
            count = g.call("PWATCH-COUNT", watch)
            if count != copied:
                copy_published(files, args.directory)
                copied = count
        if first != wav.getnframes():
            raise ValueError("truncated WAV data")
        with operation_limit(g, ARCHIVE_OPERATIONS):
            checked("PWATCH-FLUSH", g.call("PWATCH-FLUSH", watch))
        if g.call("PWATCH-COUNT", watch) != copied:
            copy_published(files, args.directory)

def transmit_file(monitor, raw, destination, *, clock=1, lead=12, trail=3, amplitude=12000):
    monitor._put_frame(raw)
    g = monitor.g
    with mounted(g, 2*monitor.history_frames) as files, operation_limit(g, ARCHIVE_OPERATIONS):
        checked("PMON-TRANSMIT-FILE", g.call("PMON-TRANSMIT-FILE", *files.path("/tx.pktclip"),
                monitor.payload, len(raw), lead, trail, amplitude, clock, monitor.instance))
        save_archive_bytes(destination, files.read("/tx.pktclip"))


def _listen(monitor, capture, timeout, destination):
    if timeout <= 0:
        raise ValueError("capture timeout must be positive")
    g = monitor.g
    device = g.machine.memory.mmio.audio_input
    with mounted(g, 2*monitor.history_frames) as files:
        with watch_output(monitor, files, monitor.history_frames, 0, first_path="/rx.pktclip") as watch:
            deadline = time.monotonic() + timeout
            while (remaining := deadline - time.monotonic()) > 0:
                if capture.error:
                    raise capture.error
                if not device.wait(min(remaining, 0.25)):
                    continue
                with operation_limit(g, ARCHIVE_OPERATIONS):
                    _, err = g.call("PWATCH-CAPTURE", time.monotonic_ns(), watch, results=2)
                checked("PWATCH-CAPTURE", err)
                if g.call("PWATCH-COUNT", watch):
                    save_archive_bytes(destination, files.read("/rx.pktclip"))
                    return
    raise TimeoutError("timed input did not complete before the capture deadline")

def main(argv=None):
    parser = argparse.ArgumentParser(prog="radio_bench.packet_monitor", description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    tx = subs.add_parser("transmit", help="modulate AX.25 frame bytes and save the transmitted clip")
    tx.add_argument("frame", help="hexadecimal octets, from destination address through information")
    tx.add_argument("output", type=Path)
    tx.add_argument("--rate", type=int, default=48000)
    tx.add_argument("--history", type=int, metavar="FRAMES")
    rx = subs.add_parser("receive", help="monitor a PCM16 WAV and save a clip for each received frame")
    rx.add_argument("wav", type=Path)
    rx.add_argument("directory", type=Path)
    rx.add_argument("--history", type=int, metavar="FRAMES")
    rx.add_argument("--before", type=int, metavar="FRAMES")
    rx.add_argument("--after", type=int, metavar="FRAMES")
    rx.add_argument("--window", type=int, nargs=2, metavar=("FIRST", "END"),
                    help="also save this sample interval, including when no packet decodes")
    live = subs.add_parser("listen", help="save the first packet received on a named PipeWire input")
    live.add_argument("output", type=Path)
    live.add_argument("--node", default="akashic-packet-monitor")
    live.add_argument("--rate", type=int, default=48000)
    live.add_argument("--block", type=int, default=480, metavar="FRAMES")
    live.add_argument("--history", type=int, metavar="FRAMES")
    live.add_argument("--queue-frames", type=int, help="capture queue capacity, default 16 blocks")
    live.add_argument("--timeout", type=float, default=30, metavar="SECONDS")
    listing = subs.add_parser("inspect", help="show frame bytes, timing, levels and available audio")
    listing.add_argument("files", nargs="+", type=Path)
    export = subs.add_parser("export", help="write one WAV per recorded span into a new directory")
    export.add_argument("file", type=Path)
    export.add_argument("directory", type=Path)
    play = subs.add_parser("replay", help="decode the saved spans on their original clock")
    play.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "transmit":
            raw = bytes.fromhex(args.frame)
            if not raw:
                raise ValueError("a transmitted frame requires at least one octet")
            with PacketMonitor(open_guest(), args.rate, args.history if args.history is not None else args.rate*3) as monitor:
                transmit_file(monitor, raw, args.output)
            print(args.output)
        elif args.command == "receive":
            _receive(args)
        elif args.command == "listen":
            guest = open_guest()
            from host_audio.pipewire import PipeWireCapture
            history = args.history if args.history is not None else args.rate*3
            with PacketMonitor(guest, args.rate, history, block_frames=args.block) as monitor:
                device = guest.machine.memory.mmio.audio_input
                with PipeWireCapture(device, name=args.node, channels=1, max_block_frames=args.block,
                                     queue_frames=args.queue_frames if args.queue_frames is not None else 16*args.block) as capture:
                    print(f"Connect the audio source to {args.node} using pw-link", flush=True)
                    _listen(monitor, capture, args.timeout, args.output)
            print(args.output)
        elif args.command == "inspect":
            for file in args.files:
                g = open_guest()
                with open_recording(g, file.read_bytes()) as (_, clip):
                    g.call("PCLIP-INSPECT", clip, results=0)
                    print(f"{file}\n{g.machine.drain_uart_output().decode()}", end="")
        elif args.command == "replay":
            frames = replay(args.file.read_bytes())
            for event in frames:
                print(f"{event.sender or '?'} > {event.destination or '?'}  "
                      f"clock {event.clock}, sample {event.sample}  {event.raw.hex(' ')}")
            print(f"{len(frames)} decoded")
        else:
            g = open_guest()
            with open_recording(g, args.file.read_bytes()) as (_, clip), mounted(g, args.file.stat().st_size) as output:
                args.directory.mkdir()
                cursor = 0
                while True:
                    with operation_limit(g, ARCHIVE_OPERATIONS):
                        cursor, done, err = g.call("PCLIP-EXPORT-STEP", *output.path("/"), cursor, clip, results=3)
                    checked("PCLIP-EXPORT-STEP", err)
                    copy_published(output, args.directory)
                    if done:
                        break
    except (ValueError, OSError, KeyError, wave.Error, zipfile.BadZipFile, EOFError) as e:
        print(f"{parser.prog}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
