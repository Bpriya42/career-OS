"""Access logs keep method, path and status only (plan §9.3)."""

import logging

from career_os.app import _DropQueryString


def test_query_string_is_dropped_from_access_logs() -> None:
    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d', None, None)
    record.args = ("127.0.0.1:5000", "GET", "/jobs?q=Acme%20Robotics", "1.1", 200)
    assert _DropQueryString().filter(record)
    assert record.getMessage() == '127.0.0.1:5000 - "GET /jobs HTTP/1.1" 200'
