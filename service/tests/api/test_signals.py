import logging
from datetime import datetime

import factories as f

from career_os.db.connection import connect
from career_os.db.repos.platform import PlatformRepo
from career_os.obs import logging as obs_logging

BODY = {"targetType": "cover_letter", "targetId": 4, "text": "edited draft"}


def test_unknown_target_is_404(client):
    assert client.post("/signals/copy", json=BODY).status_code == 404


def test_copy_records_feedback_row(client, cfg, monkeypatch):
    call_id = f.llm_call(cfg.db_path, prompt_id="cover_letter")
    monkeypatch.setattr(PlatformRepo, "copy_target", lambda self, t, i: ("draft", call_id))
    assert client.post("/signals/copy", json=BODY).status_code == 204
    with connect(cfg.db_path) as c:
        rows = c.execute("SELECT * FROM feedback_events WHERE kind='copied'").fetchall()
    assert len(rows) == 1
    row = rows[0]
    assert row["llm_call_id"] == call_id
    assert row["edit_distance"] is not None and row["edit_distance"] > 0
    assert (row["subject_type"], row["subject_id"]) == ("cover_letter", 4)


def test_logging_is_configured_by_create_app(cfg):
    from career_os.app import create_app

    obs_logging.reset_for_tests()
    try:
        create_app(cfg, start_worker=False)
        logging.getLogger("career_os.api").warning("a test warning")
        today = datetime.now().astimezone().strftime("%Y-%m-%d")
        path = cfg.data_dir / "logs" / f"{today}.jsonl"
        assert path.exists() and "a test warning" in path.read_text(encoding="utf-8")
    finally:
        obs_logging.reset_for_tests()
