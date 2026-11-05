import gzip
import re

from career_os.obs import trace


def test_round_trip_and_path(tmp_path):
    rel = trace.write_payload(tmp_path, "uid1", {"a": 1, "apiKey": "k"})
    assert re.fullmatch(r"traces/\d{4}/\d{2}/\d{2}/uid1\.json\.gz", rel)
    assert trace.read_payload(tmp_path, rel) == {"a": 1, "apiKey": "[redacted]"}


def test_read_refuses_escape_and_missing(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (tmp_path / "outside.json.gz").write_bytes(gzip.compress(b"{}"))
    assert trace.read_payload(data, "../outside.json.gz") is None
    assert trace.read_payload(data, "traces/nope.json.gz") is None
    assert trace.read_payload(data, None) is None


def test_run_uid():
    assert len(trace.new_run_uid()) == 32
