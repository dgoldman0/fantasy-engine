# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""A guest request, a Dire Wolf reply, and both saved recordings independently decoded."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

import pytest

from radio_bench.guest_files import checked, mounted, operation_limit
from radio_bench.packet_monitor import copy_published, transmit_file, watch_output
from radio_bench.packet_recording import Recording, wave_bytes
from radio_bench.packet_station import ARCHIVE_OPERATIONS, PacketMonitor, ROOTS, replay
from fantasy_engine.workspace import workspace_root
from radio_leviathan import boot_station
from radio_live import graph
from radio_reference import Reference
from radio_stations import Station
from radio_tnc import exchange


RATE, PERIOD = 48000, 480


def digest(data):
    return hashlib.sha256(data).hexdigest()


@contextmanager
def recorded_input(monitor, directory, stem, postroll):
    """Keep the receiver running while the bench measures the virtual input pins."""
    g = monitor.g
    with mounted(g, 2*monitor.history_frames) as files, watch_output(
            monitor, files, monitor.history_frames, postroll) as watch:
        def poll():
            took, err = g.call("PWATCH-CAPTURE", time.monotonic_ns(), watch, results=2)
            checked("PWATCH-CAPTURE", err)
            return took
        yield poll
        with operation_limit(g, ARCHIVE_OPERATIONS):
            checked("PWATCH-FLUSH", g.call("PWATCH-FLUSH", watch))
        assert g.call("PWATCH-COUNT", watch) == 1
        collection = directory / stem
        collection.mkdir()
        copy_published(files, collection)
        artifact, = collection.iterdir()
        artifact.rename(directory / (stem + ".pktclip"))


