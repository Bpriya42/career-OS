"""Research call (plan §10.2): web search, pause_turn continuation, refusal and no-search fallbacks.

Fake SDK clients only; no network. Company names are synthetic.
"""

from types import SimpleNamespace

import anthropic
import httpx
import pytest

from career_os.llm.client import Llm, ModelRefused, ProviderUnavailable, Subject
from career_os.llm.providers.anthropic_provider import FALLBACK_BETA, AnthropicProvider
from career_os.llm.providers.base import ResearchResult, Usage
from career_os.prompts.research import PROMPT


def usage(i=1000, o=200):
    return SimpleNamespace(
        input_tokens=i, output_tokens=o, cache_read_input_tokens=0, cache_creation_input_tokens=None
    )


def text(t, cites=()):
    return SimpleNamespace(
        type="text", text=t, citations=[SimpleNamespace(url=u, title=title) for title, u in cites]
    )


SEARCH = SimpleNamespace(type="server_tool_use", name="web_search")


def response(stop, *blocks):
    return SimpleNamespace(stop_reason=stop, content=list(blocks), usage=usage())


@pytest.fixture
def ant(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-not-real")
    p = AnthropicProvider()
    sent: list[dict] = []

    def use(*results):
        queue = list(results)

        def create(**kw):
            sent.append({**kw, "messages": list(kw["messages"])})
            r = queue.pop(0)
            if isinstance(r, Exception):
                raise r
            return r

        p.client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
        return sent

    return p, use


def research(p):
    return p.research(model="claude-opus-5-5", effort="high", user="Research Acme Robotics")


def test_request_shape_web_search_and_fallbacks(ant) -> None:
    p, use = ant
    sent = use(
        response(
            "end_turn",
            SEARCH,
            text("Acme Robotics builds warehouse robots.", [("Acme", "https://acme.example/a")]),
        )
    )
    result, u, stop = research(p)
    kw = sent[0]
    assert kw["tools"] == [{"type": "web_search_20260209", "name": "web_search", "max_uses": 5}]
    assert kw["betas"] == [FALLBACK_BETA] and kw["fallbacks"] == "default"
    assert kw["output_config"] == {"effort": "high"} and kw["max_tokens"] == 8000
    assert "temperature" not in kw and "thinking" not in kw
    assert result.text == "Acme Robotics builds warehouse robots. ([Acme](https://acme.example/a))"
    assert result.citations == [("Acme", "https://acme.example/a")]
    assert (u.web_searches, stop) == (1, "end_turn")


def test_pause_turn_is_continued_and_usage_summed(ant) -> None:
    p, use = ant
    first = response("pause_turn", SEARCH, text("Acme Robotics raised a Series B in March 2026."))
    sent = use(first, response("end_turn", SEARCH, text(" It is hiring to scale its fleet software.")))
    result, u, _ = research(p)
    assert len(sent) == 2
    assert sent[1]["messages"][-1] == {"role": "assistant", "content": first.content}
    assert result.text.endswith("It is hiring to scale its fleet software.")
    assert (u.input_tokens, u.output_tokens, u.web_searches) == (2000, 400, 2)


def test_pause_turn_continuations_are_capped(ant) -> None:
    p, use = ant
    sent = use(*[response("pause_turn", text("x")) for _ in range(5)])
    research(p)
    assert len(sent) == 5


def test_refusal_after_fallback_is_billed(ant) -> None:
    p, use = ant
    use(response("refusal"))
    with pytest.raises(ModelRefused, match="declined after fallback") as e:
        research(p)
    assert e.value.usage is not None and e.value.usage.input_tokens == 1000


def test_rejected_search_tool_falls_back_to_no_search(ant) -> None:
    p, use = ant
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    err = anthropic.BadRequestError(
        "bad",
        response=httpx.Response(400, request=req),
        body={"error": {"type": "invalid_request_error", "message": "web_search tool is not enabled"}},
    )
    sent = use(err, response("end_turn", text("Acme Robotics: could not verify funding.")))
    result, u, _ = research(p)
    assert "tools" not in sent[1]
    assert "Web search is not available" in sent[1]["messages"][0]["content"]
    assert result.text == "Acme Robotics: could not verify funding." and u.web_searches == 0


def test_other_errors_are_not_retried_without_search(ant) -> None:
    p, use = ant
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    err = anthropic.InternalServerError(
        "x", response=httpx.Response(529, request=req), body={"error": {"type": "overloaded_error"}}
    )
    sent = use(err)
    with pytest.raises(ProviderUnavailable, match="Anthropic error 529: overloaded"):
        research(p)
    assert len(sent) == 1


# ---------- façade ----------


class Stub:
    name = "anthropic"

    def __init__(self, out):
        self.out = out

    def research(self, **kw):
        if isinstance(self.out, Exception):
            raise self.out
        return self.out, Usage(1000, 200, web_searches=3), "end_turn"


def test_facade_records_cost_with_web_searches(repo, rules) -> None:
    repo.ensure_default_settings(rules)
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = Stub(ResearchResult("Acme Robotics builds robots.", []))
    assert llm.research(prompt=PROMPT, subject=Subject("job", 1), run_uid="r1", user="u").value.text == (
        "Acme Robotics builds robots."
    )
    p = rules.pricing.models["claude-haiku-5-5"]  # the research group's fresh-install model
    search = rules.pricing.webSearchPer1000["anthropic"] / 1000
    expected = (1000 * p.input + 200 * p.output) / 1e6 + 3 * search
    assert repo.month_spend() == (pytest.approx(expected), 1)


def test_facade_prefixes_refusal(repo, rules) -> None:
    repo.ensure_default_settings(rules)
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = Stub(ModelRefused("model declined after fallback", Usage(10, 0)))
    with pytest.raises(ModelRefused, match="^research: model declined after fallback$"):
        llm.research(prompt=PROMPT, subject=Subject("job", 1), run_uid="r1", user="u")
    assert repo.month_spend()[1] == 1
