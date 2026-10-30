"""PAGE METRICS parsing: normal, overflow, maxdimen goal, missing line (plan §11.3, §13)."""

import pytest

from career_os.domain.page_metrics import parse_page_metrics


def line(total: float, goal: float) -> str:
    return f"junk\n=== PAGE METRICS: pagetotal={total}pt, pagegoal={goal}pt ===\nmore"


def test_normal_fill() -> None:
    r = parse_page_metrics(line(700.0, 720.0), 1)
    assert r is not None
    assert not r.overflow and not r.underflow
    assert r.fill == pytest.approx(700 / 720)
    assert r.bottom_whitespace_in == pytest.approx(20 / 72)


def test_underflow() -> None:
    r = parse_page_metrics(line(600.0, 720.0), 1)
    assert r is not None and r.underflow


def test_overflow_by_metrics_or_pages() -> None:
    assert parse_page_metrics(line(730.0, 720.0), 1).overflow  # type: ignore[union-attr]
    assert parse_page_metrics(line(700.0, 720.0), 2).overflow  # type: ignore[union-attr]


def test_maxdimen_goal_means_full() -> None:
    r = parse_page_metrics(line(715.0, 16383.99), 1)
    assert r is not None and r.fill == 1.0 and not r.overflow


def test_real_log_has_no_space_before_closing_marker() -> None:
    # \typeout{... pagegoal=\the\pagegoal ===}: TeX drops the space after the control word.
    r = parse_page_metrics("=== PAGE METRICS: pagetotal=76.15pt, pagegoal=751.60756pt===\n[2]", 2)
    assert r is not None and r.pagegoal_pt == 751.60756 and r.overflow


def test_missing_line() -> None:
    assert parse_page_metrics("no metrics here", 1) is None
