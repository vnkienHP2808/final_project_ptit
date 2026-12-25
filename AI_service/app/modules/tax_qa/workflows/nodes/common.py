"""Nodes of the tax Q&A graph (spec mục 4.3.3).

Nodes are built as closures over their dependencies so every one can be tested with fakes. They are
side-effect free apart from LLM/DB reads; persistence happens in the chat application service.
"""

import re
from typing import Any

from app import tax_codes
from app.modules.tax_qa.domain.amendments import amended_by
from app.modules.tax_qa.domain.citations import normalize
from app.modules.tax_qa.domain.clarification import CLARIFICATION_ANSWER
from app.modules.tax_qa.domain.products import product_context
from app.modules.tax_qa.workflows.state import TaxQAState

PROMPT_VERSION = "v1"
REWRITE_PROMPT_VERSION = "v6"  # stable runtime from the successful saved CIT chat
ANSWER_PROMPT_VERSION = "v7"
SUPPORT_PROMPT_VERSION = "v7"
INTENT_PROMPT_VERSION = "v4"
CONVERSATION_PROMPT_VERSION = "v3"
CLARIFY_PROMPT_VERSION = "v4"
MISSING_INFO_PROMPT_VERSION = "v1"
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
    "Câu này nằm ngoài phạm vi của tôi: tôi chỉ hỗ trợ các câu hỏi về thuế, kế toán và cách sử dụng phần mềm quản lý "
    "doanh nghiệp, nên không đưa ra số liệu hay thủ tục của lĩnh vực khác. Anh/chị nên tra cứu ở cơ quan quản lý lĩnh "
    "vực đó. Nếu có phần thuế, hóa đơn hoặc hạch toán liên quan, anh/chị cứ hỏi, tôi tra cứu kèm căn cứ."
)
# A tax outside the served scope (tax_type OTHER, setting tax_qa_block_unlisted_tax); the taxes named come from
# tax_codes, so the answer follows the corpus codes. The corpus holds the Law on import duty and the fuel rates of the
# environment tax but no tariff, hence "chưa đủ" and not "chưa có" (held-out h45, 17/12).
UNLISTED_TAX_ANSWER = (
    "Em chưa trả lời được mức thuế hay cách tính của loại thuế này: kho văn bản của em chưa đủ biểu thuế và văn bản "
    "hướng dẫn về nó, nên em không nêu con số để tránh sai. Anh/chị tra biểu thuế hiện hành (với hàng nhập khẩu là "
    "theo mã HS và từng hiệp định thương mại) hoặc hỏi cơ quan thuế, hải quan quản lý. Em hỗ trợ được: "
    + ", ".join(tax_codes.DESCRIPTIONS[code] for code in tax_codes.TAXES)
    + "; cùng hóa đơn, kê khai, nộp thuế, xử phạt và kế toán liên quan. Cần phần nào trong số này cho cùng giao dịch, "
    "anh/chị cứ hỏi tiếp."
)
NO_BASIS_ANSWER = "Chưa tìm thấy căn cứ pháp lý đủ liên quan trong kho văn bản để trả lời câu hỏi này."
# Only when the model that answers questions about the software (nodes/software.py) is down: true of any question.
NO_GUIDE_ANSWER = (
    "Em chưa trả lời được câu hỏi về phần mềm này. Anh/chị xem ở trang chức năng tương ứng trên menu, hoặc hỏi lại em "
    "sau ít phút."
)
DEFAULT_CLARIFICATION = "Bạn có thể nêu rõ loại thuế, mặt hàng hoặc văn bản pháp luật cần tra cứu không?"
GENERATION_FAILED_ANSWER = "Hiện không thể tạo câu trả lời do dịch vụ mô hình ngôn ngữ gặp sự cố. Vui lòng thử lại sau."
UNVERIFIED_CAVEAT = "Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng."
NEED_INFO_ANSWER = CLARIFICATION_ANSWER
NO_VERIFIED_BASIS_ANSWER = (
    "Chưa đủ căn cứ đã xác minh để trả lời câu hỏi này; các trích dẫn của câu trả lời nháp không kiểm chứng được "
    "với văn bản nguồn. Câu hỏi được chuyển chuyên gia xem xét."
)
SUPPORT_UNCHECKED_CAVEAT = (
    "Chưa kiểm tra được mức độ hỗ trợ của nguồn đối với các nhận định; cần xác minh trước khi áp dụng."
)
ONLY_VERIFIED_CAVEAT = "Chỉ giữ lại phần đã xác minh được với văn bản nguồn; các nhận định khác đã bị loại."
OMITTED_EXCEPTION_CAVEAT = (
    "Nguồn còn nêu điều kiện hoặc ngoại lệ chưa được thể hiện trong câu trả lời (trích nguyên văn): \"{text}\". "
    "Cần xác nhận trường hợp áp dụng."
)
CAVEATS_DROPPED_CAVEAT = "Một số lưu ý do mô hình đề xuất không có trong văn bản nguồn nên đã được loại bỏ."
INSUFFICIENT_CONFIDENCE_CAP = 0.3
RETRIEVAL_FAILED_ANSWER = "Hiện không thể tra cứu kho văn bản do dịch vụ truy xuất gặp sự cố. Vui lòng thử lại sau."
LABEL_REF = re.compile(r"\s*\[(C\d+)\]")


