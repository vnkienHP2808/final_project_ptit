"""Agent answer nodes (spec 2026-10-31-agent-answer): one model researches and answers; a checker only gives
feedback and the same model revises once; code checks every citation and amount."""

import asyncio
import json
import logging
import re
import time
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.actions import PROFILE_KIND, action_card, changes, target_key, title
from app.modules.tax_qa.domain.attachments import attachment_note, file_known, file_sources, rules_for_files
from app.modules.tax_qa.domain.cit_calculation import (
    calculation_block,
    calculation_known,
    expert_reasons,
    guaranteed_statement,
)
from app.modules.tax_qa.domain.legal_terms import law_searches
from app.modules.tax_qa.domain.memory import memory_block
from app.modules.tax_qa.domain.period_tax import (
    computed_from_erp,
    period_block,
    period_caveats,
    period_clarification,
    period_known,
    period_statements,
    period_summary,
    without_data_gaps,
)
from app.modules.tax_qa.domain.products import (
    candidate_context,
    product_context,
    product_identity,
    uncovered_products,
)
from app.modules.tax_qa.domain.query import agent_question
from app.modules.tax_qa.domain.temporal import question_days
from app.modules.tax_qa.domain.vat_rules import VAT_RULES_CAVEAT, has_lists, has_rules, rules_block
from app.modules.tax_qa.workflows.action_tools import (
    ActionArgumentError,
    product_tax_draft,
    proposed_note,
    tax_profile_draft,
)
from app.modules.tax_qa.workflows.agent_answer import (
    AMOUNT_LOST_NOTE,
    FIELD_GUIDE,
    MAX_NEW_PER_ROUND,
    MAX_ROUNDS,
    MAX_SEARCHES,
    AgentAnswer,
    AgentAnswerV10,
    AgentTurn,
    AgentTurnV10,
    CheckResult,
    amount_lost,
    checked_options,
    has_time,
    numbered,
    passage_entry,
    quoted_chunks,
    readable,
    remaining_seconds,
    render_answer,
    source_names,
    verify_statements,
    without_action_talk,
)
from app.modules.tax_qa.workflows.agent_tools import (
    ACTION_TOOLS,
    DUTY_STEPS,
    MAX_CALLS,
    ActionCheck,
    ItemLawReview,
    ItemReview,
    ProposeProductTax,
    ProposeTaxProfile,
    ReadArticle,
    SearchLaw,
    SearchWeb,
    TaxReview,
    TaxScope,
    ToolArgumentError,
    article_path,
    document_number,
    offered,
    parse_arguments,
)
from app.modules.tax_qa.workflows.law_tools import (
    article_passages,
    case_passages,
    missing_in_corpus,
    search_lanes,
    search_seeds,
    unread_references,
)
from app.modules.tax_qa.workflows.nodes import retrieval as retrieval_nodes
from app.modules.tax_qa.workflows.nodes.common import (
    GENERATION_FAILED_ANSWER,
    INSUFFICIENT_CONFIDENCE_CAP,
    NO_BASIS_ANSWER,
    SUPPORT_UNCHECKED_CAVEAT,
    format_context,
    resolve_citations,
    response,
)
from app.modules.tax_qa.workflows.progress_details import documents, listing
from app.modules.tax_qa.workflows.state import TaxQAState
from app.modules.tax_qa.workflows.web_lookup import search_web
from app.modules.tax_qa.workflows.web_tools import web_sources
from app.prompts.registry import render_prompt
from app.shared.errors import JevUnavailableError, LLMError, RetrievalError, ServiceUnavailable
from app.shared.progress import report_step
from app.shared.tracing import TraceContext
from app.tax_codes import ALL_CODES, DESCRIPTIONS, KEYWORDS

log = logging.getLogger(__name__)

DRAFT_HEADER = ("\n\nBẢN NHÁP LƯỢT TRƯỚC CỦA BẠN (các trường hợp và truy vấn đã tìm; nguồn mới đã thêm vào cuối "
                "NGUỒN):\n")
NO_SEARCH_LEFT = " (không còn lượt tìm: searches phải là [])"
# v5 with read_article: the article references in the sources not yet read, pointed out (law_tools.unread_references)
UNREAD = "\n\nDẪN CHIẾU TRONG NGUỒN CHƯA ĐỌC (read_article nếu nội dung đó có thể đổi câu trả lời): "
# Prompts in ReAct/IRCoT form (Báo cáo 7.5): a turn that still searches writes only its cases and searches, so only
# the last turn holds an answer. The loop then tells a turn it cannot search when the round after it would not fit,
# and makes one answer turn when a round ends without one (search skipped or failed, next turn failed).
REACT_VERSIONS = frozenset({"v4"})
# Native tool calling (spec 2026-11-18-agent-tools): the model calls tools through the API and answers in AgentAnswer.
# v6 = v5 + when to call propose_* (plan 2026-11-22 1b); v7 = v6, the proposal left to code (ACTION_CARD_LINE);
# v8 = v7 + the usual case of an ERP product concluded first (report "Cải thiện trợ lý thuế sau đo lần hai", 0 USD
# checks 23/11), and code drops what the answer says about proposals (without_action_talk)
# v9 = v8 + answers first, computes in shown steps that code redoes, opens the article a source refers to, speaks to
# each day the question names (Báo cáo 9.133)
# v10 = v9 + `missing` only for what was asked, `missing_related` for the rest, yes/no answered in its first word
# (Kế hoạch sửa lỗi sau RAGAS 18-12, việc 4)
TOOL_VERSIONS = frozenset({"v5", "v6", "v7", "v8", "v9", "v10"})
ACTION_TALK_VERSIONS = frozenset({"v8", "v9", "v10"})
RELATED_VERSIONS = frozenset({"v10"})
# v9 and later: the second checker prompt and the "show the sum" note for a dropped amount
SHOWN_SUM_VERSIONS = frozenset({"v9", "v10"})
# v8: a revision that keeps no statement falls back to the ones the checker did not flag (23/11 act_04: three kept
# statements, one flagged, the revision answered nothing and the turn became insufficient_evidence)
KEEP_UNFLAGGED_VERSIONS = frozenset({"v8", "v9", "v10"})
# v9: what read_article may use beyond the room of the searches
READ_RESERVE_VERSIONS = frozenset({"v9", "v10"})
NO_ROOM = ("Có đoạn khớp nhưng không còn chỗ để thêm: {places}. Đoạn nào cần cho câu trả lời thì mở bằng read_article "
           "(nêu cả khoản nếu Điều dài).")
NO_TIME_FOR_TOOLS = "Không còn thời gian gọi công cụ: trả lời từ NGUỒN đã có."
TOOL_FAILED = "Công cụ lỗi, không thêm được nguồn: trả lời từ NGUỒN đã có."
NOTHING_ADDED = "Không thêm được đoạn mới (đã có trong NGUỒN hoặc không tìm thấy)."
WEB_LIMIT = "Bỏ qua: đã hết lượt tìm web của câu hỏi này."
ACTION_LIMIT = "Bỏ qua: đã đủ số đề xuất cho lượt này."
ACTION_STORE_FAILED = "Không tạo được đề xuất: chưa lưu được đề xuất. Trả lời mà không có đề xuất."
ACTION_ERP_FAILED = "Không tạo được đề xuất: chưa đọc được dữ liệu ERP. Trả lời mà không có đề xuất."
# Appended to an insufficient_evidence turn that still shows a profile card (the user's own data needs no legal basis).
PROFILE_CARD_LINE = "Đã tạo đề xuất {labels} cập nhật hồ sơ thuế, chờ bạn bấm Xác nhận."
# An answered turn with cards (plan 2026-11-22): said by code, so the model never has to cite it.
ACTION_CARD_LINE = "Đã tạo đề xuất {labels} ({titles}), chờ bạn bấm Xác nhận."
WEB_CAVEAT = ("Một số văn bản liên quan chưa có trong kho đã đối chiếu; xem mục Nguồn web tham khảo (chưa đối chiếu) "
              "và kiểm tra văn bản gốc trước khi áp dụng.")
SCOPE_TAXES = 4  # items searched by the scope step (plan 2026-11-22 item 10), the prompt asks for at most four
SCOPE_NOTE = ("\n\nCÁC Ý GIAO DỊCH CHẠM TỚI (hệ thống xác định, không phải nguồn): {aspects}. Kết luận cho từng ý "
              "trong statements, mỗi kết luận dẫn NGUỒN; ý nào NGUỒN chưa đủ để kết luận thì ghi vào missing, nêu rõ "
              "ý đó.\n")
# v3 (2026-12-09): the model judges every area of tax_codes, then each area that applies gets its own passages
# v7 (2026-12-22): v6, and a question on the rate or class of one item keeps only the area asked and what decides it
SCOPE_REVIEWS = {"v3": TaxReview, "v4": ItemReview, "v5": ItemLawReview, "v6": ItemReview, "v7": ItemReview}
AREA_SEARCHES = 5  # one for each area first, then the second search of an area
ITEM_SEARCHES = 6  # v4: the items asked about (at most three), the other taxes, the steps, the other areas
AREA_PASSAGES = 2  # new seed passages for a search
AREA_EXTRA_TOKENS = 3000  # context beyond the room of the agent's own searches, shared out between the areas
AREA_NOTE = ("\n\nCÁC LĨNH VỰC GIAO DỊCH CHẠM TỚI (hệ thống xác định, không phải nguồn):\n{areas}\nTrả lời điều "
             "được hỏi trước. Sau đó kết luận ngắn cho từng lĩnh vực còn lại khi NGUỒN có quy định áp dụng cho chính "
             "giao dịch này, nêu tên lĩnh vực và dẫn NGUỒN. Lĩnh vực đọc NGUỒN thấy không phát sinh thì bỏ qua; có "
             "phát sinh mà NGUỒN chưa đủ thì ghi vào missing.\n"
             "Ngoại lệ: người dùng hỏi vì sao, hoặc thấy một quy định vô lý, thì chỉ kết luận lĩnh vực nào làm rõ lý "
             "do đó; hóa đơn, kê khai, kế toán không được hỏi thì bỏ qua, không ghi vào statements hay missing.\n")
