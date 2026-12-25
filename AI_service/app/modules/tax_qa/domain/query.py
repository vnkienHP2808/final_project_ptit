"""Reject explicit entity assumptions in search rewrites; never derive user facts from a rewrite."""

import re

from app.modules.tax_qa.domain.applicability import CORPORATE, HOUSEHOLD, business_type, explicit_business_type_choice
from app.modules.tax_qa.domain.product_resolution import product_field_reply
from app.modules.tax_qa.domain.task_context import pending_field


def clean_rewrite(query: str, keywords: list[str]) -> tuple[str, list[str]]:
    """Routing metadata is not a term that appears in legal text."""
    topics = {
        "TAX_ADMIN": "thủ tục thuế",
        "ACCOUNTING": "kế toán",
        "INVOICE": "hóa đơn",
        "PENALTY": "xử phạt",
        "OTHER": "",
    }
    query = re.sub(r"\b(" + "|".join(topics) + r")\b", lambda m: topics[m.group()], query)
    return " ".join(query.split()), [k for k in keywords if k.strip().upper() not in topics]


def is_clarification_reply(state: dict) -> bool:
    if state.get("conversation_resolution"):
        return state["conversation_resolution"]["mode"] == "clarification"
    assistant = next((m for m in reversed(state.get("history", [])) if m.get("role") == "assistant"), {})
    return pending_field(assistant) is not None


def answered_product_field(state: dict, field: str | None) -> bool:
    # All typed facts share the same no-repeat rule. Legacy form replies below
    # remain supported for sessions created before task frames existed.
    resolution = state.get("conversation_resolution") or {}
    if resolution.get("mode") in {"clarification", "correction"} and any(
        f["field"] == field and f["source_turn_id"] == state.get("current_turn_id")
        and f.get("assertion") == "reported" for f in resolution.get("active_facts", [])
    ):
        return True
    if field not in {"product_form", "product_composition"} or not product_field_reply(state["question"]):
        return False
    assistant = next((m for m in reversed(state.get("history", [])) if m.get("role") == "assistant"), {})
    return pending_field(assistant) == field


def _pending_user_history(state: dict) -> list[str]:
    history = state.get("history", [])
    if is_clarification_reply(state):
        assistant = next((m for m in reversed(history) if m.get("role") == "assistant"), {})
        requests = (assistant.get("conversation_state") or {}).get("requests", [])
        if requests and requests[-1].get("task", {}).get("pending_field"):
            task = requests[-1]["task"]
            goals = set(task.get("pending_request_turn_ids") or task.get("root_turn_ids", []))
            pending = [r["question"] for r in requests if r["turn_id"] in goals or
                       goals.intersection(r.get("task", {}).get("pending_request_turn_ids") or
                                          r.get("task", {}).get("root_turn_ids", []))]
            if pending:
                return pending
        # Older sessions may already contain repeated clarifications. Keep the
        # original task through that chain, not just the last short field reply.
        start = 0
        for i, message in enumerate(history):
            if message.get("role") == "assistant" and pending_field(message) is None:
                start = i + 1
        return [m.get("content", "") for m in history[start:] if m.get("role") == "user"]
    return []


def pending_question(state: dict) -> str:
    """A safe fallback retains the user's pending task when the latest turn is a field reply."""
    previous = "\n".join(_pending_user_history(state))
    return f"{previous}\nBổ sung của người dùng: {state['question']}" if previous else state["question"]


MAX_CARRIED_REQUESTS = 4  # the conversation view keeps 16 requests; the agent needs the few this turn follows


