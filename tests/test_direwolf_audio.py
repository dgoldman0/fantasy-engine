# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Cross-decode independently generated audio with frame repair disabled."""

from pathlib import Path

from radio_bench.channel import AudioCapture
from radio_reference import Reference
from radio_stations import Station, control_pcm, digest, numbered, receive, record, reset_clock, transmit


def test_reference_audio_in_both_directions(tmp_path):
    ref = Reference(tmp_path)
    rows = []
    for rate in (48000, 44100):
        a, b = Station("N0CALL", 1, rate), Station("N0CALL", 2, rate)
        inp = ref.generate(["N0CALL-1>N0CALL-2:reference 01"], rate)
        from_ref = ref.decode(inp, rate, 1)
        assert receive(b, AudioCapture(inp, rate)) == from_ref
        template = a.encode(b.call, b.ssid, b"reference 01")
        assert all((x & 127 if i in (6, 13) else x) == (y & 127 if i in (6, 13) else y)
                   for i, (x, y) in enumerate(zip(template, from_ref[0], strict=True)))
        rows.append(dict(rate=rate, source="gen_packets", received=1, pcm_sha256=digest(inp),
                         frame_hex=from_ref[0].hex()))
        for direction, (sender, peer) in enumerate(((a, b), (b, a))):
            frames = numbered(sender, peer)
            clean, active = transmit(sender, frames, prefix=17+31*direction)
            noisy, measured = clean.with_noise(18, 262202+direction, active)
            assert ref.decode(noisy.pcm, rate, 10) == frames
            rows.append(dict(rate=rate, source=sender.call, received=10, pcm_sha256=digest(noisy.pcm),
                             snr_db=measured, frame_sha256=digest(b"".join(frames))))
        frame = a.encode(b.call, b.ssid, b"after bad FCS")
        bad = control_pcm(frame, rate, True)
        assert ref.decode(bytes(rate//5) + bad, rate, 0) == []
        assert ref.decode(bad + a.transmit(frame), rate, 1) == [frame]
    record("direwolf-audio", dict(tools={n:digest(Path(p).read_bytes()) for n,p in ref.tools.items()},
                                  results=rows))


def test_tone_offset_sweep(tmp_path):
    ref = Reference(tmp_path)
    station = Station("N0CALL", 2, 48000)
    texts = [f"N0CALL-1>N0CALL-2:frequency {i}" for i in range(3)]
    expected = ref.decode(ref.generate(texts, 48000), 48000, 3)
    rows = []
    for offset in (0, -100, 100, -250, 250, -500, 500):
        pcm = ref.generate(texts, 48000, offset)
        reset_clock(station)
        got = receive(station, AudioCapture(pcm, 48000))
        assert got == [f for f in expected if f in got]
        rows.append(dict(offset_hz=offset, sent=len(texts), received=len(got), lost=3-len(got)))
    assert rows[0]["lost"] == 0 and any(row["lost"] for row in rows)
    record("tone-sweep", rows)
