# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Boot a separate MegaPad and LM1 for each end of the primary exchange."""

import sys
import time

from fantasy_engine.workspace import workspace_root
from radio_stations import Station

from native_forth import load_sources
from simulator.platform import create_address_space
from simulator.runtime import MegaForthRuntime

sys.path.insert(0, str(workspace_root()/"lm1"/"emu"))
from lm1 import chiplet
from lm1.image import build
from lm1.word import tag_fixnum


def boot_station(call, ssid, rate, *, clock, roots=()):
    megapad = workspace_root()/"megapad"
    library = chiplet.LIBRARY
    assert chiplet.built_digest(library) == chiplet.source_digest(megapad), (
        "Build the matching LM1 chiplet with make -C lm1/chiplet before the station qualification")
    memory = create_address_space(external_size=32 << 20, hbw_size=1 << 20, chiplet_ports=1)
    machine = MegaForthRuntime(memory=memory, execution_backend="native")
    machine.chiplet_ports.attach_module(0, library)
    machine.rtc.bind_monotonic_clock(time.monotonic_ns)
    load_sources(machine, [("kdos.f", (megapad/"kdos.f").read_bytes()),
                           ("chiplet.f", (megapad/"chiplet.f").read_bytes()),
                           ("userland", b"ENTER-USERLAND\n")], 5_000_000)
    station = Station(call, ssid, rate, clock=clock, booted=machine, roots=roots)
    g = station.g
    assert g.call("CHIP-PRESENT?", 0) and g.call("CHIP-ID@", 0, 0) == 0x4348495000000001
    # This LM1 image rings its host after boot and on each received doorbell.
    # The modem runs on MegaPad; the two hosts never exchange mailbox state.
    program = build(f"""LI r2, {tag_fixnum(1)}
        LI r4, {tag_fixnum(0)}
        LI r3, {tag_fixnum(0)}
        ready: SEND r2, r3
        RECV r5, r4
        BR ready""").tobytes()
    addr, error = g.call("XMEM-ALLOT?", len(program), results=2)
    assert error == 0
    machine.memory.write_bytes(addr, program)
    assert g.call("CHIP-BOOT", addr, len(program), 0) == 0
    assert g.call("CHIP-UP?", 0)
    ports = machine.chiplet_ports
    port = ports.first_port_id
    assert ports.mailbox.pending_mask(0) & (1 << port)
    ports.mailbox.acknowledge(0, port)
    assert ports.mailbox.send(0, port)
    for _ in range(40):
        ports.step()
        if ports.mailbox.pending_mask(0) & (1 << port):
            break
    assert ports.mailbox.pending_mask(0) & (1 << port)
    ports.mailbox.acknowledge(0, port)
    return station
