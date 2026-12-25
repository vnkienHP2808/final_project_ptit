"""Model-generated dialogue, with a hand-back to grounded business workflows."""

import json
import re
import time

from pydantic import Field, model_validator

from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.domain.conversation_memory import (
    cancellation_answer,
    conversation_view,
    says_cancel,
    validated_cancellation,
)
from app.modules.tax_qa.domain.memory import address_instruction
from app.modules.tax_qa.domain.task_context import open_requests
from app.modules.tax_qa.workflows.nodes.common import format_history, response
from app.modules.tax_qa.workflows.schemas import ConversationResult
from app.modules.tax_qa.workflows.state import TaxQAState
from app.prompts.registry import render_prompt
from app.shared.errors import LLMError
from app.shared.progress import report_delta
from app.shared.tracing import TraceContext

CITATION_LABEL = re.compile(r"\s*\[C\d+\]", re.IGNORECASE)
UNAVAILABLE = "Hiện mình chưa thể tạo phản hồi do dịch vụ mô hình gặp sự cố. Bạn thử lại sau nhé."

CANCEL_INSTRUCTIONS = """
OPEN_REQUESTS là các yêu cầu nghiệp vụ USER chưa được trả lời. Chỉ khi câu mới nói rõ bỏ/không cần
một yêu cầu đó nữa (thôi bỏ qua, không cần nữa, huỷ câu đó) thì route=reply, ghi cancelled_turn_ids
(turn_id trong OPEN_REQUESTS) và cancel_quote là cụm nguyên văn của câu mới; hệ thống tự viết lời xác
nhận. Cảm ơn, chào hay đổi chủ đề không phải huỷ: để cancelled_turn_ids=[] và cancel_quote rỗng.
"""


def cancellable_schema(state: dict):
    """Only offered while a request is open, so ordinary dialogue keeps its plain schema."""
    class CancellableConversation(ConversationResult):
        cancelled_turn_ids: list[str] = Field(default_factory=list, max_length=8)
        cancel_quote: str = Field(default="", max_length=300)

        @model_validator(mode="after")
        def valid_cancel(self):
            if self.cancelled_turn_ids and self.route != "reply":
                raise ValueError("A cancel is a reply; a business question is not a cancel")
            if self.cancelled_turn_ids and self.answer.strip() and not says_cancel(self.cancel_quote):
                self.cancelled_turn_ids, self.cancel_quote = [], ""  # the reply it wrote is the answer
            validated_cancellation(state, {"mode": "cancel" if self.cancelled_turn_ids else "new_topic",
                                           "related_turn_ids": [], "cancelled_turn_ids": self.cancelled_turn_ids,
                                           "cancel_quote": self.cancel_quote})
            return self
    return CancellableConversation


