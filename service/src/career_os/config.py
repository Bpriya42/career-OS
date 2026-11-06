import os
import secrets
import shutil
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

REPO = Path(__file__).resolve().parents[3]  # service/src/career_os/config.py → repo root


@dataclass(frozen=True)
class Config:
    repo: Path
    data_dir: Path
    db_path: Path
    apps_dir: Path
    profile_dir: Path
    rules_dir: Path
    port: int
    token: str
    latex_bin: str | None
    api_key_set: bool
    openai_key_set: bool = False
    twin_root: Path | None = (
        None  # TWIN_ROOT env; twin_paths.effective_twin_root prefers the twin.root setting
    )


def load_config() -> Config:
    load_dotenv(REPO / ".env")
    data = Path(os.environ["CAREER_OS_DATA_DIR"]) if os.environ.get("CAREER_OS_DATA_DIR") else REPO / "data"
    data.mkdir(parents=True, exist_ok=True)
    token = os.environ.get("SERVICE_TOKEN", "").strip()
    if not token:
        tf = data / "token.txt"
        if not tf.exists():
            tf.write_text(secrets.token_hex(32), encoding="utf-8")
            print(f"Paste this token into the extension Options page: {tf.read_text().strip()}")
        token = tf.read_text(encoding="utf-8").strip()
    latex = os.environ.get("LATEX_BIN", "").strip() or shutil.which("pdflatex")
    return Config(
        repo=REPO,
        data_dir=data,
        db_path=data / "career-os.sqlite",
        apps_dir=data / "applications",
        profile_dir=REPO / "profile",
        rules_dir=REPO / "rules",
        port=int(os.environ.get("SERVICE_PORT", "4317")),
        token=token,
        latex_bin=latex,
        api_key_set=bool(os.environ.get("ANTHROPIC_API_KEY")),
        openai_key_set=bool(os.environ.get("OPENAI_API_KEY")),
        twin_root=Path(t) if (t := os.environ.get("TWIN_ROOT", "").strip()) else None,
    )
