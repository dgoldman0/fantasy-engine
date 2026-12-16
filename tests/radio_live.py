# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Clocked, receive-only station qualification on an isolated PipeWire graph."""

from contextlib import contextmanager, ExitStack
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import time
import wave

import pytest

from fantasy_engine.workspace import workspace_root
from radio_leviathan import boot_station
from radio_stations import Station, control_pcm, record
from native_forth import load_sources
from host_audio.pipewire import PipeWireCapture

RATE, PERIOD = 48000, 480
CONFIG = Path(__file__).parent / "fixtures" / "packet-loopback.conf"


def waveform(path, duration):
    sender = Station("N0CALL", 1, RATE)
    expected = []
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", ""))
        for seq in range(duration // 3):
            prefix = f"live/{seq:04d} ".encode()
            data = (prefix + bytes(range(256)))[:256] if seq == 0 else prefix + b"\x00\xc0\xdb\xff"
            frame = sender.encode("N0CALL", 2, data)
            expected.append(frame)
            # Independent bit encoder and tone synthesizer, previously checked against the guest.
            pcm = control_pcm(frame, RATE, False)
            lead = RATE // 4
            tail = 3 * RATE - lead - len(pcm) // 2
            assert tail >= 0
            wav.writeframesraw(bytes(2 * lead))
            wav.writeframesraw(pcm)
            wav.writeframesraw(bytes(2 * tail))
        assert wav.getnframes() == duration * RATE
    return expected


def stop(process):
    if process.poll() is None:
        process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def until(lookup, explanation, processes=()):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if value := lookup():
            return value
        for child in processes:
            if child.poll() is not None:
                raise RuntimeError(f"{child.args[0]} exited with {child.returncode}: {explanation}")
        time.sleep(.015)
    raise TimeoutError(explanation)


@contextmanager
def graph(directory, wav, device, queue_frames, cap, timing=False):
    env = {**os.environ, "XDG_RUNTIME_DIR": str(directory), "PIPEWIRE_RUNTIME_DIR": str(directory),
           "PIPEWIRE_REMOTE": "pipewire-0", "XDG_CONFIG_HOME": str(directory),
           "XDG_STATE_HOME": str(directory)}
    with ExitStack() as held:
        log = held.enter_context((directory/"audio.log").open("w"))
        def launch(args):
            p = subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=log)
            held.callback(stop, p)
            return p
        server = launch(["pipewire", "-c", str(CONFIG)])
        until(lambda: (directory/"pipewire-0").is_socket(), "private graph socket", [server])
        capture = held.enter_context(PipeWireCapture(device, name="mp64-capture", channels=1,
                    max_block_frames=PERIOD, queue_frames=queue_frames, environment=env, helper=cap,
                    timing=timing))
        player = launch(["pw-cat", "--playback", "--target", "0", "--latency", str(PERIOD),
                         "-P", '{ node.name = reference-player adapter.auto-port-config = '
                         '{ mode = dsp position = preserve } }', str(wav)])
        def port(direction, name):
            result = subprocess.run(["pw-link", direction], env=env, capture_output=True,
                                    text=True, timeout=2)
            return next((x.strip() for x in result.stdout.splitlines()
                         if x.strip().startswith(name + ":")), None)
        try:
            children = (server, player, capture.process)
            source = until(lambda: port("-o", "reference-player"), "reference output", children)
            sink = until(lambda: port("-i", "mp64-capture"), "capture input", children)
            subprocess.run(["pw-link", source, sink], env=env, check=True, timeout=2)
            if not capture.wait_started(3):
                raise TimeoutError("no clocked capture after connecting the virtual ports")
            yield capture
        except Exception:
            log.flush()
            print((directory/"audio.log").read_text()[-4000:])
            raise