def screenable(state: dict) -> bool:
    """Only a message with nothing pending may skip the router: a short reply to a question the assistant asked, a
    product picker or an open request belongs to that business turn, however much it looks like small talk."""
    if state.get("selected_products") or state.get("product_candidates"):
        return False
    if state.get("attached_files"):  # a question about an attached file is never small talk (spec §4.1)
        return False
    last = next((m for m in reversed(state.get("history", [])) if m.get("role") in {"assistant", "expert"}), {})
    picker = ((last.get("conversation_state") or {}).get("product_resolution") or {}).get("status") == "ambiguous"
    if last.get("clarification") or picker:
        return False
    return not open_requests(conversation_view(state)["requests"])


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    versions = deps.prompts or PromptVersions()

    async def screen_conversation(state: TaxQAState) -> dict:
        if not screenable(state):
            return {}
        started = time.perf_counter()
        try:
            result = await deps.conversation_screen.screen(state["question"])
        except Exception as exc:  # noqa: BLE001 - the router decides as before
            if trace is not None:
                trace.record("conversation_screen", started, output_excerpt=f"failed: {type(exc).__name__}")
            return {}
        if trace is not None:
            trace.record("conversation_screen", started, output_excerpt=json.dumps(result))
        if not result["dialogue_only"]:
            return {"conversation_screen": result}
        return {"conversation_screen": result, "intent": "conversation", "tax_type": None, "source_type": "legal"}

    async def stream_reply(state: TaxQAState) -> dict:
        """Plan 2026-11-20-conversation-streaming: the screen already decided this is dialogue, so the model writes
        the reply as plain text and each piece goes to the reader as it arrives, as chat products do."""
        system, user = render_prompt(
            "conversation_reply",
            versions.conversation_reply,
            history=format_history(state.get("history", []), deps.settings.history_max_turns),
            question=state["question"],
            address=address_instruction((state.get("user_memory") or {}).get("address")),
        )
        try:
            text = await deps.gateway.stream_text(
                "conversation", system, user, report_delta, trace=trace, node_name="generate_conversation",
                prompt_version=versions.conversation_reply)
        except LLMError:
            return {"response": response(state, answer=UNAVAILABLE, status="error",
                                         error_code="conversation_unavailable")}
        # The prompt forbids citation labels; one that slips through never reaches the saved reply.
        answer = CITATION_LABEL.sub("", text).strip()
        return {
            "response": response(
                state,
                answer=answer,
                intent="conversation",
                confidence=1.0,
                citation_check={"mode": "conversation", "generated": True, "grounding": "assistant_capabilities",
                                "streamed": True},
            )
        }

    async def generate_conversation(state: TaxQAState) -> dict:
        requests = conversation_view(state)["requests"]
        pending = open_requests(requests)
        screened = (state.get("conversation_screen") or {}).get("dialogue_only")
        if screened and not pending and deps.settings.tax_qa_conversation_stream_enabled:
            return await stream_reply(state)
        system, user = render_prompt(
            "conversation",
            versions.conversation,
            history=format_history(state.get("history", []), deps.settings.history_max_turns),
            question=state["question"],
        )
        schema = ConversationResult
        if pending:
            questions = {r["turn_id"]: r["question"] for r in requests}
            system += CANCEL_INSTRUCTIONS
            user += "\nOPEN_REQUESTS:\n" + json.dumps(
                [{"turn_id": e["turn_id"], "question": questions.get(e["turn_id"], "")[:300]} for e in pending],
                ensure_ascii=False)
            schema = cancellable_schema(state)
        try:
            result: ConversationResult = await deps.gateway.structured_completion(
                "conversation",
                system,
                user,
                schema,
                trace=trace,
                node_name="generate_conversation",
                prompt_version=versions.conversation,
            )
        except LLMError:
            return {
                "response": response(
                    state,
                    answer=UNAVAILABLE,
                    status="error",
                    error_code="conversation_unavailable",
                )
            }
        if cancelled := getattr(result, "cancelled_turn_ids", []):
            ids = list(dict.fromkeys(cancelled))
            return {
                "conversation_resolution": {"mode": "cancel", "related_turn_ids": ids, "cancelled_turn_ids": ids},
                "response": response(state, answer=cancellation_answer(state, ids), intent="conversation",
                                     confidence=1.0, citation_check={"mode": "cancel", "cancelled_turn_ids": ids}),
            }
        if result.route != "reply":
            return {
                "intent": result.route,
                "tax_type": result.tax_type if result.route in {"tax_question", "accounting_question"} else None,
                "source_type": "user_guide" if result.route == "system_action" else "legal",
            }
        return {
            "response": response(
                state,
                answer=result.answer.strip(),
                intent="conversation",
                confidence=1.0,
                citation_check={"mode": "conversation", "generated": True, "grounding": "assistant_capabilities"},
            )
        }

    nodes = {"generate_conversation": generate_conversation}
    if deps.settings.tax_qa_conversation_fast_path_enabled and deps.conversation_screen is not None:
        nodes["screen_conversation"] = screen_conversation
    return nodes
