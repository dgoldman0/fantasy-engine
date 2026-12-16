# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Two independent station disks exchange the bytes emitted by their KDOS serial ports."""
import sys

from fantasy_engine.workspace import workspace_root

sys.path.insert(0, str(workspace_root() / "akashic" / "local_testing"))
from radio_station_disk import DiskStation, make_disk


def test_two_disks_exchange_retry_and_show_guest_state(tmp_path):
    left, right = tmp_path / "sender.img", tmp_path / "receiver.img"
    for path in (left, right):
        make_disk(path, 2)
    sender = DiskStation(left, b"N0CALL", 14, create=True)
    DiskStation(right, create=True)
    assert sender.durable_call("STATION-QUEUE", *sender.span(b"NOCALL"), *sender.span(b"Testing"),
                               *sender.span(b"003"), 10, 610, 30, sender.station, results=2) == (1, 0)
    sender = DiskStation(left, b"N0CALL", 14)
    request, status, err = sender.tick(11)
    assert (status, err) == (0, 0)
    assert request.startswith(b"\xc0\x00") and request.endswith(b":NOCALL   :Testing{003\xc0")
    receiver = DiskStation(right)
    bad = b"\xc0\x00invalid AX.25\xc0"
    # The station counts an unusable frame as a discard and keeps polling.
    wire, _, err = receiver.tick(12, bad + request)
    assert err == 0 and wire == b""
    assert receiver.g.call("STATION-DISCARDS", receiver.station, results=2) == (1, -24)
    first_ack, status, err = receiver.tick(12)
    assert (status, err) == (0, 0) and first_ack.endswith(b":N0CALL-14:ack003\xc0")
    assert sender.tick(40) == (b"", 4, 0)
    assert sender.tick(41) == (request, 0, 0)
    receiver = DiskStation(right)
    assert receiver.tick(42, request) == (first_ack, 0, 0)
    assert sender.tick(43, first_ack) == (b"", 0, 0)
    assert len(receiver.console("SMB-INBOX.")) == 1
    received = receiver.console("SMB-SHOW", 1)
    assert received[0].split()[5] == "12"
    assert received[1] == "N0CALL-14 > NOCALL Testing {003"
    report = DiskStation(left, b"N0CALL", 14)
    outbox = report.console("SMB-OUTBOX.")
    assert len(outbox) == 1 and outbox[0].split()[:4] == ["1", "acknowledged", "attempts", "2"]
    row = report.console("SMB-SHOW", 1)
    assert bytes.fromhex(row[2]) == request[2:-1]
    assert row[3].split() == ["attempt", "1", "submitted", "started", "11", "finished", "11"]
    assert row[4].split() == ["attempt", "2", "submitted", "started", "41", "finished", "41"]
    assert report.console("SMB-USAGE.")[0].split()[-1] == str(2 << 20)
