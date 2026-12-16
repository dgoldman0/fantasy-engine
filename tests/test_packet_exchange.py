# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Station qualification through the ordinary queue, codec and audio interfaces."""

import json
from pathlib import Path

from radio_bench.channel import AudioCapture
from radio_leviathan import boot_station
from radio_stations import Station, control_pcm, digest, numbered, receive, record, reset_clock, transmit


def test_two_booted_stations_clean_and_noisy():
    frozen = json.loads((Path(__file__).parent/"fixtures"/"packet-audio.json").read_text())
    evidence = []
    for rate in (48000, 44100):
        a = boot_station("N0CALL", 1, rate, clock=7)
        b = boot_station("N0CALL", 2, rate, clock=13)
        for direction, (local, peer) in enumerate(((a, b), (b, a))):
            expected = numbered(local, peer)
            clean, active = transmit(local, expected, prefix=17+31*direction)
            seed = 262202 + direction
            noisy, measured = clean.with_noise(18, seed, active)
            assert abs(measured-18) < 0.01
            sender = f"{local.call}-{local.ssid}"
            fixture = next(r for r in frozen if r["rate"] == rate and r["sender"] == sender)
            assert (seed, list(active), digest(noisy.pcm), digest(b"".join(expected))) == (
                fixture["seed"], fixture["active"], fixture["pcm_sha256"], fixture["packet_sha256"])
            for mode, channel in (("clean", clean), ("noise", noisy)):
                reset_clock(peer)
                got = receive(peer, channel)
                assert got == expected
                evidence.append(dict(rate=rate, sender=local.call, receiver=peer.call,
                                     mode=mode, sent=len(expected), received=len(got),
                                     active=list(active), seed=seed if mode=="noise" else None,
                                     snr_db=measured if mode=="noise" else None,
                                     pcm_sha256=digest(channel.pcm), packet_sha256=digest(b"".join(got))))
        frame = a.encode(b.call, b.ssid, b"recovery")
        reset_clock(b)
        bad = control_pcm(frame, rate, True)
        assert receive(b, AudioCapture(bytes(2*rate//10), rate)) == []
        assert receive(b, AudioCapture(bad, rate, b.index)) == []
        assert receive(b, AudioCapture(a.transmit(frame), rate, b.index)) == [frame]
    record("two-station", evidence)


def test_noise_and_clock_error_sweeps():
    local, peer = Station("N0CALL", 1, 48000), Station("N0CALL", 2, 48000)
    frames = numbered(local, peer, count=3)
    clean, active = transmit(local, frames)
    rows = []
    for mode, points in (("snr_db", (18, 6, 0, -6, -12)), ("clock_ppm", (0, 1000, 10000, 50000, 100000, -100000))):
        for value in points:
            if mode == "clock_ppm":
                signal, measured = clean.clock_error(value), None
            else:
                signal, measured = clean.with_noise(value, 262202, active)
            reset_clock(peer)
            got = receive(peer, signal)
            assert got == [f for f in frames if f in got]
            rows.append(dict(variable=mode, setting=value, measured_snr=measured, sent=len(frames),
                             received=len(got), lost=len(frames)-len(got)))
    for variable, reference in (("snr_db", 18), ("clock_ppm", 0)):
        sweep = [r for r in rows if r["variable"] == variable]
        assert next(r["lost"] for r in sweep if r["setting"] == reference) == 0
        assert any(r["lost"] for r in sweep)
    record("channel-sweeps", rows)
