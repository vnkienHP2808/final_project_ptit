"""Plan 2026-11-13-conversation-fast-path: clear dialogue skips the router; everything else is routed as before."""

import json
from dataclasses import replace

import pytest

from app.config import Settings
from app.infrastructure.llm.gateway import build_routes
from app.modules.tax_qa.application.conversation_screen import EXAMPLES, ConversationScreen, load_examples
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.schemas import ConversationResult
from app.prompts.registry import render_prompt
from app.shared.errors import LLMUnavailableError
from app.shared.progress import listening
from app.shared.tracing import TraceContext
from tests.unit.test_conversation import conversation_deps
from tests.unit.test_tax_qa_graph import request

EXAMPLES_FOR_TEST = {"version": "test", "conversation": ["xin chào", "cảm ơn"], "business": ["thuế gtgt", "5 tỷ"]}
# Two-dimensional stand-ins: x = dialogue, y = business. Unknown text is ambiguous.
VECTORS = {"xin chào": [1.0, 0.0], "cảm ơn": [0.98, 0.2], "thuế gtgt": [0.0, 1.0], "5 tỷ": [0.2, 0.98],
           "Hello": [0.99, 0.1], "chào em, thuế gtgt bánh?": [0.7, 0.7]}


class FakeEmbedder:
    def __init__(self, fail=False):
        self.fail, self.queries, self.batches = fail, [], 0

    async def embed_query(self, text):
        if self.fail:
            raise RuntimeError("embedding down")
        self.queries.append(text)
        return VECTORS.get(text, [0.6, 0.6])

    async def embed_batch(self, texts):
        self.batches += 1
        return [VECTORS[t] for t in texts]


def screened_deps(*, jev=False, intent="conversation", fail=False, enabled=True, result=None):
    dependency, gateway, retrieval, provider = conversation_deps(jev=jev, intent=intent, result=result)
    settings = dependency.settings.model_copy(update={"tax_qa_conversation_fast_path_enabled": enabled})
    embedder = FakeEmbedder(fail=fail)
    screen = ConversationScreen(embedder, settings, EXAMPLES_FOR_TEST)
    return replace(dependency, settings=settings, conversation_screen=screen), gateway, retrieval, provider, embedder


def test_dialogue_route_uses_its_own_model_settings():
    settings = Settings(model_conversation="google/gemini-2.5-flash-lite", model_conversation_fallback="openai/x")
    route = build_routes(settings)["conversation"]
    assert route.primary == "google/gemini-2.5-flash-lite" and route.fallback == "openai/x"
    assert build_routes(settings)["answer"].primary == settings.model_answer


def test_shipped_examples_have_both_labels_and_no_overlap_with_the_routing_eval_set():
    examples = load_examples()
    assert examples["conversation"] and examples["business"]
    eval_set = json.loads((EXAMPLES.parents[2] / "tests/eval/conversation_routing.v1.json").read_text("utf-8"))
    questions = {c["question"].casefold() for c in eval_set["cases"]}
    assert not questions & {e.casefold() for e in examples["conversation"] + examples["business"]}


@pytest.mark.parametrize("jev", [False, True])
async def test_clear_dialogue_skips_the_router_and_is_still_generated(jev):
    dependency, gateway, retrieval, provider, embedder = screened_deps(jev=jev)
    trace = TraceContext()
    result = await run_tax_qa(request("Hello"), dependency, trace)
    assert result["intent"] == "conversation" and result["answer"] == "Phản hồi do model kiểm thử tạo."
    assert [c["task"] for c in gateway.calls] == ["conversation"]
    assert provider.calls == [] and retrieval.search_calls == []
    screen = next(e for e in trace.events if e.node_name == "conversation_screen")
    assert json.loads(screen.output_excerpt)["dialogue_only"] is True


@pytest.mark.parametrize("jev", [False, True])
async def test_mixed_or_unclear_message_goes_to_the_router(jev):
    dependency, gateway, retrieval, provider, _ = screened_deps(jev=jev, intent="tax_question")
    result = await run_tax_qa(request("chào em, thuế gtgt bánh?"), dependency)
    assert result["intent"] == "tax_question" and retrieval.search_calls
    assert ("intent" in [c["task"] for c in gateway.calls]) is not jev and len(provider.calls) >= (1 if jev else 0)


async def test_dialogue_model_still_hands_a_misrouted_request_back():
    dependency, gateway, retrieval, _, _ = screened_deps(
        result=ConversationResult(route="tax_question", tax_type="VAT", answer="draft"))
    result = await run_tax_qa(request("Hello"), dependency)
    assert result["intent"] == "tax_question" and retrieval.search_calls and "draft" not in result["answer"]


@pytest.mark.parametrize("history", [
    [{"role": "user", "content": "Tính thuế TNDN"},
     {"role": "assistant", "content": "Cần doanh thu.", "clarification": "Doanh thu năm bao nhiêu?"}],
    [{"role": "user", "content": "thuế nước Lavie"},
     {"role": "assistant", "content": "Chọn sản phẩm.", "conversation_state": {
         "product_resolution": {"status": "ambiguous", "candidates": [{"id": 1}]}}}],
])
async def test_a_reply_to_a_pending_question_is_never_screened(history):
    dependency, gateway, _, _, embedder = screened_deps()
    req = request("Hello")
    req["history"] = history
    await run_tax_qa(req, dependency)
    assert embedder.queries == [] and gateway.calls[0]["task"] == "intent"


