"""Scorecard rendering (plan §10.6, literal): the model returns numbers and lists; code prints the rubric's
required format (dot leaders to column 37) and computes the format row from PAGE METRICS."""

from career_os.domain.page_metrics import FillReport


def _leader(label: str) -> str:
    return f"{label} {'.' * max(3, 35 - len(label))} "


def render_scorecard(company: str, role: str, s: dict, m: FillReport, threshold: int) -> str:
    def row(label: str, pts: int, mx: int, note: str = "") -> str:
        return f"{_leader(label)}{pts} / {mx}" + (f"   ({note})" if note else "")

    total = s["ats"] + s["evidence"] + s["impact"] + s["relevance"] + s["verbs"] + s["format"]
    if s["truthfulness"] != "PASS":
        action = "DO NOT SEND"
    elif total >= threshold:
        action = "SEND"
    elif total >= 70:
        action = "FIX"
    else:
        action = "REWORK"
    truth = "PASS" if s["truthfulness"] == "PASS" else f"FAIL — {s['truthfulnessDetail']}"
    lines = [
        f"RESUME SCORECARD — {company} / {role}",
        "",
        f"{_leader('Truthfulness')}{truth}",
        row("ATS parsability & keywords", s["ats"], 30, f"keyword match {s['keywordMatchPct']}%"),
        row("Evidence & quantification", s["evidence"], 20),
        row("Impact & XYZ structure", s["impact"], 15),
        row("Relevance ordering", s["relevance"], 15),
        row("Verb & language quality", s["verbs"], 10),
        row(
            "Format discipline", s["format"], 10, f"{m.pages} page, ~{round(m.fill * 100)}% via PAGE METRICS"
        ),
        " " * 37 + "---------",
        f"{_leader('TOTAL')}{total} / 100   -> {action}",
        "",
        "Still uncovered must-haves from the JD:",
        *([f"- {u}  (no verified evidence exists; do not fabricate)" for u in s["uncovered"]] or ["- none"]),
        "",
        "Transferable soft gaps:",
        *[f"- {x}  (surfaced)" for x in s["softSurfaced"]],
        *[f"- {x}  (still unsourced)" for x in s["softUnsourced"]],
        "",
        f"Weakest criterion: {s['weakest']}. {s['weakestNote']}",
    ]
    return "\n".join(lines) + "\n"


def format_points(m: FillReport, compiled_ok: bool = True) -> int:
    """The format row (§10.6), computed by code; it overrides the model."""
    if not compiled_ok or m.pages > 1 or m.overflow:
        return 1
    if m.fill >= 0.95:
        return 10
    if m.underflow:
        return 4
    return 7


def scorecard_total(s: dict) -> int:
    return s["ats"] + s["evidence"] + s["impact"] + s["relevance"] + s["verbs"] + s["format"]


def render_with_autofix(before: str, after: str | None) -> str:
    """A.5 "printing before and after": the before scorecard, a divider, then the after scorecard."""
    return before if after is None else before + "\n--- after auto-fix ---\n\n" + after


def render_manual_edit(card: str, version: int, failures: list[str]) -> str:
    """A scorecard for a manual edit (§11.5): says which version it scores and lists every failing line."""
    head = f"Manual edit, version {version}. Re-checked line by line against the ground truth.\n\n"
    if not failures:
        return head + card
    listed = "\n".join(f"- {f}" for f in failures)
    return head + card + f"\nLines that failed Stage 0:\n{listed}\n"
