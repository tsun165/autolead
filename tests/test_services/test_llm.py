import pytest
from langchain_core.messages import AIMessage, AIMessageChunk

from src.config import get_settings
from src.services import llm
from src.services.llm import LLMUnavailableError, chain, get_llm, invoke


@pytest.fixture(autouse=True)
def fresh_settings():
    get_settings.cache_clear()
    llm._breaker.clear()
    yield
    get_settings.cache_clear()
    llm._breaker.clear()


def test_fpt_provider_uses_fpt_endpoint_and_model(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fpt")
    monkeypatch.setenv("FPT_API_KEY", "test-key")
    monkeypatch.setenv("FPT_MODEL", "gpt-oss-120b")
    monkeypatch.setenv("LLM_AGENT_CHAIN", "")

    model = get_llm()

    assert model.openai_api_base == "https://mkp-api.fptcloud.com/v1"
    assert model.model_name == "gpt-oss-120b"


def test_each_fpt_model_can_have_its_own_key(monkeypatch):  # ADR-046
    monkeypatch.setenv("FPT_API_KEY", "shared-key")
    monkeypatch.setenv("FPT_MODEL_KEYS", '{"DeepSeek-V4-Flash": "deepseek-key"}')
    assert llm.build("fpt:DeepSeek-V4-Flash").openai_api_key.get_secret_value() == "deepseek-key"
    assert llm.build("fpt:gpt-oss-120b").openai_api_key.get_secret_value() == "shared-key"


def test_openai_provider_uses_default_endpoint(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("MODEL_NAME", "gpt-4o")
    monkeypatch.setenv("LLM_AGENT_CHAIN", "")

    model = get_llm()

    assert model.openai_api_base is None
    assert model.model_name == "gpt-4o"


def test_chains_per_role(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fpt")
    monkeypatch.setenv("FPT_MODEL", "gpt-oss-120b")
    monkeypatch.setenv("LLM_AGENT_CHAIN", "fpt:gpt-oss-120b, openai:gpt-4o")
    monkeypatch.setenv("LLM_JSON_CHAIN", "")
    monkeypatch.setenv("LLM_JUDGE_CHAIN", "")
    monkeypatch.setenv("LLM_IMPORT_CHAIN", "")  # whatever .env says
    assert chain("agent") == ["fpt:gpt-oss-120b", "openai:gpt-4o"]
    assert chain("json") == ["fpt:gpt-oss-120b"]
    assert chain("judge") == []  # no judge unless configured: it must differ from the agent model
    assert chain("import") == ["fpt:gpt-oss-120b"]  # no import chain: the json chain (ADR-045)
    monkeypatch.setenv("LLM_IMPORT_CHAIN", "fpt:DeepSeek-V4-Flash,fpt:gpt-oss-120b")
    get_settings.cache_clear()
    assert chain("import") == ["fpt:DeepSeek-V4-Flash", "fpt:gpt-oss-120b"]


def test_import_role_gets_its_own_timeout_and_token_budget(monkeypatch):
    monkeypatch.setenv("LLM_IMPORT_CHAIN", "fpt:a")
    monkeypatch.setenv("LLM_IMPORT_TIMEOUT_S", "90")
    monkeypatch.setenv("LLM_IMPORT_MAX_TOKENS", "6000")
    monkeypatch.setenv("LLM_IMPORT_THINKING", "false")  # whatever .env says
    seen = {}

    class Model(Scripted):
        def model_copy(self, update):
            seen.update(update)
            return self

    def build(spec, temperature=None, timeout=None):
        seen["timeout"] = timeout
        return Model(spec, {"fpt:a": ["{}"]}, [])

    monkeypatch.setattr(llm, "build", build)
    invoke("import", [])
    thinking_off = {"chat_template_kwargs": {"thinking": False}}
    assert seen == {"timeout": 90, "max_tokens": 6000, "stream_usage": True, "extra_body": thinking_off}

    seen.clear()
    monkeypatch.setenv("LLM_IMPORT_THINKING", "true")
    get_settings.cache_clear()
    invoke("import", [])
    assert "extra_body" not in seen


class Scripted:
    """Stands in for a provider: raises or answers in the given order."""

    def __init__(self, spec, outcomes, calls):
        self.spec, self.outcomes, self.calls = spec, outcomes, calls

    def model_copy(self, update):
        return self

    def bind_tools(self, tools):
        return self

    def stream(self, messages, config=None):
        self.calls.append(self.spec)
        outcome = self.outcomes[self.spec].pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        for i in range(0, len(outcome), 2):  # a few chunks, like a provider streaming tokens
            yield AIMessageChunk(content=outcome[i : i + 2])


def _providers(monkeypatch, outcomes):
    calls: list[str] = []
    monkeypatch.setenv("LLM_AGENT_CHAIN", ",".join(outcomes))
    monkeypatch.setattr(llm, "build", lambda spec, temperature=None, timeout=None: Scripted(spec, outcomes, calls))
    return calls


def test_streamed_answer_is_one_message_with_ttft(monkeypatch):  # ADR-047
    _providers(monkeypatch, {"fpt:a": ["xin chào"]})
    result = invoke("agent", [])
    assert isinstance(result.message, AIMessage) and not isinstance(result.message, AIMessageChunk)
    assert result.message.content == "xin chào"
    assert 0 <= result.ttft_ms <= result.ms


def test_retry_once_then_answer_is_not_degraded(monkeypatch):
    calls = _providers(monkeypatch, {"fpt:a": [TimeoutError(), "ok"]})
    result = invoke("agent", [])
    assert result.message.content == "ok" and not result.degraded and calls == ["fpt:a", "fpt:a"]


def test_falls_back_to_next_provider_and_says_so(monkeypatch):
    calls = _providers(monkeypatch, {"fpt:a": [TimeoutError(), TimeoutError()], "fpt:b": ["ok"]})
    result = invoke("agent", [])
    assert result.provider == "fpt:b" and result.degraded
    assert calls == ["fpt:a", "fpt:a", "fpt:b"] and len(result.errors) == 2


def test_all_providers_down_raises(monkeypatch):
    _providers(monkeypatch, {"fpt:a": [RuntimeError(), RuntimeError()]})
    with pytest.raises(LLMUnavailableError):
        invoke("agent", [])


def test_circuit_opens_after_repeated_failures(monkeypatch):
    calls = _providers(monkeypatch, {"fpt:a": [RuntimeError()] * 6, "fpt:b": ["ok"] * 4})
    for _ in range(3):
        invoke("agent", [])  # fpt:a fails twice each time, fpt:b answers
    calls.clear()
    result = invoke("agent", [])
    assert calls == ["fpt:b"] and result.degraded  # fpt:a skipped while its circuit is open
    assert "circuit open" in result.errors[0]
