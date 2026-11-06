"""The Llm façade: provider per group, spend cap before every call, cost recording (plan §10.1a)."""

import pytest

from career_os.llm.client import Llm, ModelRefused, ProviderUnavailable, SpendCapReached, Subject
from career_os.llm.providers.base import Usage
from career_os.prompts.screening import PROMPT


class Stub:
    name = "anthropic"

    def __init__(self, out):
        self.out, self.calls = out, 0

    def structured(self, **kw):
        self.calls += 1
        if isinstance(self.out, Exception):
            raise self.out
        return self.out, Usage(1_000_000, 100_000, 2_000_000, 400_000), "end_turn"


def make(repo, rules, out, **settings):
    repo.ensure_default_settings(rules)
    base = repo.settings()
    llm = Llm(repo, rules.pricing, lambda: base | settings, sleep=lambda s: None)
    stub = Stub(out)
    llm._providers["anthropic"] = stub
    return llm, stub


def ask(llm):
    return llm.structured(
        group="screening",
        prompt=PROMPT,
        subject=Subject("job", 1),
        run_uid="r1",
        system_text="s",
        user="u",
        schema=str,
    )


def test_cost_uses_pricing_json(repo, rules) -> None:
    llm, _ = make(repo, rules, "parsed")
    assert ask(llm).value == "parsed"
    p = rules.pricing.models["claude-haiku-5-5"]
    expected = p.input + 0.1 * p.output + 2 * p.cacheRead + 0.4 * p.cacheWrite5m
    assert repo.month_spend() == (pytest.approx(expected), 1)


def test_cap_is_checked_before_every_call(repo, rules) -> None:
    llm, stub = make(repo, rules, "parsed", **{"spend.monthlyCapUsd": "0.15"})
    ask(llm)  # $0 spent so far → allowed; this call costs more than the cap
    with pytest.raises(SpendCapReached, match=r"Monthly cap \$0.15 reached"):
        ask(llm)
    assert stub.calls == 1


def test_unknown_model_price_refuses_before_calling(repo, rules) -> None:
    llm, stub = make(repo, rules, "parsed", **{"model.screening": "claude-unpriced-1"})
    with pytest.raises(RuntimeError, match="No price for claude-unpriced-1"):
        ask(llm)
    assert stub.calls == 0


def test_refusal_is_prefixed_and_billed(repo, rules) -> None:
    llm, _ = make(repo, rules, ModelRefused("model declined (cyber)", Usage(10, 1)))
    with pytest.raises(ModelRefused, match=r"^screening: model declined \(cyber\)$"):
        ask(llm)
    assert repo.month_spend()[1] == 1


def test_provider_errors_are_not_prefixed_and_cost_nothing(repo, rules) -> None:
    llm, _ = make(repo, rules, ProviderUnavailable("Anthropic error 400: bad request"))
    with pytest.raises(ProviderUnavailable, match=r"^Anthropic error 400: bad request$"):
        ask(llm)
    assert repo.month_spend() == (0.0, 1)  # a zero-cost error row is still a row


def test_unknown_provider(repo, rules) -> None:
    llm, _ = make(repo, rules, "parsed", **{"provider.screening": "other"})
    with pytest.raises(ValueError, match="unknown provider"):
        ask(llm)
