"""One line about what a node did, for the thinking panel of a streamed turn (plan 2026-11-14-chat-thinking-steps).

Lines are made by code from the node's result: what the turn understood, which documents it read, what it searched
for and what the check found. Never the draft statements: an answer is shown only after the check passed or revised it.
"""

from collections.abc import Callable, Iterable
from typing import Any

from app.tax_codes import DESCRIPTIONS

MAX_DOCUMENTS = 3


def documents(chunks: Iterable[dict], already: Iterable[dict] = ()) -> list[str]:
    """Document numbers in the order first seen, leaving out those already shown."""
    seen = {c.get("document_number") for c in already}
    found: list[str] = []
    for chunk in chunks:
        number = (chunk.get("document_number") or "").strip()
        if number and number not in seen and number not in found:
            found.append(number)
    return found


def listing(numbers: list[str]) -> str:
    shown = ", ".join(numbers[:MAX_DOCUMENTS])
    more = len(numbers) - MAX_DOCUMENTS
    return shown + (f" và {more} văn bản khác" if more > 0 else "")


def _intent(state: dict, result: dict) -> list[str]:
    code = result.get("tax_type")
    if result.get("intent") in {"tax_question", "accounting_question"} and code in DESCRIPTIONS and code != "OTHER":
        return [f"Câu hỏi về {DESCRIPTIONS[code]}"]
    return []


def _rewrite(state: dict, result: dict) -> list[str]:
    parts = result.get("request_units") or result.get("request_parts") or []
    return [f"Tách thành {len(parts)} ý cần trả lời"] if len(parts) > 1 else []


def _products(state: dict, result: dict) -> list[str]:
    names = [p.get("name") for p in state.get("selected_products") or [] if isinstance(p, dict) and p.get("name")]
    if not names:
        return []
    return ["Sản phẩm đang hỏi: " + ", ".join(names[:MAX_DOCUMENTS])
            + (f" và {len(names) - MAX_DOCUMENTS} sản phẩm khác" if len(names) > MAX_DOCUMENTS else "")]


def _retrieve(state: dict, result: dict) -> list[str]:
    if "candidates" not in result or result.get("response"):
        return []
    found = len(result["candidates"])
    return [f"Tìm được {found} đoạn văn bản liên quan" if found else "Chưa tìm thấy đoạn văn bản phù hợp"]


def _context(state: dict, result: dict) -> list[str]:
    chunks = result.get("context_chunks")
    if not chunks:
        return []
    numbers = documents(chunks)
    return [f"Đọc {len(chunks)} đoạn từ {listing(numbers)}"] if numbers else []


def _added(state: dict, result: dict) -> list[str]:
    """Passages a later search node appended to the context."""
    if "context_chunks" not in result:
        return []
    before = state.get("context_chunks") or []
    new = [c for c in result["context_chunks"] if c.get("chunk_id") not in {b.get("chunk_id") for b in before}]
    numbers = documents(new)
    return [f"Đọc thêm {len(new)} đoạn từ {listing(numbers)}"] if new and numbers else []


def _vat_rules(state: dict, result: dict) -> list[str]:
    if (result.get("vat_rules") or {}).get("labels"):
        return ["Gắn quy định thuế suất GTGT áp cho sản phẩm"]
    return []


def _cit(state: dict, result: dict) -> list[str]:
    view = result.get("cit_calculation")
    if not view:
        return []
    lines = ["Tính thuế TNDN bằng công thức theo biểu thuế suất trong kho luật"]
    erp = view.get("erp_revenue") or {}
    if erp.get("used"):  # counts only: the amount is the company's data, the panel shows how the answer was made
        lines.append(f"Lấy doanh thu {erp['year']} từ {erp['sale_count']:,} hóa đơn trên hệ thống".replace(",", "."))
    elif "used" in erp:
        lines.append(f"Hóa đơn năm {erp['year']} chưa đủ cả năm, sẽ hỏi lại doanh thu")
    income = view.get("income_derivation")
    if income and "income" in income:
        lines.append(f"Tính thu nhập tính thuế {income['span']} từ doanh thu và chi phí")
    elif income:
        lines.append(f"Thiếu số liệu để tính thu nhập tính thuế {income['span']}, sẽ hỏi lại")
    return lines


