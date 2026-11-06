"""The `Llm` façade (TP ADR-0029): the one choke point for model calls.

`_invoke` is the only method that calls a provider. It resolves the group's provider/model/effort, refuses an
unpriced model, checks the monthly cap, retries 429/5xx/timeouts twice itself (the SDKs run with
`max_retries=0`), and writes one `llm_calls` row, one gzip payload and the `prompt_versions` upsert for every
call, success or failure.
"""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from dataclasses import asdict, dataclass, is_dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Literal, TypeVar

from pydantic import BaseModel, ValidationError

from career_os.db.repos.obs import ObsRepo
from career_os.domain.decision import SubjectType
from career_os.llm.providers.base import LlmProvider, ResearchResult, Usage
from career_os.obs import events
from career_os.obs.redact import redact
from career_os.obs.trace import LlmCallRow, write_payload

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from career_os.obs.prompts import PromptSpec
    from career_os.rules import Pricing

T = TypeVar("T", bound=BaseModel)
Group = Literal["screening", "research", "kit", "resume", "audit", "outreach"]

log = logging.getLogger("career_os.llm")

RETRY_DELAYS = (2.0, 8.0)
_RETRYABLE = re.compile(r"\b(429|5\d\d|overloaded|timed? ?out|timeout)\b", re.I)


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
    """The API answered with an error or could not be reached. The message carries the HTTP status."""


class SpendCapReached(Exception):
    pass


@dataclass(frozen=True)
class Subject:
    type: SubjectType
    id: int | None = None


@dataclass(frozen=True)
class Traced[V]:
    value: V
    llm_call_id: int


def _ms(t0: float) -> int:
    return int((time.monotonic() - t0) * 1000)


