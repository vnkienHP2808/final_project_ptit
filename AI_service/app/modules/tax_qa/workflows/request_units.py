"""Versioned, source-attributed units for retrieval and final-answer coverage."""

from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model, model_validator

from app.modules.tax_qa.domain.conversation_memory import DEPENDENT, conversation_view, resolve_conversation
from app.modules.tax_qa.domain.query import focused_request, is_clarification_reply
from app.modules.tax_qa.domain.task_context import owed_request_turn_ids
from app.modules.tax_qa.workflows.conversation_rewrite import ConversationPlan, FactProposal
from app.modules.tax_qa.workflows.schemas import ReferencedRewriteResult, TaxType


class RequestUnit(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source_id: int = Field(description="ID nguyên trong UNIT_SOURCES; không dùng ID của REQUEST_SOURCES")
    query: str = Field(min_length=5, max_length=600)
    fallback_query: str = Field(min_length=5, max_length=600)
    keywords: list[str] = Field(default_factory=list, max_length=4,
        description="Cụm pháp lý ngắn để tìm đúng đối tượng/điều kiện; không chép cả câu hỏi.")
    tax_type: TaxType | None


class UnitRewriteResult(ReferencedRewriteResult):
    provider_compact_schema: ClassVar[bool] = True
    conversation: ConversationPlan
    units: list[RequestUnit] = Field(min_length=1, max_length=4, description=
        "Tối đa 4 việc độc lập thực sự được hỏi, chọn source_id từ UNIT_SOURCES; mỗi việc có query "
        "đầy đủ ngữ cảnh và fallback_query. Hóa đơn và kê khai là hai source_id khác nhau.")


class CaseRequestUnit(RequestUnit):
    application_intent: Literal["general_rule", "apply_to_case"] = Field(description=
        "general_rule: hỏi quy định/công thức chung; apply_to_case: xác định mức/nghĩa vụ/số tiền "
        "cho sản phẩm hoặc trường hợp cụ thể, kể cả khi câu mới chỉ là lời nối tiếp.")


def unit_sources(state: dict) -> list[dict]:
    requests = [{"turn_id": state["current_turn_id"], "question": state["question"]},
                *conversation_view(state)["requests"]]
    sources, seen = [], set()
    for request in requests:
        question = request["question"]
        if question in seen:
            continue  # Retried identical requests do not create duplicate work.
        seen.add(question)
        for part in focused_request({"question": question}, segment=True)["sources"]:
            sources.append({"source_id": len(sources) + 1, "source_turn_id": request["turn_id"],
                            "request_quote": part["text"][:240]})
    return sources


def same_request(state: dict, turn_ids: set[str]) -> set[str]:
    """Turns that asked the same question are one request: `unit_sources` keeps only the first copy of a
    re-sent question, so a later copy must not count as different work (live 28/10)."""
    questions = {r["turn_id"]: r["question"] for r in conversation_view(state)["requests"]}
    asked = {questions[t] for t in turn_ids if t in questions}
    return turn_ids | {t for t, q in questions.items() if q in asked}


def bound_unit_schema(state: dict, *, case_resolution: bool = False, normalize_search_metadata: bool = False,
                      legal_query: bool = False):
    from app.modules.tax_qa.workflows.rewrite_normalization import optimized_rewrite_base
    sources = {s["source_id"]: s for s in unit_sources(state)}
    unit_fields: dict = {"source_id": (Literal[tuple(sources)], Field())}
    if legal_query:  # domain/legal_query.py: the search text in the statutes' words, apart from `query`
        unit_fields["legal_query"] = (str, Field(min_length=5, max_length=600))
    selected_type = create_model("SelectedUnit", __base__=CaseRequestUnit if case_resolution else RequestUnit,
                                 **unit_fields)
    rewrite_base = UnitRewriteResult
    if normalize_search_metadata:
        # Preserve every justified fact instead of spending another completion
        # compressing nine real conditions into an arbitrary eight-item budget.
        conversation_type = create_model("BoundedRichConversation", __base__=ConversationPlan,
                                         facts=(list[FactProposal], Field(max_length=12)))
        richer = create_model("RichUnitRewrite", __base__=UnitRewriteResult,
                              conversation=(conversation_type, Field()))
        rewrite_base = optimized_rewrite_base(richer)
    base = create_model("SourcedUnitRewrite", __base__=rewrite_base,
                        units=(list[selected_type], Field(min_length=1, max_length=4)))

    class BoundUnitRewrite(base):
        @model_validator(mode="after")
        def valid_units(self):
            if self.conversation.mode in DEPENDENT and not conversation_view(state)["requests"]:
                # Nothing earlier to continue: the session's first request is a new topic, whatever it is called
                # (live 22/11: "Hồ sơ thuế đang ghi sai…" read as a correction failed every repair and errored).
                self.conversation.mode, self.conversation.related_turn_ids = "new_topic", []
            chosen = [sources[u.source_id] for u in self.units]
            # One clause may carry one unit per entity ("Cả 3 sản phẩm … bao nhiêu?", 11/11); only the same clause
            # with the same query is the same requested work.
            work = {(u.source_id, " ".join(u.query.lower().split())) for u in self.units}
            if len(work) != len(self.units):
                raise ValueError("Select distinct UNIT_SOURCES IDs or distinct queries; do not duplicate the same "
                                 "requested work")
            if self.conversation.mode == "summary":
                related = list(dict.fromkeys(s["source_turn_id"] for s in chosen
                                             if s["source_turn_id"] != state["current_turn_id"]))
                if not related:
                    raise ValueError("Summary units must name concrete work from earlier USER turns, "
                                     "not quote only the generic current request to summarize")
                self.conversation.related_turn_ids = related
            elif self.conversation.mode == "clarification" and is_clarification_reply(state):
                decision = resolve_conversation(state, self.conversation.model_dump())
                roots = set(decision["task"]["root_turn_ids"])
                goals = same_request(state, set(decision["task"].get("pending_request_turn_ids") or roots))
                permitted = {state["current_turn_id"], *self.conversation.related_turn_ids, *roots, *goals}
                if any(s["source_turn_id"] not in permitted for s in chosen):
                    raise ValueError("Clarification units must refer to the current or explicitly related USER turns")
                if goals and not any(s["source_turn_id"] in goals for s in chosen):
                    raise ValueError("Clarification units must retain the original pending task, not only a slot reply")
                if case_resolution:
                    prior_units = [u for r in conversation_view(state)["requests"] for u in r.get("request_units", [])]
                    for unit, source in zip(self.units, chosen, strict=True):
                        previous = [u for u in prior_units if u.get("source_turn_id") == source["source_turn_id"]
                                    and u.get("request_quote") == source["request_quote"]]
                        if any(u.get("application_intent") and u["application_intent"] != unit.application_intent
                               for u in previous):
                            raise ValueError("A slot reply must preserve the original request's application intent")
            elif any(s["source_turn_id"] != state["current_turn_id"] for s in chosen):
                # Work from an earlier turn is reusable only while it is still owed an answer (a failed turn does
                # not close it); otherwise a follow-up states its own work and history goes in the query.
                owed = (same_request(state, set(owed_request_turn_ids(conversation_view(state)["requests"],
                                                                      set(self.conversation.related_turn_ids))))
                        if self.conversation.mode in {"clarification", "follow_up", "correction"} else set())
                owed -= set(self.conversation.cancelled_turn_ids)
                if any(s["source_turn_id"] not in {state["current_turn_id"], *owed} for s in chosen):
                    raise ValueError("New/follow-up work must select current user clauses; only a related request "
                                     "that has not been answered yet may be continued; use history in the query")
            resolve_conversation(state, self.conversation.model_dump())
            return self
    return BoundUnitRewrite


def resolved_units(result: UnitRewriteResult, state: dict) -> list[dict]:
    sources = {s["source_id"]: s for s in unit_sources(state)}
    return [{"unit_id": f"U{i}", **u.model_dump(), **sources[u.source_id]}
            for i, u in enumerate(result.units, 1)]
