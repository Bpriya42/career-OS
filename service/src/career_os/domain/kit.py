"""Code checks on the application kit (plan §10.5, §10.7). Pure: the model's kit in, checked rows out.

Every proving quote must be found in a fact file loaded for this run; a COVERED keyword whose quote fails
becomes MISSING, a Direct/Transferable soft ask becomes Unverified, and a phrasing swap whose "before" is
not a real bullet (or whose "after" changes a number) is dropped. Coverage % is computed here, never
taken from the model.
"""

from dataclasses import dataclass

from career_os.domain.keywords import KeywordItem, must_have_coverage_pct
from career_os.domain.verify import numbers_preserved, verify_quote

NOT_FOUND = "quote not found in ground truth"


@dataclass(frozen=True)
class CheckedKeyword:
    keyword: str
    group: str | None
    tier: str  # must | bonus
    covered: bool
    proving_quote: str | None
    proof_file: str | None
    note: str = ""


@dataclass(frozen=True)
class CheckedSoftAsk:
    ask: str
    label: str  # Direct | Transferable | Missing | Unverified
    proving_quote: str | None
    proof_file: str | None
    resume_surface: str | None
    note: str = ""


@dataclass(frozen=True)
class CheckedSwap:
    keyword: str
    before: str
    after: str
    source_file: str
    ok: bool
    note: str = ""


@dataclass(frozen=True)
class ProofLinkRow:
    claim: str
    url: str | None
    note: str


def check_keywords(items, fact_files: dict[str, str]) -> list[CheckedKeyword]:
    out: list[CheckedKeyword] = []
    for k in items:
        proof = verify_quote(k.provingQuote, k.sourceFile, fact_files) if k.covered else None
        covered = bool(k.covered and proof)
        note = NOT_FOUND if k.covered and not proof else ""
        out.append(
            CheckedKeyword(
                k.keyword, k.group, k.tier, covered, k.provingQuote if covered else None, proof, note
            )
        )
    return out


def coverage_pct(keywords: list[CheckedKeyword]) -> int:
    return must_have_coverage_pct(
        [KeywordItem(k.keyword, k.group, k.tier, k.covered, k.proving_quote) for k in keywords]
    )


def must_units(keywords: list[CheckedKeyword]) -> int:
    """Must-have units: OR-group members count as one (§7.9)."""
    return len({k.group or f"solo:{k.keyword}" for k in keywords if k.tier == "must"})


def check_soft_asks(items, fact_files: dict[str, str]) -> list[CheckedSoftAsk]:
    out: list[CheckedSoftAsk] = []
    for s in items:
        label, proof, note = s.label, None, ""
        if label in ("Direct", "Transferable"):
            proof = verify_quote(s.provingQuote, s.sourceFile, fact_files)
            if proof is None:
                label, note = "Unverified", NOT_FOUND
        surface = s.resumeSurface if label in ("Direct", "Transferable") else None
        out.append(CheckedSoftAsk(s.ask, label, s.provingQuote if proof else None, proof, surface, note))
    return out


def check_swaps(items, fact_files: dict[str, str]) -> list[CheckedSwap]:
    out: list[CheckedSwap] = []
    for s in items:
        proof = verify_quote(s.before, s.sourceFile, fact_files)
        changed = numbers_preserved(s.after, s.before) if proof else []
        if proof is None:
            out.append(CheckedSwap(s.keyword, s.before, s.after, s.sourceFile, False, NOT_FOUND))
        elif changed:
            out.append(
                CheckedSwap(
                    s.keyword, s.before, s.after, proof, False, f"number changed: {', '.join(changed)}"
                )
            )
        else:
            out.append(CheckedSwap(s.keyword, s.before, s.after, proof, True))
    return out


def three_proof_links(links) -> list[ProofLinkRow]:
    """Exactly three rows (A.4 step 4): extra links are dropped, missing ones say there is no public proof."""
    rows = [ProofLinkRow(p.claim, p.url, p.note) for p in links][:3]
    while len(rows) < 3:
        rows.append(ProofLinkRow("(no further headline claim)", None, "no public proof"))
    return rows
