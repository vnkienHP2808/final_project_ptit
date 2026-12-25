import asyncio
import base64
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
async def test_every_route_caps_max_tokens_so_the_provider_does_not_reserve_the_model_maximum(
    gateway: LLMGateway,
) -> None:
    assert all(route.max_tokens for route in gateway.routes.values())
    route = respx.post(CHAT_URL).mock(
        return_value=httpx.Response(200, json=chat_completion_json('{"intent": "tax_question", "confidence": 0.9}'))
    )
    await gateway.structured_completion("intent", "sys", "q", IntentOut)
    assert json.loads(route.calls[0].request.read())["max_tokens"] == gateway.routes["intent"].max_tokens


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


def broken_body() -> httpx.Response:
    # feedback 12/11 turn 10: OpenRouter answered 200 with a body that is not JSON; the client raised
    # json.JSONDecodeError, which escaped the retry loop and became an HTTP 500 for the user.
    return httpx.Response(200, content=b"\n\n   ", headers={"content-type": "application/json"})


@respx.mock
async def test_a_response_body_that_is_not_json_is_retried(gateway: LLMGateway) -> None:
    route = respx.post(CHAT_URL).mock(
        side_effect=[broken_body(), httpx.Response(200, json=chat_completion_json('{"intent": "x", "confidence": 1}'))]
    )
    result = await gateway.structured_completion("intent", "s", "u", IntentOut)
    assert result.intent == "x"
    assert route.call_count == 2


@respx.mock
async def test_bodies_that_are_never_json_end_as_unavailable(gateway: LLMGateway) -> None:
    route = respx.post(CHAT_URL).mock(side_effect=lambda request: broken_body())
    with pytest.raises(LLMUnavailableError):
        await gateway.structured_completion("answer", "s", "u", IntentOut)
    assert route.call_count == 2 * (gateway.settings.llm_max_retries + 1)  # primary and fallback, each retried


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


def test_answer_route_defaults_to_the_measured_model_with_a_different_vendor_fallback() -> None:
    route = build_routes(Settings(_env_file=None))["answer"]
    assert route.primary == "openai/gpt-6-luna"
    assert route.fallback == "anthropic/claude-sonnet-4.5"


@respx.mock
async def test_a_timeout_fails_over_to_the_fallback_model_without_retrying_the_primary(gateway: LLMGateway) -> None:
    gateway.routes["intent"] = type(gateway.routes["intent"])("primary/model", "fallback/model", 5, 1000)
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.read())["model"]
        calls.append(model)
        if model == "primary/model":
            raise httpx.ReadTimeout("stalled", request=request)
        return httpx.Response(200, json=chat_completion_json('{"intent": "tax_question", "confidence": 0.9}'))

    respx.post(CHAT_URL).mock(side_effect=handler)
    result = await gateway.structured_completion("intent", "sys", "q", IntentOut)
    assert result.intent == "tax_question"
    assert calls == ["primary/model", "fallback/model"]  # one wait on the primary, not three


@respx.mock
@pytest.mark.parametrize("task", ["intent", "rewrite", "clarify", "answer", "verify", "missing_info"])
async def test_nano_chat_profile_uses_supported_parameters_without_expensive_fallback(settings, task):
    nano = "openai/gpt-5-nano"
    profile = settings.model_copy(
        update={
            "model_intent": nano,
            "model_rewrite": nano,
            "model_answer": nano,
            "model_verify": nano,
            "model_missing_info": nano,
            "model_answer_fallback": "",
            "model_fallback_fast": "",
            "model_fallback_lite": "",
            "llm_max_retries": 0,
        }
    )
    gateway = LLMGateway(profile, backoff_base=0)
    received = []

    def respond(request):
        body = json.loads(request.read())
        received.append(body)
        assert body["model"] == nano
        assert "temperature" not in body
        assert body["reasoning"] == {"effort": "minimal", "exclude": True}
        assert body["response_format"]["type"] == "json_schema"
        assert body["provider"]["require_parameters"] is True
        assert body["provider"]["data_collection"] == "deny"
        return httpx.Response(503, json={"error": "synthetic outage"})

    respx.post(CHAT_URL).mock(side_effect=respond)
    with pytest.raises(LLMUnavailableError):
        await gateway.structured_completion(task, "sys", "q", IntentOut)
    assert len(received) == 1
    assert not gateway.routes[task].fallback


