r"""A PROJECTS-first resume from the model is stored in the fixed order (Priya's decision, 2026-11-10)."""

import re
from datetime import UTC, datetime

from career_os.domain.models import JobDraft
from career_os.llm.client import Llm
from career_os.worker.generate import run_generation

from . import gen_data as d
from .test_generation import through_kit


def _sections(tex: str) -> list[str]:
    return re.findall(r"\\resumesection\{([^}]*)\}", tex)


def _block(tex: str, name: str) -> str:
    m = re.search(r"\\resumesection\{" + name + r"\}.*?(?=\\resumesection\{|\\end\{document\})", tex, re.S)
    assert m
    return m.group(0).rstrip()


def projects_first(tex: str) -> str:
    head, rest = tex.split("\\resumesection{EDUCATION}", 1)
    edu_exp, tail = rest.split("\\resumesection{PROJECTS}", 1)
    proj, tail2 = tail.split("\\resumesection{SKILLS}", 1)
    return (
        head
        + "\\resumesection{PROJECTS}"
        + proj
        + "\\resumesection{EDUCATION}"
        + edu_exp
        + "\\resumesection{SKILLS}"
        + tail2
    )


def test_projects_first_model_tex_is_stored_in_the_fixed_order(cfg, rules, repo) -> None:
    bad = projects_first(d.FULL_TEX)
    assert _sections(bad)[0] == "PROJECTS"
    stub = through_kit().queue("ResumeResult", d.resume(bad)).queue("AuditResult", d.AUDIT_PASS)
    stub.queue("ScoreResult", d.score())
    repo.ensure_default_settings(rules)
    draft = {"title": "ML Engineer", "company": "Acme Robotics", "jdText": d.JD, "source": "manual"}
    job_id = repo.insert_job(JobDraft.model_validate(draft), datetime.now(UTC).isoformat())
    repo.set_status(job_id, "awaiting_generation")
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = stub
    run_generation(cfg, rules, repo, job_id, llm=llm, compiler=d.fake_compiler())
    art = repo.current_artifacts(job_id)["tex"]
    stored = (cfg.data_dir / art["path"]).read_text(encoding="utf-8")
    assert _sections(stored) == ["EXPERIENCE", "EDUCATION", "PROJECTS", "SKILLS"]
    assert _block(stored, "PROJECTS") == _block(d.FULL_TEX, "PROJECTS")
    assert stored.split("\\begin{document}")[0] == d.FULL_TEX.split("\\begin{document}")[0]
