# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
from radio_live import check_delivery, trial


def test_clocked_virtual_station(tmp_path):
    """One and ten minutes of packets on a virtual audio clock. The report
    records missed 10 ms deadlines and the wake and completion figures as
    measurements of the host; the test checks delivery alone."""
    for duration in (60, 600):
        directory = tmp_path / str(duration)
        directory.mkdir(mode=0o700)
        check_delivery(trial(directory, duration))
