"""Anthropic implementation of the provider interface (plan §10.1, §10.1a). Default provider."""

from __future__ import annotations

import os

import anthropic

from career_os.llm.client import ApiKeyMissing, LlmError, ModelRefused, ProviderUnavailable
from career_os.llm.providers.base import T, Usage


class AnthropicProvider:
    name = "anthropic"

    def __init__(self) -> None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise ApiKeyMissing("API key not set (ANTHROPIC_API_KEY)")
        self.client = anthropic.Anthropic(max_retries=3, timeout=600.0)

    def structured(
        self, *, model: str, effort: str, system_text: str, user: str, schema: type[T], max_tokens: int
    ) -> tuple[T, Usage, str]:
        try:
            res = self.client.messages.parse(
                model=model,
                max_tokens=max_tokens,
                output_config={"effort": effort},
                output_format=schema,
                # One system block, cached: the ground truth is the stable prefix (§10.3).
                system=[{"type": "text", "text": system_text, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": user}],
            )
        except anthropic.APIStatusError as e:  # after the SDK's own retries
            raise ProviderUnavailable(f"Anthropic error {e.status_code}: {_reason(e)}") from e
        except anthropic.APIConnectionError as e:
            raise ProviderUnavailable("Anthropic API unreachable") from e
        usage = _usage(res.usage)
        stop = res.stop_reason or ""
        if stop == "refusal":
            category = getattr(res.stop_details, "category", None) or "unspecified"
            raise ModelRefused(f"model declined ({category})", usage)
        if stop == "max_tokens":
            raise LlmError("output truncated (max_tokens)", usage)
        if res.parsed_output is None:
            raise LlmError("response did not match schema", usage)
        return res.parsed_output, usage, stop


def _usage(u) -> Usage:
    return Usage(
        input_tokens=u.input_tokens,
        output_tokens=u.output_tokens,
        cache_read_tokens=u.cache_read_input_tokens or 0,
        cache_write_tokens=u.cache_creation_input_tokens or 0,
    )


def _reason(e: anthropic.APIStatusError) -> str:
    """ "overloaded" for server-side errors; for a rejected request (400/404/413/422) the API's message
    too, which names the bad parameter or model, cut to 300 characters."""
    body = e.body if isinstance(e.body, dict) else {}
    err = body.get("error") if isinstance(body.get("error"), dict) else {}
    kind = str(err.get("type") or "request failed").removesuffix("_error").replace("_", " ")
    message = " ".join(str(err.get("message") or "").split())
    if e.status_code in (400, 404, 413, 422) and message:
        return f"{kind} — {message[:300]}"
    return kind
