"""Synthetic model outputs for generation tests. Quotes come from tests/fixtures/profile ("Alex Example")."""

from pathlib import Path

from career_os.latex.checks import item_texts
from career_os.latex.compile import CompileResult
from career_os.llm.schemas import AuditResult, Claim, KitResult, ResumeFix, ResumeResult, ScoreResult

MASTER = "ground_truth/Master_Resume.md"
LANE = "ground_truth/role_variants/Role_2_AIML_Engineer.md"

RAG = "Built a retrieval-augmented support assistant in Python and FastAPI that answered 1,200 tickets per week."  # noqa: E501
LATENCY = "Cut p95 API latency from 840 ms to 310 ms by adding a Redis cache in front of the search service."
EVAL = "Wrote an evaluation harness with 250 labelled questions that caught 3 regressions before release."
AIRFLOW = (
    "Ported a sensor-logging pipeline from cron scripts to Airflow, reducing failed nightly runs by 40%."
)
REACT = "Added a React dashboard showing robot battery health across 18 test units."
SKILLS = "Python, TypeScript, FastAPI, React, PostgreSQL, Airflow, PyTorch, LangGraph, Docker"

JD = """Acme Robotics is hiring a Machine Learning Engineer, New Grad to build and ship LLM-powered tools.

Location: Boston, MA (hybrid)

What you bring
- 0-2 years of experience building software in Python
- Experience with retrieval-augmented generation (RAG) or agent frameworks
- Experience evaluating LLM systems
- Must be authorized to work in the United States.

Nice to have
- Kubernetes
"""

# 15 must-have keywords (one OR-group of two counts once → 14 units), plus one bonus.
COVERED = [
    ("Python", RAG),
    ("FastAPI", RAG),
    ("retrieval-augmented generation", RAG),
    ("evaluation", EVAL),
    ("regressions", EVAL),
    ("latency", LATENCY),
    ("Redis", LATENCY),
    ("Airflow", AIRFLOW),
    ("pipeline", AIRFLOW),
    ("React", REACT),
    ("dashboard", REACT),
    ("PostgreSQL", SKILLS),
]


def keywords(missing: tuple[str, ...] = ("model serving",), invented: bool = False) -> list[dict]:
    out = [
        {
            "keyword": k,
            "group": None,
            "tier": "must",
            "covered": True,
            "provingQuote": q,
            "sourceFile": MASTER,
        }
        for k, q in COVERED
    ]
    out += [
        {"keyword": "RAG", "group": "g1", "tier": "must", "covered": True, "provingQuote": RAG, "sourceFile": MASTER},  # noqa: E501
        {"keyword": "agent frameworks", "group": "g1", "tier": "must", "covered": False, "provingQuote": None,
         "sourceFile": None},
    ]  # fmt: skip
    out += [
        {
            "keyword": k,
            "group": None,
            "tier": "must",
            "covered": False,
            "provingQuote": None,
            "sourceFile": None,
        }
        for k in missing
    ]
    if invented:
        out[0] = out[0] | {"provingQuote": "Shipped Python services to 4 million users."}
    out.append(
        {"keyword": "Kubernetes", "group": None, "tier": "bonus", "covered": False, "provingQuote": None,
         "sourceFile": None}
    )  # fmt: skip
    return out


def evidence(central_label: str = "Direct") -> list[dict]:
    return [
        {
            "requirement": "0-2 years of experience building software in Python",
            "jdQuote": "- 0-2 years of experience building software in Python",
            "importance": "core",
            "provingQuote": RAG,
            "sourceFile": MASTER,
            "gapNote": "",
            "label": central_label,
        },
        {
            "requirement": "Experience with retrieval-augmented generation (RAG) or agent frameworks",
            "jdQuote": "- Experience with retrieval-augmented generation (RAG) or agent frameworks",
            "importance": "core",
            "provingQuote": RAG,
            "sourceFile": MASTER,
            "gapNote": "",
            "label": "Direct",
        },
        {
            "requirement": "Experience evaluating LLM systems",
            "jdQuote": "- Experience evaluating LLM systems",
            "importance": "supporting",
            "provingQuote": EVAL,
            "sourceFile": MASTER,
            "gapNote": "",
            "label": "Direct",
        },
        {
            "requirement": "Kubernetes",
            "jdQuote": "- Kubernetes",
            "importance": "preferred",
            "provingQuote": None,
            "sourceFile": None,
            "gapNote": "no container orchestration in the fact files",
            "label": "Missing",
        },
    ]


