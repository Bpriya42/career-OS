"""Synthetic model outputs for generation tests. Quotes come from tests/fixtures/profile ("Alex Example")."""

from career_os.llm.schemas import KitResult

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
