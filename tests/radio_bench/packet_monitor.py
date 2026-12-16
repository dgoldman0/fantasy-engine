# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Bench glue between host files and the KDOS packet monitor.

Each function moves bytes between the host and a private guest volume and
calls the KDOS word that does the work: PMON-TRANSMIT-FILE generates and
records a packet's waveform, PWATCH-FILE monitors a WAV file, PWATCH-LISTEN
monitors the capture device until its guest predicate ends the watch, and
PCLIP-INSPECT and PCLIP-EXPORT-DIR read an archive. PCLIP-REPLAY's glue is
``packet_station.replay``. Step allowances scale with the work: each capture
block, exported span or second of listening gets the allowance one capture
call has (``ARCHIVE_OPERATIONS``).
"""

from contextlib import contextmanager
import math
import time

from .guest_files import checked, mounted, operation_limit
from .packet_recording import save_archive_bytes
from .packet_station import ARCHIVE_OPERATIONS, open_recording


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
    """Copy every archive in the private volume's root to DIRECTORY, remove
    it from the volume, and return the copies' paths."""
    g = files.g
    g.machine.drain_uart_output()
    g.call("VFS-DIR", files.volume, results=0)
    listing = g.machine.drain_uart_output().decode().splitlines()
    copied = []
    for line in listing:
        name, _size = line.split()
        destination = directory / name
        archive = "/" + name
        save_archive_bytes(destination, files.read(archive))
        checked("VFS-RM", g.call("VFS-RM", *files.path(archive)))
        copied.append(destination)
    return copied


def transmit_file(monitor, raw, destination, *, clock=1, lead=12, trail=3, amplitude=12000):
    monitor._put_frame(raw)
    g = monitor.g
    with mounted(g, 2*monitor.history_frames) as files, operation_limit(g, ARCHIVE_OPERATIONS):
        checked("PMON-TRANSMIT-FILE", g.call("PMON-TRANSMIT-FILE", *files.path("/tx.pktclip"),
                monitor.payload, len(raw), lead, trail, amplitude, clock, monitor.instance))
        save_archive_bytes(destination, files.read("/tx.pktclip"))


def receive_file(monitor, wav, directory, *, before, after, window=None, clock=1):
    """Monitor WAV, the bytes of a mono PCM16 WAV file, with PWATCH-FILE on
    CLOCK and copy each archive it publishes into DIRECTORY: one for each
    received frame, with BEFORE and AFTER frames of audio around it, and one
    for WINDOW, a (first, end) interval, when given."""
    g = monitor.g
    blocks = math.ceil(len(wav) / (2 * monitor.block_frames)) + 1
    with mounted(g, len(wav)) as source, mounted(g, 4*monitor.history_frames) as files:
        source.write("/input.wav", wav)
        with watch_output(monitor, files, before, after) as watch:
            if window is not None:
                checked("PWATCH-RANGE", g.call("PWATCH-RANGE", *window, clock, watch))
            with operation_limit(g, ARCHIVE_OPERATIONS * blocks):
                checked("PWATCH-FILE", g.call("PWATCH-FILE", *source.path("/input.wav"), clock, watch))
        directory.mkdir(exist_ok=True)
        return copy_published(files, directory)


# The guest's deadline for PWATCH-LISTEN: continue while MS@ is before it.
DEADLINE = """
: bench-until ( deadline-ms -- more? ) MS@ > ;
: bench-until-xt ['] bench-until ;
"""


def listen(monitor, timeout, destination):
    """Run PWATCH-LISTEN on the capture device until the first received
    frame's archive is published or TIMEOUT seconds pass on the guest's clock,
    and save that archive at DESTINATION. The archive holds the retained
    history through the end of the frame's capture block."""
    if timeout <= 0:
        raise ValueError("listening needs a positive timeout")
    g = monitor.g
    rtc = g.machine.memory.mmio.rtc
    if rtc.clock_mode == "manual":
        rtc.bind_monotonic_clock(time.monotonic_ns)
    if g.machine.find(b"BENCH-UNTIL-XT") is None:
        g.machine.evaluate(DEADLINE.encode(), source_name="bench deadline", step_budget=g.call_steps)
    deadline = g.call("MS@") + math.ceil(1000 * timeout)
    blocks = math.ceil(timeout * monitor.rate / monitor.block_frames) + 1
    with mounted(g, 2*monitor.history_frames) as files:
        with watch_output(monitor, files, monitor.history_frames, 0, first_path="/rx.pktclip") as watch:
            with operation_limit(g, ARCHIVE_OPERATIONS * blocks):
                checked("PWATCH-LISTEN", g.call("PWATCH-LISTEN", g.call("bench-until-xt"), deadline,
                                                watch))
            if not g.call("PWATCH-COUNT", watch):
                raise TimeoutError("no frame arrived before the guest's deadline")
            save_archive_bytes(destination, files.read("/rx.pktclip"))


def inspect(g, archive):
    """PCLIP-INSPECT's report on the archive's bytes."""
    with open_recording(g, archive) as (_, clip):
        g.machine.drain_uart_output()
        g.call("PCLIP-INSPECT", clip, results=0)
        return g.machine.drain_uart_output().decode()


def export(g, archive, directory):
    """Export the archive's data spans as WAV files, with its report, through
    PCLIP-EXPORT-DIR, and copy them into DIRECTORY, which must not exist. An
    archive that fails its checks leaves no directory."""
    with open_recording(g, archive) as (_, clip), mounted(g, len(archive)) as output:
        with operation_limit(g, ARCHIVE_OPERATIONS * (g.call("PCLIP-SPANS", clip) + 1)):
            _cursor, err = g.call("PCLIP-EXPORT-DIR", *output.path("/"), clip, results=2)
        checked("PCLIP-EXPORT-DIR", err)
        directory.mkdir()
        return copy_published(output, directory)
