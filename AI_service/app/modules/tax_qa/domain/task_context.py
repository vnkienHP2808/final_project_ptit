"""Task frames reference user turns and entity IDs, never assistant legal conclusions."""

from app.modules.tax_qa.domain.clarification import QUESTIONS, asked_field
from app.modules.tax_qa.domain.product_resolution import references

TASK_CONTEXT_VERSION = "v3"
TASK_CONTEXT_INSTRUCTIONS = """
TASK_CONTEXT v3: CONVERSATION_MEMORY.requests có task với root_turn_ids,
entity_refs và pending_field. Đây là tham chiếu nghiệp vụ, không phải nguồn luật.
Phân biệt trả lời dữ kiện đang chờ (clarification), hỏi thêm (follow_up), sửa dữ kiện
(correction), đổi việc (new_topic) và tham chiếu không rõ (ambiguous).
Lời bổ sung ngắn cho BẤT KỲ pending_field nào phải tiếp tục yêu cầu USER gốc;
không coi tên phương pháp/kỳ/số tiền là một yêu cầu mới. Chọn related_turn_ids
của đúng tác vụ, kể cả khi có lời cảm ơn hoặc tác vụ khác xen giữa. Không mặc định
lấy lượt gần nhất. Khi đổi sản phẩm, không mang đặc tính riêng của hàng cũ sang
hàng mới. Khi đổi chủ đề độc lập, không kế thừa sản phẩm hay dữ kiện của tác vụ cũ.
Nếu có nhiều đối tượng mà câu mới không chỉ rõ, chọn ambiguous và hỏi lại.
Với clarification, units được chọn từ yêu cầu USER đang chờ đã chỉ trong related_turn_ids,
không chỉ từ lời bổ sung. pending_request_turn_ids chỉ đúng yêu cầu đang chờ;
root_turn_ids là gốc ngữ cảnh sản phẩm và có thể thuộc khâu/giao dịch cũ.
Không quay lại khâu bán trong nước khi yêu cầu đang chờ đã chuyển sang nhập khẩu.
Không tạo fact từ entity_refs hay mô tả ERP.
CONVERSATION_MEMORY.open_requests là các yêu cầu USER chưa được trả lời (đang chờ dữ kiện
waiting_for, hoặc lượt trước lỗi/chưa đủ căn cứ). Câu mới gửi lại, nhắc lại hay chỉ bổ sung
dữ kiện cho một yêu cầu đang mở là tiếp tục yêu cầu đó (clarification nếu nó đang chờ dữ kiện,
ngược lại follow_up): related_turn_ids gồm turn_id của nó và units chọn từ yêu cầu đó; không coi
là yêu cầu mới. Lời trợ lý dạng [Lượt này chưa trả lời được ...] không phải câu trả lời.
Chỉ khi câu hiện tại nói rõ bỏ/không cần một yêu cầu đang mở nữa (thôi bỏ qua, không cần tính
nữa, huỷ câu đó) mới ghi cancelled_turn_ids và cancel_quote nguyên văn; không coi đổi chủ đề hay
cảm ơn là huỷ. Nếu câu chỉ để huỷ, mode=cancel, related_turn_ids là các turn bị huỷ và unit chọn
chính câu hiện tại; nếu còn hỏi việc khác thì giữ mode của việc đó và không tiếp tục yêu cầu đã huỷ.
"""


# A request is owed an answer until a turn on it ends with one of these. A failed turn (insufficient evidence,
# error, deadline) leaves it open: live 28/10 a user re-sending a fact after a failed answer was told the original
# request no longer existed, because only a clarification question kept a request pending.
CLOSING_STATUSES = frozenset({"answered", "out_of_scope"})
# An open request expires once this many later USER turns have passed without returning to it (Rasa-style
# interrupted flows are offered back, not kept forever): an old failure must not be pulled into a new task.
OWED_REQUEST_MAX_AGE = 6


def open_requests(requests: list[dict]) -> list[dict]:
    """The to-do list of USER requests still owed an answer, oldest first, with what each is waiting for."""
    owed: dict[str, dict] = {}
    for position, request in enumerate(requests):
        task = request.get("task") or {}
        goals = task.get("pending_request_turn_ids") or []
        # An explicit cancel closes a request without answering it (Rasa's pattern_cancel_flow); a change of
        # topic does not, so an interrupted request can still be resumed until it expires.
        for turn_id in request.get("cancelled_turn_ids") or []:
            owed.pop(turn_id, None)
        # An answered turn that still carries a follow-up question leaves its request open, waiting for that field.
        if request.get("status") in CLOSING_STATUSES and not task.get("pending_field"):
            for turn_id in {request["turn_id"], *goals, *task.get("root_turn_ids", [])}:
                owed.pop(turn_id, None)
            continue
        # A turn saved without a task (an error before memory was written) still asked for its own request.
        # A later failed or clarifying turn on the same request refreshes its age and what it waits for.
        for turn_id in goals or ([] if task else [request["turn_id"]]):
            owed[turn_id] = {"turn_id": turn_id, "waiting_for": task.get("pending_field"),
                             "last_status": request.get("status"), "position": position}
    oldest = len(requests) - OWED_REQUEST_MAX_AGE
    return [{k: v for k, v in e.items() if k != "position"} for e in owed.values() if e["position"] >= oldest]