ITEM_NOTE = ("\nCÁC KHOẢN CÂU HỎI NÊU: {items}. Kết luận riêng cho từng khoản: mỗi khoản ít nhất một ý riêng trong "
             "statements, mở đầu bằng đúng tên khoản như trên, không gộp hai khoản vào một ý. Khoản nào khác về bên "
             "cung cấp, hình thức chi trả hoặc chứng từ thì nêu điểm khác. Khoản nào NGUỒN chỉ có quy định chung thì "
             "nói rõ đó là quy định chung và ghi đúng tên khoản đó vào missing.\n")
# 09/12 v4: the items split right, yet 030 still answered the three fees in one statement; the answer is sent back once
ITEM_GAPS = ("Câu trả lời trên chưa có ý riêng cho: {items}. Viết lại câu trả lời: mỗi khoản này một ý riêng mở đầu "
             "bằng đúng tên khoản, không gộp với khoản khác; nêu quy định NGUỒN áp dụng cho chính khoản đó và điểm "
             "khác về bên cung cấp, hình thức chi trả hoặc chứng từ khi NGUỒN có; gọi công cụ khi NGUỒN chưa đủ. Khoản "
             "NGUỒN chỉ có quy định chung thì nói rõ đó là quy định chung và ghi đúng tên khoản vào missing. Giữ các ý "
             "khác đã có câu nguồn.")
STEP_NOTE = ("\nCÁC BƯỚC NGHĨA VỤ CÓ THỂ THAY ĐỔI VÌ DỮ KIỆN CÂU HỎI: {steps}. Kết luận ngắn từng bước khi NGUỒN có "
             "quy định áp dụng; bước NGUỒN chưa đủ thì ghi vào missing.\n")
# Only a tax is asked for again: invoices, accounting and procedures are usually part of the conclusion on a tax
GAP_TAXES = ("VAT", "CIT", "PIT")
AREA_GAPS = ("Câu trả lời trên chưa có kết luận về: {areas}. Nếu giao dịch có phát sinh ở đó: gọi công cụ khi NGUỒN "
             "chưa đủ, rồi viết lại câu trả lời đầy đủ, giữ các ý đã có câu nguồn và thêm kết luận còn thiếu. Nếu "
             "không phát sinh: viết lại đúng câu trả lời trên.")
WEB_QUERY_CHARS = 300  # the user's question as the code-called web query (plan 2026-11-22 item 5)
WEB_FIRST = ("\n\nLOẠI THUẾ NGOÀI KHO: câu hỏi thuộc loại thuế hoặc lĩnh vực mà kho không phân loại, kho có thể không "
             "có văn bản điều chỉnh. Hệ thống đã tìm trên các trang được phép; kết quả [W#] không phải nguồn, không "
             "đưa vào evidence. Phần kho chưa có ghi vào missing, nêu số hiệu văn bản mà kết quả web cho biết.\n")
# PROVINCIAL_WEB_20261123: what the query is for, then what the model is told about the results
WEB_PROVINCIAL_QUERY = ("\n\nĐoạn kho vừa đọc giao việc quy định cho Hội đồng nhân dân cấp tỉnh; kho không chứa nghị "
                        "quyết của tỉnh. Viết câu tìm văn bản quy định phần câu hỏi cần (loại văn bản, cơ quan, nội "
                        "dung).\n")
WEB_PROVINCIAL = ("\n\nVĂN BẢN ĐỊA PHƯƠNG: một đoạn trên giao việc quy định cho Hội đồng nhân dân cấp tỉnh, kho không "
                  "chứa nghị quyết của tỉnh. Hệ thống đã tìm trên các trang được phép; kết quả [W#] không phải nguồn, "
                  "không đưa vào evidence. Phần kho chưa có ghi vào missing, nêu số hiệu văn bản mà kết quả web cho "
                  "biết.\n")
DRAFT_FIRST = ("Trên là bản nháp của bạn từ NGUỒN ban đầu. Gọi công cụ cho phần missing và trường hợp chưa có câu "
               "nguồn; rồi viết lại câu trả lời đầy đủ: giữ các trường hợp và ý của bản nháp đã có câu nguồn, thêm ý "
               "từ nguồn mới.")


def draft(turn: AgentTurn, done: list, added: list[dict]) -> str:
    """What the next turn reads of the one before: its cases and what its searches added, never its statements."""
    return DRAFT_HEADER + json.dumps(
        {"cases": [c.model_dump() for c in turn.cases], "searches_done": [s.model_dump() for s in done],
         "found": [c["label"] for c in added] or "không thêm được đoạn mới"}, ensure_ascii=False)


def unanswered(turn: AgentTurn) -> bool:
    """A search turn in ReAct form: it asked for sources and wrote neither an answer nor a question."""
    return bool(turn.searches) and not turn.statements and not turn.clarification


def item_gaps(turn: AgentTurn, items: list[str]) -> list[str]:
    """The items of the question no statement with a source names alone (another item's name inside this one's does
    not count, "phí" within "phí giao hàng")."""
    said = [" ".join(s.text.lower().split()) for s in turn.statements if s.evidence]
    names = [" ".join(item.lower().split()) for item in items]
    return [item for item, name in zip(items, names, strict=True)
            if not any(name in text and not any(other in text for other in names if other not in name)
                       for text in said)]


ANSWERED_CONFIDENCE = 0.8
# Every asked part answered, but the answer names a related step the sources lack (missing_related, prompt v10).
RELATED_GAP_CONFIDENCE = 0.6
FLAGGED_KEPT_CAVEAT = ("Một phần nhận định bị người kiểm tra độc lập góp ý nhưng vẫn được giữ sau khi đối chiếu lại "
                       "nguồn; cần xác minh trước khi áp dụng.")
FLAGGED_UNREVISED_CAVEAT = ("Một phần nhận định bị người kiểm tra độc lập góp ý nhưng chưa được xem lại; cần xác minh "
                            "trước khi áp dụng.")
# Why code removed a statement (verify_statements), told to the model in the one revision. Code is never wrong here:
# kept as written, the statement is removed again.
DROP_NOTES = {
    "amount_not_in_quotes": ("có số tiền không có trong câu hỏi hay trong câu nguồn được trích (code kiểm, giữ nguyên "
                             "sẽ bị loại lại). Nếu ý này cần cho câu trả lời, viết lại: dẫn câu nguồn nêu đúng số đó, "
                             "hoặc nêu quy định mà không nêu số tự tính."),
    "citation_not_in_sources": ("dẫn [C#][Q#] không có trong NGUỒN (code kiểm, giữ nguyên sẽ bị loại lại). Nếu ý này "
                                "cần cho câu trả lời, viết lại với [C#][Q#] có trong NGUỒN."),
    "web_evidence": ("dẫn kết quả web [W#], không phải nguồn (code kiểm, giữ nguyên sẽ bị loại lại). Chỉ giữ ý có câu "
                     "nguồn [C#][Q#]; phần kho chưa có ghi vào missing."),
}

SHOW_THE_SUM = (" Số tự tính thì viết đủ phép tính ngay trong statement, dạng A − B = C hoặc A × r% = D, mỗi số kèm "
                "đơn vị, mọi số hạng lấy từ câu hỏi, câu nguồn được trích hoặc kết quả phép tính trước. Hiệu và tổng "
                "trung gian cũng phải có phép tính riêng. Số tự đặt để minh họa thì mở đầu ví dụ bằng \"Giả sử\" và "
                "đưa từng số vào phép tính; thuế suất trong ví dụ vẫn lấy từ câu nguồn.")


def recomputed_line(statement: dict) -> str:
    """The checker judges each statement against its own quotes, so it took a total whose calculation stood in another
    statement for one nobody had worked out, and the revision gave it up (17/12)."""
    amounts = ", ".join(f"{a:,} đồng".replace(",", ".") for a in statement.get("recomputed", []))
    return f"\nHệ thống đã tính lại, phép tính ra các số này là đúng: {amounts}" if amounts else ""


def show_the_sum(dropped: dict) -> str:
    """Which figures code could not find or recompute, so the revision repairs those and keeps the rest."""
    amounts = ", ".join(f"{a:,} đồng".replace(",", ".") for a in dropped.get("amounts", []))
    return SHOW_THE_SUM + (f" Số chưa có căn cứ hoặc phép tính: {amounts}." if amounts else "")


def build_response_fields(turn: AgentTurn, kept: list[dict], dropped: list[dict], review: dict | None,
                          chunks: list[dict], searches: list[dict]) -> dict[str, Any]:
    """ChatResponse fields (spec §5.4): any statement left ⇒ answered, with the question beside it (choice A)."""
    review = review or {}
    options = checked_options(turn, chunks) if turn.clarification else []
    sources = source_names(chunks)
    turn = turn.model_copy(update={"missing": [readable(m, sources) for m in turn.missing],
                                   "clarification": turn.clarification and readable(turn.clarification, sources)})
    related = [readable(m, sources) for m in getattr(turn, "missing_related", [])]
    asked: dict[str, Any] = {}
    if turn.clarification:
        # The field, not the text, is the conversation state (domain/clarification.asking): a question the model
        # did not file under a known fact still waits for the user's reply.
        asked = {"clarification": turn.clarification, "clarification_field": turn.clarification_field or "details",
                 "clarification_options": [{"choice": o["choice"], "rate": None, "label": o["label"]}
                                           for o in options] or None}
    flagged = [f["text"] for f in review.get("flagged", [])]
    flagged_kept = [t for t in flagged if t in {s["text"] for s in kept}]
    unchecked = bool(kept) and (not review or bool(review.get("failed") or review.get("skipped")))
    unrevised = bool(flagged) and not review.get("revised")
    caveats = [SUPPORT_UNCHECKED_CAVEAT] if unchecked else []
    if unrevised:
        caveats.append(FLAGGED_UNREVISED_CAVEAT)
    elif flagged_kept:
        caveats.append(FLAGGED_KEPT_CAVEAT)
    needs_expert = bool(turn.missing) or unchecked or unrevised or bool(flagged_kept)
    cited = [{"label": label, "quote": quote} for s in kept for (label, _), quote in zip(s["refs"], s["quotes"],
                                                                                         strict=True)]
    cited += [{"label": o["label"], "quote": o["quote"]} for o in options]
    # an attached file is a source the statements cite, never a legal citation (spec 2026-11-30 §4.3)
    legal = [c for c in chunks if c.get("kind") != "file"]
    names = {c["label"]: c["structure_path"] for c in chunks if c.get("kind") == "file"}
    base = {"citations": resolve_citations({"citations": cited}, legal), "caveats": caveats,
            "needs_expert": needs_expert,
            "citation_check": {"agent": {"dropped": dict(Counter(d["reason"] for d in dropped)),
                                         "flagged": len(flagged), "flagged_kept": len(flagged_kept),
                                         "revised": bool(review.get("revised")),
                                         "search_rounds": sum(1 for s in searches if "added" in s)}}}
    if kept:
        shown = [{**s, "text": readable(s["text"], sources)} for s in kept]
        confidence = (INSUFFICIENT_CONFIDENCE_CAP if needs_expert
                      else RELATED_GAP_CONFIDENCE if related else ANSWERED_CONFIDENCE)
        return {**base, **asked, "status": "answered", "answer": render_answer(shown, turn.missing, names, related),
                "confidence": confidence}
    if turn.clarification:
        return {**base, **asked, "status": "needs_clarification", "answer": turn.clarification,
                "confidence": INSUFFICIENT_CONFIDENCE_CAP}
    missing = "\n\nNguồn trong kho chưa có: " + "; ".join(turn.missing) if turn.missing else ""
    return {**base, "status": "insufficient_evidence", "answer": NO_BASIS_ANSWER + missing, "confidence": 0.0}


