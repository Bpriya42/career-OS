import json
import logging

import pytest

from career_os.obs import logging as ol


@pytest.fixture(autouse=True)
def _reset():
    ol.reset_for_tests()
    yield
    ol.reset_for_tests()


def test_one_json_line_with_masked_detail(tmp_path):
    ol.configure(tmp_path, "tok-TESTKEY-0123456789")
    logging.getLogger("career_os.x").info(
        "hello tok-TESTKEY-0123456789", extra={"event": "x.y", "detail": {"apiKey": "k"}}
    )
    files = list((tmp_path / "logs").glob("*.jsonl"))
    assert len(files) == 1
    lines = files[0].read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert row["event"] == "x.y" and row["detail"]["apiKey"] == "[redacted]"
    assert "TESTKEY" not in lines[0]


def test_size_rollover(tmp_path):
    ol.configure(tmp_path, "tok-TESTKEY-0123456789")
    ol._handler.max_bytes = 50  # tiny, stands in for max_mb patched small
    log = logging.getLogger("career_os.y")
    for i in range(3):
        log.info("line %s with some padding to pass the limit", i)
    names = sorted(p.name for p in (tmp_path / "logs").glob("*.jsonl"))
    assert len(names) == 3 and any(n.endswith(".1.jsonl") for n in names)