def test_request_reply_through_virtual_audio_and_saved_clips(tmp_path):
    helper = workspace_root()/"megapad"/"host_audio"/"mp64-pw-capture"
    if not helper.is_file() or not all(shutil.which(s) for s in ("pipewire", "pw-cat", "pw-link")):
        pytest.skip("build the MegaPad capture client and install the PipeWire tools")
    ref = Reference(tmp_path)
    station = boot_station("N0CALL", 1, RATE, clock=1, roots=ROOTS)
    peer = Station("N0CALL", 2, RATE)
    monitor = PacketMonitor(station.g, RATE, 3*RATE, source=7)
    radio = monitor.g.machine.memory.mmio.audio_input
    raw = station.encode("N0CALL", 2, b"request/0042\x00\xc0\xdb\xff")
    reply = peer.encode("N0CALL", 1, b"reply/0042\x00\xdb\xc0"+hashlib.sha256(raw).digest()[:8])
    tx_path = tmp_path/"request.pktclip"
    transmit_file(monitor, raw, tx_path, clock=31, lead=32, trail=8)
    tx = Recording.load(tx_path)
    requested = tx.packet
    tx_pcm, = [s.pcm for s in tx.spans if s.kind == "data"]

    def answer(wire):
        received = peer.kiss_receive(wire)
        assert received == requested.raw
        external = monitor.observe_external(received, "rx", port=0, source=11, arrival_ns=time.monotonic_ns())
        assert external.clock is None and external.sample is None
        monitor.packet_clip(external).save(tmp_path/"tnc-request.pktclip")
        return peer.kiss_write(reply)

    in_wire, out_wire, emitted = exchange(tmp_path, ref, tx_pcm+bytes(RATE), answer, len(reply))
    # Connection and drain silence are part of this independent player's recording.
    playback = bytes(RATE) + emitted + bytes(RATE)
    wav = tmp_path/"reply.wav"
    wav.write_bytes(wave_bytes(playback, RATE))
    interface_pcm = bytearray()
    clock = None
    rx_path = tmp_path/"reply.pktclip"
    with recorded_input(monitor, tmp_path, "reply", len(playback)//2+RATE) as service:
        def receive_one():
            nonlocal clock
            assert service()
            block = radio.last
            assert block.first == len(interface_pcm)//2
            if clock is None:
                clock = block.clock
            assert block.clock == clock
            interface_pcm.extend(block.pcm)

        with graph(tmp_path, wav, radio, 24*PERIOD, helper) as capture:
            deadline = time.monotonic() + 6
            while len(interface_pcm) < len(playback):
                assert time.monotonic() < deadline and capture.error is None
                if radio.wait(.05):
                    receive_one()
            assert radio.lost == capture.transport_dropped == capture.graph_xrun == 0
        while radio.wait(0):
            receive_one()
    rx = Recording.load(rx_path)
    received = rx.packet
    assert received.raw == reply and received.clock == clock and received.source == 7 and received.arrival_ns > 0
    rx_pcm, = [s.pcm for s in rx.spans if s.kind == "data"]
    assert rx_pcm == bytes(interface_pcm)
    rows = []
    for clip, played, expected in ((tx, tx_pcm, raw), (rx, rx_pcm, reply)):
        local = replay(clip)
        other = ref.decode(played, RATE, 1)
        assert [p.raw for p in local] == other == [expected] == [clip.packet.raw]
        if clip.direction == "rx":
            assert local[0].sample == received.sample
        rows.append(dict(direction=clip.direction, clock=clip.clock, frames=clip.levels.count,
                         packet_sample=clip.packet.sample, replay_completion=local[0].sample,
                         pcm_sha256=digest(played), frame_hex=expected.hex(),
                         guest_decoded=len(local), direwolf_decoded=len(other)))

    # A known input discontinuity, through the same guest audio device. The
    # following waveform is the distinct reply actually transmitted by Dire Wolf.
    fresh = radio.attach(RATE, 1, PERIOD)
    gap_start = rows[0]["replay_completion"] - len(raw)*4*(RATE//1200)
    gap_end = gap_start + 2*PERIOD
    both = tx_pcm + emitted
    try:
        with recorded_input(monitor, tmp_path, "interruption", len(both)//2+RATE) as service:
            for begin, end in ((0, gap_start), (gap_end, len(both)//2)):
                for first in range(begin, end, PERIOD):
                    part = both[2*first:2*min(end, first+PERIOD)]
                    assert radio.offer(fresh, first, part, time.monotonic_ns())
                    assert service()
    finally:
        radio.detach(fresh)
    gap = Recording.load(tmp_path/"interruption.pktclip")
    assert gap.packet.raw == reply
    assert [(s.first, s.frames) for s in gap.spans if s.kind == "gap"] == [(gap_start, 2*PERIOD)]
    assert gap.levels.count == len(both)//2-2*PERIOD
    assert [(p.raw, p.sample) for p in replay(gap)] == [(reply, gap.packet.sample)]
    assert ref.decode(gap.spans[0].pcm, RATE, 0) == []
    assert ref.decode(gap.spans[2].pcm, RATE, 1) == [reply]
    monitor.close()
    report = dict(rate_hz=RATE, block_frames=PERIOD, repair_bits=0, packets=rows,
                  reference_tools_sha256={k:digest(Path(v).read_bytes()) for k,v in ref.tools.items()},
                  request_kiss=in_wire.hex(), reply_kiss=out_wire.hex(), tnc_reply_pcm_sha256=digest(emitted),
                  missing_first=gap_start, missing_frames=2*PERIOD, following_frame_hex=reply.hex(),
                  gap_clock=fresh, gap_replay_completion=gap.packet.sample,
                  input_device_pcm_sha256=digest(interface_pcm), input_frames=len(interface_pcm)//2)
    if evidence := os.environ.get("AKASHIC_RADIO_REPORT_DIR"):
        target = Path(evidence)
        for name in ("request.pktclip", "reply.pktclip", "interruption.pktclip", "tnc-request.pktclip"):
            shutil.copyfile(tmp_path/name, target/name)
        (target/"exchange.json").write_text(json.dumps(report, indent=2)+"\n")
