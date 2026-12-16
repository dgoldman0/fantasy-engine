# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Drive independently booted Akashic guests using PCM and sample indices."""

import hashlib
import json
import os
from pathlib import Path
import sys

import pytest

from radio_bench.channel import AudioCapture
from fantasy_engine.workspace import workspace_root

if not (workspace_root()/"akashic"/"local_testing").is_dir():
    pytest.skip("the radio station qualification needs the Akashic checkout", allow_module_level=True)
sys.path.insert(0, str(workspace_root() / "akashic" / "local_testing"))
from packet_station import Station
from test_hdlc import FLAG, frame_bits


def record(name, data):
    directory = os.environ.get("AKASHIC_RADIO_REPORT_DIR")
    if directory:
        Path(directory, name+".json").write_text(json.dumps(data, indent=2, sort_keys=True)+"\n")
    return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def numbered(sender, receiver, count=10):
    frames = [sender.encode(receiver.call, receiver.ssid,
                            f"{sender.call}-{sender.ssid}/{i:02d} ".encode()+b"\x00\xc0\xdb\xff")
              for i in range(count)]
    assert len(set(frames)) == count
    return frames


def transmit(sender, frames, prefix=53, suffix=130):
    audio = b"".join(sender.transmit(frame) for frame in frames)
    active = (prefix, prefix+len(audio)//2)
    return AudioCapture(bytes(2*prefix)+audio+bytes(2*suffix), sender.rate), active


def receive(station, capture):
    assert station.rate == capture.rate
    received = []
    for first, block in capture.blocks((71, 480, 193, 37)):
        received.extend(frame for frame, _ in station.receive(
            block, gap=first-station.index, deliver=station.deliver))
    return received


def reset_clock(station, first=0):
    station.g.call("SAMPLE-RESET", first, station.stream, results=0)
    station.g.call("AFSK-RX-RESET", station.rx, results=0)
    station.index = first


def control_pcm(body, rate, damage):
    """Independent NRZI synthesizer for a deliberate bad checksum on the air."""
    import math
    import struct
    bits = FLAG*12 + frame_bits(body, damage=damage) + FLAG*4
    out = bytearray()
    phase, last, mark = 0.0, -1, True
    for i in range((len(bits)*rate+1199)//1200):
        symbol = i*1200//rate
        if symbol != last:
            last = symbol
            if not bits[symbol]:
                mark = not mark
        out.extend(struct.pack("<h", round(12000*math.sin(phase))))
        phase = (phase+2*math.pi*(1200 if mark else 2200)/rate) % (2*math.pi)
    return bytes(out)