@respx.mock
async def test_nano_fallback_rebuilds_sampling_parameters_for_gpt41(gateway):
    gateway.routes["answer"] = type(gateway.routes["answer"])("openai/gpt-5-nano", "openai/gpt-4.1", 25, 12000)
    requests = []

    def respond(request):
        body = json.loads(request.read())
        requests.append(body)
        if body["model"] == "openai/gpt-5-nano":
            assert "temperature" not in body
            assert body["reasoning"]["effort"] == "minimal"
            return httpx.Response(400, json={"error": "synthetic rejection"})
        assert body["temperature"] == 0.0
        assert "reasoning" not in body
        return httpx.Response(200, json=chat_completion_json('{"intent":"ok","confidence":1}'))

    respx.post(CHAT_URL).mock(side_effect=respond)
    result = await gateway.structured_completion("answer", "sys", "q", IntentOut)
    assert result.intent == "ok" and len(requests) == 2


@respx.mock
@pytest.mark.parametrize("model", ["openai/gpt-6-luna", "anthropic/claude-haiku-5.5"])
async def test_reasoning_models_omit_temperature_but_keep_provider_policy(gateway, model):
    gateway.routes["answer"] = type(gateway.routes["answer"])(model, "", 25, 12000)
    requests = []

    def respond(request):
        requests.append(json.loads(request.read()))
        return httpx.Response(200, json=chat_completion_json('{"intent":"ok","confidence":1}'))

    respx.post(CHAT_URL).mock(side_effect=respond)
    await gateway.structured_completion("answer", "sys", "q", IntentOut)
    body = requests[0]
    assert "temperature" not in body and body["reasoning"] == {"effort": "low", "exclude": True}
    assert body.get("seed") == (2026 if model == "openai/gpt-6-luna" else None)
    assert body["response_format"]["type"] == "json_schema"
    assert body["provider"]["require_parameters"] is True and body["provider"]["data_collection"] == "deny"


@respx.mock
async def test_deepseek_runs_without_thinking_and_keeps_its_sampling_parameters(gateway):
    gateway.routes["answer"] = type(gateway.routes["answer"])("deepseek/deepseek-v4.1-flash", "openai/gpt-4.1", 25,
                                                              12000)
    requests = []

    def respond(request):
        body = json.loads(request.read())
        requests.append(body)
        return httpx.Response(200, json=chat_completion_json('{"intent":"ok","confidence":1}'))

    respx.post(CHAT_URL).mock(side_effect=respond)
    await gateway.structured_completion("answer", "sys", "q", IntentOut)
    assert requests[0]["reasoning"] == {"enabled": False} and requests[0]["temperature"] == 0.0
    assert requests[0]["provider"]["quantizations"] == ["bf16", "fp16", "fp8"]


@respx.mock
async def test_a_schema_repair_is_counted_as_a_second_call_with_its_cache_reads(gateway):
    first = chat_completion_json('{"intent": 1}', prompt_tokens=2000)
    first["usage"]["prompt_tokens_details"] = {"cached_tokens": 0}
    repaired = chat_completion_json('{"intent":"ok","confidence":1}', prompt_tokens=2100)
    repaired["usage"]["prompt_tokens_details"] = {"cached_tokens": 1920}  # the resent prefix was a cache hit
    first["provider"], repaired["provider"] = "SlowHost", "FastHost"
    respx.post(CHAT_URL).mock(side_effect=[httpx.Response(200, json=first), httpx.Response(200, json=repaired)])
    trace = TraceContext()
    await gateway.structured_completion("intent", "sys", "q", IntentOut, trace=trace, node_name="classify_intent")
    usage = json.loads(next(e for e in trace.events if e.node_name == "llm_usage").output_excerpt)
    details = usage.pop("call_details")
    assert usage == {"node": "classify_intent", "calls": 2, "input_tokens": 4100, "cached_input_tokens": 1920}
    # Each HTTP call says who served it and how fast, so a slow step can be traced to its provider.
    assert [d["provider"] for d in details] == ["SlowHost", "FastHost"]
    assert all(d["output_tokens"] == 5 and d["duration_ms"] >= 0 for d in details)
    # ...and how its output text splits by field, so the field the output time goes to can be found.
    assert details[0]["output_chars"] == {"total": 13} and details[1]["output_chars"]["intent"] == 2


