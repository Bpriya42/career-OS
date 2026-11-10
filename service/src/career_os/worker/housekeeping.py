"""Daily housekeeping: retention purge (TP ADR-0026, ADR-0034)."""

from __future__ import annotations

import logging

from career_os.obs import events, retention
from career_os.worker.task_handlers import liveness

log = logging.getLogger("career_os.worker")


def run_daily(cfg, repo) -> dict[str, int]:
    with events.span(repo, "housekeeping", "daily") as h:
        counts = retention.purge(cfg.data_dir, repo, repo.settings())
        h.detail.update(counts)
    try:
        liveness.run(cfg, repo)  # records its own E:housekeeping.liveness; never blocks the purge
    except Exception:
        log.warning("liveness re-check failed", exc_info=True)
    return counts


if __name__ == "__main__":
    from career_os.config import load_config
    from career_os.db.migrate import migrate
    from career_os.db.repo import Repo

    _cfg = load_config()
    migrate(_cfg.db_path)
    print(run_daily(_cfg, Repo(_cfg.db_path)))