def gates(wa=("authorized_to_work_only", "- Must be authorized to work in the United States.")) -> dict:
    return {
        "location": {"category": "us_hybrid", "evidenceLine": "Location: Boston, MA (hybrid)"},
        "experience": {
            "minYears": 0,
            "isHardMinimum": True,
            "includesInternships": False,
            "alternativeMet": False,
            "ambiguous": False,
            "evidenceLine": "- 0-2 years of experience building software in Python",
        },
        "workAuthorization": {"category": wa[0], "evidenceLine": wa[1]},
    }


def kit(
    *,
    company_type: str = "growth",
    central: str = "direct",
    scope: str = "comparable",
    closable: bool = True,
    n_missing: int = 1,
    wa=None,
    invented_keyword: bool = False,
) -> KitResult:
    missing = tuple(["model serving", "Triton", "vLLM", "CUDA", "TensorRT"][:n_missing])
    return KitResult.model_validate(
        {
            "gates": gates(wa) if wa else gates(),
            "evidence": evidence(),
            "softAsks": [
                {
                    "ask": "Demo tools to robotics operators",
                    "label": "Transferable",
                    "provingQuote": REACT,
                    "sourceFile": MASTER,
                    "resumeSurface": "dashboard used across 18 test units",
                },
                {
                    "ask": "Run customer workshops",
                    "label": "Direct",
                    "provingQuote": "Ran customer workshops for 12 enterprise clients.",
                    "sourceFile": MASTER,
                    "resumeSurface": "customer workshops",
                },
            ],
            "fit": {
                "justifications": {
                    k: f"synthetic {k}"
                    for k in (
                        "requirements",
                        "centralWork",
                        "scope",
                        "workLane",
                        "titleLane",
                        "logistics",
                        "domainDepth",
                    )
                },
                "centralWork": central,
                "scope": scope,
                "workLane": "building_shipping_ai",
                "titleLane": "exact_target_role",
                "location": "hybrid_us",
                "salary": "unlisted",
                "sponsorship": "unstated",
                "aiSignals": ["RAG", "LLM", "agent frameworks"],
            },
            "judgement": {
                "competition": "mid_or_7_21d",
                "coverageGapClosable": closable,
                "companyType": company_type,
            },
            "keywords": keywords(missing, invented_keyword),
            "phrasingSwaps": [
                {
                    "keyword": "model serving",
                    "before": RAG,
                    "after": "Built and served a retrieval-augmented support assistant (model serving) in Python "  # noqa: E501
                    "and FastAPI that answered 1,200 tickets per week.",
                    "sourceFile": MASTER,
                },
                {
                    "keyword": "Triton",
                    "before": LATENCY,
                    "after": "Cut p95 latency from 840 ms to 300 ms with Triton.",
                    "sourceFile": MASTER,
                },
            ],
            "cannotCover": ["CUDA"],
            "proofLinks": [
                {"claim": "RAG support assistant", "url": "github.com/alex-example/agent-sandbox", "note": ""}
            ],
            "outreachHook": "Your fleet tools need the retrieval work I shipped at Globex Labs.",
            "pitch60s": "I build and ship LLM tools in Python.",
        }
    )


