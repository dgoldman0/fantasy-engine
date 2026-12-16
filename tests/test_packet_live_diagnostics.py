# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
from radio_live import check_delivery, trial


def test_ten_minute_capture_handoffs_and_service_cpu_time(tmp_path):
    """Ten minutes with every handoff stage traced. Late handoffs are a
    measurement of the host and stay in the report."""
    result = trial(tmp_path, 600, detailed=True)
    check_delivery(result)
    assert "handoff_ns" in result
