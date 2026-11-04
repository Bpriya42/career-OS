"""Provider-neutral LLM interface (plan §10.1a, D21)."""

from dataclasses import dataclass
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    web_searches: int = 0


@dataclass(frozen=True)
class ResearchResult:
    text: str  # markdown with inline links
    citations: list[tuple[str, str]]  # (title, url)


class LlmProvider(Protocol):
    name: str

    def structured(
        self, *, model: str, effort: str, system_text: str, user: str, schema: type[T], max_tokens: int
    ) -> tuple[T, Usage, str]:
        """Returns (parsed, usage, stop_reason). Raises LlmError on refusal, truncation, bad schema."""
        ...

    def research(self, *, model: str, effort: str, user: str) -> tuple[ResearchResult, Usage, str]:
        """Cited company research with web search (plan §10.2). Usage covers every continuation."""
        ...
