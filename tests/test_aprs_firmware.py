# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Run the KDOS packet station and its recorder on one emulated MP64 CPU."""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import sys

from fantasy_engine.workspace import workspace_root

ws = workspace_root()
sys.path.insert(0, str(ws / "akashic" / "local_testing"))
sys.path.insert(0, str(ws / "megapad"))
from asm import assemble
from forth_snapshot import _run_input, megapad_module_lines, module_source_lines, printed_output
from emulator.system import MegapadSystem


ROOTS = ("radio/audio-station.f", "radio/station-volume.f", "radio/clip-file.f")
SOURCE_LIMIT = 1_500_000_000
PROGRAM_LIMIT = 500_000_000
PROGRAM = """
VARIABLE fw-volume  VARIABLE fw-box  VARIABLE fw-monitor  VARIABLE fw-link
VARIABLE fw-id  VARIABLE fw-clip  VARIABLE fw-frames  VARIABLE fw-count
CREATE fw-route 2 AX25-ADDRESS-SIZE * ALLOT
CREATE fw-expected 2 CELLS ALLOT  CREATE fw-digest SHA256-LEN ALLOT
GUARD fw-lock

: fw-open ( -- )
    2097152 A-XMEM ARENA-NEW THROW VFS-RAM-BINDING 0 VFS-NEW THROW fw-volume !
    fw-volume @ 2097152 fw-lock -1 SMB-OPEN THROW fw-box !
    S" APRS" 0 -1 fw-route AX25-ADDRESS! THROW
    S" N0CALL" 14 0 fw-route AX25-ADDRESS-SIZE + AX25-ADDRESS! THROW
    8000 AX25-UI-MAX-BYTES 8000 160 PMON-NEW THROW fw-monitor !
    fw-route 2 3 7 600 fw-box @ SMB-DELIVERY 6 fw-monitor @ AST-NEW THROW fw-link ! ;

: fw-send ( -- )
    S" NOCALL" S" Chip" S" A1" 10 610 30 fw-link @ AST-STATION STATION-QUEUE THROW fw-id !
    BEGIN 10 10000 -1 fw-link @ AST-POLL-AT NIP THROW AUDIO-OUT-GENERATION UNTIL
    fw-id @ 1 fw-box @ SMB-DELIVERY DELIVERY-ATTEMPT THROW DELIVERY-SUBMITTED <> IF -24 THROW THEN
    10 <> SWAP 10 <> OR IF -24 THROW THEN ;

: fw-record ( -- )
    fw-monitor @ PMON-TX-HISTORY HISTORY.END @ fw-frames !
    S" /station.pktclip" fw-volume @ 0 fw-frames @ 1 PACKET-TX 0 fw-monitor @ PCLIP-SAVE-HISTORY THROW
    fw-link @ AST-FREE fw-monitor @ PMON-FREE
    S" /station.pktclip" fw-volume @ PCLIP-OPEN THROW fw-clip ! ;

: fw-observe ( obs context -- ior )
    DROP DUP FRAME.DATA @ SWAP FRAME.LENGTH @ fw-expected 2@ COMPARE IF -24 EXIT THEN 1 fw-count +! 0 ;
: fw-hash-block ( pcm first frames kind clip context -- ior )
    2DROP HISTORY-DATA <> IF DROP 2DROP -24 EXIT THEN 2* NIP SHA256-UPDATE ;
: fw-hash ( -- )
    SHA256-INIT THROW 160 ['] fw-hash-block 0 fw-clip @ PCLIP-VISIT-SAMPLES THROW fw-digest SHA256-FINAL THROW ;
: fw-readback ( -- )
    fw-id @ fw-box @ SMB-DELIVERY DELIVERY-PAYLOAD THROW fw-expected 2!
    123 ['] fw-observe 0 160 fw-clip @ PCLIP-REPLAY THROW
    fw-count @ 1 <> IF -24 THROW THEN
    fw-clip @ PCLIP-LEVELS S16.COUNT @ fw-frames @ <> IF -24 THROW THEN
    ['] fw-hash SHA256-WITH-TRANSACTION
    ." FW-AX25 " fw-expected 2@ FMT-.HEX CR
    ." FW-PCM " fw-digest SHA256-. CR
    ." FW-FRAMES " fw-frames @ . CR ;

: fw-run ( -- )
    fw-open ." FW-OPEN" CR fw-send ." FW-SENT" CR fw-record ." FW-REOPENED" CR fw-readback
    fw-clip @ PCLIP-CLOSE fw-box @ SMB-FREE fw-volume @ VFS-DESTROY ;
: fw-check ( -- ) ['] fw-run CATCH ." FW-STATUS " . CR ;
fw-check
BYE
""".strip().splitlines()