def test_field_chars_sums_string_leaves_by_field_name_at_every_depth():
    from app.infrastructure.llm.gateway import _field_chars

    out = '{"checks":[{"reason":"abc","facts":[{"quote":"12"}]},{"reason":"de"}],"answer":"xyz"}'
    assert _field_chars(out) == {"total": len(out), "reason": 5, "quote": 2, "answer": 3}
    assert _field_chars("not json") is None


def test_answer_and_checker_schemas_put_the_decision_before_the_content():
    from app.infrastructure.llm.gateway import response_format_for
    from app.modules.tax_qa.workflows.case_resolution import bound_case_answer, with_case_checks
    from app.modules.tax_qa.workflows.statement_answer import StatementAnswerResult
    from app.modules.tax_qa.workflows.unit_support import unit_support_schema

    def keys(schema):
        wire = response_format_for(schema)["json_schema"]["schema"]
        assert wire["required"] == list(wire["properties"])  # strict: all required, same order
        return list(wire["properties"])

    state = {"request_units": [], "context_chunks": []}
    assert keys(bound_case_answer(state))[:5] == ["case_assessments", "insufficient_context", "needs_clarification",
                                                  "missing_field", "statements"]
    assert keys(StatementAnswerResult)[:4] == ["insufficient_context", "needs_clarification", "missing_field",
                                               "statements"]
    assert keys(with_case_checks(unit_support_schema([], [], set()), state))[0] == "case_checks"
    assert keys(IntentOut) == list(IntentOut.model_fields)  # schemas without an order are untouched


def test_checker_verdicts_go_out_as_one_required_key_per_claim_and_come_back_as_the_list():
    # Live 28/10 the checker returned claim_evidence=[] in 4 of 5 turns; a required key per claim cannot be omitted.
    from app.infrastructure.llm.gateway import response_format_for
    from app.modules.tax_qa.workflows.unit_support import unit_support_schema

    schema = unit_support_schema([[1], [2, 3]], [], {"C1"})
    wire = response_format_for(schema)["json_schema"]["schema"]
    claims = wire["properties"]["claim_evidence"]
    assert claims["required"] == ["claim_1", "claim_2"] and claims["additionalProperties"] is False
    assert "item_id" not in wire["$defs"]["claim_evidence_body"]["properties"]
    assert wire["properties"]["caveat_evidence"]["type"] == "array"  # nothing to key: stays an (empty) list
    verdict = {"supported": True, "citation_indices": [1], "reason": ""}
    body = {"claim_evidence": {"claim_1": verdict, "claim_2": {**verdict, "citation_indices": [3]}},
            "caveat_evidence": [], "source_conflicts": [], "unresolved_conditions": [], "omitted_conditions": []}
    assert [v.item_id for v in schema.model_validate(body).claim_evidence] == [1, 2]
    with pytest.raises(ValueError, match="keys must be claim_<ID>"):
        schema.model_validate({**body, "claim_evidence": {"1": verdict, "claim_2": verdict}})
    with pytest.raises(ValueError, match=r"expected IDs \[1, 2\], got \[1\]"):
        schema.model_validate({**body, "claim_evidence": {"claim_1": verdict}})


def rate_limited() -> httpx.Response:
    # 13/11 chain run: flash-lite, served only by Google AI Studio on OpenRouter, answered this three times in a row
    return httpx.Response(429, json={"error": {"message": "Provider returned error", "code": 429, "metadata": {
        "raw": "google/gemini-2.5-flash-lite is temporarily rate-limited upstream."}}})


