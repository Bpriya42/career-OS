"""career-os-verify-latex reports a missing toolchain and, when pdflatex exists, compiles the fixture."""

import os
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from career_os.latex.verify_toolchain import NOT_FOUND, main, verify

TEMPLATE = Path(__file__).resolve().parents[1] / "fixtures" / "profile" / "rules" / "Resume_Template.tex"
LATEX = os.getenv("LATEX_BIN") or shutil.which("pdflatex")


@pytest.mark.parametrize("latex_bin", [None, "", "C:/nowhere/pdflatex.exe"])
def test_missing_pdflatex_is_reported(latex_bin: str | None, capsys: pytest.CaptureFixture[str]) -> None:
    assert verify(latex_bin, TEMPLATE) == 1
    assert NOT_FOUND in capsys.readouterr().err


@pytest.mark.skipif(LATEX is None, reason="pdflatex not installed")
def test_fixture_template_compiles() -> None:
    assert verify(LATEX, TEMPLATE) == 0


def test_main_checks_twin_template_and_hints_twin_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = SimpleNamespace(latex_bin=sys.executable, twin_root=tmp_path, profile_dir=tmp_path / "p")
    monkeypatch.setattr("career_os.config.load_config", lambda: cfg)
    with pytest.raises(SystemExit) as exc:
        main()
    err = capsys.readouterr().err
    assert exc.value.code == 1
    assert "02_Resume_System" in err
    assert "TWIN_ROOT" in err
    assert "import_twin" not in err
