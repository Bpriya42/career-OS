"""Manual edit with real pdflatex (plan §11.5, §11.1: -no-shell-escape, 60 s timeout). Skipped without it.

The resume is the synthetic "Alex Example" one; the model is the stub, so no live call is made.
"""

import dataclasses
import os
import shutil

import pytest

from . import gen_data as d
from .edit_helpers import edited, use_stub, versions
from .gen_stub import GenStub

LATEX = os.getenv("LATEX_BIN") or shutil.which("pdflatex")
pytestmark = pytest.mark.skipif(LATEX is None, reason="pdflatex not installed")


def test_edit_compiles_with_pdflatex_and_the_download_is_the_new_pdf(client, ready_job) -> None:
    client.app.state.cfg = dataclasses.replace(client.app.state.cfg, latex_bin=LATEX)
    use_stub(client, GenStub().queue("AuditResult", d.AUDIT_PASS).queue("ScoreResult", d.score()))
    client.app.state.compiler = None  # the real pdflatex
    old_pdf = client.get(f"/jobs/{ready_job}/artifacts/pdf").content

    res = client.put(f"/jobs/{ready_job}/resume", json={"tex": edited(client, ready_job), "baseVersion": 1})
    assert res.status_code == 200, res.text
    out = res.json()
    assert out["compile"]["ok"] is True and out["compile"]["pages"] == 1
    assert 0 < out["compile"]["fill"] <= 1
    new_pdf = client.get(f"/jobs/{ready_job}/artifacts/pdf").content
    assert new_pdf.startswith(b"%PDF") and new_pdf != old_pdf
    assert versions(client, ready_job, "pdf") == [(1, "generated"), (2, "manual_edit")]


def test_broken_latex_is_a_422_with_the_error(client, ready_job) -> None:
    client.app.state.cfg = dataclasses.replace(client.app.state.cfg, latex_bin=LATEX)
    stub = use_stub(client, GenStub())
    client.app.state.compiler = None
    tex = edited(client, ready_job).replace(r"\resumesection{SKILLS}", r"\notacommand{SKILLS}")
    res = client.put(f"/jobs/{ready_job}/resume", json={"tex": tex, "baseVersion": 1})
    assert res.status_code == 422
    assert res.json()["detail"].startswith("LaTeX did not compile:")
    assert "Undefined control sequence" in res.json()["detail"]
    assert stub.calls == [] and versions(client, ready_job, "tex") == [(1, "generated")]