def run_checked(system, uart, lines, limit, name, marker):
    uart.clear()
    payload = ("\n".join(lines) + "\n").encode()
    steps = _run_input(system, payload, limit, uart)
    text = uart.decode(errors="replace")
    output = printed_output(name, lines, text)
    assert marker in output.splitlines(), f"{name} stopped at {steps:,} instructions\n{text[-1800:]}"
    return steps, output


def test_compiled_station_plays_and_reopens_its_waveform():
    def timeout(signum, frame):
        raise TimeoutError("the MP64 station check exceeded two minutes")

    previous = signal.signal(signal.SIGALRM, timeout)
    signal.alarm(120)
    try:
        system = MegapadSystem(num_cores=1, worker_count=1, ram_size=1 << 20, ext_mem_size=32 << 20)
        uart, playback = bytearray(), []
        system.uart.on_tx = uart.append

        def submit(pcm, rate, channels):
            playback.append((bytes(pcm), rate, channels))
            return True

        system.audio.on_submit = submit
        system.audio.on_playing = lambda: False
        system.audio.on_stop = lambda: None
        system.load_binary(0, assemble((ws / "megapad" / "bios.asm").read_text()))
        system.boot()
        source = [*megapad_module_lines("kdos.f"), "ENTER-USERLAND", "JIT-RESET", "JIT-ON",
                  *module_source_lines(ROOTS), "JIT-OFF", ': fw-loaded ." FW-SOURCE-READY" CR ;', "fw-loaded"]
        build_steps, _ = run_checked(system, uart, source, SOURCE_LIMIT, "station source", "FW-SOURCE-READY")
        steps, output = run_checked(system, uart, PROGRAM, PROGRAM_LIMIT, "station program", "FW-REOPENED")
        assert re.search(r"^FW-STATUS +0 *$", output, re.M), output
        frame = bytes.fromhex(re.search(r"^FW-AX25 +([a-fA-F0-9]+)", output, re.M)[1])
        expected = bytes.fromhex("82a0a4a64040e09c60868298987d03f0") + b":NOCALL   :Chip{A1"
        assert frame == expected
        assert len(playback) == 1
        pcm, rate, channels = playback[0]
        frames = int(re.search(r"^FW-FRAMES +(\d+)", output, re.M)[1])
        digest = hashlib.sha256(pcm).hexdigest()
        assert (rate, channels) == (8000, 1) and frames > 0 and len(pcm) == 2*frames and any(pcm)
        assert "FW-PCM " + digest in output.splitlines()
        if directory := os.environ.get("AKASHIC_RADIO_REPORT_DIR"):
            report = dict(source_instructions=build_steps, program_instructions=steps,
                          source_limit=SOURCE_LIMIT, program_limit=PROGRAM_LIMIT,
                          full_cores=1, submissions=len(playback), decoded_frames=1, rate_hz=rate,
                          channels=channels, pcm_frames=frames, pcm_sha256=digest, ax25_hex=frame.hex())
            (Path(directory) / "station-firmware.json").write_text(json.dumps(report, indent=2) + "\n")
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
