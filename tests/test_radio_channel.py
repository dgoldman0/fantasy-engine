# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
import math
import struct

import pytest
from radio_bench.channel import AudioCapture


def test_timing_noise_and_clipping():
    data = struct.pack("<2048h", *(round(23000*math.sin(i/4)) for i in range(2048)))
    signal = AudioCapture(data, 44100, 71)
    blocks = list(signal.blocks((1, 37, 480)))
    assert [a for a, _ in blocks[:4]] == [71, 72, 109, 589]
    assert b"".join(b for _, b in blocks) == data
    assert signal.clock_error(0) is signal
    assert len(signal.clock_error(10000).pcm) == 2*(2047*101//100+1)
    noisy, measured = signal.with_noise(18, 71, (100, 2000))
    assert (noisy, measured) == signal.with_noise(18, 71, (100, 2000))
    x = struct.unpack("<2048h", data)[100:2000]
    y = struct.unpack("<2048h", noisy.pcm)[100:2000]
    assert measured == pytest.approx(10*math.log10(sum(a*a for a in x) /
                                                 sum((a-b)**2 for a, b in zip(x, y))))
    assert abs(measured-18) < 0.01
    assert signal.with_noise(-10, 71, (100, 2000))[1] > -10
    with pytest.raises(ValueError):
        list(signal.blocks([0]))


def test_station_checks_resolve_the_run_workspace(tmp_path):
    from fantasy_engine.testing.suites import FantasyEngineRepo, Unit

    repo = FantasyEngineRepo(tmp_path / "fantasy-engine", tmp_path)
    station = Unit(repo, "tests/test_packet_exchange.py")
    assert station.set == "outside"
    for unit in (station, Unit(repo, "tests/test_radio_channel.py")):
        env = repo.launch(unit, "python3").env
        assert env["FE_WORKSPACE"] == str(tmp_path)
        assert env["MEGAPAD_ROOT"] == str(tmp_path / "megapad")
