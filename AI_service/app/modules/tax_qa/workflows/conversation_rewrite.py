"""Conversation resolution shares the existing rewrite call and provider repair budget."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.tax_qa.domain.conversation_memory import conversation_view, resolve_conversation
from app.modules.tax_qa.workflows.schemas import ReferencedRewriteResult, TaxType


class FactProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    field: Literal["revenue", "taxable_income", "cost", "other_income", "exempt_income", "loss_carried", "profit",
                   "vat_input_other", "vat_carried", "pit_other", "employer_insurance",
                   "related_party", "business_type", "tax_method", "industry", "location", "unit_accounting",
                   "product_form", "product_composition", "purpose", "other"]
    quote: str = Field(min_length=1, max_length=500)
    source_turn_id: str
    period: str = Field(max_length=100)
    assertion: Literal["reported", "hypothetical"]
    replaces_fact_ids: list[str] = Field(max_length=8)


class ConversationPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    mode: Literal["new_topic", "follow_up", "clarification", "correction", "summary", "ambiguous", "cancel"]
    related_turn_ids: list[str] = Field(max_length=8)
    fact_ids: list[str] = Field(max_length=24)
    facts: list[FactProposal] = Field(max_length=8)
    tax_type: TaxType | None
    inherit_date_from: str | None
    cancelled_turn_ids: list[str] = Field(default_factory=list, max_length=8, description=
        "turn_id trong open_requests mà câu hiện tại nói rõ là bỏ/không cần nữa; [] nếu không huỷ")
    cancel_quote: str = Field(default="", max_length=300, description=
        "Cụm nguyên văn của câu hiện tại thể hiện việc huỷ; rỗng khi không huỷ")


class ConversationRewriteResult(ReferencedRewriteResult):
    conversation: ConversationPlan
    request_parts: list[str] = Field(min_length=1, max_length=8, description=
        "Từng vế cần trả lời, trích cụm ngắn nguyên văn câu hỏi hiện tại. Tách các chủ đề trong câu ghép: "
        "'hóa đơn và kê khai thuế' phải thành ['hóa đơn', 'kê khai thuế'], không gộp thành một phần.")


def bound_conversation_schema(state: dict) -> type[ConversationRewriteResult]:
    class BoundConversationRewrite(ConversationRewriteResult):
        @model_validator(mode="after")
        def valid_provenance(self):
            resolve_conversation(state, self.conversation.model_dump())
            texts = [state["question"]]
            if self.conversation.mode == "summary":
                related = [r["question"] for r in conversation_view(state)["requests"]
                           if r["turn_id"] in self.conversation.related_turn_ids]
                texts.extend(related)
                if any(not any(p.strip() and p in text for p in self.request_parts) for text in related):
                    raise ValueError("For summary, request_parts must name work from each selected user turn; "
                                     "quote those turns, not only a generic request to summarize")
            if len(set(self.request_parts)) != len(self.request_parts) or any(
                not p.strip() or not any(p in text for text in texts) for p in self.request_parts
            ):
                raise ValueError("request_parts must quote the current question, or selected user turns for summary")
            return self

    return BoundConversationRewrite
