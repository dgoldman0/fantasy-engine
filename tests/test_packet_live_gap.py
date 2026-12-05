from radio_live import trial


def test_interruption_discards_partial_packet_and_delivers_following_frame(tmp_path):
    row = trial(tmp_path, 6, recovery=True)
    assert row["gaps"] and row["capture_gap_frames"] > 0
    assert row["packet_match"] and row["packets_received"] == 1
