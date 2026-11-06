import factories as f


def test_typical_without_history(client):
    r = client.get("/estimate", params={"action": "screen"}).json()
    assert r["basis"] == "typical" and r["count"] == 1 and r["perItemUsd"] > 0
    assert r["usd"] == r["perItemUsd"] and r["model"]


def test_history_after_three_ok_calls(client, cfg):
    for _ in range(3):
        f.llm_call(cfg.db_path, cost=0.02, prompt_id="screening", status="ok")
    r = client.get("/estimate", params={"action": "screen"}).json()
    assert r["basis"] == "history" and r["perItemUsd"] == 0.02 and r["usd"] == 0.02


def test_failed_calls_do_not_count(client, cfg):
    for _ in range(3):
        f.llm_call(cfg.db_path, cost=0.02, prompt_id="screening", status="error")
    assert client.get("/estimate", params={"action": "screen"}).json()["basis"] == "typical"


def test_count_multiplies(client, cfg):
    for _ in range(3):
        f.llm_call(cfg.db_path, cost=0.02, prompt_id="screening", status="ok")
    r = client.get("/estimate", params={"action": "screen", "count": 5}).json()
    assert r["count"] == 5 and r["usd"] == 0.1


def test_tailor_sums_several_prompts(client):
    tailor = client.get("/estimate", params={"action": "tailor"}).json()
    screen = client.get("/estimate", params={"action": "screen"}).json()
    assert tailor["basis"] == "typical" and tailor["perItemUsd"] > screen["perItemUsd"]


def test_unknown_action_is_422(client):
    assert client.get("/estimate", params={"action": "nope"}).status_code == 422


def test_tailor_history_uses_real_score_prompt_id(client, cfg):
    for pid in ("research", "kit", "resume", "audit", "fit_edit", "score"):
        for _ in range(3):
            f.llm_call(cfg.db_path, cost=0.01, prompt_id=pid, status="ok")
    r = client.get("/estimate", params={"action": "tailor"}).json()
    assert r["basis"] == "history" and r["perItemUsd"] == 0.06
