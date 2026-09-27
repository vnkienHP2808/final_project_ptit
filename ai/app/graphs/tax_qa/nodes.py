"""Nodes of the tax Q&A graph (spec mục 4.3.3).

Nodes are built as closures over their dependencies so every one can be tested with fakes. They are
side-effect free apart from LLM/DB reads; persistence happens at the workflow boundary (app.services.chat).
"""

import re
from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.graphs.tax_qa.schemas import AnswerResult, ClarificationResult, IntentResult, RewriteResult
from app.graphs.tax_qa.state import TaxQAState
from app.prompts.registry import render_prompt
from app.services.ingestion.pipeline import guess_tax_types
from app.services.llm_gateway import LLMError
from app.tracing import TraceContext

PROMPT_VERSION = "v1"
RISK_KEYWORDS = (
    "ưu đãi",
    "miễn thuế",
    "miễn, giảm",
    "miễn giảm",
    "giảm thuế",
    "hoàn thuế",
    "xử phạt",
    "phạt",
    "truy thu",
)
SYSTEM_ACTION_HINTS = ("làm sao", "làm thế nào", "cách ", "thao tác", "trên phần mềm", "trên hệ thống", "ở đâu")
TAX_HINTS = ("thuế", "hóa đơn", "hoá đơn", "vat", "gtgt", "kê khai", "khấu trừ")
ACCOUNTING_HINTS = ("hạch toán", "tài khoản", "bút toán", "sổ sách", "báo cáo tài chính", "kế toán")

OUT_OF_SCOPE_ANSWER = (
    "Xin lỗi, tôi chỉ hỗ trợ các câu hỏi về thuế, kế toán và cách sử dụng phần mềm quản lý doanh nghiệp."
)
NO_BASIS_ANSWER = "Chưa tìm thấy căn cứ pháp lý đủ liên quan trong kho văn bản để trả lời câu hỏi này."
NO_GUIDE_ANSWER = "Chưa tìm thấy hướng dẫn thao tác phù hợp trong tài liệu hướng dẫn sử dụng."
DEFAULT_CLARIFICATION = "Bạn có thể nêu rõ loại thuế, mặt hàng hoặc văn bản pháp luật cần tra cứu không?"
GENERATION_FAILED_ANSWER = "Hiện không thể tạo câu trả lời do dịch vụ mô hình ngôn ngữ gặp sự cố. Vui lòng thử lại sau."
UNVERIFIED_CAVEAT = "Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng."
INSUFFICIENT_CONFIDENCE_CAP = 0.3
RETRIEVAL_FAILED_ANSWER = "Hiện không thể tra cứu kho văn bản do dịch vụ truy xuất gặp sự cố. Vui lòng thử lại sau."
LABEL_REF = re.compile(r"\s*\[(C\d+)\]")


class Gateway(Protocol):
    async def structured_completion(self, task: str, system: str, user: str, schema: type, **kwargs) -> Any: ...


class Retrieval(Protocol):
    async def hybrid_search(self, query, keywords, tax_types=None, on_date=None, source_type="legal", top_k=None): ...
    async def rerank(self, query, candidates, top_k=None): ...
    async def expand_context(self, chunks, max_tokens=None): ...


@dataclass
class TaxQADeps:
    gateway: Gateway
    retrieval: Retrieval
    settings: Settings


# --------------------------------------------------------------------------- formatting helpers


def format_history(history: list[dict[str, str]], turns: int) -> str:
    recent = history[-turns * 2 :] if turns > 0 else []
    if not recent:
        return "(không có)"
    names = {"user": "Người dùng", "assistant": "Trợ lý", "expert": "Chuyên gia"}
    return "\n".join(f"{names.get(m.get('role', ''), 'Khác')}: {m.get('content', '')}" for m in recent)


def format_company(context: dict[str, str | None] | None) -> str:
    context = context or {}
    labels = {"business_type": "Loại hình", "tax_method": "Phương pháp tính thuế", "industry": "Ngành nghề"}
    parts = [f"{label}: {context[key]}" for key, label in labels.items() if context.get(key)]
    return "; ".join(parts) or "(không có)"


def format_context(chunks: list[dict[str, Any]]) -> str:
    blocks = [
        f"[{c['label']}] {c['document_number']} — {c['structure_path']} ({c['document_title']})\n{c['content']}"
        for c in chunks
    ]
    return "\n\n".join(blocks)


def heuristic_intent(question: str) -> tuple[str, str | None]:
    lowered = question.lower()
    if any(h in lowered for h in SYSTEM_ACTION_HINTS) and not any(h in lowered for h in ("được không", "bao nhiêu")):
        return "system_action", None
    if any(h in lowered for h in ACCOUNTING_HINTS) and not any(h in lowered for h in TAX_HINTS):
        return "accounting_question", None
    tax_types = guess_tax_types(lowered)
    return "tax_question", tax_types[0] if len(tax_types) == 1 else "OTHER"


