"""Provider request shapes and stop-reason handling with fake SDK clients (no network, plan §10.1/§10.1a)."""

from types import SimpleNamespace

import anthropic
import httpx
import pytest
from pydantic import BaseModel

from career_os.llm.client import ApiKeyMissing, LlmError, ModelRefused, ProviderUnavailable
from career_os.llm.providers.anthropic_provider import AnthropicProvider
from career_os.llm.providers.openai_provider import OpenAIProvider


class Out(BaseModel):
    answer: str


OK = Out(answer="ok")


def anthropic_response(stop="end_turn", parsed=OK, category=None):
    return SimpleNamespace(
        stop_reason=stop,
        stop_details=SimpleNamespace(category=category) if category else None,
        parsed_output=parsed,
        usage=SimpleNamespace(
            input_tokens=100, output_tokens=20, cache_read_input_tokens=900, cache_creation_input_tokens=None
        ),
    )


@pytest.fixture
def ant(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-not-real")
    p = AnthropicProvider()
    sent: list[dict] = []

    def use(res):
        def parse(**kw):
            sent.append(kw)
            if isinstance(res, Exception):
                raise res
            return res

        p.client = SimpleNamespace(messages=SimpleNamespace(parse=parse))
        return sent

    return p, use


def call(p):
    return p.structured(
        model="claude-haiku-5-5", effort="low", system_text="SYS", user="USER", schema=Out, max_tokens=99
    )


def test_anthropic_request_shape_and_usage(ant) -> None:
    p, use = ant
    sent = use(anthropic_response())
    parsed, usage, stop = call(p)
    assert parsed == Out(answer="ok") and stop == "end_turn"
    assert (usage.input_tokens, usage.output_tokens, usage.cache_read_tokens, usage.cache_write_tokens) == (
        100,
        20,
        900,
        0,
    )
    kw = sent[0]
    assert kw["output_config"] == {"effort": "low"} and kw["output_format"] is Out
    assert kw["system"] == [{"type": "text", "text": "SYS", "cache_control": {"type": "ephemeral"}}]
    assert kw["messages"] == [{"role": "user", "content": "USER"}]
    assert "temperature" not in kw and "thinking" not in kw


def test_anthropic_refusal(ant) -> None:
    p, use = ant
    use(anthropic_response(stop="refusal", parsed=None, category="cyber"))
    with pytest.raises(ModelRefused, match=r"model declined \(cyber\)") as e:
        call(p)
    assert e.value.usage is not None  # billed even though refused


def test_anthropic_truncation_and_schema(ant) -> None:
    p, use = ant
    use(anthropic_response(stop="max_tokens"))
    with pytest.raises(LlmError, match="output truncated"):
        call(p)
    use(anthropic_response(parsed=None))
    with pytest.raises(LlmError, match="response did not match schema"):
        call(p)


def test_anthropic_status_error_names_only_the_error_type(ant) -> None:
    p, use = ant
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    err = anthropic.APIStatusError(
        "overloaded",
        response=httpx.Response(529, request=req),
        body={"type": "error", "error": {"type": "overloaded_error", "message": "echo of the request"}},
    )
    use(err)
    with pytest.raises(ProviderUnavailable) as e:
        call(p)
    assert str(e.value) == "Anthropic error 529: overloaded"


def test_missing_keys(monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ApiKeyMissing, match=r"API key not set \(ANTHROPIC_API_KEY\)"):
        AnthropicProvider()
    with pytest.raises(ApiKeyMissing, match=r"API key not set \(OPENAI_API_KEY\)"):
        OpenAIProvider()


def test_openai_request_shape_and_cached_tokens(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    p = OpenAIProvider()
    sent: list[dict] = []
    res = SimpleNamespace(
        status="completed",
        output_parsed=Out(answer="ok"),
        usage=SimpleNamespace(
            input_tokens=1000,
            output_tokens=50,
            input_tokens_details=SimpleNamespace(cached_tokens=800, cache_write_tokens=150),
        ),
    )
    p.client = SimpleNamespace(responses=SimpleNamespace(parse=lambda **kw: sent.append(kw) or res))
    parsed, usage, _ = call(p)
    assert parsed == Out(answer="ok")
    # OpenAI's input_tokens include cache reads and writes; each is billed at its own rate
    assert (usage.input_tokens, usage.cache_read_tokens, usage.cache_write_tokens) == (50, 800, 150)
    assert sent[0]["text_format"] is Out and sent[0]["reasoning"] == {"effort": "low"}
    assert sent[0]["input"][0] == {"role": "system", "content": "SYS"}

    res.output_parsed = None
    with pytest.raises(ModelRefused):
        call(p)


def test_anthropic_400_shows_the_api_reason(ant) -> None:
    p, use = ant
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    err = anthropic.APIStatusError(
        "bad",
        response=httpx.Response(400, request=req),
        body={
            "type": "error",
            "error": {"type": "invalid_request_error", "message": "output_format: bad schema"},
        },
    )
    use(err)
    with pytest.raises(ProviderUnavailable) as e:
        call(p)
    assert str(e.value) == "Anthropic error 400: invalid request — output_format: bad schema"
