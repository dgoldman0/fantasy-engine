"""A guest request, a Dire Wolf reply, and both saved recordings independently decoded."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

import pytest

from fantasy_engine.packet_recording import Recording, wave_bytes
from fantasy_engine.packet_station import PacketMonitor, ROOTS, replay
from fantasy_engine.workspace import workspace_root
from radio_leviathan import boot_station
from radio_live import graph
from radio_reference import Reference
from radio_stations import Station
from radio_tnc import exchange


RATE, PERIOD = 48000, 480


def digest(data):
    return hashlib.sha256(data).hexdigest()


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
    requested = monitor.transmit(raw, clock=31, lead=32, trail=8)
    tx_path = tmp_path/"request.pktclip"
    monitor.clip("tx", requested.clock, 0, requested.sample+1, requested).save(tx_path)
    tx = Recording.load(tx_path)
    tx_pcm, = [s.pcm for s in tx.spans if s.kind == "data"]

    def answer(wire):
        received = peer.kiss_receive(wire)
        assert received == requested.raw
        external = monitor.observe_external(received, "rx", port=0, source=11, arrival_ns=time.monotonic_ns())
        assert external.clock is None and external.sample is None
        Recording.packet_only(external).save(tmp_path/"tnc-request.pktclip")
        return peer.kiss_write(reply)

    in_wire, out_wire, emitted = exchange(tmp_path, ref, tx_pcm+bytes(RATE), answer, len(reply))
    # Connection and drain silence are part of this independent player's recording.
    playback = bytes(RATE) + emitted + bytes(RATE)
    wav = tmp_path/"reply.wav"
    wav.write_bytes(wave_bytes(playback, RATE))
    observed, interface_pcm = [], bytearray()
    clock = None
    with graph(tmp_path, wav, radio, 24*PERIOD, helper) as capture:
        for block, events in monitor.captured_blocks(capture, timeout=6):
            assert block.first == len(interface_pcm)//2
            if clock is None:
                clock = block.clock
            assert block.clock == clock
            interface_pcm.extend(block.pcm)
            observed.extend(events)
            if len(interface_pcm)//2 >= len(playback)//2:
                break
        assert capture.error is None and radio.lost == capture.transport_dropped == capture.graph_xrun == 0
    while radio.wait(0):
        observed.extend(monitor.receive_device())
        block = radio.last
        assert (block.first, block.clock) == (len(interface_pcm)//2, clock)
        interface_pcm.extend(block.pcm)
    assert [p.raw for p in observed] == [reply]
    received, = observed
    assert received.clock == clock and received.source == 7 and received.arrival_ns > 0
    rx_path = tmp_path/"reply.pktclip"
    monitor.clip("rx", clock, 0, len(interface_pcm)//2, received).save(rx_path)
    rx = Recording.load(rx_path)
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
    after_gap = []
    try:
        for begin, end in ((0, gap_start), (gap_end, len(both)//2)):
            for first in range(begin, end, PERIOD):
                part = both[2*first:2*min(end, first+PERIOD)]
                assert radio.offer(fresh, first, part, time.monotonic_ns())
                after_gap.extend(monitor.receive_device())
    finally:
        radio.detach(fresh)
    assert [p.raw for p in after_gap] == [reply]
    gap_path = tmp_path/"interruption.pktclip"
    monitor.clip("rx", fresh, 0, len(both)//2, after_gap[0]).save(gap_path)
    gap = Recording.load(gap_path)
    assert [(s.first, s.frames) for s in gap.spans if s.kind == "gap"] == [(gap_start, 2*PERIOD)]
    assert gap.levels.count == len(both)//2-2*PERIOD
    assert [(p.raw, p.sample) for p in replay(gap)] == [(reply, after_gap[0].sample)]
    assert ref.decode(gap.spans[0].pcm, RATE, 0) == []
    assert ref.decode(gap.spans[2].pcm, RATE, 1) == [reply]
    monitor.close()
    report = dict(rate_hz=RATE, block_frames=PERIOD, repair_bits=0, packets=rows,
                  reference_tools_sha256={k:digest(Path(v).read_bytes()) for k,v in ref.tools.items()},
                  request_kiss=in_wire.hex(), reply_kiss=out_wire.hex(), tnc_reply_pcm_sha256=digest(emitted),
                  missing_first=gap_start, missing_frames=2*PERIOD, following_frame_hex=reply.hex(),
                  gap_clock=fresh, gap_replay_completion=after_gap[0].sample,
                  input_device_pcm_sha256=digest(interface_pcm), input_frames=len(interface_pcm)//2)
    if evidence := os.environ.get("AKASHIC_RADIO_REPORT_DIR"):
        target = Path(evidence)
        for name in ("request.pktclip", "reply.pktclip", "interruption.pktclip", "tnc-request.pktclip"):
            shutil.copyfile(tmp_path/name, target/name)
        (target/"exchange.json").write_text(json.dumps(report, indent=2)+"\n")