def is_risky(question: str) -> bool:
    lowered = question.lower()
    return any(keyword in lowered for keyword in RISK_KEYWORDS)


def resolve_citations(answer: dict[str, Any], context_chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_label = {c["label"]: c for c in context_chunks}
    resolved, seen = [], set()
    for citation in answer.get("citations", []):
        chunk = by_label.get(citation.get("label"))
        if chunk is None or citation["label"] in seen:
            continue
        seen.add(citation["label"])
        resolved.append(
            {
                "chunk_id": chunk["chunk_id"],
                "document_number": chunk["document_number"],
                "structure_path": chunk["structure_path"],
                "quote": citation.get("quote", ""),
                "label": citation["label"],
            }
        )
    return resolved


def response(state: TaxQAState, **fields: Any) -> dict[str, Any]:
    payload = {
        "answer": "",
        "citations": [],
        "confidence": 0.0,
        "needs_expert": False,
        "clarification": None,
        "caveats": [],
        "intent": state.get("intent", "tax_question"),
        "trace_id": state.get("trace_id", ""),
    }
    payload.update(fields)
    return payload


# --------------------------------------------------------------------------- nodes


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict[str, Any]:
    gateway, retrieval, settings = deps.gateway, deps.retrieval, deps.settings

    async def classify_intent(state: TaxQAState) -> dict[str, Any]:
        system, user = render_prompt(
            "intent_classify",
            PROMPT_VERSION,
            history=format_history(state.get("history", []), 1),
            question=state["question"],
        )
        try:
            result: IntentResult = await gateway.structured_completion(
                "intent",
                system,
                user,
                IntentResult,
                trace=trace,
                node_name="classify_intent",
                prompt_version=PROMPT_VERSION,
            )
            intent, tax_type = result.intent, result.tax_type
        except LLMError:
            intent, tax_type = heuristic_intent(state["question"])
        return {
            "intent": intent,
            "tax_type": tax_type if intent == "tax_question" else None,
            "source_type": "user_guide" if intent == "system_action" else "legal",
        }

    async def out_of_scope(state: TaxQAState) -> dict[str, Any]:
        return {"response": response(state, answer=OUT_OF_SCOPE_ANSWER, confidence=1.0)}

    async def rewrite_query(state: TaxQAState) -> dict[str, Any]:
        system, user = render_prompt(
            "query_rewrite",
            PROMPT_VERSION,
            company_context=format_company(state.get("company_context")),
            history=format_history(state.get("history", []), settings.history_max_turns),
            question=state["question"],
        )
        try:
            result: RewriteResult = await gateway.structured_completion(
                "rewrite",
                system,
                user,
                RewriteResult,
                trace=trace,
                node_name="rewrite_query",
                prompt_version=PROMPT_VERSION,
            )
            return {"rewritten_query": result.query.strip() or state["question"], "keywords": result.keywords[:5]}
        except LLMError:
            return {"rewritten_query": state["question"], "keywords": []}

    async def retrieve(state: TaxQAState) -> dict[str, Any]:
        tax_type = state.get("tax_type")
        source_type = state.get("source_type", "legal")
        tax_types = [tax_type] if tax_type and tax_type != "OTHER" and source_type == "legal" else None
        try:
            candidates = await retrieval.hybrid_search(
                state["rewritten_query"],
                state.get("keywords", []),
                tax_types=tax_types,
                on_date=state.get("on_date"),
                source_type=source_type,
            )
            ranked = await retrieval.rerank(state["rewritten_query"], candidates)
        except (LLMError, SQLAlchemyError, OSError):
            # Embedding provider or database unavailable: end on the safe branch (spec 4.6.1).
            return {"candidates": [], "response": response(state, answer=RETRIEVAL_FAILED_ANSWER)}
        return {"candidates": ranked}

    async def clarify(state: TaxQAState) -> dict[str, Any]:
        snippets = "\n".join(
            f"- {c.document_number} {c.structure_path}: {c.content[:150]}" for c in state.get("candidates", [])[:3]
        )
        system, user = render_prompt(
            "clarify_question", PROMPT_VERSION, question=state["question"], snippets=snippets or "(không có)"
        )
        try:
            result: ClarificationResult = await gateway.structured_completion(
                "clarify",
                system,
                user,
                ClarificationResult,
                trace=trace,
                node_name="ask_clarification",
                prompt_version=PROMPT_VERSION,
            )
            clarification = result.clarification
        except LLMError:
            clarification = DEFAULT_CLARIFICATION
        message = NO_GUIDE_ANSWER if state.get("source_type") == "user_guide" else NO_BASIS_ANSWER
        return {
            "clarification": clarification,
            "response": response(state, answer=message, clarification=clarification),
        }

    async def expand_context(state: TaxQAState) -> dict[str, Any]:
        expanded = await retrieval.expand_context(state.get("candidates", []), settings.max_context_tokens)
        context = [
            {
                "label": f"C{i}",
                "chunk_id": c.chunk_id,
                "document_number": c.document_number,
                "document_title": c.document_title,
                "structure_path": c.structure_path,
                "content": c.content,
            }
            for i, c in enumerate(expanded, start=1)
        ]
        return {"context_chunks": context}

    async def generate(state: TaxQAState) -> dict[str, Any]:
        feedback = ""
        if state.get("validation_error"):
            feedback = (
                f"\nCâu trả lời trước không hợp lệ: {state['validation_error']}. "
                "Hãy trả lời lại, chỉ dùng các nhãn đoạn có trong danh sách."
            )
        system, user = render_prompt(
            "answer_with_citation",
            PROMPT_VERSION,
            company_context=format_company(state.get("company_context")),
            context=format_context(state.get("context_chunks", [])),
            question=state["question"],
            rewritten_query=state.get("rewritten_query") or state["question"],
            feedback=feedback,
        )
        try:
            result: AnswerResult = await gateway.structured_completion(
                "answer",
                system,
                user,
                AnswerResult,
                trace=trace,
                node_name="generate_with_citation",
                prompt_version=PROMPT_VERSION,
            )
        except LLMError:
            return {"answer": None, "response": response(state, answer=GENERATION_FAILED_ANSWER)}
        return {"answer": result.model_dump()}

    async def validate_answer(state: TaxQAState) -> dict[str, Any]:
        answer = state.get("answer") or {}
        labels = {c["label"] for c in state.get("context_chunks", [])}
        citations = answer.get("citations", [])
        error = None
        if not str(answer.get("answer", "")).strip():
            error = "câu trả lời rỗng"
        elif answer.get("insufficient_context"):
            error = None
        elif unknown := sorted({c["label"] for c in citations} - labels):
            error = f"các nhãn không tồn tại trong ngữ cảnh: {', '.join(unknown)}"
        elif not citations and state.get("intent") in {"tax_question", "accounting_question"}:
            error = "thiếu trích dẫn cho kết luận về thuế"
        return {"validation_error": error}

    async def prepare_retry(state: TaxQAState) -> dict[str, Any]:
        return {"retry_count": state.get("retry_count", 0) + 1}

    async def low_confidence(state: TaxQAState) -> dict[str, Any]:
        answer = dict(state.get("answer") or {})
        labels = {c["label"] for c in state.get("context_chunks", [])}
        answer["citations"] = [c for c in answer.get("citations", []) if c["label"] in labels]
        kept = {c["label"] for c in answer["citations"]}
        answer["answer"] = (
            LABEL_REF.sub(lambda m: m.group(0) if m.group(1) in kept else "", str(answer.get("answer", ""))).strip()
            or GENERATION_FAILED_ANSWER
        )
        answer["confidence"] = min(float(answer.get("confidence", 0.0)), INSUFFICIENT_CONFIDENCE_CAP)
        answer["caveats"] = [*answer.get("caveats", []), UNVERIFIED_CAVEAT]
        return {"answer": answer, "validation_error": None}

    async def escalation_check(state: TaxQAState) -> dict[str, Any]:
        answer = state.get("answer") or {}
        confidence = float(answer.get("confidence", 0.0))
        insufficient = bool(answer.get("insufficient_context"))
        if insufficient:
            confidence = min(confidence, INSUFFICIENT_CONFIDENCE_CAP)
            needs_expert = False
        elif state.get("intent") == "system_action":
            needs_expert = False
        else:
            needs_expert = confidence < settings.escalation_confidence or is_risky(state["question"])
        citations = [] if insufficient else resolve_citations(answer, state.get("context_chunks", []))
        return {
            "needs_expert": needs_expert,
            "response": response(
                state,
                answer=answer.get("answer", ""),
                citations=citations,
                confidence=confidence,
                needs_expert=needs_expert,
                caveats=list(answer.get("caveats", [])),
            ),
        }

    return {
        "classify_intent": classify_intent,
        "out_of_scope": out_of_scope,
        "rewrite_query": rewrite_query,
        "retrieve": retrieve,
        "ask_clarification": clarify,
        "expand_context": expand_context,
        "generate_with_citation": generate,
        "validate_answer": validate_answer,
        "prepare_retry": prepare_retry,
        "low_confidence": low_confidence,
        "escalation_check": escalation_check,
    }
