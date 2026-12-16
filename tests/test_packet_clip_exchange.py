# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Reopen the four archived independent radio-bench recordings on KDOS."""
import json
from pathlib import Path
import signal
import sys

from fantasy_engine.workspace import workspace_root
from radio_bench.guest_files import mounted, operation_limit
from radio_bench.packet_recording import Recording


REFERENCE = Path(__file__).resolve().parent / "fixtures/radio/packet-monitor-20261205"
CALLBACK = (
    "VARIABLE reference-count",
    ": reference-frame ( obs target -- ior )"
    " reference-count @ IF 2DROP -18 EXIT THEN 1 reference-count !"
    " OVER OBS.DIRECTION @ SWAP AX25-UI-MAX-BYTES OBSERVATION-BYTES PACKET-OBSERVE NIP ;",
    ": reference-xt ['] reference-frame ;",
)


def test_four_reference_archives_round_trip_through_the_guest_and_replay(tmp_path):
    ws = workspace_root()
    sys.path.insert(0, str(ws / "akashic"))
    from toolchain.guest import GuestSession

    def timeout(signum, frame):
        raise TimeoutError("Reference recording exchange exceeded two minutes")

    previous = signal.signal(signal.SIGALRM, timeout)
    signal.alarm(120)
    try:
        record = json.loads((REFERENCE / "exchange.json").read_text())
        request, reply = record["packets"]
        cases = [("request", request["replay_completion"], request["frame_hex"]),
                 ("reply", reply["replay_completion"], reply["frame_hex"]),
                 ("interruption", record["gap_replay_completion"], record["following_frame_hex"]),
                 ("tnc-request", None, None)]
        g = GuestSession.open(ws/"akashic"/"akashic", ws/"megapad", ("radio/clip-file.f",), prelude=CALLBACK)
        target = g.reserve(g.call("OBSERVATION-BYTES", g.call("AX25-UI-MAX-BYTES")))
        for name, sample, raw in cases:
            src = REFERENCE / f"{name}.pktclip"
            expected = Recording.load(src)
            with mounted(g, 2*src.stat().st_size) as files:
                files.write("/input", src.read_bytes())
                steps = g.steps
                with operation_limit(g, 30_000_000):
                    clip, err = g.call("PCLIP-OPEN", *files.path("/input"), results=2)
                assert err == 0 and clip, (name, err)
                imported = g.steps - steps
                steps = g.steps
                with operation_limit(g, 30_000_000):
                    assert g.call("PCLIP-SAVE-AS", *files.path("/copy"), clip) == 0, name
                exported = g.steps - steps
                copy = tmp_path / f"{name}.pktclip"
                copy.write_bytes(files.read("/copy"))
                assert Recording.load(copy) == expected
                g.call("!", 0, g.call("reference-count"), results=0)
                steps = g.steps
                with operation_limit(g, 50_000_000):
                    err = g.call("PCLIP-REPLAY", 12345, g.call("reference-xt"), target, 480, clip)
                replayed = g.steps - steps
                count = g.call("@", g.call("reference-count"))
                if sample is None:
                    assert err == -24 and count == 0
                    assert expected.clock is None and expected.packet.raw.hex() == request["frame_hex"]
                else:
                    assert err == 0 and count == 1, (name, err, count)
                    def field(word):
                        return g.call("@", g.call(word, target))
                    assert g.read(field("FRAME.DATA"), field("FRAME.LENGTH")).hex() == raw
                    assert (field("FRAME.SAMPLE-INDEX"), field("FRAME.SAMPLE-CLOCK")) == (sample, expected.clock)
                    assert (field("FRAME.PORT"), field("FRAME.SOURCE")) == (expected.port, expected.source)
                g.call("PCLIP-CLOSE", clip, results=0)
                print(f"{name}: import {imported:,}, export {exported:,}, replay {replayed:,} guest operations")
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
