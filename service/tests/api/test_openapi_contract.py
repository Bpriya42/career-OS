"""Snapshot of /openapi.json (plan §12.1). When it changes, update extension/src/types.ts in the same commit.

Regenerate after an intended change with:
    UPDATE_OPENAPI_SNAPSHOT=1 uv run pytest tests/api/test_openapi_contract.py
"""

import json
import os
from pathlib import Path

SNAPSHOT = Path(__file__).with_name("openapi.snapshot.json")


def test_openapi_matches_snapshot(client) -> None:
    spec = client.get("/openapi.json").json()
    if os.environ.get("UPDATE_OPENAPI_SNAPSHOT") == "1":
        SNAPSHOT.write_text(
            json.dumps(spec, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    expected = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert spec == expected, (
        "API contract changed: update extension/src/types.ts, then regenerate the snapshot"
    )