@respx.mock
async def test_a_rate_limited_primary_fails_over_at_once_instead_of_waiting_out_its_retries(gateway: LLMGateway):
    gateway.routes["conversation"] = type(gateway.routes["conversation"])("primary/model", "fallback/model", 5, 1000)
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.read())["model"]
        calls.append(model)
        if model == "primary/model":
            return rate_limited()
        return httpx.Response(200, json=chat_completion_json('{"intent": "x", "confidence": 1}', model=model))

    respx.post(CHAT_URL).mock(side_effect=handler)
    trace = TraceContext()
    result = await gateway.structured_completion("conversation", "s", "u", IntentOut, trace=trace)
    assert result.intent == "x"
    assert calls == ["primary/model", "fallback/model"]
    assert trace.events[0].used_fallback is True


@respx.mock
async def test_the_last_model_still_retries_a_rate_limit(gateway: LLMGateway):
    gateway.routes["conversation"] = type(gateway.routes["conversation"])("primary/model", "fallback/model", 5, 1000)
    calls: list[str] = []
    answers = iter([rate_limited(), httpx.Response(200, json=chat_completion_json('{"intent": "y", "confidence": 1}'))])

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.read())["model"]
        calls.append(model)
        return rate_limited() if model == "primary/model" else next(answers)

    respx.post(CHAT_URL).mock(side_effect=handler)
    result = await gateway.structured_completion("conversation", "s", "u", IntentOut)
    assert result.intent == "y"
    assert calls == ["primary/model", "fallback/model", "fallback/model"]  # nothing left to fail over to



# Native tool calling (spec 2026-11-18-agent-tools)
SEARCH_TOOL = {"type": "function", "function": {"name": "search_law", "description": "Tìm luật.", "parameters": {
    "type": "object", "additionalProperties": False, "required": ["query"],
    "properties": {"query": {"type": "string"}}}, "strict": True}}


def tool_call_json(*calls: tuple[str, str, str]) -> dict:
    body = chat_completion_json("")
    body["choices"][0]["message"] = {"role": "assistant", "content": None, "tool_calls": [
        {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}}
        for call_id, name, arguments in calls]}
    body["choices"][0]["finish_reason"] = "tool_calls"
    return body


@respx.mock
async def test_a_tool_turn_returns_the_calls_and_the_assistant_message_for_the_next_turn(gateway):
    route = respx.post(CHAT_URL).mock(return_value=httpx.Response(200, json=tool_call_json(
        ("call_1", "search_law", '{"query": "thuế suất nước khoáng"}'))))
    trace = TraceContext()
    messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "q"}]
    step = await gateway.tool_completion("answer", messages, [SEARCH_TOOL], IntentOut, trace=trace,
                                         node_name="agent_research")
    body = json.loads(route.calls[0].request.read())
    assert body["tools"] == [SEARCH_TOOL] and body["tool_choice"] == "auto"
    assert body["response_format"]["json_schema"]["name"] == "IntentOut"
    assert [(c.id, c.name, c.arguments) for c in step.calls] == [
        ("call_1", "search_law", '{"query": "thuế suất nước khoáng"}')]
    assert step.parsed is None and step.message["tool_calls"][0]["function"]["name"] == "search_law"
    assert "search_law" in trace.events[0].output_excerpt


@respx.mock
async def test_a_tool_turn_with_an_answer_parses_it_into_the_schema(gateway):
    respx.post(CHAT_URL).mock(return_value=httpx.Response(200, json=chat_completion_json(
        '{"intent": "tax_question", "confidence": 0.9}')))
    step = await gateway.tool_completion("answer", [{"role": "user", "content": "q"}], [SEARCH_TOOL], IntentOut)
    assert step.calls == [] and step.parsed.intent == "tax_question"


@respx.mock
async def test_with_tool_choice_none_a_tool_call_is_not_an_answer_and_is_repaired_without_tools_callable(gateway):
    route = respx.post(CHAT_URL).mock(side_effect=[
        httpx.Response(200, json=tool_call_json(("call_1", "search_law", "{}"))),
        httpx.Response(200, json=chat_completion_json('{"intent": "x", "confidence": 1}'))])
    step = await gateway.tool_completion("answer", [{"role": "user", "content": "q"}], [SEARCH_TOOL], IntentOut,
                                         tool_choice="none")
    assert step.parsed.intent == "x" and route.call_count == 2
    assert all(json.loads(c.request.read())["tool_choice"] == "none" for c in route.calls)


