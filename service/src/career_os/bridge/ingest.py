"""Contract stub (implemented by WP B4). B3 creates bridge/paths.py in the same wave, so RootPaths is
imported for type checking only."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from career_os.bridge.paths import RootPaths
    from career_os.rules import Rules


def ingest_new_history_rows(
    src,
    paths: RootPaths,
    rules: Rules,
    settings: dict[str, str],
    *,
    scan_run_id: int | None,
    source_label: str,
) -> list[int]:
    """Read scan-history.tsv from the stored cursor, insert new scan_results (triaged), advance the cursor,
    call worker.hooks.after_scan, return the new scan_results ids."""
    raise NotImplementedError