class Llm:
    def __init__(
        self,
        repo,
        pricing: Pricing,
        settings_fn: Callable[[], dict[str, str]],
        data_dir: Path | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.repo, self.pricing, self.settings, self.sleep = repo, pricing, settings_fn, sleep
        self.data_dir = data_dir or repo.db_path.parent
        self._providers: dict[str, LlmProvider] = {}

    def _provider(self, name: str) -> LlmProvider:
        if name not in self._providers:
            if name == "anthropic":
                from career_os.llm.providers.anthropic_provider import AnthropicProvider

                self._providers[name] = AnthropicProvider()
            elif name == "openai":
                from career_os.llm.providers.openai_provider import OpenAIProvider

                self._providers[name] = OpenAIProvider()
            elif name == "fake":
                from career_os.llm.providers.fake_provider import FakeProvider

                self._providers[name] = FakeProvider()
            else:
                raise ValueError(f"unknown provider {name}")
        return self._providers[name]

    def structured(
        self,
        *,
        group: Group,
        prompt: PromptSpec,
        subject: Subject,
        run_uid: str,
        system_text: str,
        user: str,
        schema: type[T],
        twin_hashes: dict[str, str] | None = None,
        pipeline_run_id: int | None = None,
        max_tokens: int = 16000,
    ) -> Traced[T]:
        def call(p, model, effort):
            return p.structured(
                model=model,
                effort=effort,
                system_text=system_text,
                user=user,
                schema=schema,
                max_tokens=max_tokens,
            )

        return self._invoke(
            group,
            prompt,
            subject,
            run_uid,
            pipeline_run_id,
            twin_hashes,
            {"system": system_text, "user": user, "schema": schema.__name__},
            call,
        )

    def research(
        self,
        *,
        prompt: PromptSpec,
        subject: Subject,
        run_uid: str,
        user: str,
        pipeline_run_id: int | None = None,
    ) -> Traced[ResearchResult]:
        """Company research with web search (plan §10.2), on the `research` group."""

        def call(p, model, effort):
            return p.research(model=model, effort=effort, user=user)

        return self._invoke(
            "research",
            prompt,
            subject,
            run_uid,
            pipeline_run_id,
            None,
            {"system": None, "user": user, "schema": "ResearchResult"},
            call,
        )

    def _invoke(
        self, group, prompt, subject, run_uid, pipeline_run_id, twin_hashes, envelope, call
    ) -> Traced:
        s = self.settings()
        provider, model, effort = s[f"provider.{group}"], s[f"model.{group}"], s[f"effort.{group}"]
        if model not in self.pricing.models:  # refuse before spending, so the cap can never be wrong
            raise RuntimeError(f"No price for {model} in rules/pricing.json; add it before using this model")
        base = {
            "group": group,
            "prompt": prompt,
            "subject": subject,
            "run_uid": run_uid,
            "run_id": pipeline_run_id,
            "provider": provider,
            "model": model,
            "effort": effort,
            "twin_hashes": twin_hashes,
            "envelope": envelope,
        }
        cap = float(s["spend.monthlyCapUsd"])
        if self.repo.month_spend_usd() >= cap:
            self._record(
                **base,
                usage=None,
                status="cap_blocked",
                error=None,
                latency=None,
                retries=0,
                stop=None,
                response=None,
            )
            raise SpendCapReached(f"Monthly cap ${cap:.2f} reached")
        retries, t0 = 0, time.monotonic()
        while True:
            try:
                parsed, usage, stop = call(self._provider(provider), model, effort)
                break
            except ProviderUnavailable as e:
                if retries < len(RETRY_DELAYS) and _RETRYABLE.search(str(e)):
                    self.sleep(RETRY_DELAYS[retries])
                    retries += 1
                    continue
                self._record(
                    **base,
                    usage=None,
                    status="error",
                    error=str(e),
                    latency=_ms(t0),
                    retries=retries,
                    stop=None,
                    response=None,
                )
                raise
            except ModelRefused as e:
                self._record(
                    **base,
                    usage=e.usage,
                    status="refused",
                    error=str(e),
                    latency=_ms(t0),
                    retries=retries,
                    stop=None,
                    response=None,
                )
                raise type(e)(f"{prompt.id}: {e}", e.usage) from e
            except ApiKeyMissing:
                raise  # nothing was sent; no row
            except LlmError as e:
                self._record(
                    **base,
                    usage=e.usage,
                    status="error",
                    error=str(e),
                    latency=_ms(t0),
                    retries=retries,
                    stop=None,
                    response=None,
                )
                raise type(e)(f"{prompt.id}: {e}", e.usage) from e
            except ValidationError as e:  # never surface the message: it echoes model output
                self._record(
                    **base,
                    usage=None,
                    status="schema_error",
                    error=f"{e.error_count()} errors",
                    latency=_ms(t0),
                    retries=retries,
                    stop=None,
                    response=None,
                )
                raise LlmError(f"{prompt.id}: response did not match schema") from e
        if isinstance(parsed, BaseModel):
            response = parsed.model_dump(mode="json")
        else:
            response = asdict(parsed) if is_dataclass(parsed) else parsed
        call_id = self._record(
            **base,
            usage=usage,
            status="ok",
            error=None,
            latency=_ms(t0),
            retries=retries,
            stop=stop,
            response=response,
        )
        return Traced(parsed, call_id)

    def _record(
        self,
        *,
        group,
        prompt,
        subject,
        run_uid,
        run_id,
        provider,
        model,
        effort,
        twin_hashes,
        envelope,
        usage: Usage | None,
        status,
        error,
        latency,
        retries,
        stop,
        response,
    ) -> int:
        price = self.pricing.models[model]
        u = usage or Usage(0, 0)
        cost = (
            u.input_tokens * price.input
            + u.output_tokens * price.output
            + u.cache_read_tokens * price.cacheRead
            + u.cache_write_tokens * price.cacheWrite5m
        ) / 1e6
        cost += u.web_searches * self.pricing.webSearchPer1000.get(provider, 0.0) / 1000
        clean_error = redact(error) if error else None
        call_uid = uuid.uuid4().hex
        payload_path = write_payload(
            self.data_dir, call_uid, {**envelope, "response": response, "error": clean_error}
        )
        now = datetime.now(UTC).isoformat()
        obs = ObsRepo(self.repo)
        call_id = obs.insert_llm_call(
            LlmCallRow(
                call_uid=call_uid,
                run_id=run_id,
                run_uid=run_uid,
                provider=provider,
                model=model,
                effort=effort,
                settings_group=group,
                prompt_id=prompt.id,
                prompt_version=prompt.version,
                prompt_hash=prompt.hash,
                input_tokens=u.input_tokens,
                output_tokens=u.output_tokens,
                cache_read_tokens=u.cache_read_tokens,
                cache_write_tokens=u.cache_write_tokens,
                web_searches=u.web_searches,
                cost_usd=cost,
                latency_ms=latency,
                status=status,
                error=clean_error,
                retries=retries,
                stop_reason=stop,
                subject_type=subject.type,
                subject_id=subject.id,
                twin_hashes=json.dumps(twin_hashes) if twin_hashes else None,
                payload_path=payload_path,
                at=now,
            )
        )
        stored = obs.upsert_prompt_version(prompt.id, prompt.version, prompt.hash, now)
        if stored is not None and stored != prompt.hash:
            events.emit(
                self.repo,
                "worker",
                "prompt_hash_drift",
                "failed",
                detail={
                    "promptId": prompt.id,
                    "version": prompt.version,
                    "storedHash": stored,
                    "currentHash": prompt.hash,
                },
            )
        log.info(
            "llm.call %s %s",
            prompt.id,
            status,
            extra={
                "event": "llm.call",
                "run_uid": run_uid,
                "duration_ms": latency,
                "subject_type": subject.type,
                "subject_id": subject.id,
                "detail": {"group": group, "model": model, "costUsd": round(cost, 6), "retries": retries},
            },
        )
        return call_id
