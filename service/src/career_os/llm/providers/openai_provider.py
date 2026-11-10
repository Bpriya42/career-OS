"""OpenAI implementation of the provider interface (plan §10.1a, D21). Optional; off by default.

Checked against openai 3.41 (`responses.parse(text_format=…)`, `output_parsed`, `usage.input_tokens_details`).
"""

from __future__ import annotations

import os

import openai
from openai import OpenAI

from career_os.llm.client import ApiKeyMissing, LlmError, ModelRefused, ProviderUnavailable
from career_os.llm.providers.base import ResearchResult, T, Usage

_EFFORT = {"low": "low", "medium": "medium", "high": "high"}


class OpenAIProvider:
    name = "openai"

    def __init__(self) -> None:
        if not os.environ.get("OPENAI_API_KEY"):
            raise ApiKeyMissing("API key not set (OPENAI_API_KEY)")
        self.client = OpenAI(max_retries=0, timeout=600.0)  # reads OPENAI_API_KEY

    def structured(
        self, *, model: str, effort: str, system_text: str, user: str, schema: type[T], max_tokens: int
    ) -> tuple[T, Usage, str]:
        try:
            res = self.client.responses.parse(
                model=model,
                input=[{"role": "system", "content": system_text}, {"role": "user", "content": user}],
                text_format=schema,
                reasoning={"effort": _EFFORT[effort]},  # omit for non-reasoning models
                max_output_tokens=max_tokens,
            )
        except openai.APIStatusError as e:
            raise ProviderUnavailable(f"OpenAI error {e.status_code}") from e
        except openai.APITimeoutError as e:
            raise ProviderUnavailable("OpenAI request timed out") from e
        except openai.APIConnectionError as e:
            raise ProviderUnavailable("OpenAI API unreachable") from e
        usage = _usage(res)
        if getattr(res, "status", None) == "incomplete":
            raise LlmError("output truncated (incomplete)", usage)
        if res.output_parsed is None:
            raise ModelRefused("no parsed output (refusal or schema mismatch)", usage)
        return res.output_parsed, usage, "end_turn"

    def research(self, *, model: str, effort: str, user: str) -> tuple[ResearchResult, Usage, str]:
        try:
            res = self.client.responses.create(
                model=model,
                input=user,
                tools=[{"type": "web_search"}],
                reasoning={"effort": _EFFORT[effort]},
            )
        except openai.APIStatusError as e:
            raise ProviderUnavailable(f"OpenAI error {e.status_code}") from e
        except openai.APITimeoutError as e:
            raise ProviderUnavailable("OpenAI request timed out") from e
        except openai.APIConnectionError as e:
            raise ProviderUnavailable("OpenAI API unreachable") from e
        cites: list[tuple[str, str]] = []
        for item in res.output:
            if getattr(item, "type", "") != "message":
                continue
            for part in item.content:
                for a in getattr(part, "annotations", None) or []:
                    if getattr(a, "type", "") == "url_citation" and (a.title or a.url, a.url) not in cites:
                        cites.append((a.title or a.url, a.url))
        searches = sum(1 for item in res.output if getattr(item, "type", "") == "web_search_call")
        usage = _usage(res, searches)
        text = (res.output_text or "").strip()
        if not text:
            raise ModelRefused("no research text returned (refusal)", usage)
        return ResearchResult(text, cites), usage, "end_turn"


def _usage(res, web_searches: int = 0) -> Usage:
    u = res.usage
    details = getattr(u, "input_tokens_details", None)
    cached = getattr(details, "cached_tokens", 0) or 0
    written = getattr(details, "cache_write_tokens", 0) or 0
    return Usage(
        input_tokens=u.input_tokens - cached - written,  # input_tokens includes cache reads and writes
        output_tokens=u.output_tokens,
        cache_read_tokens=cached,
        cache_write_tokens=written,
        web_searches=web_searches,
    )