# ---------- resume ----------

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
FULL_TEX = (FIXTURES / "resume" / "Alex_Example_Resume.tex").read_text(encoding="utf-8")
ETL_ENTRY_START = r"\entry{\href{https://github.com/alex-example/etl-toy}"
END_ITEMIZE = r"\end{itemize}"


def claims_for(tex: str) -> list[dict]:
    r"""One claim per \item (the fixture resume copies master lines verbatim), plus the skills line."""
    out = [{"resumeText": t, "sourceQuote": t, "sourceFile": MASTER} for t in item_texts(tex)]
    out.append({"resumeText": SKILLS, "sourceQuote": SKILLS, "sourceFile": MASTER})
    return out


def without_etl(tex: str) -> str:
    """The full resume minus the ETL Toy entry (3 bullets): about 0.85 in of empty page (underflow)."""
    start = tex.index(ETL_ENTRY_START)
    end = tex.index(END_ITEMIZE, start) + len(END_ITEMIZE)
    return tex[:start] + tex[end:]


def resume(tex: str = FULL_TEX, claims: list[dict] | None = None) -> ResumeResult:
    return ResumeResult.model_validate(
        {
            "passA": [{"original": RAG, "rewritten": RAG, "keywordsInjected": [], "sourceFile": LANE}],
            "passB": [
                {"candidate": "Agent Sandbox", "adds": "LangGraph", "earnsSpace": True, "sourceFile": MASTER}
            ],
            "passC": {"quantDensity": "ok", "outcomeChaining": "ok", "themeLeads": "ok", "adjustments": []},
            "sectionOrder": ["EDUCATION", "EXPERIENCE", "PROJECTS", "SKILLS"],
            "tex": tex,
            "claims": claims if claims is not None else claims_for(tex),
        }
    )


def fix(tex: str = FULL_TEX, claims: list[dict] | None = None, unchanged: bool = False) -> ResumeFix:
    return ResumeFix(
        tex=tex,
        claims=[Claim.model_validate(c) for c in (claims if claims is not None else claims_for(tex))],
        unchanged=unchanged,
        note="",
    )


AUDIT_PASS = AuditResult(failures=[], verdict="PASS")


def inflated(tex: str = FULL_TEX) -> tuple[str, list[dict]]:
    """Golden 9: the resume says 1,500 tickets; the source line says 1,200."""
    bad = tex.replace("answered 1,200 tickets", "answered 1,500 tickets")
    claims = claims_for(bad)
    for c in claims:
        if "1,500" in c["resumeText"]:
            c["sourceQuote"] = RAG
    return bad, claims


# ---------- compile and score ----------


def fake_compiler(pagetotal: float = 711.8, pagegoal: float = 736.0, pages: int = 1):
    """Stands in for pdflatex: writes the log line TeX writes (note "pt===") and a PDF, like a real run."""

    def compile_(tex_path: Path, job_name: str) -> CompileResult:
        log = (
            f"=== PAGE METRICS: pagetotal={pagetotal}pt, pagegoal={pagegoal}pt===\n"
            f"Output written on {job_name}.pdf ({pages} page, 1234 bytes).\n"
        )
        for ext in (".log", ".aux", ".out"):
            (tex_path.parent / f"{job_name}{ext}").write_text(log, encoding="latin-1")
        pdf = tex_path.parent / f"{job_name}.pdf"
        pdf.write_bytes(b"%PDF-1.5 fake " + tex_path.read_bytes()[:64])
        return CompileResult(True, pdf, log, [], pages)

    return compile_


def score(ats=27, evidence=18, impact=14, relevance=14, verbs=9, weakest="ATS keywords") -> ScoreResult:
    return ScoreResult(
        ats=ats,
        evidence=evidence,
        impact=impact,
        relevance=relevance,
        verbs=verbs,
        keywordMatchPct=82,
        uncovered=["Kubernetes"],
        softSurfaced=["user studies"],
        softUnsourced=[],
        weakest=weakest,
        weakestNote='Covering "model serving" in exact JD wording would raise it.',
    )