def identities(state: TaxQAState) -> list[str]:
    """The turn's own identifiers that must not leave in a web query: the selected products' SKUs."""
    return [v["sku"] for p in state.get("selected_products", []) for v in (p.get("variants") or [])
            if isinstance(v, dict) and isinstance(v.get("sku"), str)]


# A rule left to the provincial council: the figure sits in a provincial resolution, a document the corpus never
# holds (0 USD checks 23/11 §4: caught web_06 in both runs, no turn whose corpus held the answer, none of FULL50 v5).
PROVINCIAL_RULE = re.compile(r"Hội đồng nhân dân (?:cấp )?(?:tỉnh|các tỉnh)[^.;]{0,80}(?:quy định|quyết định|ban hành)",
                             re.IGNORECASE)


def opens_web(entries: list[dict], added: list[dict] = (), provincial: bool = False) -> bool:
    """The corpus fell short in this round (spec 2026-11-20-web-search §3): a read_article found no such document or
    article, or the round searched and no search added a passage; with `provincial`, also a passage read in the round
    that leaves its rule to the provincial council."""
    if any(e.get("tool") == "read_article" and missing_in_corpus(e.get("skipped", "")) for e in entries):
        return True
    if provincial and provincial_rule(added):
        return True
    searched = [e for e in entries if e.get("tool") == "search_law" and "args" in e]
    return bool(searched) and not any(e.get("added") for e in searched)


def provincial_rule(added: list[dict]) -> str:
    """The first sentence, in the passages a round added, that leaves its rule to the provincial council; ""."""
    for c in added:
        content = c.get("content", "")
        if match := PROVINCIAL_RULE.search(content):
            start = max(content.rfind("\n", 0, match.start()), content.rfind(". ", 0, match.start())) + 1
            end = next((i for i in (content.find(".", match.end()), content.find("\n", match.end())) if i >= 0),
                       len(content))
            return f"{c.get('document_number', '')}: {content[start:end + 1].strip()}".strip(": ")
    return ""


def company(state: TaxQAState) -> str:
    # The profile as in spike 2, then the shared ERP block every other step already reads: products are read live from
    # the ERP database for each turn (bind_task_context re-reads them by id), so no copy goes stale. Empty without one.
    # Then the hint naming the pinned VAT rules (spec 2026-11-02 §4), empty when none were pinned.
    return (json.dumps(state.get("company_context", {}), ensure_ascii=False) + product_context(state)
            + candidate_context(state)
            + rules_block(state.get("vat_rules")) + calculation_block(state.get("cit_calculation"))
            + period_block(state.get("period_tax")) + memory_block(state.get("user_memory"))
            + attachment_note(state))


def context_ids(chunks: list[dict]) -> list[list[str]]:
    """Every passage the last turn held, in label order: what an evaluation needs to rebuild the context."""
    return [[c["label"], c.get("document_number"), c.get("structure_path"), str(c["chunk_id"])] for c in chunks]


def date_line(state: TaxQAState) -> str:
    """The date the sources were searched for and, when the question names several days, those days."""
    days = question_days(state["question"])
    if len(days) < 2:
        if asked := state.get("date_asked"):
            return (f"{state['on_date']} (theo mốc thời gian nêu trong câu hỏi; ngày hỏi là {asked}). Nói rõ trong câu "
                    "trả lời là áp dụng quy định tại mốc này")
        return str(state["on_date"])
    return (f"{state['on_date']} (nguồn được tìm theo ngày này). Câu hỏi nêu các mốc: "
            + ", ".join(d.strftime("%d/%m/%Y") for d in days))


