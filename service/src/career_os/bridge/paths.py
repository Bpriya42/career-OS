"""RootPaths: the managed career-ops data root (TP ADR-0025)."""

import uuid
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RootPaths:
    root: Path

    @classmethod
    def for_cfg(cls, cfg) -> "RootPaths":
        p = cls(cfg.data_dir / "career-ops-root")
        for d in (p.root, p.root / "config", p.root / "data", p.root / "imports", p.root / "tmp"):
            d.mkdir(parents=True, exist_ok=True)
        if not (p.root / "data" / "blacklist.md").exists():
            (p.root / "data" / "blacklist.md").write_text("", encoding="utf-8")
        return p

    portals = property(lambda s: s.root / "portals.yml")
    profile = property(lambda s: s.root / "config" / "profile.yml")
    applications = property(lambda s: s.root / "data" / "applications.md")
    scan_history = property(lambda s: s.root / "data" / "scan-history.tsv")
    pipeline = property(lambda s: s.root / "data" / "pipeline.md")
    portal_health = property(lambda s: s.root / "data" / "portal-health.tsv")
    scan_runs = property(lambda s: s.root / "data" / "scan-runs.tsv")

    def tmp_file(self, stem: str, suffix: str) -> Path:
        return self.root / "tmp" / f"{stem}-{uuid.uuid4().hex[:8]}{suffix}"