def owed_request_turn_ids(requests: list[dict], related: set[str]) -> list[str]:
    """Open requests the current turn is related to, directly or through a related turn that continued them."""
    pending_of_related = {t for r in requests if r["turn_id"] in related
                          for t in (r.get("task") or {}).get("pending_request_turn_ids") or []}
    return [e["turn_id"] for e in open_requests(requests)
            if e["turn_id"] in related or e["turn_id"] in pending_of_related]


pending_field = asked_field


def task_for_turn(current_id: str, selected_products: list, decision: dict, result: dict,
                  request_turn_ids: list[str] | None = None) -> dict:
    """Create a bounded frame; dependent turns retain their original task roots. `request_turn_ids` are the USER
    turns whose clauses this turn's work came from: a re-sent request still waits on the turn that states it."""
    task = decision.get("task") or {}
    refs = task.get("entity_refs", [])
    if selected_products:
        refs = refs or [{"kind": "product", **references(p), "source_turn_id": current_id}
                        for p in selected_products]
    roots = task.get("root_turn_ids") or [current_id]
    field = result.get("clarification_field") if result.get("clarification_field") in QUESTIONS else next(
        (f for f, q in QUESTIONS.items() if q == result.get("clarification")), None)  # results built without it
    pending = ((task.get("pending_request_turn_ids") or roots)
               if decision.get("mode") == "clarification" else list(dict.fromkeys(request_turn_ids or [current_id])))
    owed = field or result.get("status") not in CLOSING_STATUSES
    frame = {"version": 1, "root_turn_ids": roots[:8], "entity_refs": refs[:3], "pending_field": field,
             "pending_request_turn_ids": pending[:8] if owed else []}
    if field and result.get("clarification_options"):
        # The choice names let the next turn read a short reply ("loại thứ hai", "chỉ sơ chế") against them.
        frame["pending_options"] = [o["choice"] for o in result["clarification_options"]][:4]
    return frame


def resolve_task(state: dict, decision: dict, requests: list[dict]) -> dict:
    """Bind identities only after semantic resolution; never guess between entity groups."""
    current = state["current_turn_id"]
    products = state.get("selected_products", [])
    related = set(decision["related_turn_ids"])
    frames = [r.get("task", {}) for r in requests if r["turn_id"] in related]
    roots = list(dict.fromkeys(root for f in frames for root in f.get("root_turn_ids", [])))
    pending = list(dict.fromkeys([*(uid for f in frames if f.get("pending_field")
        for uid in (f.get("pending_request_turn_ids") or f.get("root_turn_ids", []))),
        *owed_request_turn_ids(requests, related)]))
    continuation = {"pending_request_turn_ids": pending if decision["mode"] == "clarification" else []}
    if products:
        old_refs = [ref for f in frames for ref in f.get("entity_refs", [])]
        same_entities = {(r["kind"], r["id"]) for r in old_refs} == {("product", p["id"]) for p in products}
        continuing = decision["mode"] in {"follow_up", "clarification", "correction"}
        keep_root = continuing and (same_entities or not old_refs)
        return {"root_turn_ids": roots if keep_root and roots else [current], "entity_refs": [
            {"kind": "product", **references(p), "source_turn_id": next((r["source_turn_id"]
                for r in old_refs if r["kind"] == "product" and r["id"] == p["id"]), current)} for p in products],
            "ambiguous": False, **continuation}
    if decision["mode"] in {"new_topic", "ambiguous", "cancel"}:
        return {"root_turn_ids": [current], "entity_refs": [], "ambiguous": False}
    groups = {tuple(sorted((ref["kind"], ref["id"]) for ref in f.get("entity_refs", [])))
              for f in frames if f.get("entity_refs")}
    refs = next((f["entity_refs"] for f in reversed(frames) if f.get("entity_refs")), [])
    return {"root_turn_ids": roots[:8] or decision["related_turn_ids"][:8],
            "entity_refs": refs if len(groups) <= 1 else [], "ambiguous": len(groups) > 1, **continuation}
