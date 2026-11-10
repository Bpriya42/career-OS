"""Daily housekeeping: retention purge (TP ADR-0026, ADR-0034)."""

from __future__ import annotations

from career_os.obs import events, retention


def run_daily(cfg, repo) -> dict[str, int]:
    with events.span(repo, "housekeeping", "daily") as h:
        counts = retention.purge(cfg.data_dir, repo, repo.settings())
        h.detail.update(counts)
    return counts


if __name__ == "__main__":
    from career_os.config import load_config
    from career_os.db.migrate import migrate
    from career_os.db.repo import Repo

    _cfg = load_config()
    migrate(_cfg.db_path)
    print(run_daily(_cfg, Repo(_cfg.db_path)))
