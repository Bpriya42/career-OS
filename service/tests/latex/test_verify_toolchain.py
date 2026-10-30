"""career-os-verify-latex reports a missing toolchain and, when pdflatex exists, compiles the fixture."""

import os
import shutil
from pathlib import Path

import pytest

from career_os.latex.verify_toolchain import NOT_FOUND, verify

TEMPLATE = Path(__file__).resolve().parents[1] / "fixtures" / "profile" / "rules" / "Resume_Template.tex"
LATEX = os.getenv("LATEX_BIN") or shutil.which("pdflatex")


@pytest.mark.parametrize("latex_bin", [None, "", "C:/nowhere/pdflatex.exe"])
def test_missing_pdflatex_is_reported(latex_bin: str | None, capsys: pytest.CaptureFixture[str]) -> None:
    assert verify(latex_bin, TEMPLATE) == 1
    assert NOT_FOUND in capsys.readouterr().err


@pytest.mark.skipif(LATEX is None, reason="pdflatex not installed")
def test_fixture_template_compiles() -> None:
    assert verify(LATEX, TEMPLATE) == 0