def known(state: TaxQAState) -> str:
    """Figures the code check accepts besides the question and the cited quotes: what names the selected products
    and what the CIT calculator printed (plan 2026-11-12). A figure the model computes itself is still removed."""
    return "\n".join([product_identity(state), calculation_known(state.get("cit_calculation")),
                      period_known(state.get("period_tax")), file_known(state)])


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    settings = deps.settings
    deadline = settings.chat_deadline_seconds
    margin = settings.tax_qa_agent_margin_seconds
    version = settings.tax_qa_agent_prompt_version  # agent_answer and agent_revise share one system prompt
    check_version = "v2" if version in SHOWN_SUM_VERSIONS else "v1"
    react = version in REACT_VERSIONS
    tools = version in TOOL_VERSIONS
    tool_names = list(settings.tax_qa_agent_tools)
    # search_web (spec 2026-11-20-web-search): listed, wired and configured, it is still offered only once the corpus
    # fell short in the turn; the other tools are offered from the first turn as before.
    web_ready = ("search_web" in tool_names and deps.web_search is not None and bool(settings.web_search_domains)
                 and bool(settings.tavily_api_key) and settings.web_search_max_calls_per_turn > 0)
    base_tools = [name for name in tool_names if name != "search_web"]
    # propose_* (spec 2026-11-21-agent-confirmed-actions §3.1): offered only to who may confirm the kind, with the ERP
    # and the store wired, and the product tool only when the turn has a product.
    actions_ready = deps.action_reader is not None and deps.agent_actions is not None

    def turn_tools(state: TaxQAState) -> list[str]:
        roles = set(state.get("user_roles") or [])

        def open_now(name: str) -> bool:
            kind = ACTION_TOOLS.get(name)
            if kind is None:
                return True
            if not actions_ready or state.get("user_id") is None:
                return False
            if not roles & set(settings.agent_action_roles.get(kind, [])):
                return False
            return name != "propose_product_tax" or bool(state.get("selected_products"))

        return [name for name in base_tools if open_now(name)]
    turn_cls = AgentTurnV10 if version in RELATED_VERSIONS else AgentTurn
    final_cls = AgentAnswerV10 if version in RELATED_VERSIONS else AgentAnswer
    answer_schema = final_cls if tools else turn_cls
    retrieve = retrieval_nodes.make_nodes(deps, trace)["retrieve"]

    def record(node: str, payload: dict, started: float) -> None:
        if trace is not None:
            trace.record(node, started, prompt_version="v1", output_excerpt=json.dumps(payload, ensure_ascii=False))

    def bound(state: TaxQAState) -> float | None:
        """Time a step after the first model turn may take: what is left minus the margin kept for the response
        (spec 6.1). None when the graph start is unknown."""
        left = remaining_seconds(state, deadline)
        return None if left is None else max(left - margin, 0.0)

    async def search(state: TaxQAState, question: str, chunks: list[dict], searches: list,
                     room: int) -> tuple[list, int, list]:
        """Spike-2 search (law_tools.search_seeds): each query is one retrieval lane; each new seed is expanded alone
        inside the room left, and its passages are appended after the old context (never reshaping it)."""
        passages, room, log = await search_seeds(retrieve, deps.retrieval, state, question,
                                                 {c["chunk_id"] for c in chunks}, searches[:MAX_SEARCHES], room,
                                                 MAX_NEW_PER_ROUND)
        return [passage_entry(f"C{len(chunks) + i}", p) for i, p in enumerate(passages, 1)], room, log

    async def read(state: TaxQAState, chunks: list[dict], args: ReadArticle, room: int) -> tuple[list, int, dict, str]:
        """read_article (law_tools.article_passages), its passages appended after the context. The note says why
        nothing was added."""
        entry = {"tool": "read_article", "args": args.model_dump()}
        report_step(f"Đọc {article_path(args.article)}{f' khoản {args.clause}' if args.clause else ''} "
                    f"{document_number(args.document_number) or args.document_number}")
        passages, why = await article_passages(
            deps.retrieval, args.document_number, args.article, args.clause, state.get("on_date"), room,
            known_ids={c["chunk_id"] for c in chunks},
            known_paths={(c.get("document_number"), c.get("structure_path")) for c in chunks})
        if not passages:
            return [], room, {**entry, "skipped": why}, why
        added = [passage_entry(f"C{len(chunks) + i}", p) for i, p in enumerate(passages, 1)]
        return added, room - sum(p.token_count for p in passages), {**entry, "added": [c["label"] for c in added]}, why

    async def case_sources(state: TaxQAState, chunks: list[dict], room: int
                           ) -> tuple[list[dict], int, dict | None, dict | None]:
        """An expert case is guidance, not a source: the answer concludes only what NGUỒN holds, and a case's point
        fell to "chưa có" whenever the passages behind it were not retrieved (CASE_STORE_20261127: 7 of the 7 turns
        that read a case and still failed). The passages the expert cited join the context before the first turn
        (law_tools.case_passages) and each case names their labels. Returns the passages added, the room left, the
        memory with the labels and the log entry; the last two are None without a case that cites a passage."""
        memory = state.get("user_memory") or {}
        cases = memory.get("cases") or []
        if not settings.tax_qa_agent_case_sources or not any(c.get("chunk_ids") for c in cases):
            return [], room, None, None
        held = {c["chunk_id"]: c["label"] for c in chunks}
        added: list[dict] = []
        # "sources", not "added": the response counts the entries with "added" as search rounds
        entry: dict[str, Any] = {"round": 0, "auto": "case_sources", "cases": [], "sources": []}
        labelled = []
        for case in cases:
            ids = case.get("chunk_ids") or []
            if not ids:
                labelled.append(case)
                continue
            entry["cases"].append(case.get("id"))
            try:
                passages, why = await case_passages(deps.retrieval, ids, state.get("on_date"), room, set(held))
            except (RetrievalError, OSError):  # a lookup failure leaves the case as guidance only, never the turn
                passages, why = [], "failed"
            if why in ("budget", "failed"):
                entry.setdefault("skipped", {})[case.get("id")] = why
            new = [passage_entry(f"C{len(chunks) + len(added) + i}", p) for i, p in enumerate(passages, 1)]
            room -= sum(p.token_count for p in passages)
            added += new
            held.update({e["chunk_id"]: e["label"] for e in new})
            labels = {held[i] for i in ids if i in held} | {e["label"] for e in new}
            labelled.append({**case, "labels": sorted(labels, key=lambda label: int(label[1:]))})
        entry["sources"] = [e["label"] for e in added]
        return added, room, {**memory, "cases": labelled}, entry

    async def web(state: TaxQAState, args: SearchWeb, found: list[dict]) -> tuple[dict, str]:
        """search_web (web_lookup.search_web), with the steps shown to the user."""
        report_step(f"Tìm trên các trang được phép: “{args.query}”")
        entry, note = await search_web(deps, args, found, identities(state))
        if "kept" in entry:
            report_step(f"Tìm trên các trang được phép: {entry['kept']} kết quả")
        return entry, note

    async def propose(state: TaxQAState, args: Any, sources: list[dict], action_turn: dict) -> tuple[dict, str]:
        """propose_*: checked against the ERP, stored as a proposal; nothing in the ERP changes here."""
        name = "propose_product_tax" if isinstance(args, ProposeProductTax) else "propose_tax_profile"
        entry = {"tool": name, "args": args.model_dump()}
        try:
            if isinstance(args, ProposeProductTax):
                rows = await deps.action_reader.products({"product_ids": [args.product_id]})
                draft = product_tax_draft(args, state.get("selected_products") or [], rows,
                                          await deps.action_reader.tax_categories(), sources)
            else:
                draft = tax_profile_draft(args, await deps.action_reader.tax_profile(), sources)
        except ActionArgumentError as exc:
            return {**entry, "refused": str(exc)}, f"Không tạo được đề xuất: {exc}."
        except (ServiceUnavailable, OSError):
            return {**entry, "error": "erp_unavailable"}, ACTION_ERP_FAILED
        for row in action_turn["proposed"]:  # the same change twice in one turn: the first proposal stands
            if (row["kind"], row["target"], row["after"]) == (draft["kind"], draft["target"], draft["after"]):
                return {**entry, "action_id": row["id"], "label": row["label"]}, proposed_note(
                    row["label"], title(row["kind"], row["target"]), changes(row["kind"], row["before"], row["after"]))
        if action_turn["count"] >= settings.agent_action_max_per_turn:  # stored proposals, replaced ones included
            return {**entry, "skipped": "limit"}, ACTION_LIMIT
        label = f"A{action_turn['count'] + 1}"
        try:
            row = await deps.agent_actions.propose({**draft, "session_id": state["session_id"],
                                                    "turn_id": state["current_turn_id"], "user_id": state["user_id"],
                                                    "label": label})
        except Exception:  # best effort: a failed store never costs the answer
            log.warning("agent action write failed", exc_info=True)
            return {**entry, "error": "store_failed"}, ACTION_STORE_FAILED
        action_turn["count"] += 1
        key = target_key(draft["kind"], draft["target"])  # the store supersedes the earlier one: show only the latest
        action_turn["proposed"] = [r for r in action_turn["proposed"] if (r["kind"], target_key(r["kind"], r["target"]))
                                   != (draft["kind"], key)]
        action_turn["proposed"].append(row)
        report_step(f"Đề xuất {label}: {title(row['kind'], row['target'])}")
        return {**entry, "action_id": row["id"], "label": label}, proposed_note(
            label, title(row["kind"], row["target"]), changes(row["kind"], row["before"], row["after"]))

    async def rescue(state: TaxQAState, chunks: list[dict], steps: list[dict], lane: str, room: int,
                     best_only: bool = True) -> list[dict]:
        """v9: a search whose best passage had no room gets it from the tokens kept aside, instead of only the shorter
        ones ranked below it, or nothing (LangSmith 17/12: the penalty article was found first and left out).
        `best_only` off: the best passage left out, whatever its rank."""
        mine = [s for s in steps if lane in (s.get("units") or s.get("lanes") or [])]
        if not mine or (best_only and mine[0].get("skipped") != "budget"):
            return []
        for step in [s for s in mine if s.get("skipped") == "budget"]:
            passages, _ = await case_passages(deps.retrieval, [step["seed"]], state.get("on_date"), room,
                                                        {c["chunk_id"] for c in chunks})
            if passages:
                added = [passage_entry(f"C{len(chunks) + i}", p) for i, p in enumerate(passages, 1)]
                steps.append({"seed": step["seed"], "units": [lane], "added": [c["chunk_id"] for c in added],
                              "reserve": True})
                step["skipped"] = "rescued"
                return added
        return []

    async def run_calls(state: TaxQAState, question: str, chunks: list[dict], calls: list,
                        room: int, allowed: list[str] | None = None,
                        web_turn: dict | None = None,
                        action_turn: dict | None = None,
                        reserve: dict | None = None) -> tuple[list, int, list, list[str]]:
        """The tool calls of one model turn: every search_law call is one lane of a single search (as the searches
        of a v4 turn), then each read_article. Returns the passages added, the room left, one log entry per call and
        what each call's tool message says. `reserve` holds the tokens only read_article may use."""
        reserve = reserve if reserve is not None else {"left": 0}
        notes: list[str] = [""] * len(calls)
        entries: list[dict] = [{} for _ in calls]
        parsed: dict[int, Any] = {}
        for i, call in enumerate(calls):
            if i >= MAX_CALLS:
                entries[i], notes[i] = {"tool": call.name, "skipped": "limit"}, f"Bỏ qua: tối đa {MAX_CALLS} lời gọi."
                continue
            try:
                parsed[i] = parse_arguments(call.name, call.arguments, tool_names if allowed is None else allowed)
            except ToolArgumentError as exc:
                entries[i], notes[i] = {"tool": call.name, "error": str(exc)}, f"Lỗi: {exc}."
        added: list[dict] = []
        searches = [(i, args) for i, args in parsed.items() if isinstance(args, SearchLaw)]
        if searches:
            for _, args in searches:  # the thinking panel (plan 2026-11-14-chat-thinking-steps)
                report_step(f"Tìm thêm: “{args.query}”")
            found, room, steps = await search(state, question, chunks, [args for _, args in searches], room)
            if reserve["left"]:
                for lane in range(1, len(searches) + 1):
                    rescued = await rescue(state, [*chunks, *found], steps, f"S{lane}", reserve["left"])
                    found += rescued
                    reserve["left"] -= sum(c.get("token_count") or 0 for c in rescued)
            by_id = {c["chunk_id"]: c for c in found}
            for lane, (i, args) in enumerate(searches, 1):
                # the passages of the seeds this call's lane found, each passage given to the first lane only
                mine = [by_id[cid] for s in steps if f"S{lane}" in s.get("units", []) for cid in s.get("added", [])
                        if cid in by_id and not any(by_id[cid] is a for a in added)]
                added += mine
                entries[i] = {"tool": "search_law", "args": args.model_dump(), "added": [c["label"] for c in mine],
                              **({"log": steps} if lane == 1 else {})}
            rest = [c for c in found if not any(c is a for a in added)]  # a seed that carried no lane
            if rest:
                added += rest
                entries[searches[0][0]]["added"] += [c["label"] for c in rest]
            for i, _ in searches:
                mine = [c for c in added if c["label"] in entries[i]["added"]]
                lane = f"S{[n for n, _ in searches].index(i) + 1}"
                left_out = list(dict.fromkeys(s["where"] for s in steps if s.get("skipped") == "budget"
                                              and lane in s.get("lanes", [])))[:MAX_CALLS] if reserve["left"] else []
                notes[i] = "\n".join(filter(None, [
                    "Đã thêm vào NGUỒN:\n" + format_context(numbered(mine)) if mine else "",
                    NO_ROOM.format(places="; ".join(left_out)) if left_out else ""])) or NOTHING_ADDED
        for i, args in parsed.items():
            if isinstance(args, ReadArticle):
                free = max(room, 0) + reserve["left"]
                read_added, left, entries[i], note = await read(state, [*chunks, *added], args, free)
                from_reserve = min(free - left, reserve["left"])
                reserve["left"] -= from_reserve
                room -= free - left - from_reserve
                added += read_added
                notes[i] = ((note + "\n" if note else "") + "Đã thêm vào NGUỒN:\n"
                            + format_context(numbered(read_added))) if read_added else note
        for i, args in parsed.items():
            if isinstance(args, SearchWeb) and web_turn is not None:
                if web_turn["calls"] >= settings.web_search_max_calls_per_turn:
                    entries[i], notes[i] = {"tool": "search_web", "skipped": "limit"}, WEB_LIMIT
                    continue
                web_turn["calls"] += 1
                entries[i], notes[i] = await web(state, args, web_turn["found"])
        for i, args in parsed.items():
            if isinstance(args, ProposeProductTax | ProposeTaxProfile) and action_turn is not None:
                entries[i], notes[i] = await propose(state, args, [*chunks, *added], action_turn)
        if "read_article" in tool_names and calls and (unread := unread_references(added, [*chunks, *added])):
            notes[-1] += UNREAD + "; ".join(unread)
        return added, room, entries, notes

    async def area_sources(state: TaxQAState, question: str, chunks: list[dict], wanted: list[tuple[str, str]],
                           room: int, review: ItemReview | None = None
                           ) -> tuple[dict, list, int, dict[str, dict]]:
        """Prompt v3: the areas are the lanes of one search, each expanded within an equal share of the room, so a
        long article of one tax never leaves another without a passage. Returns the log entry, the passages, the room
        left and for each area its queries and the labels of its passages. One area alone adds nothing: the retrieval
        before this step already searched it. `review` (v4): the searches come in order, several in one area."""
        entry: dict[str, Any] = {"round": 0, "auto": "tax_scope", "taxes": list(dict.fromkeys(c for c, _ in wanted)),
                                 "tools": []}
        if review is not None:
            entry |= {"items": review.named_items(), "steps": review.changed_steps()}
        if len(entry["taxes"] if review is None else wanted) < 2:
            return entry, [], room, {}
        if review is None:
            seen: dict[str, int] = {}
            ranked = []
            for code, query in wanted:
                ranked.append((seen.get(code, 0), code, query))
                seen[code] = seen.get(code, 0) + 1
            wanted = [(code, query) for _, code, query in sorted(ranked, key=lambda r: r[0])[:AREA_SEARCHES]]
        searches = [SearchLaw(query=query, tax_type=code) for code, query in wanted[:ITEM_SEARCHES]]
        alone, written = set(), {}
        if review is not None and settings.tax_qa_agent_tax_scope_law_words:
            # the searches of the items come first, in the order of the items
            lanes = next((i for i, s in enumerate(searches) if s.tax_type != review.asked), len(searches))
            area = DESCRIPTIONS[review.asked].split(",")[0].split("(")[0].strip()
            items = review.named_items()[:lanes]
            # v5: the model's law words for each item; v4: the hand-written table (domain/legal_terms.py)
            queries = ([f"{area} {words}" if words else None for words in review.item_law_words()[:lanes]]
                       if isinstance(review, ItemLawReview) else law_searches(question, items, area))
            for i, query in enumerate(queries):
                if query and query not in {s.query for s in searches}:
                    written[i] = searches[i].query
                    searches[i] = SearchLaw(query=query, tax_type=review.asked)
                    alone.add(i)
        for args in searches:
            report_step(f"Tìm thêm: “{args.query}”")
        # one retrieve for all of them: the lanes share its ranking pool and its concurrency limit
        found = await retrieve({**state, "request_units": search_lanes(question, searches, frozenset(alone)),
                                "lane_limits": True})
        if found.get("response"):  # the retrieve node turned a store failure into its safe answer
            raise RetrievalError("search failed")
        total = room + AREA_EXTRA_TOKENS
        known = {c["chunk_id"] for c in chunks}
        share = total // len(searches)
        added: list[dict] = []
        areas: dict[str, dict] = {}
        labels: dict[str, str] = {}
        empty: list[tuple] = []
        short: list[tuple] = []  # searches of what was asked that still miss a passage for lack of room
        asked = min(len(review.named_items()), len(searches)) if review is not None else 0
        for i, args in enumerate(searches, 1):
            mine = [c for c in found.get("candidates", []) if f"S{i}" in c.unit_ids]
            # a passage an earlier search added still belongs to this one, without taking one of its places
            shared = [labels[c.chunk_id] for c in mine if c.chunk_id in labels]

            async def seeds(_: dict, own: list = mine) -> dict:
                return {"candidates": own}
            passages, _, steps = await search_seeds(seeds, deps.retrieval, state, question, known | set(labels), [args],
                                                    share, AREA_PASSAGES)
            new = []
            for p in passages:
                labels[p.chunk_id] = f"C{len(chunks) + len(added) + 1}"
                new.append(labels[p.chunk_id])
                added.append(passage_entry(labels[p.chunk_id], p))
                total -= p.token_count
            area = areas.setdefault(args.tax_type, {"queries": [], "labels": []})
            area["queries"].append(args.query)
            area["labels"] += [label for label in [*shared, *new] if label not in area["labels"]]
            entry["tools"].append({"tool": "search_law", "args": args.model_dump(), "added": new, "shared": shared,
                                   **({"written": written[i - 1]} if i - 1 in written else {})})
            if late := ([s for s in steps if s.get("skipped") == "budget"]
                        if steps and steps[0].get("skipped") == "budget" else []):
                empty.append((entry["tools"][-1], area, late))
            elif (i <= asked and args.tax_type == review.asked and sum("added" in s for s in steps) < AREA_PASSAGES
                  and (late := [s for s in steps if s.get("skipped") == "budget"])):
                short.append((entry["tools"][-1], area, late))
        # A share was too small for what its search found: the best passage, from what the other areas left. Then the
        # second passage of a search on what was asked, at most one more share (17/12: the list that settles the rate
        # of a lease came second and had no room, while the other areas left 2000 tokens)
        for tool, area, late, limit in ([(*row, None) for row in empty] + [(*row, share) for row in short]
                                        if version in READ_RESERVE_VERSIONS else []):
            for p in await rescue(state, [*chunks, *added], [{**s, "lanes": ["S1"]} for s in late], "S1",
                                  total if limit is None else min(total, limit), best_only=limit is None):
                labels[p["chunk_id"]] = p["label"]
                added.append(p)
                total -= p.get("token_count") or 0
                tool["added"].append(p["label"])
                area["labels"].append(p["label"])
        return entry, added, max(min(total, room), 0), areas

    def area_gaps(turn: AgentTurn, areas: dict[str, dict]) -> list[str]:
        """The taxes of the checklist no statement concludes on: none cites a passage found for it or names it."""
        cited = {r.label for s in turn.statements for r in s.evidence}
        said = " ".join(s.text for s in turn.statements if s.evidence).lower()
        return [code for code in GAP_TAXES if code in areas and not cited & set(areas[code]["labels"])
                and not any(word in said for word in KEYWORDS[code])]

    async def tax_scope(state: TaxQAState, question: str, chunks: list[dict], room: int
                        ) -> tuple[dict, list, int, dict[str, dict]]:
        """Plan 2026-11-22 item 10: the taxes the transaction touches (one JSON call), each searched by its own code
        when there are several; the passages join the context of the first turn."""
        scope_version = settings.tax_qa_agent_tax_scope_prompt_version
        checklist = scope_version in SCOPE_REVIEWS
        codes = "\n".join(f"- {code}: {DESCRIPTIONS[code]}" for code in ALL_CODES if code != "OTHER")
        system, user = render_prompt("agent_tax_scope", scope_version, codes=codes, company=company(state),
                                     question=question)
        try:
            scope = await asyncio.wait_for(deps.gateway.structured_completion(
                "answer", system, user, SCOPE_REVIEWS.get(scope_version, TaxScope), trace=trace,
                node_name="agent_tax_scope", prompt_version=scope_version), timeout=bound(state))
            if checklist:
                by_item = scope if isinstance(scope, ItemReview) else None
                return await asyncio.wait_for(area_sources(state, question, chunks, scope.searches(), room, by_item),
                                              timeout=bound(state))
        except (LLMError, ValidationError, TimeoutError) as exc:
            return {"round": 0, "auto": "tax_scope", "error": type(exc).__name__}, [], room, {}
        except (JevUnavailableError, RetrievalError, OSError) as exc:
            if not checklist:
                raise
            # the answer still has the passages retrieved for the question and the agent's own searches
            return {"round": 0, "auto": "tax_scope", "error": type(exc).__name__}, [], room, {}
        picked: dict[tuple[str, str], SearchLaw] = {}  # v2: one tax may hold several aspects, a repeat is dropped
        for item in scope.taxes:
            key = (item.tax_type, " ".join(item.query.lower().split()))
            if item.tax_type != "OTHER" and key not in picked and len(picked) < SCOPE_TAXES:
                picked[key] = SearchLaw(query=item.query, tax_type=item.tax_type)
        entries, added = [], []
        if len(picked) > 1:
            batches = list(picked.values())
            for start in range(0, len(batches), MAX_SEARCHES):
                batch = batches[start:start + MAX_SEARCHES]
                found, room, _ = await search(state, question, [*chunks, *added], batch, room)
                added += found
                entries += [{"tool": "search_law", "args": args.model_dump(),
                             **({"added": [c["label"] for c in found]} if i == 0 else {})}
                            for i, args in enumerate(batch)]
        return {"round": 0, "auto": "tax_scope", "taxes": [a.tax_type for a in picked.values()],
                "tools": entries}, added, room, {}

    async def action_check(state: TaxQAState, question: str, chunks: list[dict], current: Any, kinds: list[str],
                           action_turn: dict) -> dict:
        """plan 2026-11-22 1(b): one structured call after the answer decides whether it calls for a change; code then
        proposes through the same checks as a tool call. A failure keeps the answer without a proposal."""
        step = time.perf_counter()
        answer = "\n".join(f"- {s.text}" for s in current.statements) or "(không có ý nào)"
        check_version = settings.tax_qa_agent_action_check_prompt_version
        system, user = render_prompt("agent_action_check", check_version, company=company(state), question=question,
                                     answer=answer, context=format_context(numbered(chunks)))
        try:
            decision = await asyncio.wait_for(deps.gateway.structured_completion(
                "answer", system, user, ActionCheck, trace=trace, node_name="agent_action_check",
                prompt_version=check_version), timeout=bound(state))
        except (LLMError, ValidationError, TimeoutError) as exc:
            return {"error": type(exc).__name__}
        made = []
        for name, args in [("propose_product_tax", decision.product_tax),
                           ("propose_tax_profile", decision.tax_profile)]:
            if args is not None and name in kinds:
                entry, _ = await propose(state, args, chunks, action_turn)
                made.append(entry)
        return {"proposals": made, "seconds": round(time.perf_counter() - step, 1)}

    async def agent_research_tools(state: TaxQAState) -> dict[str, Any]:
        """agent_research for prompt v5 (spec 2026-11-18-agent-tools): one conversation; each model turn calls tools
        or answers. Same rounds, time thresholds and fallbacks as v4: a turn without time for a round after it gets
        tool_choice "none", and a round ending on tool calls gets one answer turn if it can still finish."""
        started = time.perf_counter()
        question = agent_question(state)
        chunks = quoted_chunks(state.get("context_chunks", []))
        room = settings.max_context_tokens + settings.tax_qa_agent_extra_context_tokens - sum(
            c.get("token_count") or len(c["content"]) // 3 for c in chunks if c.get("context_role") != "pinned")
        search_need = (settings.tax_qa_agent_search_seconds + settings.tax_qa_agent_call_seconds
                       + settings.tax_qa_agent_check_seconds)
        cited, room, memory, case_log = await case_sources(state, chunks, room)
        if memory is not None:
            chunks, state = [*chunks, *cited], {**state, "user_memory": memory}
        scope_log, scoped, areas = None, [], {}
        if settings.tax_qa_agent_tax_scope and has_time(state, deadline, settings.tax_qa_agent_call_seconds
                                                        + search_need):
            scope_log, added, room, areas = await tax_scope(state, question, chunks, room)
            chunks = [*chunks, *added]
            scoped = [(t["args"]["tax_type"], t["args"]["query"]) for t in scope_log.get("tools") or []]
        pinned = has_rules(state.get("vat_rules"))
        rounds = min(MAX_ROUNDS, settings.tax_qa_vat_rules_search_rounds) if pinned else MAX_ROUNDS
        system, user = render_prompt("agent_answer", version, fields=FIELD_GUIDE, on_date=date_line(state),
                                     company=company(state), question=question,
                                     context=format_context(numbered([*chunks, *file_sources(state)])))
        system += rules_for_files(state)
        if "read_article" in tool_names and (unread := unread_references(chunks, chunks)):
            user += UNREAD + "; ".join(unread)  # what read_article can follow in the context already retrieved
        items = (scope_log or {}).get("items") or [] if areas else []
        if areas:
            user += AREA_NOTE.format(areas="\n".join(
                f"- {DESCRIPTIONS[code]}: {'; '.join(area['queries'])} → "
                + ("".join(f"[{label}]" for label in area["labels"]) or "không thêm được đoạn mới")
                for code, area in areas.items()))
            if len(items) > 1:
                user += ITEM_NOTE.format(items="; ".join(items))
            if steps := scope_log.get("steps"):
                user += STEP_NOTE.format(steps="; ".join(DUTY_STEPS[step] for step in steps))
        elif len(scoped) > 1:
            user += SCOPE_NOTE.format(aspects="; ".join(f"{DESCRIPTIONS[code]}: {query}" for code, query in scoped))
        messages: list[dict[str, Any]] = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        turns, log, current, pending = [], [x for x in (case_log, scope_log) if x], None, False
        mine = turn_tools(state)
        web_turn: dict[str, Any] = {"found": [], "calls": 0, "open": False, "offered": list(mine)}
        action_turn: dict[str, Any] = {"proposed": [], "count": 0}
        reserve = {"left": settings.tax_qa_agent_read_reserve_tokens if version in READ_RESERVE_VERSIONS else 0}
        def web_left() -> bool:
            return web_ready and web_turn["calls"] < settings.web_search_max_calls_per_turn

        async def code_web(reason: str, context: list[dict], round_no: int) -> str:
            """Code calls the web; the model only writes the query, offered search_web alone and made to call it (the
            question itself found Q&A pages without document numbers, 0/6, WEB_SEARCH_20261122 web_gaps_other). Any
            failure → the question. Returns the results for the model, "" when the search found nothing."""
            web_turn["calls"] += 1
            query, source = state["question"][:WEB_QUERY_CHARS], "question"
            try:
                written = await asyncio.wait_for(deps.gateway.tool_completion(
                    "answer", context, offered(["search_web"]), final_cls, tool_choice="required", trace=trace,
                    node_name="agent_web_query", prompt_version=version), timeout=bound(state))
                args = [parse_arguments(c.name, c.arguments, ["search_web"]) for c in written.calls[:1]]
                if args and isinstance(args[0], SearchWeb) and args[0].query.strip():
                    query, source = args[0].query, "model"
            except (LLMError, ValidationError, TimeoutError, ToolArgumentError):
                pass
            before = len(web_turn["found"])
            entry, note = await web(state, SearchWeb(query=query), web_turn["found"])
            log.append({"round": round_no, "auto": reason, "query_from": source, "tools": [entry]})
            return note if len(web_turn["found"]) > before else ""

        if settings.tax_qa_agent_web_for_unclassified_tax and web_left() and state.get("tax_type") == "OTHER":
            # plan 2026-11-22 item 5: a tax the corpus has no code for is the one sign that told a missing document
            # from a missing detail (WEB_SEARCH_20261122 coverage_probe); code calls the web, the model never had to.
            if note := await code_web("unclassified_tax", messages, 0):
                messages[1]["content"] += WEB_FIRST + note

        def tool_list() -> list[str]:
            web_open = web_ready and web_turn["open"] and web_turn["calls"] < settings.web_search_max_calls_per_turn
            return [*mine, "search_web"] if web_open else list(mine)

        async def ask(choice: str):
            # The first turn is unbounded here, as in v4 (the outer deadline covers it).
            web_turn["offered"] = tool_list()
            specs = offered(web_turn["offered"])
            return await asyncio.wait_for(deps.gateway.tool_completion(
                "answer", messages, specs, final_cls, tool_choice=choice if specs else "none", trace=trace,
                node_name="agent_research", prompt_version=version), timeout=bound(state) if turns else None)

        def answer_all(calls: list, note: str) -> None:
            messages.extend({"role": "tool", "tool_call_id": c.id, "content": note} for c in calls)

        loop, sent_back = rounds + 1, False
        if settings.tax_qa_agent_draft_first:
            # A draft from the first context before any tool result comes in (TimeoutError raises, as a first turn).
            step = time.perf_counter()
            try:
                reply = await ask("none")
            except (LLMError, ValidationError) as exc:
                record("agent_research_failed", {"round": "draft", "error": type(exc).__name__}, step)
                return {"response": response(state, answer=GENERATION_FAILED_ANSWER, status="error",
                                             error_code="answer_unavailable")}
            current = reply.parsed.as_turn()
            turns.append(current.model_dump())
            web_turn["open"] = web_turn["open"] or bool(current.missing)
            if current.missing and rounds:
                messages += [{"role": "assistant", "content": reply.parsed.model_dump_json()},
                             {"role": "user", "content": DRAFT_FIRST}]
            else:
                loop = 0
        for round_no in range(loop):
            left = rounds - round_no
            allow = bool(left) and has_time(state, deadline, settings.tax_qa_agent_plan_seconds + search_need)
            if left and not allow:
                log.append({"round": round_no + 1, "skipped": "time_budget", "before_turn": True})
            step = time.perf_counter()
            try:
                reply = await ask("auto" if allow else "none")
            except (LLMError, ValidationError, TimeoutError) as exc:
                if not turns and isinstance(exc, TimeoutError):
                    raise
                record("agent_research_failed", {"round": round_no, "error": type(exc).__name__}, step)
                if not turns:
                    return {"response": response(state, answer=GENERATION_FAILED_ANSWER, status="error",
                                                 error_code="answer_unavailable")}
                break
            if reply.parsed is not None:
                pending = False
                turns.append(reply.parsed.as_turn().model_dump())
                if sent_back and not reply.parsed.statements:
                    break  # the rewrite lost what the first answer had grounded: keep that one
                current = reply.parsed.as_turn()
                check = allow and not sent_back and bool(current.statements)
                gaps = area_gaps(current, areas) if check else []
                loose = item_gaps(current, items) if check and len(items) > 1 else []
                if (gaps or loose) and has_time(state, deadline, settings.tax_qa_agent_plan_seconds + search_need):
                    sent_back = True
                    log.append({"round": round_no + 1, "auto": "scope_gaps", "gaps": gaps,
                                **({"items": loose} if loose else {})})
                    ask_again = [AREA_GAPS.format(areas="; ".join(DESCRIPTIONS[code] for code in gaps))] if gaps else []
                    ask_again += [ITEM_GAPS.format(items="; ".join(loose))] if loose else []
                    messages += [{"role": "assistant", "content": reply.parsed.model_dump_json()},
                                 {"role": "user", "content": "\n".join(ask_again)}]
                    continue
                break
            pending = True
            turns.append({"tool_calls": [{"name": c.name, "arguments": c.arguments} for c in reply.calls]})
            messages.append(reply.message)
            if not has_time(state, deadline, search_need):
                log.append({"round": round_no + 1, "skipped": "time_budget"})
                answer_all(reply.calls, NO_TIME_FOR_TOOLS)
                break
            step = time.perf_counter()
            try:
                added, room, entries, notes = await asyncio.wait_for(
                    run_calls(state, question, chunks, reply.calls, room, web_turn["offered"], web_turn,
                              action_turn, reserve),
                    timeout=bound(state))
            except (TimeoutError, JevUnavailableError, RetrievalError, OSError) as exc:
                failed = ("timeout" if isinstance(exc, TimeoutError) else "jev" if isinstance(exc, JevUnavailableError)
                          else "retrieval")
                if failed == "timeout":
                    record("agent_search_failed", {"round": round_no + 1, "error": "timeout"}, step)
                log.append({"round": round_no + 1, "failed": failed})
                answer_all(reply.calls, TOOL_FAILED)
                break
            messages.extend({"role": "tool", "tool_call_id": c.id, "content": note}
                            for c, note in zip(reply.calls, notes, strict=True))
            web_turn["open"] = web_turn["open"] or opens_web(entries, added,
                                                             settings.tax_qa_agent_web_on_provincial_rule)
            if settings.tax_qa_agent_web_on_provincial_rule and web_left() and (rule := provincial_rule(added)):
                # PROVINCIAL_WEB_20261123: offered search_web after this passage, the model searched the corpus again
                # (web_06, 0/2); the rule never fired where the corpus held the answer, so code calls the web.
                # The matched sentence stays out of the prompt: in a fee annex it may be another fee's row (web_06
                # matched "bình tuyển, công nhận"); the question names the subject, the log keeps the sentence.
                context = [messages[0], {"role": "user", "content": messages[1]["content"] + WEB_PROVINCIAL_QUERY}]
                note = await code_web("provincial_rule", context, round_no + 1)
                log[-1]["rule"] = rule[:200]
                if note:
                    messages[-1]["content"] += WEB_PROVINCIAL + note
            log.append({"round": round_no + 1, "tools": entries,
                        "searches": [e["args"] for e in entries if e.get("tool") == "search_law" and "args" in e],
                        "added": [f"{c['label']} {c['document_number']} | {c['structure_path']}" for c in added],
                        "seconds": round(time.perf_counter() - step, 1)})
            numbers = documents(added)
            report_step(f"Đọc thêm {len(added)} đoạn từ {listing(numbers)}, soạn lại" if added and numbers
                        else "Không tìm thêm được đoạn mới")
            chunks = [*chunks, *added]
        answer_turn = None
        if pending and turns:
            # The round ended on tool calls: one turn answers from the sources already read, if it can still finish.
            answer_turn = "no_time"
            if has_time(state, deadline, settings.tax_qa_agent_call_seconds):
                step = time.perf_counter()
                try:
                    reply = await ask("none")
                except (LLMError, ValidationError, TimeoutError) as exc:
                    record("agent_research_failed", {"round": "answer", "error": type(exc).__name__}, step)
                    answer_turn = "failed"
                else:
                    current = reply.parsed.as_turn()
                    turns.append(current.model_dump())
                    answer_turn = "ran"
        if current is None:  # no answer turn completed: no statement, the turn says it found no basis
            empty = {"cases": [], "statements": [], "clarification": None, "clarification_field": None,
                     "clarification_options": [], "missing": []}
            current = final_cls.model_validate(
                {**empty, **({"missing_related": []} if version in RELATED_VERSIONS else {})}).as_turn()
        if version in ACTION_TALK_VERSIONS:
            current = without_action_talk(current)
        kinds = [name for name in mine if name in ACTION_TOOLS]
        checked = None
        if (settings.tax_qa_agent_action_check and kinds and not action_turn["count"]
                and has_time(state, deadline, settings.tax_qa_agent_call_seconds)):
            checked = await action_check(state, question, chunks, current, kinds, action_turn)
        # what this user's turn could call (actions need role, ERP, products) first, so a cut excerpt keeps it: plan
        # 2026-11-22 1(a), 0/12 proposals could not tell "not offered" from "not called"
        record("agent_research", {"turns": len(turns), "offered": mine, "proposed": action_turn["count"],
                                  **({"action_check": checked} if checked is not None else {}),
                                  "searches": log, "context": len(chunks), "context_ids": context_ids(chunks),
                                  "turn_outputs": turns, "tools": tool_names,
                                  **({"web_results": len(web_turn["found"])} if web_turn["calls"] else {}),
                                  **({"answer_turn": answer_turn} if answer_turn else {})}, started)
        return {"agent_chunks": chunks, "agent_turns": turns, "agent_turn": current.model_dump(),
                "agent_searches": log, "agent_web": web_turn["found"],
                "agent_actions": action_turn["proposed"],
                **({"user_memory": memory} if memory is not None else {})}  # the labels, for check and revision

    async def agent_research(state: TaxQAState) -> dict[str, Any]:
        started = time.perf_counter()
        question = agent_question(state)  # the owed request, the user's reply and the turns a follow-up continues
        chunks = quoted_chunks(state.get("context_chunks", []))
        # Pinned VAT rules have their own budget (spec 2026-11-02 §4): they never shrink the room for searches.
        room = settings.max_context_tokens + settings.tax_qa_agent_extra_context_tokens - sum(
            c.get("token_count") or len(c["content"]) // 3 for c in chunks if c.get("context_role") != "pinned")
        # A search round must leave time for the answer turn after it and for the check of that answer: a round that
        # crowded the check out timed out or went unchecked (14/11: 24 timeouts, 40 skipped checks in 406 turns).
        # The revision keeps its own threshold (spec §6.1), else the second round would almost never run.
        search_need = (settings.tax_qa_agent_search_seconds + settings.tax_qa_agent_call_seconds
                       + settings.tax_qa_agent_check_seconds)
        cited, room, memory, case_log = await case_sources(state, chunks, room)
        if memory is not None:
            chunks, state = [*chunks, *cited], {**state, "user_memory": memory}
        turns, log, previous, current = [], [case_log] if case_log else [], "", None
        # A turn with pinned VAT rules already holds the rate basis: fewer search rounds keep it inside the deadline.
        pinned = has_rules(state.get("vat_rules"))
        rounds = min(MAX_ROUNDS, settings.tax_qa_vat_rules_search_rounds) if pinned else MAX_ROUNDS

        async def ask(left: int, previous: str) -> AgentTurn:
            system, user = render_prompt(
                "agent_answer", version, fields=FIELD_GUIDE, on_date=date_line(state), company=company(state),
                question=question, rounds_left=f"{left}" + ("" if left else NO_SEARCH_LEFT),
                previous=previous, context=format_context(numbered([*chunks, *file_sources(state)])))
            system += rules_for_files(state)
            # The first turn is unbounded here (the outer deadline covers it; without it there is nothing to answer
            # with); later turns must leave the margin.
            return await asyncio.wait_for(deps.gateway.structured_completion(
                "answer", system, user, turn_cls, trace=trace, node_name="agent_research", prompt_version=version),
                timeout=bound(state) if turns else None)

        for round_no in range(rounds + 1):
            left = rounds - round_no
            if react and left and not has_time(state, deadline, settings.tax_qa_agent_plan_seconds + search_need):
                # A search turn writes no answer: when the round after it cannot fit, this turn must answer.
                log.append({"round": round_no + 1, "skipped": "time_budget", "before_turn": True})
                left = 0
            step = time.perf_counter()
            try:
                current = await ask(left, previous)
            except (LLMError, ValidationError, TimeoutError) as exc:
                if not turns and isinstance(exc, TimeoutError):
                    raise
                record("agent_research_failed", {"round": round_no, "error": type(exc).__name__}, step)
                if not turns:
                    return {"response": response(state, answer=GENERATION_FAILED_ANSWER, status="error",
                                                 error_code="answer_unavailable")}
                current = turn_cls.model_validate(turns[-1])  # the last turn the model completed
                break
            turns.append(current.model_dump())
            if not current.searches or not left:
                break
            if not has_time(state, deadline, search_need):
                log.append({"round": round_no + 1, "skipped": "time_budget"})
                previous = draft(current, [], [])
                break
            step = time.perf_counter()
            for s in current.searches[:MAX_SEARCHES]:  # the thinking panel (plan 2026-11-14-chat-thinking-steps)
                report_step(f"Tìm thêm: “{s.query}”")
            try:
                added, room, steps = await asyncio.wait_for(
                    search(state, question, chunks, current.searches, room), timeout=bound(state))
            except (TimeoutError, JevUnavailableError, RetrievalError, OSError) as exc:
                failed = ("timeout" if isinstance(exc, TimeoutError) else "jev" if isinstance(exc, JevUnavailableError)
                          else "retrieval")
                if failed == "timeout":
                    record("agent_search_failed", {"round": round_no + 1, "error": "timeout"}, step)
                log.append({"round": round_no + 1, "failed": failed})
                previous = draft(current, [], [])
                break
            log.append({"round": round_no + 1, "searches": [s.model_dump() for s in current.searches],
                        "added": [f"{c['label']} {c['document_number']} | {c['structure_path']}" for c in added],
                        "log": steps, "seconds": round(time.perf_counter() - step, 1)})
            numbers = documents(added)
            report_step(f"Đọc thêm {len(added)} đoạn từ {listing(numbers)}, soạn lại" if added and numbers
                        else "Không tìm thêm được đoạn mới")
            chunks = [*chunks, *added]
            previous = draft(current, current.searches, added)
        answer_turn = None
        if react and turns and unanswered(current):
            # The round ended on a search turn (ReAct form keeps no draft answer): one turn answers from the sources
            # already read, if it can still finish; else the turn has no statement and says it found no basis.
            answer_turn = "no_time"
            if has_time(state, deadline, settings.tax_qa_agent_call_seconds):
                step = time.perf_counter()
                try:
                    current = await ask(0, previous)
                except (LLMError, ValidationError, TimeoutError) as exc:
                    record("agent_research_failed", {"round": "answer", "error": type(exc).__name__}, step)
                    answer_turn = "failed"
                else:
                    turns.append(current.model_dump())
                    answer_turn = "ran"
        # Every turn in full: a 500-character model-output excerpt hid the cases and missing list (DIAGNOSIS 31/10).
        record("agent_research", {"turns": len(turns), "searches": log, "context": len(chunks),
                                  "turn_outputs": turns, **({"answer_turn": answer_turn} if answer_turn else {})},
               started)
        return {"agent_chunks": chunks, "agent_turns": turns, "agent_turn": current.model_dump(),
                "agent_searches": log, **({"user_memory": memory} if memory is not None else {})}

    async def agent_check(state: TaxQAState) -> dict[str, Any]:
        started = time.perf_counter()
        question = agent_question(state)
        current = turn_cls.model_validate(state["agent_turn"])
        chunks = state["agent_chunks"]
        kept, dropped = verify_statements(current, [*chunks, *file_sources(state)], question, known=known(state))
        review = None
        if kept and not has_time(state, deadline, settings.tax_qa_agent_check_seconds):
            review = {"skipped": "time_budget", "flagged": []}
        elif kept:
            listing = "\n\n".join(f"Statement {n}: {s['text']}\nCâu nguồn được trích:\n"
                                  + "\n".join(f"- {q}" for q in s["quotes"]) + recomputed_line(s)
                                  for n, s in enumerate(kept, 1))
            system, user = render_prompt("agent_check", check_version, question=question, company=company(state),
                                         statements=listing)
            try:
                result = await asyncio.wait_for(deps.gateway.structured_completion(
                    "verify", system, user, CheckResult, trace=trace, node_name="agent_check",
                    prompt_version=check_version),
                    timeout=bound(state))
            except (LLMError, ValidationError, TimeoutError) as exc:
                record("agent_check_failed", {"error": type(exc).__name__}, started)
                review = {"failed": True, "flagged": []}
            else:
                # Feedback only: a flag is sent back to the model that holds the whole task, never deleted here.
                flags = [v for v in result.verdicts if not v.supported and 1 <= v.statement <= len(kept)]
                review = {"verdicts": [v.model_dump() for v in result.verdicts], "revised": False,
                          "flagged": [{"statement": v.statement, "text": kept[v.statement - 1]["text"],
                                       "problem": v.problem} for v in flags]}
        uncovered = uncovered_products(state, [s["text"] for s in kept] + [current.clarification or ""]) if kept \
            else []
        if uncovered:
            # Several products and one left out (09/11): sent back to the model once, like a checker flag.
            review = {**(review or {"flagged": []}), "uncovered": uncovered}
        # A cited statement code removed is sent back once too (011, 11/11: the 1,6 tỷ cap was lost with a figure the
        # model computed). One citing nothing is the model's own note that the source lacks something (002, 012, 022,
        # 044): a revision cannot ground it. With nothing kept the checker never ran, so a revision stays unchecked.
        cited = {s.text for s in current.statements if s.evidence}
        lost = [d for d in dropped if d["text"] in cited]
        if lost:
            review = {**(review or {"flagged": [], "skipped": "no_statements"}), "dropped": lost}
        record("agent_check", {"kept": len(kept), "dropped": [d["reason"] for d in dropped],
                               "flagged": len((review or {}).get("flagged", [])), "uncovered": uncovered,
                               "checker": "skipped" if review and review.get("skipped")
                               else "failed" if review and review.get("failed") else "ran" if review else "none"},
               started)
        return {"agent_kept": kept, "agent_dropped": dropped, "agent_review": review}

    async def agent_revise(state: TaxQAState) -> dict[str, Any]:
        started = time.perf_counter()
        question = agent_question(state)
        review = state["agent_review"]
        if not has_time(state, deadline, settings.tax_qa_agent_revise_seconds):
            record("agent_revise", {"skipped": "time_budget"}, started)
            return {"agent_review": {**review, "revise_skipped": "time_budget"}}
        chunks = state["agent_chunks"]
        notes = "\n".join([*(f"- Statement {f['statement']} «{f['text']}»: {f['problem']}" for f in review["flagged"]),
                           *(f"- Statement «{d['text']}» đã bị code loại khỏi câu trả lời: {DROP_NOTES[d['reason']]}"
                             + (show_the_sum(d)
                                if version in SHOWN_SUM_VERSIONS and d["reason"] == "amount_not_in_quotes" else "")
                             for d in review.get("dropped", []))])
        if review.get("uncovered"):
            notes = "\n".join(filter(None, [notes, (
                "- Chưa có statement nào nói riêng về sản phẩm: " + ", ".join(review["uncovered"])
                + ". Thêm statement có dẫn nguồn, gọi đúng tên sản phẩm; chưa đủ dữ kiện thì nêu rõ cần biết gì.")]))
        system, user = render_prompt(
            "agent_revise", version, fields=FIELD_GUIDE, on_date=date_line(state), company=company(state),
            question=question, previous=json.dumps(state["agent_turn"], ensure_ascii=False), notes=notes,
            context=format_context(numbered([*chunks, *file_sources(state)])))
        system += rules_for_files(state)
        try:
            revised = await asyncio.wait_for(deps.gateway.structured_completion(
                "answer", system, user, answer_schema, trace=trace, node_name="agent_revise", prompt_version=version),
                timeout=bound(state))
        except (LLMError, ValidationError, TimeoutError) as exc:
            record("agent_revise", {"failed": type(exc).__name__}, started)
            return {"agent_review": {**review, "revise_failed": True}}
        if isinstance(revised, AgentAnswer):
            revised = revised.as_turn()
        if version in ACTION_TALK_VERSIONS:
            revised = without_action_talk(revised)
        kept, dropped = verify_statements(revised, [*chunks, *file_sources(state)], question, known=known(state),
                                          earlier=turn_cls.model_validate(state["agent_turn"]))
        flagged = {f["text"] for f in review.get("flagged", [])}
        survivors = [s for s in state.get("agent_kept", []) if s["text"] not in flagged]
        if version in KEEP_UNFLAGGED_VERSIONS and not kept and survivors and not revised.clarification:
            record("agent_revise", {"emptied": True, "kept_previous": len(survivors),
                                    "turn_output": revised.model_dump()}, started)
            return {"agent_kept": survivors, "agent_turns": [*state.get("agent_turns", []), revised.model_dump()],
                    "agent_review": {**review, "revised": True, "revise_emptied": True}}
        uncovered = uncovered_products(state, [s["text"] for s in kept] + [revised.clarification or ""])
        record("agent_revise", {"kept": len(kept), "dropped": [d["reason"] for d in dropped],
                               "uncovered": uncovered, "turn_output": revised.model_dump()}, started)
        return {"agent_turn": revised.model_dump(), "agent_turns": [*state.get("agent_turns", []),
                                                                    revised.model_dump()],
                "agent_kept": kept, "agent_dropped": dropped,
                "agent_review": {**review, "revised": True, "uncovered": uncovered}}

    async def agent_respond(state: TaxQAState) -> dict[str, Any]:
        started = time.perf_counter()
        kept = list(state.get("agent_kept", []))
        calculation = state.get("cit_calculation")
        if added := guaranteed_statement(calculation, kept, state["agent_chunks"]):
            # The calculator computed the tax and no statement states it: code states it, citing the formula.
            kept.append(added)
        period = state.get("period_tax")
        period_added = period_statements(period, kept, state["agent_chunks"])  # spec 2026-11-16 §7, the same way
        kept += period_added
        final = turn_cls.model_validate(state["agent_turn"])
        if computed_from_erp(period, calculation):  # spec 2026-11-16: data gaps are asked for, not missing law
            final = final.model_copy(update={"missing": without_data_gaps(final.missing)})
        result = build_response_fields(final, kept,
                                       state.get("agent_dropped", []), state.get("agent_review"),
                                       [*state["agent_chunks"], *file_sources(state)], state.get("agent_searches", []))
        if calculation:
            result["citation_check"]["calculator"] = {
                key: calculation[key] for key in ("status", "tax_year", "rate", "conditional_rate", "amount", "missing",
                                                   "assumption", "rule_ids", "provisional_source")
            } | {"statement_added": bool(added)}
            if calculation["status"] == "needs_expert":
                result["caveats"] = [*result["caveats"], "Máy tính thuế TNDN của hệ thống chưa ra số tiền vì "
                                     + "; ".join(expert_reasons(calculation)) + "; cần chuyên gia xác nhận."]
                result["needs_expert"] = True
                result["confidence"] = min(result["confidence"], INSUFFICIENT_CONFIDENCE_CAP)
        if has_lists(state.get("vat_rules")) and result["status"] == "answered":
            # The match of the product against the pinned lists rests on its ERP name and description (spec
            # 2026-11-02 §4, option A); a note, not a reason to call an expert. Only an answer matched a product
            # against a list: not a question back, and not when only the rates (Điều 9) were valid.
            result["caveats"] = [*result["caveats"], VAT_RULES_CAVEAT]
        if period and not period.get("denied"):
            result["citation_check"]["period_tax"] = {
                "span": period["span"], "statements_added": len(period_added),
                "taxes": {t: {"status": r["status"], "amount": r.get("amount")} for t, r in period["taxes"].items()}}
        result["caveats"] = [*result["caveats"], *period_caveats(period, calculation)]
        ask = period_clarification(period, calculation, state.get("company_context"))
        if ask and result["status"] == "answered":
            # what the user may add for a more exact figure: the "cần bổ sung" block, apart from the legal answer.
            # It lists every figure the code could not read (live 16/11: the model's own one-line question about the
            # prior-year revenue hid the rest), so it replaces a question the model wrote beside its statements.
            result["clarification"] = ask
            # the request stays open for those figures (task_context.open_requests: an answered turn with a pending
            # field), so the user's reply continues it (live 16/11: "Bổ sung: thuế GTGT đầu vào … 25 triệu" failed as
            # new work picking an answered request)
            result["clarification_field"] = "details"
            result.pop("clarification_options", None)
        elif (calculation and calculation["status"] == "missing_inputs" and result["status"] == "answered"
              and not result.get("clarification_field")):
            # The calculator still lacks the user's figures, so the answer asks for them even when the model wrote
            # that ask into the answer rather than as a question: the request stays open (live 15/11: the reply
            # "DT 2026 14 tỷ, chi phí 12 tỷ …" was refused as new work picking an answered request)
            result["clarification_field"] = "details"
        summary = period_summary(period, calculation)
        if summary and result["status"] == "answered":
            # code's table first: tax | provisional amount | deadline (feedback 16/11), then the explanation
            result["answer"] = summary + "\n\n" + result["answer"]
        uncovered = (state.get("agent_review") or {}).get("uncovered") or []
        if uncovered and result["status"] == "answered":
            # Still left out after the one revision: the answer says so instead of passing for a full one.
            result["answer"] += "\n\nChưa có kết luận cho: " + ", ".join(uncovered) + "."
            result["needs_expert"] = True
            result["confidence"] = min(result["confidence"], INSUFFICIENT_CONFIDENCE_CAP)
        if result["status"] == "answered" and amount_lost(
                state.get("requested_outputs", []), state.get("agent_dropped", []),
                [s["text"] for s in kept] + ([summary] if summary else [])):
            result["answer"] += "\n\n" + AMOUNT_LOST_NOTE
            result["needs_expert"] = True
            result["confidence"] = min(result["confidence"], INSUFFICIENT_CONFIDENCE_CAP)
        found = state.get("agent_web") or []
        if found:  # spec 2026-11-20-web-search §4.4: references beside the answer, never among its citations
            result["web_sources"] = web_sources(found)
            lacking = sorted({d["number"] for e in found for d in e["documents"] if d["in_corpus"] is False})
            result["citation_check"]["web"] = {"results": len(found), "missing_documents": lacking}
            if lacking:
                result["caveats"] = [*result["caveats"], WEB_CAVEAT]
        if final.missing and not found and result["status"] in ("answered", "insufficient_evidence"):
            # the "Tìm thêm trên web" button (web_lookup.py): the laws' names only, never the name of the user's file
            laws = source_names(state["agent_chunks"])
            result["_web_missing"] = [readable(m, laws) for m in final.missing]
        proposals = state.get("agent_actions") or []
        if proposals and result["status"] in ("answered", "insufficient_evidence"):  # spec ...-actions §3.3
            # Without a cited statement only the profile kind shows: what the user stated needs no legal basis (§3.1).
            shown = [row for row in proposals if result["status"] == "answered" or row["kind"] == PROFILE_KIND]
            if shown:
                now = datetime.now(UTC)
                result["actions"] = [action_card(row, now) for row in shown]
                if result["status"] == "answered":
                    result["answer"] += "\n\n" + ACTION_CARD_LINE.format(
                        labels=", ".join(r["label"] for r in shown),
                        titles="; ".join(title(r["kind"], r["target"]) for r in shown))
                if result["status"] == "insufficient_evidence":
                    result["answer"] += "\n\n" + PROFILE_CARD_LINE.format(labels=", ".join(r["label"] for r in shown))
        record("agent_respond", {"status": result["status"]}, started)
        return {"response": response(state, **result)}

    return {"agent_research": agent_research_tools if tools else agent_research, "agent_check": agent_check,
            "agent_revise": agent_revise,
            "agent_respond": agent_respond}
