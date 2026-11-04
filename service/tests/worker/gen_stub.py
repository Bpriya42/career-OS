"""Stub generation provider (plan §13): answers each call from a queue keyed by output schema.

Every call is recorded. A schema with no queued answer raises, so a test fails if the pipeline makes a call
it should not (for example a second research call after Retry).
"""

from collections import defaultdict

from pydantic import BaseModel

from career_os.llm.providers.base import ResearchResult, Usage

USAGE = Usage(input_tokens=20000, output_tokens=3000, cache_read_tokens=15000)


class GenStub:
    name = "anthropic"

    def __init__(self) -> None:
        self.queues: dict[str, list] = defaultdict(list)
        self.calls: list[tuple[str, dict]] = []

    def queue(self, kind: str, *outs) -> "GenStub":
        self.queues[kind].extend(outs)
        return self

    def _next(self, kind: str):
        if not self.queues[kind]:
            raise AssertionError(f"unexpected model call: {kind}")
        out = self.queues[kind].pop(0)
        if isinstance(out, Exception):
            raise out
        return out

    def research(self, **kw):
        self.calls.append(("research", kw))
        out = self._next("research")
        return (out if isinstance(out, ResearchResult) else ResearchResult(out, [])), USAGE, "end_turn"

    def structured(self, **kw):
        kind = kw["schema"].__name__
        self.calls.append((kind, kw))
        out = self._next(kind)
        if callable(out) and not isinstance(out, BaseModel):
            out = out(kw)  # computed from the request (e.g. a fit edit that depends on the tex)
        return out, USAGE, "end_turn"

    def count(self, kind: str) -> int:
        return sum(1 for k, _ in self.calls if k == kind)
