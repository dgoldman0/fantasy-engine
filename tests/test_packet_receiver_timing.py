# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Sustained MP64 deadlines from PCM publication through AX.25 frame dequeue."""

from bisect import bisect_left
from dataclasses import dataclass
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import struct

from radio_stations import Station, digest, numbered, record, transmit

from forth_snapshot import ForthSnapshot, printed_output
from packet_modem_profile import reserve


FIXTURES = Path(__file__).parent / "fixtures"
ROOTS = ("signal/afsk1200-rx.f", "net/ax25-port.f")
CORE_HZ = 100_000_000
RATES = (48000, 44100)
PERIODS_MS = (1, 10)
CLOCK = 7
ROOM = 300  # Packet and descriptor payload capacity in the reference station.


@dataclass
class Recording:
    rate: int
    frames: list[bytes]
    pcm: dict[str, bytes]
    signals: dict


def recording(rate, reference):
    sender = Station("N0CALL", 1, rate)
    peer = Station("N0CALL", 2, rate)
    frames = numbered(sender, peer)
    clean, active = transmit(sender, frames, prefix=17)
    noisy, snr = clean.with_noise(18, reference["seed"], active)
    assert list(active) == reference["active"] and digest(noisy.pcm) == reference["pcm_sha256"]
    assert digest(b"".join(frames)) == reference["packet_sha256"]

    largest = sender.encode(peer.call, peer.ssid, bytes(range(256)))
    long_clean, long_active = transmit(sender, [largest], prefix=0)
    long_seed = 262204
    long_noisy, long_snr = long_clean.with_noise(18, long_seed, long_active)
    assert abs(snr - 18) < 0.01 and abs(long_snr - 18) < 0.01
    pcm = {"clean": clean.pcm + long_clean.pcm, "noise": noisy.pcm + long_noisy.pcm}
    # End on a full 10 ms boundary at either cadence, without inventing a short final deadline.
    pad = (-(len(pcm["clean"]) // 2)) % (rate // 100)
    pcm = {name: data + bytes(2 * pad) for name, data in pcm.items()}
    signals = dict(reference_pcm_sha256=reference["pcm_sha256"], reference_seed=reference["seed"],
                   reference_snr_db=snr, long_seed=long_seed, long_snr_db=long_snr,
                   long_frame_start=len(clean.pcm) // 2, trailing_pad_samples=pad)
    return Recording(rate, [*frames, largest], pcm, signals)


def driver(max_pcm_bytes, max_blocks, frame_count):
    sizes = {"T-RX": "AFSK-RX-SIZE", "T-RING": "T-RING-BYTES",
             "T-PACKET": "T-ROOM", "T-STREAM": "SAMPLE-STREAM-SIZE",
             "T-BLOCK": "SAMPLE-BLOCK-SIZE", "T-UI": "AX25-UI-SIZE",
             "T-QUEUE": "1 FRAME-PORT-BYTES"}
    return (
        f"{ROOM} CONSTANT T-ROOM", f"{CLOCK} CONSTANT T-CLOCK",
        f"{max(RATES)} AFSK-RX-RING-BYTES CONSTANT T-RING-BYTES",
        *(reserve(name, size) for name, size in sizes.items()),
        f"{max_pcm_bytes} XMEM-ALLOT CONSTANT T-PCM",
        f"{max_blocks} 2* CELLS XMEM-ALLOT CONSTANT T-TRACE",
        "FRAME-DESC-SIZE T-ROOM + 7 + -8 AND CONSTANT T-SLOT-BYTES",
        f"{frame_count} T-SLOT-BYTES * CONSTANT T-OUTPUT-BYTES",
        "T-OUTPUT-BYTES XMEM-ALLOT CONSTANT T-OUTPUT",
        "T-OUTPUT T-OUTPUT-BYTES + CONSTANT T-OUTPUT-END",
        "JIT-ON", *(FIXTURES / "packet-receiver-timing.f").read_text().splitlines(), "JIT-OFF",
    )


def deadline_stats(costs, budget):
    # Blocks arrive periodically. Idle time before a release cannot pay for a later overrun.
    debt = peak = late = streak = longest = peak_block = 0
    for index, cycles in enumerate(costs):
        debt = max(0, debt + cycles - budget)
        if debt > peak:
            peak, peak_block = debt, index
        if debt:
            late += 1
            streak += 1
            longest = max(longest, streak)
        else:
            streak = 0
    ordered = sorted(costs)
    worst = ordered[-1]
    return dict(blocks=len(costs), budget_cycles=budget, total_cycles=sum(costs),
                mean_cycles=sum(costs) / len(costs), p99_cycles=ordered[(99 * len(costs) - 1) // 100],
                worst_cycles=worst, worst_block=costs.index(worst), meets_every_deadline=worst <= budget,
                blocks_over_budget=sum(c > budget for c in costs),
                late_with_carry=late, longest_late_streak=longest,
                peak_debt_cycles=peak, peak_debt_block=peak_block if peak else None,
                final_debt_cycles=debt)


def test_deadline_carry_starts_at_each_release():
    stats = deadline_stats([2, 14, 10, 8, 5], 10)
    assert stats["blocks_over_budget"] == 1 and stats["late_with_carry"] == 3
    assert stats["longest_late_streak"] == 3 and stats["peak_debt_cycles"] == 4
    assert stats["peak_debt_block"] == 1 and stats["final_debt_cycles"] == 0
    assert deadline_stats([10, 10], 10)["late_with_carry"] == 0


def layout(image):
    words = [': t-layout ." layout " T-PCM . T-TRACE . T-OUTPUT . T-SLOT-BYTES .',
             '    FRAME-DESC-SIZE . T-COUNTER-COST . CR ;', "t-layout"]
    output = printed_output("timing storage", words, image.run(words, max_steps=1_000_000))
    match = re.search(r"^layout\s+([\d ]+)$", output, re.M)
    assert match, output
    pcm, trace, slots, stride, header, overhead = map(int, match[1].split())
    assert 0 < overhead < 1000 and stride >= header + ROOM
    return pcm, trace, slots, stride, header, overhead


def verify_deliveries(output, slots, storage, stride, header, counts, source, period):
    packets = []
    rows = re.findall(r"^packet\s+(\d+) +(\d+) +(\d+) +(\d+) +(-?\d+)", output, re.M)
    assert len(rows) == counts[-1] == len(source.frames), output
    assert all(a <= b for a, b in zip(counts, counts[1:]))
    for i, (row, expected) in enumerate(zip(rows, source.frames, strict=True)):
        address, length, sample, clock, sampled = map(int, row)
        offset = i * stride + header
        assert address == slots + offset and length == len(expected)
        assert storage[offset:offset+length] == expected
        assert clock == CLOCK and sampled == -1
        block = bisect_left(counts, i + 1)
        first = block * source.rate * period // 1000
        end = (block + 1) * source.rate * period // 1000
        assert first <= sample < end
        if packets:
            assert packets[-1]["sample"] < sample
        packets.append(dict(frame=i, octets=length, sample=sample, block=block))
    assert packets[-1]["sample"] >= source.signals["long_frame_start"]
    return packets


def replay(image, addresses, source, mode, period):
    pcm_addr, trace, slots, stride, header, _ = addresses
    data = source.pcm[mode]
    samples = len(data) // 2
    blocks, rem = divmod(samples * 1000, source.rate * period)
    assert rem == 0
    captured = {}

    def setup(system):
        system._raw_mem_write_span(pcm_addr, data)

    def inspect(system):
        captured["trace"] = system._raw_mem_read_span(trace, blocks * 16)
        captured["slots"] = system._raw_mem_read_span(slots, len(source.frames) * stride)

    lines = [f"{source.rate} {period} T-INIT", f"{blocks} T-PLAY", "T-REPORT"]
    output = printed_output("sustained receiver", lines, image.run(
        lines, max_steps=650_000_000, setup=setup, inspect=inspect))
    assert re.search(rf"^consumed +{samples} +{samples}\b", output, re.M), output
    assert re.search(r"^stack +0\b", output, re.M), output
    costs, counts = map(list, zip(*struct.iter_unpack("<QQ", captured["trace"])))
    assert min(costs) > 0
    packets = verify_deliveries(output, slots, captured["slots"], stride, header,
                                counts, source, period)
    budget = CORE_HZ * period // 1000
    result = deadline_stats(costs, budget)
    delivery = {p["block"] for p in packets}
    ordinary = [c for i, c in enumerate(costs) if i not in delivery]
    result.update(rate=source.rate, mode=mode, period_ms=period, samples=samples,
                  first_block_cycles=costs[0], ordinary_worst_cycles=max(ordinary),
                  ordinary_blocks_over_budget=sum(c > budget for c in ordinary),
                  delivery_blocks_over_budget=sum(costs[i] > budget for i in delivery),
                  trace_sha256=hashlib.sha256(captured["trace"]).hexdigest(),
                  packets=[dict(p, cycles=costs[p["block"]]) for p in packets])
    return result, captured["trace"]


def test_sustained_receiver_and_frame_delivery():
    frozen = json.loads((FIXTURES / "packet-audio.json").read_text())
    reference_packets = {r["rate"]: r for r in frozen if r["sender"] == "N0CALL-1"}
    reference_audio = {(r["rate"], r["mode"]): r for r in
                       json.loads((FIXTURES / "packet-receiver-timing.json").read_text())}
    recordings = [recording(rate, reference_packets[rate]) for rate in RATES]
    max_bytes = max(len(s.pcm["clean"]) for s in recordings)
    max_blocks = max(len(s.pcm["clean"]) // 2 * 1000 // s.rate for s in recordings)
    frames = max(len(s.frames) for s in recordings)
    image = ForthSnapshot(ROOTS, prelude=driver(max_bytes, max_blocks, frames),
                          num_cores=1, build_steps=250_000_000)
    addresses = layout(image)
    runs, inputs, traces = [], [], bytearray()
    for source in recordings:
        for mode, data in source.pcm.items():
            reference = reference_audio[source.rate, mode]
            pcm_hash = digest(data)
            assert (len(data) // 2, pcm_hash) == (reference["samples"], reference["pcm_sha256"])
            inputs.append(dict(rate=source.rate, mode=mode, pcm_sha256=pcm_hash,
                               packet_sha256=digest(b"".join(source.frames)), **source.signals))
            for period in PERIODS_MS:
                result, trace = replay(image, addresses, source, mode, period)
                result["trace_offset_bytes"] = len(traces)
                traces.extend(trace)
                assert [p["sample"] for p in result["packets"]] == reference["completion_samples"]
                runs.append(result)
    if directory := os.environ.get("AKASHIC_RADIO_REPORT_DIR"):
        path = Path(directory, "sustained-receiver-traces.bin.gz")
        path.write_bytes(gzip.compress(traces, mtime=0))
    record("sustained-receiver", dict(core_hz=CORE_HZ, counter_bracket_cycles=addresses[-1],
                                      inputs=inputs, runs=runs))
