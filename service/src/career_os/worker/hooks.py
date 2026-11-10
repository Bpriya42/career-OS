"""Extension points between worker stages. WP B-later fills these in; until then they do nothing."""


def after_scan(src, new_result_ids: list[int]) -> None:
    """Called by bridge.ingest after new scan_results are stored."""
    pass