def sse(*chunks: dict) -> httpx.Response:
    """An OpenAI-style streamed completion: one `data:` line per chunk, then [DONE]."""
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return httpx.Response(200, content=body.encode(), headers={"Content-Type": "text/event-stream"})


def piece(text: str, model: str = "primary/model") -> dict:
    return {"id": "c1", "object": "chat.completion.chunk", "created": 0, "model": model,
            "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]}


def usage_chunk(model: str = "primary/model") -> dict:
    return {"id": "c1", "object": "chat.completion.chunk", "created": 0, "model": model, "choices": [],
            "usage": {"prompt_tokens": 40, "completion_tokens": 6, "total_tokens": 46, "cost": 0.00001}}


@respx.mock
async def test_stream_text_hands_each_piece_over_as_it_arrives_and_traces_the_usage(gateway: LLMGateway) -> None:
    gateway.routes["conversation"] = type(gateway.routes["conversation"])("primary/model", "fallback/model", 5, 500)
    route = respx.post(CHAT_URL).mock(return_value=sse(piece("Chào "), piece("anh"), piece("!"), usage_chunk()))
    seen: list[str] = []
    trace = TraceContext()
    text = await gateway.stream_text("conversation", "sys", "user", seen.append, trace=trace, node_name="reply")
    assert text == "Chào anh!" and seen == ["Chào ", "anh", "!"]
    body = json.loads(route.calls[0].request.read())
    assert body["stream"] is True and body["stream_options"] == {"include_usage": True}
    event = next(e for e in trace.events if e.node_name == "reply")
    assert event.output_tokens == 6 and event.estimated_cost == pytest.approx(0.00001)
    assert event.model_name == "primary/model"


@respx.mock
async def test_stream_text_moves_to_the_fallback_model_when_the_primary_fails_before_any_text(
    gateway: LLMGateway,
) -> None:
    gateway.routes["conversation"] = type(gateway.routes["conversation"])("primary/model", "fallback/model", 5, 500)
    respx.post(CHAT_URL).mock(side_effect=[httpx.Response(503, json={"error": {"message": "down"}}),
                                           sse(piece("Xin chào", "fallback/model"), usage_chunk("fallback/model"))])
    seen: list[str] = []
    assert await gateway.stream_text("conversation", "sys", "user", seen.append) == "Xin chào"
    assert seen == ["Xin chào"]


@respx.mock
async def test_stream_text_does_not_restart_on_another_model_once_text_was_shown(gateway: LLMGateway) -> None:
    gateway.routes["conversation"] = type(gateway.routes["conversation"])("primary/model", "fallback/model", 5, 500)
    broken = {**piece(""), "choices": [{"index": 0, "delta": {"content": ""}, "finish_reason": "error"}],
              "error": {"code": 502, "message": "provider dropped"}}
    route = respx.post(CHAT_URL).mock(return_value=sse(piece("Chào"), broken))
    seen: list[str] = []
    with pytest.raises(LLMUnavailableError):
        await gateway.stream_text("conversation", "sys", "user", seen.append)
    assert seen == ["Chào"] and route.call_count == 1


@respx.mock
async def test_stream_text_raises_when_every_model_fails(gateway: LLMGateway) -> None:
    gateway.routes["conversation"] = type(gateway.routes["conversation"])("primary/model", "fallback/model", 5, 500)
    respx.post(CHAT_URL).mock(return_value=httpx.Response(403, json={"error": {"message": "Key limit exceeded"}}))
    with pytest.raises(LLMUnavailableError):
        await gateway.stream_text("conversation", "sys", "user", lambda _: None)


@respx.mock
async def test_images_go_out_as_jpeg_data_urls_after_the_text_and_traces_keep_only_the_text(
    gateway: LLMGateway,
) -> None:
    route = respx.post(CHAT_URL).mock(
        return_value=httpx.Response(200, json=chat_completion_json('{"intent": "x", "confidence": 1}'))
    )
    trace = TraceContext(flow="product_import")
    await gateway.structured_completion("extract_products_image", "sys", "Trang 1/1", IntentOut, trace=trace,
                                        images=[b"\xff\xd8page"])

    body = json.loads(route.calls[0].request.read())
    assert body["model"] == gateway.routes["extract_products_image"].primary
    assert body["messages"][1]["content"] == [
        {"type": "text", "text": "Trang 1/1"},
        {"type": "image_url",
         "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8page").decode()}},
    ]
    # ai_traces không lưu base64 của ảnh (spec §10)
    assert trace.events[0].input_excerpt == "Trang 1/1"