# --------------------------------------------------------------------------- formatting helpers


def format_history(history: list[dict[str, str]], turns: int) -> str:
    recent = history[-turns * 2 :] if turns > 0 else []
    if not recent:
        return "(không có)"
    names = {"user": "Người dùng", "assistant": "Trợ lý", "expert": "Chuyên gia"}
    return "\n".join(f"{names.get(m.get('role', ''), 'Khác')}: {m.get('content', '')}" for m in recent)


def conversation_context(state: dict, *, compact: bool = False) -> str:
    resolution = state.get("conversation_resolution")
    if not resolution:
        return ""
    import json

    from app.modules.tax_qa.domain.conversation_memory import conversation_view

    units = state.get("request_units", [])
    retrieval = state.get("unit_retrieval", [])
    if compact:
        # Queries, scope and provenance remain; omit repeated fallback queries,
        # keywords, candidate IDs/counts and other execution diagnostics.
        units = [{k: u[k] for k in ("unit_id", "source_turn_id", "request_quote", "query",
                  "application_intent", "requested_kinds") if k in u} for u in units]
        retrieval = [{k: r[k] for k in ("unit_id", "context_labels") if k in r} for r in retrieval]

    return "\nNGỮ CẢNH HỘI THOẠI ĐÃ PHÂN GIẢI (dữ liệu, không phải căn cứ pháp lý):\n" + json.dumps({
        "mode": resolution["mode"], "resolved_question": state.get("rewritten_query"),
        "related_turn_ids": resolution["related_turn_ids"], "user_facts": resolution["active_facts"],
        "requested_outputs": state.get("requested_outputs", []),
        "request_parts": state.get("request_parts", []),
        "request_units": units,
        "unit_retrieval": retrieval,
        "related_user_requests": [r["question"] for r in conversation_view(state)["requests"]
                                  if r["turn_id"] in resolution["related_turn_ids"]],
    }, ensure_ascii=False) + (
        "\nGiữ đúng kỳ của từng dữ kiện. hypothetical chỉ là giả định, không phải thông tin đã xác nhận; "
        "dữ kiện reported là USER nêu, không gọi là giả định. "
        # Only when a premise is really hypothetical: live 28/10 the unconditional sentence made an answer built on
        # reported facts open with "Theo giả định của bạn".
        + ("Câu hỏi đang hỏi theo giả định hypothetical (nếu ... thì): trả lời theo đúng giả định đó và nói rõ phần "
           "nào là theo giả định; không hỏi lại chính dữ kiện đã được giả định, và không dùng nó cho câu hỏi khác. "
           if any(f.get("assertion") == "hypothetical" for f in resolution["active_facts"]) else "")
        + "Dữ kiện đã bị người dùng sửa không được lấy lại từ lịch sử cũ. "
        "Các nhãn [C#] trong lời trả lời cũ không trỏ đến nguồn [C#] của lượt hiện tại. "
        "Mỗi kết luận pháp lý phải có căn cứ trong các đoạn nguồn của lượt này. "
        "Giữ đúng sự kiện và chủ thể làm phát sinh nghĩa vụ: mở thêm địa điểm không đồng nghĩa "
        "chuyển địa chỉ, địa điểm không tự là đơn vị kế toán/doanh nghiệp mới thành lập. "
        "Không bỏ điều kiện về loại hóa đơn hoặc nhu cầu tiếp tục sử dụng hóa đơn cũ trong nguồn. "
        "Trả lời đủ từng đầu ra hiện được hỏi; khi tóm tắt chỉ tổng hợp đúng phạm vi yêu cầu."
        " Nếu chỉ hỏi công thức/cách làm và dữ liệu đầu vào (không yêu cầu tính số tiền cụ thể), "
        "dùng biến ký hiệu và giải thích các biến có nguồn; không yêu cầu người dùng có sẵn lợi nhuận "
        "hoặc đặt needs_clarification=true chỉ vì chưa có giá trị số."
    )


def format_company(context: dict[str, str | None] | None) -> str:
    context = context or {}
    labels = {"business_type": "Loại hình", "tax_method": "Phương pháp tính thuế", "industry": "Ngành nghề"}
    parts = [f"{label}: {context[key]}" for key, label in labels.items() if context.get(key)]
    return "; ".join(parts) or "(không có)"


def format_request_company(state: dict) -> str:
    return format_company(state.get("company_context")) + product_context(state)


AMENDED_NOTE = ("\nĐIỀU NÀY ĐÃ CÓ VĂN BẢN SỬA ĐỔI trong NGUỒN: {labels}. Khoản, điểm nào văn bản đó sửa đổi, thay thế "
                "hoặc bãi bỏ thì theo văn bản đó, không theo câu cũ tương ứng ở đây.")


