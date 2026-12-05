from radio_live import trial


def test_ten_minute_capture_handoffs_and_service_cpu_time(tmp_path):
    result = trial(tmp_path, 600, detailed=True)
    assert result["clean_pass"], result["late_handoffs"]
