"""Drive host WAV files, PipeWire ports and evidence archives for radio qualification."""

import argparse
from collections import deque
from pathlib import Path
import sys
import wave
import zipfile

from .packet_recording import wave_name
from .guest_files import checked, operation_limit
from .packet_station import ARCHIVE_OPERATIONS, PacketMonitor, open_guest, open_recording, replay


def _receive(args):
    with wave.open(str(args.wav), "rb") as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getcomptype() != "NONE":
            raise ValueError("the packet modem reads mono, signed PCM16 WAV files")
        rate = wav.getframerate()
        before = args.before if args.before is not None else 11*rate//4
        after = args.after if args.after is not None else rate//20
        if before < 1 or after < 0:
            raise ValueError("pre-roll must be positive and post-roll nonnegative")
        with PacketMonitor(open_guest(), rate, args.history if args.history is not None else rate*3) as monitor:
            args.directory.mkdir(exist_ok=True)
            pending = deque()
            def save_ready(end, *, eof=False):
                while pending and (eof or pending[0].sample+1+after <= end):
                    event = pending.popleft()
                    first = max(0, event.sample+1-before)
                    clip = monitor.clip("rx", event.clock, first, event.sample+1+after, event)
                    path = args.directory / f"rx-{event.clock}-{event.sample}.pktclip"
                    clip.save(path)
                    print(path)
            cursor = 0
            for_window = args.window
            if for_window and not 0 <= for_window[0] < for_window[1]:
                raise ValueError("the requested window requires a nonempty sample interval")
            def save_window():
                start, stop = for_window
                clip = monitor.clip("rx", 1, start, stop)
                path = args.directory / f"window-1-{start}-{stop}.pktclip"
                clip.save(path)
                print(path)
            while data := wav.readframes(monitor.block_frames):
                pending.extend(monitor.receive_pcm(data, cursor))
                cursor += len(data)//2
                save_ready(cursor)
                if for_window and for_window[1] <= cursor:
                    save_window()
                    for_window = None
            if cursor != wav.getnframes():
                raise ValueError("truncated WAV data")
            save_ready(cursor, eof=True)
            if for_window:
                save_window()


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
                event = monitor.transmit(raw)
                clip = monitor.clip("tx", event.clock, 0, event.sample+1, event)
                clip.save(args.output)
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
                    for block, frames in monitor.captured_blocks(capture, args.timeout):
                        if frames:
                            event = frames[0]
                            end = block.first + block.frames
                            break
                monitor.clip("rx", event.clock, max(0, end-history), end, event).save(args.output)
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
            with open_recording(g, args.file.read_bytes()) as (files, clip):
                args.directory.mkdir()
                for i in range(g.call("PCLIP-SPANS", clip)):
                    if g.call("PCLIP-SPAN", i, clip, results=3)[2] == g.call("HISTORY-DATA"):
                        name = "/span.wav"
                        with operation_limit(g, ARCHIVE_OPERATIONS):
                            checked("PCLIP-EXPORT-WAV", g.call("PCLIP-EXPORT-WAV", *files.path(name), i, clip))
                        (args.directory / wave_name(i)).write_bytes(files.read(name))
                        checked("VFS-RM", g.call("VFS-RM", *files.path(name)))
                g.call("PCLIP-INSPECT", clip, results=0)
                (args.directory / "recording.txt").write_bytes(g.machine.drain_uart_output())
    except (ValueError, OSError, KeyError, wave.Error, zipfile.BadZipFile, EOFError) as e:
        print(f"{parser.prog}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