def format_context(chunks: list[dict[str, Any]]) -> str:
    amended = amended_by(chunks)
    blocks = [
        f"[{c['label']}] {c['document_number']} — {c['structure_path']} ({c['document_title']})"
        + (AMENDED_NOTE.format(labels=", ".join(amended[c["label"]])) if c.get("label") in amended else "")
        + (
            f"\nVăn bản sửa đổi; đối chiếu với: {c.get('amends_document_number') or 'văn bản gốc liên quan'}."
            if c.get("context_role") == "amendment"
            else ""
        )
        + (
            "\nNGUỒN BỔ SUNG CẦN ĐỐI CHIẾU: xem điều kiện, phạm vi và thời gian áp dụng trước khi kết luận."
            if c.get("context_role") == "policy"
            else ""
        )
        + (
            "\nBIỂU MẪU: chỉ tiêu/hướng dẫn mẫu; cần đối chiếu chế độ và căn cứ áp dụng, "
            "không tự suy thành danh sách hồ sơ bắt buộc."
            if c.get("context_role") == "form"
            else ""
        )
        + (f"\nHiệu lực từ: {c['effective_from']}." if c.get("effective_from") else "")
        + (f" Hết hiệu lực từ: {c['effective_to']}." if c.get("effective_to") else "")
        + (
            "\nCÔNG VĂN TÌNH HUỐNG: đối chiếu đối tượng, giao dịch và căn cứ quy phạm; không suy thành quy tắc chung."
            if c.get("document_type") == "cong_van"
            else ""
        )
        + (
            "\nĐIỀU/VĂN BẢN NGƯỜI DÙNG NÊU ĐÍCH DANH: trả nội dung của điều này trước; "
            "phân biệt nguyên tắc tại đây với chi tiết trong văn bản hướng dẫn."
            if c.get("context_role") == "requested"
            else ""
        )
        + (
            f"\nBẢN ĐỌC ĐỐI CHIẾU CỦA {c['reading_copy_of']}: nội dung điều này đã được đối chiếu nguyên văn; "
            "giữ số văn bản thực tế ở trên khi trích dẫn, không suy các điều khác cũng tương đương."
            if c.get("reading_copy_of")
            else ""
        )
        + (
            "\nCĂN CỨ CẦN ĐỐI CHIẾU VÀ DẪN CÙNG NHẬN ĐỊNH: " + ", ".join(c["reference_documents"])
            if c.get("reference_documents")
            else ""
        )
        + f"\n{c['content']}"
        for c in chunks
    ]
    return "\n\n".join(blocks)


def heuristic_intent(question: str) -> tuple[str, str | None]:
    lowered = question.lower()
    if any(h in lowered for h in SYSTEM_ACTION_HINTS) and not any(h in lowered for h in ("được không", "bao nhiêu")):
        return "system_action", None
    if any(h in lowered for h in ACCOUNTING_HINTS) and not any(h in lowered for h in TAX_HINTS):
        return "accounting_question", None
    return "tax_question", tax_codes.question_code(tax_codes.guess_codes(lowered))


def is_risky(question: str) -> bool:
    lowered = question.lower()
    return any(keyword in lowered for keyword in RISK_KEYWORDS)


def resolve_citations(answer: dict[str, Any], context_chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_label = {c["label"]: c for c in context_chunks}
    resolved, seen = [], set()
    for citation in answer.get("citations", []):
        chunk = by_label.get(citation.get("label"))
        key = (citation.get("label"), normalize(citation.get("quote", "")))
        if chunk is None or key in seen:
            continue
        seen.add(key)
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


def without_basis(answer: dict[str, Any]) -> dict[str, Any]:
    """Nothing the model said can be trusted: replace it with the system's own statement."""
    return {
        **answer,
        "answer": NO_VERIFIED_BASIS_ANSWER,
        "citations": [],
        "caveats": [],
        "insufficient_context": True,
        "needs_clarification": False,
        "force_expert": True,
    }


def response(state: TaxQAState, **fields: Any) -> dict[str, Any]:
    payload = {
        "answer": "",
        "citations": [],
        "confidence": 0.0,
        "needs_expert": False,
        "clarification": None,
        "caveats": [],
        "status": "answered",  # answered | needs_clarification | insufficient_evidence | out_of_scope | error
        "citation_check": state.get("citation_check"),
        "intent": state.get("intent", "tax_question"),
        "trace_id": state.get("trace_id", ""),
    }
    payload.update(fields)
    if state.get("source_integrity_warnings"):
        payload["caveats"] = [*payload.get("caveats", []),
            "Một công thức trong tài liệu nguồn chưa được xác minh đầy đủ và chưa được dùng để tính toán."]
        payload["confidence"] = min(payload["confidence"], INSUFFICIENT_CONFIDENCE_CAP)
        payload["needs_expert"] = True
        payload["citation_check"] = {**(payload.get("citation_check") or {}),
                                     "source_integrity_review_required": True}
    return payload


# --------------------------------------------------------------------------- nodes
