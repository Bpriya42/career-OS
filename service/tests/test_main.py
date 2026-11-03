"""`career-os` refuses to start a second copy on the same port (it would fail the first copy's runs)."""

import socket

import pytest

from career_os import __main__ as entry


def test_second_copy_exits_before_touching_the_database(monkeypatch, capsys) -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        port = s.getsockname()[1]
        monkeypatch.setattr(entry, "load_config", lambda: type("C", (), {"port": port})())
        monkeypatch.setattr(entry, "create_app", lambda cfg: pytest.fail("create_app must not run"))
        with pytest.raises(SystemExit) as e:
            entry.main()
    assert e.value.code == 1
    assert f"already running on 127.0.0.1:{port}" in capsys.readouterr().err


def test_free_port_is_not_in_use() -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    assert entry.port_in_use(port) is False
