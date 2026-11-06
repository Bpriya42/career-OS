"""Write the static fake-provider fixtures (TP ADR-0036) to service/tests/fixtures/fake_llm/.

Usage (from the repo root):
    uv run --project service python scripts/make_fake_llm_fixtures.py

One JSON per output schema the screening and generation steps use. The outputs are the synthetic ones the
worker tests already use (person "Alex Example", employer "Acme Robotics"), so a screening plus a full
generation of the synthetic Acme Robotics posting (`gen_data.JD`) passes Stage 0 with the fake provider.
The fixtures are static: they do not depend on the request.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TESTS = REPO / "service" / "tests"
OUT = TESTS / "fixtures" / "fake_llm"
sys.path.insert(0, str(TESTS))

from worker import gen_data as d  # noqa: E402

from career_os.llm.schemas import FitEdit, ScreeningResult  # noqa: E402

JUSTIFICATIONS = {
    k: f"synthetic {k}"
    for k in ("requirements", "centralWork", "scope", "workLane", "titleLane", "logistics", "domainDepth")
}


def screening() -> ScreeningResult:
    g = d.gates()
    return ScreeningResult.model_validate(
        {
            **g,
            "statedStartDate": None,
            "softFlags": [],
            "mustHaves": d.evidence(),
            "fit": {
                "centralWork": "direct",
                "scope": "comparable",
                "workLane": "building_shipping_ai",
                "titleLane": "exact_target_role",
                "location": "hybrid_us",
                "salary": "unlisted",
                "sponsorship": "unstated",
                "aiSignals": ["RAG", "LLM", "agent frameworks"],
                "justifications": JUSTIFICATIONS,
            },
        }
    )


def write(name: str, data: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    (OUT / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    write("ScreeningResult", screening().model_dump(mode="json"))
    write(
        "ResearchResult",
        {
            "text": (
                "Acme Robotics builds warehouse robots (acme.example, March 2026). "
                "Funding: could not verify."
            ),
            "citations": [["Acme Robotics", "https://acme.example/about"]],
        },
    )
    write("KitResult", d.kit().model_dump(mode="json"))
    write("ResumeResult", d.resume().model_dump(mode="json"))
    write("ResumeFix", d.fix().model_dump(mode="json"))
    write("AuditResult", d.AUDIT_PASS.model_dump(mode="json"))
    write("ScoreResult", d.score(ats=28, evidence=18, impact=14, relevance=14, verbs=9).model_dump(mode="json"))
    write(
        "FitEdit",
        FitEdit(action="syntax", tex=d.FULL_TEX, changes=[]).model_dump(mode="json"),
    )
    print(f"wrote {len(list(OUT.glob('*.json')))} fixtures to {OUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
