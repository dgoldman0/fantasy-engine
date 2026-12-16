# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""MP64 cycles for capture, publication and delivery at two matched receiver states."""

import re
from pathlib import Path

from radio_stations import Station, record
from forth_snapshot import ForthSnapshot, printed_output
from packet_modem_profile import reserve
from emulator.system import HBW_BASE

ROOM, PERIOD = 300, 480


class ReceiverSnapshot(ForthSnapshot):
    """Preload the known waveform in the fixture's reserved high-bandwidth RAM."""
    def __init__(self, pcm, warm):
        self.pcm = pcm
        super().__init__(("audio/input.f", "signal/afsk1200-rx.f", "net/ax25-port.f"),
                         prelude=setup_words(warm), build_steps=250_000_000)

    def _new_system(self):
        system, uart = super()._new_system()
        if self._image is None:
            assert len(self.pcm) <= system.hbw_size
            system.load_binary(HBW_BASE, self.pcm)
        return system, uart


def setup_words(warm):
    sizes = {
        "L-PCM": 960, "L-REFERENCE": 960, "L-STREAM": "SAMPLE-STREAM-SIZE",
        "L-BLOCK": "SAMPLE-BLOCK-SIZE", "L-RX": "AFSK-RX-SIZE",
        "L-UI": "AX25-UI-SIZE", "L-DESC": "FRAME-DESC-SIZE",
        "L-PACKET": ROOM, "L-STORAGE": ROOM, "L-RING": "48000 AFSK-RX-RING-BYTES",
        "L-QUEUE": "1 FRAME-PORT-BYTES"}
    guest = (Path(__file__).parent/"fixtures"/"packet-live-receive.f").read_text().splitlines()
    return (
        f"{ROOM} CONSTANT L-ROOM", *(reserve(n,s) for n,s in sizes.items()),
        f"{HBW_BASE} CONSTANT L-WAVE",
        "JIT-ON", *guest,
        ": L-PUBLISH L-PCM 960 L-STREAM SAMPLE.NEXT @ L-STREAM L-BLOCK SAMPLE-PUBLISH THROW ;",
        ": L-INPUT L-PCM 960 L-STREAM L-BLOCK AUDIO-IN-READ THROW ;",
        ": L-WARM L-WAVE L-STREAM SAMPLE.NEXT @ 2* + L-PCM 960 MOVE L-PUBLISH",
        "    L-BLOCK 0 L-RX AFSK-RX-BLOCK THROW 480 <> IF -409 THROW THEN",
        "    L-RX FRAME-BUFFER-READY? IF -409 THROW THEN ;",
        ": L-PREP 0 ?DO L-WARM LOOP ;",
        ": L-READY L-REFERENCE L-PCM 960 MOVE ;",
        "JIT-OFF",
        "L-PACKET L-ROOM L-RING 48000 AFSK-RX-RING-BYTES 48000 L-RX AFSK-RX-INIT THROW",
        "SAMPLE-S16LE 1 SAMPLE-REAL 48000 1 L-STREAM SAMPLE-INIT THROW",
        "6 1 L-QUEUE 1 FRAME-PORT-BYTES FRAME-PORT-INIT THROW",
        f"{warm} L-PREP",
    )


def test_capture_and_frame_delivery_cycles():
    local = Station("N0CALL", 1, 48000)
    peer = Station("N0CALL", 2, 48000)
    frame = local.encode(peer.call, peer.ssid, bytes(range(256)))
    pcm = local.transmit(frame)
    [(actual, end)] = peer.receive(pcm, deliver=peer.deliver)
    assert actual == frame
    closing = (end - 1) // PERIOD
    image = ReceiverSnapshot(pcm, closing-1)
    layout = [': L-LAYOUT ." addresses " L-REFERENCE . L-STORAGE . CR ;', "L-LAYOUT"]
    output = printed_output("capture layout", layout, image.run(layout, max_steps=1_000_000))
    match = re.search(r"^addresses +(\d+) +(\d+)", output, re.M)
    assert match, output
    reference, storage = map(int, match.groups())
    rows = []
    for number, label in ((closing-1, "payload"), (closing, "delivery")):
        first = number * PERIOD
        block = pcm[first*2:(first+PERIOD)*2]
        assert len(block) == 960
        def setup(system):
            clock = system.audio_input.attach(48000, 1, PERIOD)
            assert clock == 1 and system.audio_input.offer(clock, first, block, 0)
            system._raw_mem_write_span(reference, block)
        row = {"window": label, "first_sample": first}
        for word, metric in (("L-PUBLISH 0 0", "publish_cycles"),
                             ("L-INPUT 0 0", "input_publish_cycles"),
                             ("L-SERVICE", "input_through_consumer_cycles")):
            received = []
            def inspect(system):
                received.append(system._raw_mem_read_span(storage, len(frame)))
            lines = [f"{number - (closing-1)} L-PREP", "L-READY",
                     f': L-TIME PERF-CYCLES >R {word} PERF-CYCLES R> - ." timed " . . . CR ;',
                     "L-TIME"]
            output = printed_output(metric, lines, image.run(
                lines, max_steps=5_000_000, setup=setup, inspect=inspect))
            m = re.search(r"^timed +(\d+) +(\d+) +(\d+)", output, re.M)
            assert m, output
            cycles, missed, length = map(int, m.groups())
            delivery = label == "delivery" and word == "L-SERVICE"
            assert missed == 0 and length == (len(frame) if delivery else 0)
            if delivery:
                assert received == [frame]
            row[metric] = cycles
        rows.append(row)
    record("live-mp64-cycles", dict(core_hz=100_000_000, block_samples=480,
                                    rate_hz=48000, completion_sample=end-1, measurements=rows))
    assert all(0 < r["input_through_consumer_cycles"] < 1_000_000 for r in rows)
