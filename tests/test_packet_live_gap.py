# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
from radio_live import trial


def test_interruption_discards_partial_packet_and_delivers_following_frame(tmp_path):
    row = trial(tmp_path, 6, recovery=True, detailed=True)
    assert row["gaps"] and row["capture_gap_frames"] > 0
    assert row["packet_match"] and row["packets_received"] == 1
    assert row["late_handoffs"] and row["handoff_ns"]["service_cpu"]["mean"] > 0
