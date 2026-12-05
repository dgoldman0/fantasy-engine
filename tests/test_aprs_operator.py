"""Exercise the operator's normal disk-image commands and raw KISS streams."""
import io
import json

import pytest

from fantasy_engine.aprs_station import main, station_image


def test_two_disk_images_queue_receive_retry_and_inspect(tmp_path, capsys):
    paths = [tmp_path/"a.img", tmp_path/"b.img"]
    calls = ["N0CALL-14", "NOCALL"]
    def run(station, now, *args, source=None, sink=None):
        return main([str(paths[station]), "--call", calls[station], "--now", str(now), *args],
                    source=source, sink=sink)
    for idx in range(2):
        assert run(idx, 1, "init", "--size-mib", "2") == 0
    with pytest.raises(SystemExit):
        run(0, 1, "init", "--size-mib", "2")
    assert run(0, 10, "queue", "NOCALL", "Testing", "--number", "003", "--ttl", "600", "--retry", "30") == 0
    assert capsys.readouterr().out.strip() == "1"
    first = io.BytesIO()
    assert run(0, 11, "send", sink=first) == 0
    assert first.getvalue().startswith(b"\xc0\x00") and first.getvalue().endswith(b":NOCALL   :Testing{003\xc0")
    first_ack = io.BytesIO()
    malformed = b"\xc0\x00invalid AX.25\xc0"
    assert run(1, 12, "receive", source=io.BytesIO(malformed + first.getvalue()), sink=first_ack) == 0
    assert "malformed" in capsys.readouterr().err
    assert first_ack.getvalue().endswith(b":N0CALL-14:ack003\xc0")
    retry = io.BytesIO()
    assert run(0, 40, "send", sink=retry) == 0 and retry.getvalue() == b""
    assert run(0, 41, "send", sink=retry) == 0 and retry.getvalue() == first.getvalue()
    second_ack = io.BytesIO()
    assert run(1, 42, "receive", source=io.BytesIO(retry.getvalue()), sink=second_ack) == 0
    assert second_ack.getvalue() == first_ack.getvalue()
    assert run(0, 43, "receive", source=io.BytesIO(second_ack.getvalue()), sink=io.BytesIO()) == 0
    assert run(1, 43, "list", "inbox") == 0
    incoming = json.loads(capsys.readouterr().out)
    assert (incoming["sender"], incoming["recipient"], incoming["text"], incoming["time"]) == (
        "N0CALL-14", "NOCALL", "Testing", 12)
    assert run(0, 43, "show", "1") == 0
    row, attempt1, attempt2 = map(json.loads, capsys.readouterr().out.splitlines())
    assert (row["state"], row["attempts"], row["number"]) == ("acknowledged", 2, "003")
    assert [(a["started"], a["state"]) for a in (attempt1, attempt2)] == [(11, "submitted"), (41, "submitted")]
    assert run(0, 43, "usage") == 0
    usage = json.loads(capsys.readouterr().out)
    assert 0 < usage["pages"] + usage["segments"] + usage["root_reserve"] < usage["limit"] == 2 << 20
    with pytest.raises(ValueError, match="bind station"):
        with station_image(paths[0], "OTHER"):
            pass


def test_partial_sink_failure_survives_closing_the_image(tmp_path):
    path = tmp_path/"failed-sink.img"
    assert main([str(path), "--call", "A", "init", "--size-mib", "1"]) == 0
    class FailedSink:
        written = 0

        def write(self, data):
            if self.written:
                raise OSError("lost sink")
            self.written = min(3, len(data))
            return self.written
    with station_image(path, "A") as station:
        assert station.queue("B", "test", 17, 100, 30) == 1
        with pytest.raises(OSError, match="lost sink"):
            station.send(18, FailedSink())
    with station_image(path, "A") as station:
        assert list(station.attempts(1, 1)) == [dict(number=1, started=18, finished=None, state="unknown")]
        assert station.send(118, None) == (1, 0)
        assert station.message(1)["state"] == "expired"


def test_a_full_filesystem_withholds_the_reply_until_space_returns(tmp_path):
    path = tmp_path/"receiver.img"
    assert main([str(path), "--call", "NOCALL", "init", "--size-mib", "1"]) == 0
    from diskutil import MP64FS, SECTOR_SIZE

    fs = MP64FS(bytearray(path.read_bytes()))
    fillers = []
    while run := fs.largest_free_run():
        name = f"occupied-{len(fillers)}"
        fs.inject_file(name, bytes(run*SECTOR_SIZE))
        fillers.append(name)
    path.write_bytes(fs.img)
    command = [str(path), "--call", "NOCALL", "--now", "10", "receive"]
    header = bytes.fromhex("82a0a4a64040e09c60868298987903f0")
    frame = b"\xc0\x00" + header + b":NOCALL   :Testing{003\xc0"
    reply = io.BytesIO()
    with pytest.raises(SystemExit):
        main(command, source=io.BytesIO(frame), sink=reply)
    assert reply.getvalue() == b""
    fs = MP64FS(bytearray(path.read_bytes()))
    for name in fillers:
        fs.delete_file(name)
    path.write_bytes(fs.img)
    with station_image(path, "NOCALL") as station:
        assert list(station.messages("inbox")) == []
    assert main(command, source=io.BytesIO(frame), sink=reply) == 0
    assert reply.getvalue().endswith(b":N0CALL-12:ack003\xc0")
