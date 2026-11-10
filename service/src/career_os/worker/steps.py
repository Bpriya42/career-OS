"""Step wrapper (plan §9.6): each step is persisted before it starts; each failure becomes a visible state."""

import logging
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from career_os.latex.fit import LatexUnavailable
from career_os.llm.client import LlmError, SpendCapReached
from career_os.obs import events
from career_os.obs.trace import new_run_uid

log = logging.getLogger("career_os.worker")


class StepFailed(Exception):
    """A step cannot go on, for a reason already written as a plain sentence for the user (§20)."""


class RunContext:
    def __init__(self, repo, run_id: int, job_id: int, failed_status: str, kind: str = "generation"):
        self.repo, self.run_id, self.job_id, self.failed_status = repo, run_id, job_id, failed_status
        self.kind = kind  # the span kind: screening | generation | regenerate_section
        self.run_uid = new_run_uid()  # groups every llm_calls row of this run (TP ADR-0029)
        repo.set_run_uid(run_id, self.run_uid)
        self.outputs: dict[str, Any] = repo.get_run_outputs(run_id)  # earlier steps, for Retry
        self.current: str | None = None

    def mark(self, name: str) -> None:
        """Record a step that has no stored output (compile: cheap, re-run on Retry) before it starts."""
        self.current = name
        self.repo.set_run_step(self.run_id, name)

    def step(self, name: str, fn: Callable[[], Any]) -> Any:
        if name in self.outputs:  # completed in a previous attempt: reuse, don't re-pay
            return self.outputs[name]
        self.current = name
        self.repo.set_run_step(self.run_id, name)  # persisted before the work starts
        result = fn()
        self.outputs[name] = result
        self.repo.save_run_outputs(self.run_id, self.outputs)
        return result


def run_guarded(ctx: RunContext, body: Callable[[], None]) -> None:
    with events.span(ctx.repo, "worker", ctx.kind, subject_type="job", subject_id=ctx.job_id) as span:
        span.detail["runUid"] = ctx.run_uid
        try:
            body()
            ctx.repo.finish_run(ctx.run_id, "succeeded")
        except SpendCapReached as e:
            _fail(ctx, "paused", "spend_cap_reached", str(e))
            span.status, span.detail["reason"] = "partial", "spend_cap"
        except StepFailed as e:
            _fail(ctx, "failed", ctx.failed_status, str(e))
            _failed_span(span, ctx, e)
        except LatexUnavailable as e:  # already a plain sentence: "pdflatex not found — set LATEX_BIN"
            _fail(ctx, "failed", ctx.failed_status, str(e))
            _failed_span(span, ctx, e)
        except LlmError as e:  # refusal, missing key, provider error, bad output: a plain sentence (§20)
            _fail(ctx, "failed", ctx.failed_status, str(e))
            _failed_span(span, ctx, e)
        except ValidationError as e:  # its message echoes the data (profile values, model output): count only
            _fail(ctx, "failed", ctx.failed_status, f"{e.title} is invalid ({e.error_count()} errors)")
            _failed_span(span, ctx, e)
        except Exception as e:  # noqa: BLE001 — every failure must be visible
            _fail(ctx, "failed", ctx.failed_status, f"{type(e).__name__}: {e}")
            _failed_span(span, ctx, e)


def _failed_span(span, ctx: RunContext, e: Exception) -> None:
    span.status = "failed"
    span.detail.update(error=type(e).__name__, step=ctx.current)


def _fail(ctx: RunContext, run_status: str, job_status: str, message: str) -> None:
    log.warning("job %s step %s %s: %s", ctx.job_id, ctx.current or "-", run_status, message)
    ctx.repo.finish_run(ctx.run_id, run_status, message)
    ctx.repo.set_status(ctx.job_id, job_status, message)
