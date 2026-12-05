"""Operate the two-way packet monitor through its guest and command interfaces."""
import hashlib
import json
import math
import struct
import zipfile

import pytest

from radio_bench.packet_monitor import main, transmit_file
from radio_bench.packet_recording import Recording
from radio_bench.packet_station import PacketMonitor, open_guest, replay


# Destination APRS, source N0CALL-1, UI, PID F0, then binary information.
RAW = bytes.fromhex("82a0a4a64040609c60868298986303f0") + b"monitor\x00\xc0\xdb\xff"


def test_operator_can_transmit_inspect_export_receive_and_replay(tmp_path, capsys):
    out, exported, inbox = tmp_path/"tx.pktclip", tmp_path/"wave", tmp_path/"received"
    assert main(["transmit", RAW.hex(), str(out)]) == 0
    tx = Recording.load(out)
    assert tx.packet.raw == RAW and tx.packet.sample == tx.end-1
    assert (tx.packet.sender, tx.packet.destination) == ("N0CALL-1", "APRS")
    assert main(["inspect", str(out)]) == 0
    assert "Last generated sample" in capsys.readouterr().out
    assert main(["export", str(out), str(exported)]) == 0
    assert main(["receive", str(exported/"span-0000.wav"), str(inbox),
                 "--after", "0", "--window", "0", "40"]) == 0
    received, = inbox.glob("rx-*.pktclip")
    rx = Recording.load(received)
    assert rx.packet.raw == RAW and rx.packet.direction == "rx"
    assert rx.packet.sample < tx.packet.sample and rx.levels.count == rx.end
    assert Recording.load(inbox/"window-1-0-40.pktclip").levels.count == 40
    assert main(["replay", str(out)]) == 0 and "1 decoded" in capsys.readouterr().out
    before = out.read_bytes()
    with pytest.raises(FileExistsError):
        tx.save(out)
    assert out.read_bytes() == before and not list(tmp_path.glob("*.partial"))