async def test_a_turn_with_selected_products_is_never_screened():
    dependency, gateway, _, _, embedder = screened_deps(intent="tax_question")
    req = request("Hello")
    req["selected_products"] = [{"id": 9, "name": "Nước khoáng", "tax_category": None}]
    await run_tax_qa(req, dependency)
    assert embedder.queries == [] and gateway.calls[0]["task"] == "intent"


async def test_screen_failure_falls_back_to_the_router():
    dependency, gateway, _, _, _ = screened_deps(fail=True)
    trace = TraceContext()
    result = await run_tax_qa(request("Hello"), dependency, trace)
    assert result["intent"] == "conversation"
    assert [c["task"] for c in gateway.calls] == ["intent", "conversation"]
    assert any(e.node_name == "conversation_screen" and "failed" in e.output_excerpt for e in trace.events)


async def test_flag_off_keeps_the_graph_as_before():
    dependency, gateway, _, _, embedder = screened_deps(enabled=False)
    await run_tax_qa(request("Hello"), dependency)
    assert embedder.queries == [] and [c["task"] for c in gateway.calls] == ["intent", "conversation"]


async def test_examples_are_embedded_once():
    screen = ConversationScreen(FakeEmbedder(), Settings(), EXAMPLES_FOR_TEST)
    first, second = await screen.screen("Hello"), await screen.screen("5 tỷ")
    assert screen.embedder.batches == 2  # one batch per label, on the first call only
    assert first["dialogue_only"] and not second["dialogue_only"]


# plan 2026-11-20-conversation-streaming: clear dialogue streams plain text to the reader as the model writes it.

def streaming_deps(**kwargs):
    dependency, gateway, retrieval, provider, embedder = screened_deps(**kwargs)
    settings = dependency.settings.model_copy(update={"tax_qa_conversation_stream_enabled": True})
    return replace(dependency, settings=settings), gateway, retrieval, provider


async def test_clear_dialogue_streams_its_reply_piece_by_piece():
    dependency, gateway, retrieval, provider = streaming_deps()
    seen = []
    with listening(lambda kind, data: seen.append((kind, data))):
        result = await run_tax_qa(request("Hello"), dependency, TraceContext())
    assert [d["text"] for k, d in seen if k == "delta"] == ["Chào ", "anh!"]
    assert result["answer"] == "Chào anh!" and result["intent"] == "conversation" and result["status"] == "answered"
    assert result["citation_check"]["streamed"] is True
    assert [(c["task"], c["schema"]) for c in gateway.calls] == [("conversation", "stream")]
    assert "không JSON" in gateway.calls[0]["system"]
    assert retrieval.search_calls == [] and provider.calls == []


async def test_a_streamed_reply_without_a_listener_is_the_same_answer():
    dependency, gateway, _, _ = streaming_deps()
    result = await run_tax_qa(request("Hello"), dependency)
    assert result["answer"] == "Chào anh!"


async def test_a_mixed_message_is_still_routed_not_streamed():
    dependency, gateway, retrieval, _ = streaming_deps(intent="tax_question")
    result = await run_tax_qa(request("chào em, thuế gtgt bánh?"), dependency)
    assert result["intent"] == "tax_question" and retrieval.search_calls
    assert all(c["schema"] != "stream" for c in gateway.calls)


async def test_streaming_off_keeps_the_routed_json_reply():
    dependency, gateway, _, _, _ = screened_deps()
    result = await run_tax_qa(request("Hello"), dependency)
    assert result["answer"] == "Phản hồi do model kiểm thử tạo."
    assert [c["schema"] for c in gateway.calls] == ["ConversationResult"]


@pytest.mark.parametrize("pieces", [LLMUnavailableError("down"), ["Chào ", LLMUnavailableError("cut")]])
async def test_a_failed_stream_ends_the_turn_with_the_usual_error_reply(pieces):
    dependency, gateway, _, _ = streaming_deps()
    gateway.set("conversation_stream", pieces)
    result = await run_tax_qa(request("Hello"), dependency)
    assert result["status"] == "error" and result["error_code"] == "conversation_unavailable"


async def test_citation_labels_never_reach_the_saved_reply():
    dependency, gateway, _, _ = streaming_deps()
    gateway.set("conversation_stream", ["Chào anh [C1]", "!"])
    result = await run_tax_qa(request("Hello"), dependency)
    assert result["answer"] == "Chào anh!"


def test_the_reply_prompt_asks_for_plain_text_and_keeps_the_guardrails():
    system, user = render_prompt("conversation_reply", "v1", history="", question="Hello")
    assert "không JSON" in system and "[C1]" in system and "Hello" in user


async def test_a_streamed_reply_is_written_in_the_remembered_address():
    """Live 22/11: the reply prompt never saw the remembered address, so code prefixed "Tao trả lời mày nhé." after
    the text had been shown (stored != streamed). The model now writes in that address from the first token."""
    dependency, gateway, _, _ = streaming_deps()
    asked = {**request("Hello"), "user_memory": {"address": {"user": "mày", "self": "tao"}}}
    await run_tax_qa(asked, dependency)
    system = gateway.calls[0]["system"] + gateway.calls[0]["user"]
    assert "mày" in system and "tao" in system


def test_reply_prompt_v2_names_the_address_and_keeps_the_guardrails():
    system, user = render_prompt("conversation_reply", "v2", history="", question="Hello",
                                 address="Gọi người dùng là «mày», tự xưng là «tao».")
    assert "không JSON" in system and "[C1]" in system and "Hello" in user and "«mày»" in system + user
