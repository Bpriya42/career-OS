"""Anthropic implementation of the provider interface (plan §10.1, §10.1a). Default provider."""

from __future__ import annotations

import os

import anthropic

from career_os.llm.client import ApiKeyMissing, LlmError, ModelRefused, ProviderUnavailable
from career_os.llm.providers.base import ResearchResult, T, Usage

# Research (plan §10.2): server-side web search; a policy decline is retried on another model inside the call.
WEB_SEARCH = {"type": "web_search_20260209", "name": "web_search", "max_uses": 5}
FALLBACK_BETA = "server-side-fallback-2026-07-01"
MAX_CONTINUATIONS = 5  # cap on pause_turn continuations
NO_SEARCH_NOTE = (
    "\n\nWeb search is not available for this request. Answer from what you already know, write "
    '"could not verify" for every statement you cannot source, and give no link you have not seen.'
)


class AnthropicProvider:
    name = "anthropic"

    def __init__(self) -> None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise ApiKeyMissing("API key not set (ANTHROPIC_API_KEY)")
        self.client = anthropic.Anthropic(max_retries=0, timeout=600.0)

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
        except anthropic.APITimeoutError as e:
            raise ProviderUnavailable("Anthropic request timed out") from e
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

    def research(self, *, model: str, effort: str, user: str) -> tuple[ResearchResult, Usage, str]:
        """Company research with web search (§10.2). If the API rejects the web-search tool (not enabled
        for this key), answer once without it so the kit still says what could not be verified."""
        try:
            return self._research(model=model, effort=effort, user=user, tools=[WEB_SEARCH])
        except ProviderUnavailable as e:
            if not _tool_rejected(e):
                raise
        return self._research(model=model, effort=effort, user=user + NO_SEARCH_NOTE, tools=[])

    def _research(
        self, *, model: str, effort: str, user: str, tools: list[dict]
    ) -> tuple[ResearchResult, Usage, str]:
        messages: list[dict] = [{"role": "user", "content": user}]
        parts: list[str] = []
        cites: list[tuple[str, str]] = []
        totals = [0, 0, 0, 0, 0]  # input, output, cache read, cache write, searches over every continuation
        stop = ""
        for _ in range(MAX_CONTINUATIONS):
            kw: dict = {
                "model": model,
                "max_tokens": 8000,
                "output_config": {"effort": effort},
                "betas": [FALLBACK_BETA],
                "fallbacks": "default",
                "messages": messages,
            }
            if tools:
                kw["tools"] = tools
            try:
                res = self.client.beta.messages.create(**kw)
            except anthropic.APIStatusError as e:
                raise ProviderUnavailable(f"Anthropic error {e.status_code}: {_reason(e)}") from e
            except anthropic.APITimeoutError as e:
                raise ProviderUnavailable("Anthropic request timed out") from e
            except anthropic.APIConnectionError as e:
                raise ProviderUnavailable("Anthropic API unreachable") from e
            u = _usage(res.usage)
            searches = sum(
                1
                for b in res.content
                if getattr(b, "type", "") == "server_tool_use" and getattr(b, "name", "") == "web_search"
            )
            step = (u.input_tokens, u.output_tokens, u.cache_read_tokens, u.cache_write_tokens, searches)
            totals = [a + b for a, b in zip(totals, step, strict=True)]
            for b in res.content:
                if getattr(b, "type", "") == "text":
                    links = _block_links(b)
                    parts.append(b.text + "".join(f" ([{t}]({url}))" for t, url in links))
                    cites += [c for c in links if c not in cites]
            stop = res.stop_reason or ""
            if stop == "pause_turn":  # the server paused a long search turn; send it back to continue
                messages.append({"role": "assistant", "content": res.content})
                continue
            break
        usage = Usage(*totals)
        if stop == "refusal":
            raise ModelRefused("model declined after fallback", usage)
        if stop == "max_tokens":
            raise LlmError("output truncated (max_tokens)", usage)
        text = "".join(parts).strip()
        if not text:
            raise LlmError("no research text returned", usage)
        return ResearchResult(text, cites), usage, stop


def _block_links(block) -> list[tuple[str, str]]:
    """(title, url) for each web citation on a text block, in order, without repeats."""
    out: list[tuple[str, str]] = []
    for c in getattr(block, "citations", None) or []:
        url = getattr(c, "url", None)
        item = (getattr(c, "title", None) or url, url)
        if url and item not in out:
            out.append(item)
    return out


def _tool_rejected(e: ProviderUnavailable) -> bool:
    """A 400 that names the tool: web search is not available here; the request itself was fine."""
    msg = str(e).lower()
    return "error 400" in msg and ("web_search" in msg or "web search" in msg or "tool" in msg)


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