def guest_driver(station):
    g = station.g
    sizes = {"L-PCM": station.pcm, "L-STREAM": station.stream, "L-BLOCK": station.block,
             "L-RX": station.rx, "L-STORAGE": station.storage, "L-UI": station.ui,
             "L-DESC": station.desc, "L-QUEUE": station.queue, "L-ROOM": station.capacity}
    # One 10 ms block cannot contain two AX.25 frames at 1,200 baud.
    source = "\n".join(f"{p} CONSTANT {n}" for n,p in sizes.items())
    source += "\n" + (Path(__file__).parent/"fixtures"/"packet-live-receive.f").read_text()
    load_sources(g.machine, [("clocked station consumer", source.encode())], 1_000_000)
    assert g.call("AUDIO-IN-INIT", station.stream) == 0
    return g


def summarize(values):
    ordered = sorted(values)
    return {"maximum": ordered[-1], "p99": ordered[(99 * len(ordered)-1)//100],
            "mean": round(sum(values)/len(values))}


class HandoffTrace:
    """Each block's handoff times, from the transport times the capture
    reader records on the block."""

    def __init__(self):
        self.rows = []

    def serviced(self, block, began, cpu_ns):
        sent, received = block.sent_ns, block.received_ns
        assert 0 < sent <= received <= began
        self.rows.append((sent - block.ready_ns, received - sent, began - received, cpu_ns))


def in_order(received, expected):
    """Whether every received packet is an expected one, in the sent order."""
    remaining = iter(expected)
    return all(any(packet == sent for sent in remaining) for packet in received)


def check_delivery(row):
    """Check what host load cannot excuse. Lateness against the 10 ms
    deadlines is a measurement of the host and stays in the report: no
    received packet may be corrupted or out of order, and when the capture
    lost no audio, every packet must arrive."""
    assert row["packets_in_order"], row["packets_received"]
    assert row["packet_match"] or not row["capture_intact"], (
        row["packets_received"], row["packets_expected"])


def trial(directory, duration, *, recovery=False, detailed=False):
    helper = workspace_root()/"megapad"/"host_audio"/"mp64-pw-capture"
    if not helper.exists() or not all(shutil.which(p) for p in ("pipewire", "pw-cat", "pw-link")):
        pytest.skip("build the MegaPad PipeWire capture client and install the PipeWire utilities")
    wav = directory/"reference.wav"
    transmitted = waveform(wav, duration)
    expected = transmitted[1:] if recovery else transmitted
    station = boot_station("N0CALL", 2, RATE, clock=1, roots=("audio/input.f",))
    g = guest_driver(station)
    device = g.machine.memory.mmio.audio_input
    packets, positions, gaps, wake, finish, work = [], [], [], [], [], []
    missed = processed = clock_next = 0
    previous_clock = None
    interrupted = False
    heartbeat = 0
    ports = g.machine.chiplet_ports
    port = ports.first_port_id
    queue_frames = PERIOD * (2 if recovery else 16)
    pcm_digest = hashlib.sha256()
    end = duration * RATE
    handoffs = HandoffTrace() if detailed else None
    with graph(directory, wav, device, queue_frames, helper, detailed) as capture:
        until_wall = time.monotonic() + duration + 4
        while processed < end:
            if capture.error:
                raise capture.error
            if time.monotonic() >= until_wall or not device.wait(2):
                raise TimeoutError(f"input stopped at {processed} of {end} sample frames")
            began = time.monotonic_ns()
            cpu_start = time.thread_time_ns() if detailed else 0
            n, gap = g.call("L-SERVICE", results=2)
            b = device.last
            assert b.frames == PERIOD and b.rate == RATE and b.channels == 1
            if b.clock != previous_clock:
                clock_next, previous_clock = 0, b.clock
            assert gap == b.first - clock_next and gap >= 0
            if gap:
                gaps.append([processed, gap])
            clock_next = b.first + b.frames
            processed += gap + b.frames
            if n:
                packets.append(g.read(station.storage, n))
                positions.append(processed)
            if processed // RATE > heartbeat:
                assert ports.mailbox.send(0, port)
                for _ in range(40):
                    ports.step()
                    if ports.mailbox.pending_mask(0) & (1 << port):
                        break
                assert ports.mailbox.pending_mask(0) & (1 << port)
                ports.mailbox.acknowledge(0, port)
                heartbeat += 1
            cpu_ns = time.thread_time_ns() - cpu_start if detailed else 0
            done = time.monotonic_ns()
            if handoffs:
                handoffs.serviced(b, began, cpu_ns)
            pcm_digest.update(b.pcm)
            wake.append(began - b.ready_ns)
            finish.append(done - b.ready_ns)
            work.append(done - began)
            missed += done > b.ready_ns + 10_000_000
            if recovery and not interrupted and processed >= RATE:
                time.sleep(.085)
                interrupted = True
        stats = dict(duration_s=duration, rate_hz=RATE, frames_per_block=PERIOD,
                     blocks=len(work), processed_through=processed, capture_gap_frames=device.lost,
                     gaps=gaps, transport_dropped_frames=capture.transport_dropped,
                     graph_xrun_ticks=capture.graph_xrun, clock_restarts=capture.restarts,
                     queue_peak_frames=device.peak_frames, queue_capacity_frames=queue_frames,
                     wake_ns=summarize(wake), completion_ns=summarize(finish), service_ns=summarize(work),
                     missed_10ms_deadlines=missed, first_10ms_misses=[
                         [i, wake[i], finish[i]] for i in range(len(work)) if finish[i]>10_000_000][:12],
                     packets_sent=len(transmitted), packets_expected=len(expected),
                     packets_received=len(packets), station_mailbox_replies=heartbeat,
                     packet_delivery_sample_limits=positions, pcm_sha256=pcm_digest.hexdigest(),
                     transmitted_packet_sha256=hashlib.sha256(b"".join(transmitted)).hexdigest(),
                     expected_packet_sha256=hashlib.sha256(b"".join(expected)).hexdigest(),
                     received_packet_sha256=hashlib.sha256(b"".join(packets)).hexdigest(),
                     packet_match=packets == expected,
                     interrupted=recovery)
        stats["capture_intact"] = not (gaps or device.lost or capture.transport_dropped
                                       or capture.graph_xrun or capture.restarts)
        stats["packets_in_order"] = in_order(packets, expected)
        stats["clean_pass"] = (not recovery and stats["packet_match"] and not missed
                               and stats["capture_intact"])
        name = f"live-{duration}s" + ("-diagnostic" if detailed else "")
        columns = ["wait", "service", "completion"]
        trace_rows = zip(wake, work, finish)
        if handoffs:
            stages = ["graph_to_native_send", "socket_to_reader", "reader_to_guest", "service_cpu"]
            columns.extend(stages)
            stats["handoff_ns"] = {stage: summarize(values)
                                  for stage, values in zip(stages, zip(*handoffs.rows))}
            stats["late_handoffs"] = [
                dict(block=i, completion_ns=finish[i], service_off_cpu_ns=work[i]-row[3],
                     **dict(zip(stages, row)))
                for i,row in enumerate(handoffs.rows) if finish[i] > 10_000_000]
            assert all(sum(row[:3]) == wake[i] for i,row in enumerate(handoffs.rows))
            trace_rows = ((*base, *rest) for base,rest in zip(trace_rows, handoffs.rows))
        stats["trace_columns_ns"] = columns
        report_dir = os.environ.get("AKASHIC_RADIO_REPORT_DIR")
        if report_dir:
            import gzip, struct
            entry = struct.Struct("<" + "q" * len(columns))
            trace = b"".join(entry.pack(*row) for row in trace_rows)
            stats["trace_sha256"] = hashlib.sha256(trace).hexdigest()
            Path(report_dir, f"{name}.bin.gz").write_bytes(gzip.compress(trace, mtime=0))
        record(name, stats)
    return stats
