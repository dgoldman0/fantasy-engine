from radio_live import trial


def test_clocked_virtual_station(tmp_path):
    rows = []
    for duration in (60, 600):
        directory = tmp_path / str(duration)
        directory.mkdir(mode=0o700)
        rows.append(trial(directory, duration))
    assert all(row["clean_pass"] for row in rows), [
        (row["duration_s"], row["packet_match"], row["capture_gap_frames"],
         row["missed_10ms_deadlines"], row["graph_xrun_ticks"]) for row in rows]
