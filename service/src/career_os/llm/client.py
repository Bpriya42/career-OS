"""The `Llm` façade (plan §10.1a): picks the provider per step, checks the monthly cap, records spend."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, TypeVar

from pydantic import BaseModel, ValidationError

from career_os.llm.providers.base import LlmProvider, ResearchResult, Usage

if TYPE_CHECKING:
    from collections.abc import Callable

    from career_os.rules import Pricing

T = TypeVar("T", bound=BaseModel)


class LlmError(Exception):
    """A model call failed in a way the user can read as is (§20). `usage` is set when tokens were spent."""

    def __init__(self, message: str, usage: Usage | None = None):
        super().__init__(message)
        self.usage = usage


class ModelRefused(LlmError):
    pass


class ApiKeyMissing(LlmError):
    pass


class ProviderUnavailable(LlmError):
    """The API answered with an error (after the SDK's retries) or could not be reached."""


class SpendCapReached(Exception):
    pass


class Llm:
    def __init__(self, repo, pricing: Pricing, settings_fn: Callable[[], dict[str, str]]):
        self.repo, self.pricing, self.settings = repo, pricing, settings_fn
        self._providers: dict[str, LlmProvider] = {}

    def _provider(self, name: str) -> LlmProvider:
        if name not in self._providers:
            if name == "anthropic":
                from career_os.llm.providers.anthropic_provider import AnthropicProvider

                self._providers[name] = AnthropicProvider()
            elif name == "openai":
                from career_os.llm.providers.openai_provider import OpenAIProvider

                self._providers[name] = OpenAIProvider()
            else:
                raise ValueError(f"unknown provider {name}")
        return self._providers[name]

    def guard_spend(self) -> None:
        cap = float(self.settings()["spend.monthlyCapUsd"])
        if self.repo.month_spend_usd() >= cap:
            raise SpendCapReached(f"Monthly cap ${cap:.2f} reached")

    def structured(
        self,
        *,
        step: str,
        run_id: int | None,
        purpose: str,
        system_text: str,
        user: str,
        schema: type[T],
        max_tokens: int = 16000,
    ) -> T:
        s = self.settings()
        provider, model, effort = s[f"provider.{step}"], s[f"model.{step}"], s[f"effort.{step}"]
        if model not in self.pricing.models:  # refuse before spending, so the cap can never be wrong
            raise RuntimeError(f"No price for {model} in rules/pricing.json; add it before using this model")
        self.guard_spend()
        try:
            parsed, usage, stop = self._provider(provider).structured(
                model=model,
                effort=effort,
                system_text=system_text,
                user=user,
                schema=schema,
                max_tokens=max_tokens,
            )
        except (ApiKeyMissing, ProviderUnavailable):
            raise  # already a full sentence (§20): "API key not set", "Anthropic error 529: overloaded"
        except LlmError as e:
            if e.usage is not None:
                self.record(run_id, purpose, provider, model, e.usage, None)
            raise type(e)(f"{purpose}: {e}") from e
        except ValidationError as e:  # never surface the message: it echoes model output
            raise LlmError(f"{purpose}: response did not match schema") from e
        self.record(run_id, purpose, provider, model, usage, stop)
        return parsed

    def research(self, *, run_id: int | None, user: str) -> ResearchResult:
        """Company research on the generation provider/model, with web search (plan §10.2)."""
        s = self.settings()
        provider, model, effort = s["provider.generation"], s["model.generation"], s["effort.generation"]
        if model not in self.pricing.models:
            raise RuntimeError(f"No price for {model} in rules/pricing.json; add it before using this model")
        self.guard_spend()
        try:
            result, usage, stop = self._provider(provider).research(model=model, effort=effort, user=user)
        except (ApiKeyMissing, ProviderUnavailable):
            raise
        except LlmError as e:
            if e.usage is not None:
                self.record(run_id, "research", provider, model, e.usage, None)
            raise type(e)(f"research: {e}") from e
        self.record(run_id, "research", provider, model, usage, stop)
        return result

    def record(
        self,
        run_id: int | None,
        purpose: str,
        provider: str,
        model: str,
        usage: Usage,
        stop_reason: str | None,
    ) -> None:
        p = self.pricing.models.get(model)
        if p is None:
            raise RuntimeError(f"No price for {model} in rules/pricing.json; add it before using this model")
        cost = (
            usage.input_tokens * p.input
            + usage.output_tokens * p.output
            + usage.cache_read_tokens * p.cacheRead
            + usage.cache_write_tokens * p.cacheWrite5m
        ) / 1e6
        cost += usage.web_searches * self.pricing.webSearchPer1000.get(provider, 0.0) / 1000
        self.repo.insert_llm_call(
            run_id, provider, model, purpose, usage, cost, stop_reason, datetime.now(UTC).isoformat()
        )
