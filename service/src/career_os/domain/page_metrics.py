import re
from dataclasses import dataclass

# TeX eats the space after "\the\pagegoal", so the log reads "...pt===" (seen with TeX Live 2026).
METRICS = re.compile(r"=== PAGE METRICS: pagetotal=([\d.]+)pt, pagegoal=([\d.]+)pt\s*===")
MAXDIMEN_PT = 16383.99


@dataclass(frozen=True)
class FillReport:
    pagetotal_pt: float
    pagegoal_pt: float
    pages: int
    overflow: bool
    fill: float
    bottom_whitespace_in: float
    underflow: bool


def parse_page_metrics(log: str, pages: int | None, underflow_inches: float = 0.75) -> FillReport | None:
    m = METRICS.search(log)
    if not m:
        return None
    total, goal = float(m.group(1)), float(m.group(2))
    if goal >= MAXDIMEN_PT:  # \pagegoal is \maxdimen when the last page is empty at \AtEndDocument
        goal = total
    p = pages or 1
    overflow = total > goal or p > 1
    fill = min(total, goal) / goal
    whitespace = max(0.0, goal - total) / 72
    return FillReport(
        total, goal, p, overflow, fill, whitespace, (not overflow) and whitespace > underflow_inches
    )