def _period_tax(state: dict, result: dict) -> list[str]:
    view = result.get("period_tax")
    if not view:
        return []
    if view.get("denied"):
        return ["Tài khoản không có quyền xem số liệu kinh doanh, sẽ hỏi số liệu"]
    names = {"VAT": "thuế GTGT", "PIT": "thuế TNCN"}
    done = [names[t] for t, r in view["taxes"].items() if r["status"] == "computed"]
    return [f"Tính {' và '.join(done)} {view['span']} từ số liệu trên hệ thống"] if done else []


def _research(state: dict, result: dict) -> list[str]:
    turn = result.get("agent_turn") or {}
    if result.get("response") or not turn:
        return []
    statements = len(turn.get("statements") or [])
    if turn.get("clarification") and not statements:
        return ["Thiếu một dữ kiện quyết định, sẽ hỏi lại"]
    return [f"Soạn xong bản nháp gồm {statements} ý"] if statements else []


def _check(state: dict, result: dict) -> list[str]:
    kept, dropped = result.get("agent_kept") or [], result.get("agent_dropped") or []
    if not kept and not dropped:
        return []
    lines = [f"Đối chiếu trích dẫn: {len(kept)}/{len(kept) + len(dropped)} ý khớp câu trong văn bản"]
    review = result.get("agent_review") or {}
    if review.get("failed"):
        lines.append("Bộ kiểm tra chưa chạy được")
    elif review.get("skipped") == "time_budget":
        lines.append("Bỏ qua kiểm tra thêm vì gần hết thời gian")
    elif "verdicts" in review:
        flagged = len(review.get("flagged") or [])
        lines.append(f"Bộ kiểm tra đánh dấu {flagged} ý cần sửa" if flagged else "Bộ kiểm tra: các ý đều có căn cứ")
    if review.get("uncovered"):
        lines.append(f"Còn {len(review['uncovered'])} sản phẩm chưa được nhắc tới")
    return lines


def _revise(state: dict, result: dict) -> list[str]:
    review = result.get("agent_review") or {}
    if review.get("revised"):
        return ["Đã sửa lại câu trả lời theo góp ý của bước kiểm tra"]
    if review.get("revise_skipped") == "time_budget":
        return ["Không kịp sửa trong thời gian cho phép"]
    if review.get("revise_failed"):
        return ["Chưa sửa được, giữ các ý đã có căn cứ"]
    return []


def _support(state: dict, result: dict) -> list[str]:
    failed = result.get("failed_labels")
    if failed is None:
        return []
    return [f"{len(failed)} trích dẫn chưa khớp nguồn" if failed else "Các trích dẫn đều khớp nguồn"]


def _business_data(state: dict, result: dict) -> list[str]:
    label = (result.get("business_data") or {}).get("label")
    return [f"Xem {label} trên hệ thống"] if label else []


DESCRIBERS: dict[str, Callable[[dict, dict], list[str]]] = {
    "business_data": _business_data,
    "classify_intent": _intent,
    "rewrite_query": _rewrite,
    "bind_task_context": _products,
    "retrieve": _retrieve,
    "expand_context": _context,
    "retrieve_branches": _added,
    "repair_retrieval": _added,
    "pin_vat_rules": _vat_rules,
    "cit_calculate": _cit,
    "period_tax_calculate": _period_tax,
    "agent_research": _research,
    "agent_check": _check,
    "agent_revise": _revise,
    "verify_support": _support,
}


def describe(name: str, state: dict, result: Any) -> list[str]:
    """Lines for the node's result; none for a node without a describer or a result that is not a state update."""
    describer = DESCRIBERS.get(name)
    if describer is None or not isinstance(result, dict):
        return []
    return describer(state, result)
