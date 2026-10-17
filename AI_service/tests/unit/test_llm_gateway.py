import json

import httpx
import pytest
import respx
from pydantic import BaseModel

from app.config import Settings
from app.services.llm_gateway import (
    LLMGateway,
    LLMOutputError,
    LLMUnavailableError,
    _strip_code_fence,
    build_routes,
)
from app.tracing import TraceContext
from tests.conftest import TEST_BASE_URL, chat_completion_json

CHAT_URL = f"{TEST_BASE_URL}/chat/completions"


class IntentOut(BaseModel):
    intent: str
    confidence: float


@respx.mock
async def test_structured_completion_parses_schema_and_traces(gateway: LLMGateway) -> None:
    route = respx.post(CHAT_URL).mock(
        return_value=httpx.Response(200, json=chat_completion_json('{"intent": "tax_question", "confidence": 0.9}'))
    )
    trace = TraceContext(flow="tax_qa")
    result = await gateway.structured_completion(
        "intent", "sys", "Thuế suất VAT?", IntentOut, trace=trace, node_name="classify_intent"
    )

    assert result.intent == "tax_question"
    assert route.call_count == 1
    body = json.loads(route.calls[0].request.read())
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["name"] == "IntentOut"
    assert body["provider"]["require_parameters"] is True
    assert body["provider"]["data_collection"] == "deny"
    assert body["provider"]["allow_fallbacks"] is True
    assert body["model"] == gateway.routes["intent"].primary
    assert trace.events[0].model_name == gateway.routes["intent"].primary
    assert trace.events[0].input_tokens == 10 and trace.events[0].output_tokens == 5
    assert trace.events[0].used_fallback is False


@respx.mock
async def test_retries_then_succeeds_on_transient_error(gateway: LLMGateway) -> None:
    route = respx.post(CHAT_URL).mock(
        side_effect=[
            httpx.Response(503, json={"error": "busy"}),
            httpx.Response(200, json=chat_completion_json('{"intent": "x", "confidence": 1}')),
        ]
    )
    result = await gateway.structured_completion("intent", "s", "u", IntentOut)
    assert result.intent == "x"
    assert route.call_count == 2


@respx.mock
async def test_falls_back_to_secondary_model_after_primary_exhausted(gateway: LLMGateway) -> None:
    primary = gateway.routes["answer"].primary
    fallback = gateway.routes["answer"].fallback

    def responder(request: httpx.Request) -> httpx.Response:
        if json.loads(request.read())["model"] == primary:
            return httpx.Response(500, json={"error": "down"})
        return httpx.Response(200, json=chat_completion_json('{"intent": "fb", "confidence": 0.5}', model=fallback))

    route = respx.post(CHAT_URL).mock(side_effect=responder)
    trace = TraceContext()
    result = await gateway.structured_completion("answer", "s", "u", IntentOut, trace=trace)

    assert result.intent == "fb"
    assert route.call_count == gateway.settings.llm_max_retries + 1 + 1
    assert trace.events[0].used_fallback is True
    assert trace.events[0].model_name == fallback


@respx.mock
async def test_non_retryable_error_skips_straight_to_fallback(gateway: LLMGateway) -> None:
    route = respx.post(CHAT_URL).mock(
        side_effect=[
            httpx.Response(400, json={"error": "bad schema for this provider"}),
            httpx.Response(200, json=chat_completion_json('{"intent": "ok", "confidence": 1}')),
        ]
    )
    result = await gateway.structured_completion("intent", "s", "u", IntentOut)
    assert result.intent == "ok"
    assert route.call_count == 2


@respx.mock
async def test_all_models_failing_raises_unavailable(gateway: LLMGateway) -> None:
    respx.post(CHAT_URL).mock(return_value=httpx.Response(502, json={"error": "gone"}))
    with pytest.raises(LLMUnavailableError):
        await gateway.structured_completion("intent", "s", "u", IntentOut)


@respx.mock
async def test_invalid_json_triggers_one_repair_call(gateway: LLMGateway) -> None:
    route = respx.post(CHAT_URL).mock(
        side_effect=[
            httpx.Response(200, json=chat_completion_json("not json at all")),
            httpx.Response(200, json=chat_completion_json('```json\n{"intent": "repaired", "confidence": 0.7}\n```')),
        ]
    )
    result = await gateway.structured_completion("intent", "s", "u", IntentOut)
    assert result.intent == "repaired"
    assert route.call_count == 2
    repair_body = route.calls[1].request.read().decode()
    assert "không hợp lệ" in repair_body


@respx.mock
async def test_repair_failure_raises_output_error(gateway: LLMGateway) -> None:
    respx.post(CHAT_URL).mock(return_value=httpx.Response(200, json=chat_completion_json("still broken")))
    with pytest.raises(LLMOutputError):
        await gateway.structured_completion("intent", "s", "u", IntentOut)


def test_strip_code_fence() -> None:
    assert _strip_code_fence('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert _strip_code_fence('{"a": 1}') == '{"a": 1}'


def test_provider_policy_pins_open_models_and_keeps_zero_data_retention() -> None:
    from app.services.llm_gateway import build_provider_policy

    deepseek = build_provider_policy("deepseek/deepseek-v4-pro")
    assert deepseek["order"] == ["Fireworks", "Together", "DeepInfra"]
    assert deepseek["quantizations"] == ["bf16", "fp16", "fp8"]
    assert build_provider_policy("anthropic/claude-sonnet-4.5")["order"][0] == "Anthropic"
    assert build_provider_policy("openai/gpt-4.1")["order"] == ["OpenAI", "Azure"]
    gemini = build_provider_policy("google/gemini-2.5-flash")
    assert "order" not in gemini and "quantizations" not in gemini
    for model in ("deepseek/x", "anthropic/x", "openai/x", "google/x"):
        policy = build_provider_policy(model)
        assert policy["require_parameters"] is True and policy["data_collection"] == "deny"
        assert policy["allow_fallbacks"] is True


@respx.mock
async def test_plain_text_requests_also_carry_the_provider_policy(gateway: LLMGateway) -> None:
    route = respx.post(CHAT_URL).mock(return_value=httpx.Response(200, json=chat_completion_json("xin chào")))
    await gateway.text_completion("summary", "sys", "user")
    body = json.loads(route.calls[0].request.read())
    assert body["provider"]["data_collection"] == "deny"


def test_answer_route_defaults_to_gpt41_with_a_different_vendor_fallback() -> None:
    route = build_routes(Settings(_env_file=None))["answer"]
    assert route.primary == "openai/gpt-4.1"
    assert route.fallback == "anthropic/claude-sonnet-4.5"