def test_vision_route_reads_images_with_luna_and_falls_back_to_flash_lite() -> None:
    route = build_routes(Settings(_env_file=None))["extract_products_image"]
    # cả hai có "image" trong input_modalities của OpenRouter (kiểm 08/12/2026)
    assert route.primary == "openai/gpt-6-luna"
    assert route.fallback == "google/gemini-2.5-flash-lite"
    assert route.max_tokens


@pytest.mark.parametrize("task", ["intent", "rewrite", "clarify", "tag_document", "missing_info", "map_columns",
                                  "extract_products", "extract_products_image", "transcribe_file_image",
                                  "transcribe_legal_page"])
def test_no_step_moved_on_08_12_still_names_a_model_openrouter_removed(task) -> None:
    # gemini-2.5-flash answered 404 on 07/12; gpt-5-nano expires on 11/12 (MODEL_REPLACE_20261208)
    route = build_routes(Settings(_env_file=None))[task]
    assert route.primary == "openai/gpt-6-luna"
    assert route.fallback and not route.fallback.startswith("openai/")  # one vendor's outage cannot take both


def test_vision_fallback_has_its_own_setting_so_a_text_only_lite_model_does_not_break_image_reading() -> None:
    # MODEL_FALLBACK_LITE dùng cho 6 route chữ; đổi nó sang model chỉ đọc chữ thì đọc ảnh dự phòng lỗi 4xx
    routes = build_routes(Settings(_env_file=None, model_fallback_lite="deepseek/deepseek-v4.1-flash"))
    assert routes["extract_products_image"].fallback == "google/gemini-2.5-flash-lite"
    assert routes["extract_products"].fallback == "deepseek/deepseek-v4.1-flash"
    route = build_routes(Settings(_env_file=None, model_vision_fallback="openai/gpt-5-mini"))["extract_products_image"]
    assert route.fallback == "openai/gpt-5-mini"


def test_vision_route_waits_long_enough_for_a_100_row_photo_but_less_than_java() -> None:
    # đo 28/11: ảnh 60 dòng mất 20,5 s (5.001 token ra, ~82 token/dòng, ~244 token/s); 100 dòng (giới hạn) ≈ 35 s.
    # Hết giờ thì gateway chuyển model dự phòng; Java chờ AI tối đa 60 s
    route = build_routes(Settings(_env_file=None))["extract_products_image"]
    assert 36 <= route.timeout_seconds < 60
    assert route.max_tokens >= 100 * 82


@respx.mock
async def test_a_cancelled_schema_repair_still_traces_the_first_call_that_was_billed(gateway):
    # nhập sản phẩm hủy lượt đang chạy (quá 100 dòng, đoạn khác lỗi, hết hạn chót): lượt đầu đã xong, đã tính tiền
    repair_started = asyncio.Event()
    calls = 0

    async def provider(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(200, json=chat_completion_json('{"intent": 1}', prompt_tokens=2000))
        repair_started.set()
        await asyncio.sleep(30)

    respx.post(CHAT_URL).mock(side_effect=provider)
    trace = TraceContext(flow="product_import")
    task = asyncio.create_task(gateway.structured_completion("intent", "s", "u", IntentOut, trace=trace,
                                                             node_name="extract_products"))
    await asyncio.wait_for(repair_started.wait(), 5)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    node = [e for e in trace.events if e.node_name == "extract_products"]
    assert len(node) == 1 and node[0].input_tokens == 2000
    usage = json.loads(next(e for e in trace.events if e.node_name == "llm_usage").output_excerpt)
    assert usage["calls"] == 1