def agent_question(state: dict) -> str:
    """The question the agent answers. A follow-up ("tính cho tôi số tiền phải trả đi?") means nothing alone, so it
    carries the related user requests and the facts the conversation step checked (verbatim USER quotes, never
    assistant text). Feedback 12/11: the agent saw only the short follow-up and said no revenue was known, though
    the user had given 5 billion one turn earlier. Nothing already in the question is repeated."""
    from app.modules.tax_qa.domain.conversation_memory import conversation_view

    question = pending_question(state)
    resolution = state.get("conversation_resolution") or {}
    related = set(resolution.get("related_turn_ids", []))
    earlier = [r["question"] for r in conversation_view(state)["requests"]
               if r["turn_id"] in related and r["question"].strip() and r["question"] not in question]
    earlier = earlier[-MAX_CARRIED_REQUESTS:]
    facts = [f for f in resolution.get("active_facts", []) if f["quote"] not in question]
    if not earlier and not facts:
        return question
    lines = []
    if earlier:
        lines += ["Các yêu cầu trước của người dùng mà lượt này nối tiếp:", *(f"- {q}" for q in earlier)]
    if facts:
        lines.append("Dữ kiện người dùng đã nêu (nguyên văn):")
        lines += [f"- {f['field']}" + (f" ({f['period']})" if f.get("period") else "") + f": «{f['quote']}»"
                  + (" (người dùng nêu như giả định hoặc ước lượng)" if f.get("assertion") == "hypothetical" else "")
                  for f in facts]
    return "\n".join(lines) + f"\nLượt hiện tại: {question}"


def request_sources(state: dict) -> list[dict]:
    """Number user turns only; model selects IDs instead of reproducing quotations."""
    turns = [*_pending_user_history(state), state["question"]]
    return [{"source_id": i, "text": text} for i, text in enumerate((t for t in turns if t.strip()), 1)]


def _request_clauses(sources: list[dict]) -> list[dict]:
    """Split coordination/punctuation, never assign classes; preserve decimal commas."""
    parts = []
    for source in sources:
        for text in re.split(r"\s+và\s+|(?<=[;?])\s+|(?<!\d),(?!\d)\s*|\n+", source["text"], flags=re.I):
            if text.strip():
                parts.append({"source_id": len(parts) + 1, "text": text.strip(),
                              "turn_id": source["source_id"], "parent_text": source["text"]})
    return parts


def focused_request(state: dict, *, segment: bool = False) -> dict:
    """A validated slot answer supplements the pending request; it is not a new goal."""
    assistant = next((m for m in reversed(state.get("history", [])) if m.get("role") == "assistant"), {})
    pending = _pending_user_history(state)
    asked = pending_field(assistant)
    product_field = asked if asked in {"product_form", "product_composition"} else None
    if product_field and pending and product_field_reply(state["question"]):
        sources = [{"source_id": i, "text": text} for i, text in enumerate(pending, 1)]
        return {"question": pending_question(state),
                "sources": _request_clauses(sources) if segment else sources,
                "context_mode": "clarification_answer", "clarification_field": product_field,
                "preserve_pending_query": True}
    if (
        asked == "business_type"
        and explicit_business_type_choice(state["question"])
        and pending
    ):
        goals = [text for text in pending if text.strip() and explicit_business_type_choice(text) is None]
        if goals:
            sources = [{"source_id": i, "text": text} for i, text in enumerate(goals, 1)]
            return {
                "question": pending_question(state),
                "sources": _request_clauses(sources) if segment else sources,
                "context_mode": "clarification_answer",
                "clarification_field": "business_type",
                "preserve_pending_query": True,
            }
    return {
        "question": state["question"],
        "sources": _request_clauses(request_sources(state)) if segment else request_sources(state),
        "context_mode": "current_request",
        "clarification_field": asked if pending else None,
        "preserve_pending_query": False,
    }


def introduces_entity(state: dict, query: str, keywords: list[str]) -> bool:
    # These are only search tripwires. Semantics and applicability still go
    # through the existing grounded generator and source-verification steps.
    text = " ".join([query, *keywords])
    corp, household = bool(CORPORATE.search(text)), bool(HOUSEHOLD.search(text))
    known = business_type(state)
    if known == "corporate":
        return household and not corp
    if known == "household":
        return corp and not household
    original = pending_question(state)
    return (corp != household) and not (CORPORATE.search(original) or HOUSEHOLD.search(original))
