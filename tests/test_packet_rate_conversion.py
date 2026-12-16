# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Carry an addressed packet between stations on different physical sample rates."""

from array import array
import struct

import pytest

from radio_bench.channel import AudioCapture
from radio_stations import Station, receive, transmit


@pytest.mark.parametrize("src,dst", [(48000, 44100), (44100, 48000)])
def test_received_packet_after_guest_rate_conversion(src, dst):
    local = Station("N0CALL", 1, src)
    peer = Station("N0CALL", 2, dst, roots=("signal/rate-fir.f",))
    g = peer.g
    frame = local.encode(peer.call, peer.ssid, b"independent sample clocks")
    channel, _ = transmit(local, [frame])
    bank_size = g.call("RATE-BANK-BYTES", 64, 32)
    bank = g.reserve(bank_size)
    assert g.call("RATE-BANK-INIT", src, dst, 64, 32, bank, bank_size) == 0
    fir_size = g.call("RATE-FIR-BYTES", bank)
    fir = g.reserve(fir_size)
    assert g.call("RATE-FIR-INIT", bank, fir, fir_size) == 0
    got, output_frames = [], 0
    for _, block in channel.blocks((83, 1, 377)):
        samples = array("h")
        for (value,) in struct.iter_unpack("<h", block):
            assert g.call("RATE-FIR-PUT", value, fir)
            while True:
                y, ready = g.call("RATE-FIR-NEXT", fir, results=2)
                if not ready:
                    break
                samples.append(y)
        pcm = struct.pack(f"<{len(samples)}h", *samples)
        got.extend(receive(peer, AudioCapture(pcm, dst, output_frames)))
        output_frames += len(samples)
    assert output_frames == ((len(channel.pcm)//2-1)*dst)//src+1
    assert got == [frame]
