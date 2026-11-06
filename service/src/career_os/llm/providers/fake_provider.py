"""Deterministic provider for e2e and smoke runs (TP ADR-0036). Allowed only with CAREER_OS_ALLOW_FAKE=1."""

from __future__ import annotations

import json
import os
from pathlib import Path

from career_os.llm.client import ApiKeyMissing, LlmError
from career_os.llm.providers.base import ResearchResult, T, Usage


class FakeProvider:
    name = "fake"
    USAGE = Usage(input_tokens=1000, output_tokens=200)

    def __init__(self, folder: Path | None = None):
        if os.environ.get("CAREER_OS_ALLOW_FAKE") != "1":
            raise ApiKeyMissing("The fake model provider is only for tests (set CAREER_OS_ALLOW_FAKE=1).")
        self.folder = folder or Path(__file__).resolve().parents[4] / "tests" / "fixtures" / "fake_llm"

    def _load(self, name: str) -> dict:
        path = self.folder / f"{name}.json"
        if not path.is_file():
            raise LlmError(f"no fake output for {name}")
        return json.loads(path.read_text(encoding="utf-8"))

    def structured(
        self, *, model: str, effort: str, system_text: str, user: str, schema: type[T], max_tokens: int
    ) -> tuple[T, Usage, str]:
        return schema.model_validate(self._load(schema.__name__)), self.USAGE, "end_turn"

    def research(self, *, model: str, effort: str, user: str) -> tuple[ResearchResult, Usage, str]:
        data = self._load("ResearchResult")
        return ResearchResult(data["text"], [tuple(c) for c in data["citations"]]), self.USAGE, "end_turn"
