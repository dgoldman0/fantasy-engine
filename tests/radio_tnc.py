# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""One offline TNC, with its serial, PCM input and PCM output under test control."""

import os
import select
import subprocess
import time
import tty


def write_before(fd, data, deadline):
    view = memoryview(data)
    while view:
        left = deadline - time.monotonic()
        assert left > 0 and select.select([], [fd], [], left)[1], "timed out writing to the TNC"
        view = view[os.write(fd, view[:4096]):]


def exchange(directory, reference, pcm, reply_for, reply_octets):
    """Wait for a decoded KISS request before asking the TNC to transmit its reply."""
    master, slave = os.openpty()
    raw = directory/"transmit.raw"
    config = directory/"direwolf.conf"
    alsa = directory/"alsa.conf"
    try:
        tty.setraw(slave)
        os.set_blocking(master, False)
        alsa.write_text('pcm.silent { type null }\n'
                        f'pcm.capturefile {{ type file slave.pcm "silent" file "{raw}" format "raw" }}\n')
        config.write_text("ADEVICE stdin capturefile\nARATE 48000\nACHANNELS 1\n"
                          "CHANNEL 0\nMYCALL N0CALL-3\nMODEM 1200\nFIX_BITS 0\n"
                          "TXDELAY 16\nTXTAIL 8\nDWAIT 0\nPERSIST 255\nSLOTTIME 1\n"
                          f"AGWPORT 0\nKISSPORT 0\nDNSSD 0\nSERIALKISS {os.ttyname(slave)} 9600\n")
        env = {**reference.env, "ALSA_CONFIG_PATH": str(alsa)}
        deadline = time.monotonic()+120
        logpath = directory/"tnc.log"
        with logpath.open("wb") as log, subprocess.Popen(
            [reference.tools["direwolf"], "-t", "0", "-c", str(config)], cwd=directory, env=env,
            stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT, bufsize=0,
        ) as tnc:
            try:
                os.set_blocking(tnc.stdin.fileno(), False)
                write_before(tnc.stdin.fileno(), pcm, deadline)
                wire = bytearray()
                while wire.count(192) < 2:
                    assert tnc.poll() is None, logpath.read_text(errors="replace")
                    left = min(5.0, deadline-time.monotonic())
                    assert left > 0, logpath.read_text(errors="replace")
                    if select.select([master], [], [], left)[0]:
                        wire.extend(os.read(master, 4096))
                sent = reply_for(bytes(wire))
                write_before(master, sent, deadline)
                # The null playback device immediately accepts a complete waveform.
                # Wait for a stable, nonempty file containing at least the frame body.
                size, since = 0, time.monotonic()
                minimum = reply_octets*8*40*2
                while time.monotonic() < deadline:
                    assert tnc.poll() is None, logpath.read_text(errors="replace")
                    current = raw.stat().st_size if raw.exists() else 0
                    if current != size:
                        size, since = current, time.monotonic()
                    elif size >= minimum and time.monotonic()-since >= 0.3:
                        break
                    time.sleep(.025)
                assert size >= minimum, logpath.read_text(errors="replace")
            finally:
                if tnc.poll() is None:
                    tnc.terminate()
                    try:
                        tnc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        tnc.kill()
                        tnc.wait()
                tnc.stdin.close()
        return bytes(wire), sent, raw.read_bytes()
    finally:
        os.close(slave)
        os.close(master)