def test_gap_replay_retention_restart_and_external_modem(tmp_path):
    g = open_guest()
    monitor = PacketMonitor(g, 48000, 96000)
    transmit_file(monitor, RAW, tmp_path/"one", clock=29)
    transmit_file(monitor, RAW+b"/2", tmp_path/"two", clock=29)
    first, second = (Recording.load(tmp_path/name).packet for name in ("one", "two"))
    tx = monitor.clip("tx", 29, 0, second.sample+1, second)
    pcm = tx.spans[0].pcm
    gap = (first.sample//2, first.sample//2+731)
    events = monitor.receive_pcm(pcm[:2*gap[0]], 0, 29)
    events += monitor.receive_pcm(pcm[2*gap[1]:], gap[1], 29)
    assert [p.raw for p in events] == [second.raw]
    clip = monitor.clip("rx", 29, 0, tx.end, events[0])
    assert [s.kind for s in clip.spans] == ["data","gap","data"]
    assert (clip.spans[1].first, clip.spans[1].frames) == (gap[0],731)
    known = pcm[:2*gap[0]] + pcm[2*gap[1]:]
    samples = [x for x, in struct.iter_unpack("<h", known)]
    assert (clip.levels.count, clip.levels.total, clip.levels.squares) == (
        len(samples), sum(samples), sum(x*x for x in samples))
    assert clip.levels.rms == pytest.approx(math.sqrt(sum(x*x for x in samples)/len(samples)))
    clip.save(tmp_path/"gap.pktclip")
    assert [(e.raw, e.sample) for e in replay(Recording.load(tmp_path/"gap.pktclip"))] == [
        (events[0].raw, events[0].sample)]
    assert monitor.clip("tx", 29, 0, tx.end).spans == tx.spans
    monitor.receive_pcm(b"\x00\x00"*10, 0, 30)
    assert monitor.clip("rx", 29, 0, 10).spans[0].kind == "other-clock"
    monitor.receive_pcm(b"\x00\x00"*10, 105000, 30)
    assert [s.kind for s in monitor.clip("rx",30,0,105011).spans] == ["expired","gap","data","pending"]
    external = monitor.observe_external(RAW, "rx", port=12, source=65, arrival_ns=12345)
    unclocked = monitor.packet_clip(external)
    unclocked.save(tmp_path/"kiss.pktclip")
    assert Recording.load(tmp_path/"kiss.pktclip") == unclocked
    assert external.sample is None and external.clock is None and external.port == 12
    assert external.arrival_ns == 12345
    with pytest.raises(ValueError, match="no sampled audio"):
        replay(unclocked)


def test_guest_buffers_released_after_partial_allocation_and_close(monkeypatch):
    g = open_guest()
    allocated, freed = [], []
    original_reserve, original_call = g.reserve, g.call
    def reserve(size):
        if len(allocated) == 2:
            raise MemoryError("injected exhaustion")
        addr = original_reserve(size)
        allocated.append(addr)
        return addr
    def call(word, *args, **kwargs):
        result = original_call(word, *args, **kwargs)
        if word == "FREE":
            freed.append(args[0])
        return result
    monkeypatch.setattr(g, "reserve", reserve)
    monkeypatch.setattr(g, "call", call)
    with pytest.raises(MemoryError, match="exhaustion"):
        PacketMonitor(g, 48000, 11)
    assert freed == list(reversed(allocated))
    monkeypatch.setattr(g, "reserve", original_reserve)
    with PacketMonitor(g, 48000, 11) as monitor:
        assert monitor.receive_pcm(b"\x00\x00", 0) == []
    released = len(freed)
    monitor.close()
    assert len(freed) == released and released > 2
    with pytest.raises(RuntimeError, match="closed"):
        monitor.receive_pcm(b"\x00\x00", 1)


def test_listen_command_takes_the_first_frame_from_the_guest_device(tmp_path, monkeypatch):
    from threading import Event
    import time
    from radio_bench import packet_monitor as command

    g = open_guest()
    from host_audio import pipewire
    with PacketMonitor(g, 48000, 48000) as sender:
        transmit_file(sender, RAW, tmp_path/"source")
        clip = Recording.load(tmp_path/"source")
        event, audio = clip.packet, clip.spans[0].pcm
    stopped = []
    class RecordedSource:
        error = None

        def __init__(self, device, *, channels, max_block_frames, queue_frames, name):
            self.device = device
            self.clock = device.attach(48000, channels, queue_frames)
            self.started = Event()
            for first in range(0, len(audio)//2, max_block_frames):
                pcm = audio[2*first:2*(first+max_block_frames)]
                assert device.offer(self.clock, first, pcm, time.monotonic_ns())
            self.started.set()

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.device.detach(self.clock)
            stopped.append(True)

    monkeypatch.setattr(command, "open_guest", lambda: g)
    monkeypatch.setattr(pipewire, "PipeWireCapture", RecordedSource)
    path = tmp_path/"heard.pktclip"
    assert main(["listen", str(path), "--queue-frames", "48000"]) == 0
    clip = Recording.load(path)
    assert stopped == [True] and clip.packet.raw == RAW
    assert 0 <= clip.packet.sample < clip.end <= event.sample+1
    assert clip.spans[0].pcm == audio[:2*clip.end]


def test_integrity_before_export(tmp_path):
    m = PacketMonitor(open_guest(), 44100, 17)
    m.receive_pcm(struct.pack("<5h", -32768, 0, 30000, 30001, 32767), 0, 9)
    clip = m.clip("rx", 9, 0, 5)
    assert clip.levels.rails == 2 and clip.levels.peak == 32768
    path = tmp_path/"source.pktclip"
    clip.save(path)
    altered = tmp_path/"broken.pktclip"
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(altered, "w") as dst:
        meta = json.loads(src.read("manifest.json"))
        meta["spans"][0]["pcm_sha256"] = hashlib.sha256(b"").hexdigest()
        dst.writestr("manifest.json", json.dumps(meta))
        dst.writestr("span-0000.wav", src.read("span-0000.wav"))
    target = tmp_path/"unpacked"
    assert main(["export", str(altered), str(target)]) == 1
    assert not target.exists()


def test_overlapping_packet_triggers_survive_to_end_of_file(tmp_path):
    import wave

    with PacketMonitor(open_guest(), 48000, 96000) as source:
        transmit_file(source, RAW, tmp_path/"first", clock=5)
        transmit_file(source, RAW+b"/second", tmp_path/"second", clock=5)
        tail = Recording.load(tmp_path/"second").packet
        data = source.clip("tx", 5, 0, tail.sample+1).spans[0].pcm
    recording = tmp_path/"both.wav"
    with wave.open(str(recording), "wb") as wav:
        wav.setparams((1, 2, 48000, 0, "NONE", "PCM"))
        wav.writeframes(data)
    destination = tmp_path/"received"
    assert main(["receive", str(recording), str(destination), "--before", "20000", "--after", "45000"]) == 0
    clips = sorted((Recording.load(p) for p in destination.glob("rx-*.pktclip")), key=lambda c: c.packet.sample)
    assert [c.packet.raw for c in clips] == [RAW, RAW+b"/second"]
    assert clips[0].end > clips[1].first
    for clip in clips:
        assert (clip.first, clip.end) == (max(0, clip.packet.sample+1-20000), clip.packet.sample+1+45000)
        assert clip.spans[-1].kind == "pending" and clip.spans[-1].first == len(data)//2
        assert b"".join(span.pcm for span in clip.spans if span.kind == "data") == data[2*clip.first:]
