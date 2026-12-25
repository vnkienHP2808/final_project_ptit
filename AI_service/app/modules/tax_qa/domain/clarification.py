"""Render follow-up questions from an allowlist, never from model-authored advice."""

from typing import Literal, get_args

CLARIFICATION_ANSWER = (
    "Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau."
)
MissingField = Literal[
    "tax_method",
    "revenue",
    "taxable_income",
    "related_party",
    "business_type",
    "industry",
    "product",
    "product_form",
    "product_composition",
    "purpose",
    "tax_period",
    "application_date",
    "transaction_type",
    "performance_status",
    "document",
    "seller_type",
    "seller_invoice",
    "accounting_regime",
    "unit_accounting",
    "recipient_residency",
    "details",
]
SpecificMissingField = Literal[tuple(f for f in get_args(MissingField) if f != "details")]

# Field names are a closed vocabulary. Without a meaning per name the model files a fact under the nearest label
# (taxable income became `tax_method`, "not a subsidiary/no related party" became `business_type`), and a later
# clarification then asks the wrong question. Every name has one meaning here; tests keep this table complete.
FIELD_GUIDE_VERSION = "v1"
FIELD_MEANINGS: dict[str, str] = {
    "tax_method": "phương pháp tính thuế đang áp dụng (khấu trừ, trực tiếp, tỷ lệ trên doanh thu); "
                  "không dùng cho số liệu",
    "revenue": "doanh thu; ghi rõ kỳ của số liệu trong reason (ví dụ năm trước liền kề)",
    "taxable_income": "thu nhập tính thuế của kỳ đang tính; khác doanh thu và lợi nhuận kế toán",
    "related_party": "là công ty con hoặc có quan hệ liên kết với doanh nghiệp khác hay không",
    "business_type": "loại hình: doanh nghiệp, hộ kinh doanh hay cá nhân kinh doanh",
    "industry": "ngành nghề, lĩnh vực hoạt động",
    "product": "hàng hóa hoặc dịch vụ cụ thể đang hỏi",
    "product_form": "dạng hàng và mức chế biến (thô, sơ chế, đã chế biến)",
    "product_composition": "thành phần, công dụng của hàng",
    "purpose": "mục đích sử dụng hàng hóa, tài sản hoặc khoản chi",
    "tax_period": "kỳ tính thuế đang hỏi",
    "application_date": "ngày áp dụng quy định cần tra cứu",
    "transaction_type": "loại giao dịch hoặc khoản tiền",
    "performance_status": "trạng thái, thời điểm bàn giao hàng hoặc hoàn thành dịch vụ",
    "document": "văn bản hoặc điều khoản cần tra cứu",
    "seller_type": "loại bên bán: tự sản xuất, bán tài sản cá nhân hay mua để bán lại",
    "seller_invoice": "loại hóa đơn bên bán cung cấp",
    "accounting_regime": "chế độ kế toán đang áp dụng",
    "unit_accounting": "địa điểm, chi nhánh hạch toán phụ thuộc hay độc lập",
    "recipient_residency": "người nhận thu nhập là cá nhân cư trú hay không cư trú",
    "details": "chỉ cho condition known khi không field nào ở trên đúng nghĩa; condition unknown không dùng details",
}
FACT_MEANINGS: dict[str, str] = {
    "revenue": "doanh thu; period ghi đúng kỳ của số đó",
    "taxable_income": "thu nhập tính thuế",
    "cost": "tổng chi phí được trừ khi tính thuế TNDN; period ghi đúng kỳ (năm, quý, tháng); không dùng cho một "
            "khoản chi lẻ như giá vốn hay lương",
    "other_income": "thu nhập khác ngoài bán hàng (lãi tiền gửi, thanh lý tài sản...); \"không có\" cũng ghi",
    "exempt_income": "thu nhập được miễn thuế TNDN; \"không có\" cũng ghi",
    "loss_carried": "lỗ các năm trước được kết chuyển sang kỳ này; \"không có\" cũng ghi",
    "vat_input_other": "thuế GTGT đầu vào của hóa đơn mua dịch vụ, chi phí khác (điện, nước, thuê mặt bằng…) ngoài "
                       "phiếu nhập hàng; quote giữ chữ \"đầu vào\"; \"không có\" cũng ghi",
    "vat_carried": "số thuế GTGT còn được khấu trừ của kỳ trước chuyển sang; \"không có\" cũng ghi",
    "pit_other": "thuế TNCN đã khấu trừ ngoài bảng lương (thưởng, thù lao…); quote giữ chữ \"ngoài bảng lương\"; "
                 "\"không có\" cũng ghi",
    "employer_insurance": "số BHXH, BHYT, BHTN phần doanh nghiệp đóng; quote giữ tên khoản bảo hiểm",
    "profit": "lợi nhuận kế toán",
    "related_party": "là công ty con hoặc có quan hệ liên kết hay không",
    "business_type": "loại hình kinh doanh",
    "tax_method": "phương pháp tính thuế, không phải số liệu",
    "industry": "ngành nghề",
    "location": "địa điểm kinh doanh",
    "unit_accounting": "địa điểm, chi nhánh hạch toán phụ thuộc hay độc lập",
    "product_form": "dạng hàng, mức chế biến",
    "product_composition": "thành phần hàng",
    "purpose": "mục đích sử dụng",
    "other": "dữ kiện khác không thuộc field nào ở trên",
}


def _glossary(meanings: dict[str, str]) -> str:
    return "\n".join(f"{name} = {meaning}" for name, meaning in meanings.items())


CASE_FIELD_GUIDE = (
    "\nFIELD_GUIDE v1: field của condition phải đúng nghĩa của dữ kiện mà điều kiện cần:\n"
    + _glossary(FIELD_MEANINGS)
    + "\nKhông gán dữ kiện của đại lượng này vào field của đại lượng khác. Khi kết luận cần một số liệu hay dữ"
    " kiện chưa có, condition của đúng dữ kiện đó là unknown và hỏi đúng field đó; không thay bằng dữ kiện khác"
    " (ví dụ không lấy doanh thu thay cho thu nhập tính thuế) và không tự suy ra từ dữ kiện khác.\n"
)
# Style applies only to a complete answer. Live 28/10 an unscoped version made the model state the rate while the
# taxable income was still unknown, which the case contract (ask, publish nothing) rightly rejected.
CASE_ANSWER_STYLE = """
Còn condition unknown thì luôn hỏi lại: needs_clarification=true, missing_field là field của condition đó,
statements=[]; không viết kết luận một phần (kể cả mức thuế đã xác định được) kèm câu hỏi.
Chỉ khi mọi condition đã known và trả lời: nếu mức được xét theo số liệu của một kỳ khác kỳ đang tính (ví dụ
doanh thu năm trước liền kề để xác định mức của năm nay), một statement nêu rõ số liệu và kỳ đó là căn cứ chọn
mức, kèm nguồn. Mỗi công thức hoặc phép tính chỉ nêu một lần; không lặp lại công thức ở statement khác.
"""
# answer v19 (spec 2026-10-30 §3.1): what is already determined is stated; only what depends on the unknown fact
# is withheld and asked for. Code drops a claim that cites the unknown branch's own sentence (unless it states that
# branch as a condition, "Nếu ... thì ...", without applying it) or states an amount.
# It replaces CASE_ANSWER_STYLE's "always ask, statements=[]" (spec §9 #5) and keeps its period/formula rules.
PER_PART_ANSWER_STYLE = """
Mỗi statement ghi unit_id của phần câu hỏi nó trả lời. Đánh giá và trả lời từng phần riêng:
- phần đủ nguồn: trả lời đầy đủ, có nguồn;
- phần hoàn toàn không có nguồn (source_missing): không viết statement cho phần đó; phần chỉ thiếu nguồn cho
  một ý phụ: vẫn viết statement cho các ý có nguồn, backend tự ghi chú phần còn thiếu;
- phần còn condition unknown: vẫn viết statement cho quy tắc chung, công thức và kết luận chỉ dựa vào dữ kiện
  đã biết (ví dụ mức thuế suất xác định từ doanh thu đã có), không viết kết luận phụ thuộc dữ kiện chưa biết,
  không chọn nhánh của condition unknown và không tính số tiền khi còn thiếu số liệu; needs_clarification=true,
  missing_field và clarification hỏi đúng dữ kiện đó. Trước câu hỏi, nêu điều đã xác định được: với mỗi nhánh
  mà nguồn quy định khác nhau, một statement bắt đầu bằng "Nếu" hoặc "Trường hợp" nêu điều kiện của nguồn và
  hệ quả của nhánh đó, application=null, không nói tình huống của người dùng thuộc nhánh nào;
- câu hỏi về nguyên tắc, cách xử lý hay các trường hợp nói chung: trả lời bằng quy tắc và điều kiện của nguồn,
  không hỏi lại dữ kiện mà câu hỏi không cần.
Một phần thiếu nguồn hoặc thiếu dữ kiện không làm bỏ các phần khác.
""" + "Khi trả lời, " + CASE_ANSWER_STYLE.split("trả lời: ", 1)[1]
# answer v18. The model words the question for this case; code shows the legal content of each option as the
# selected source sentence, so nothing the user reads about a branch is unverified model prose.
CLARIFICATION_FIELDS_GUIDE = """
- question: MỘT câu hỏi ngắn, xưng anh/chị, nhắc đúng sự vật/giao dịch người dùng đang hỏi và hỏi
  đúng dữ kiện còn thiếu; không nêu kết luận, thuế suất hay số liệu; kết thúc bằng dấu hỏi.
- asked_about_quote: cụm nguyên văn ngắn trong câu USER mà câu hỏi nhắm tới.
- options: 2-4 trường hợp mà nguồn quy định khác nhau; choice là tên ngắn, khác nhau, của trường hợp
  (ví dụ "Chỉ sơ chế"), label/quote_index chọn [Q#] trong [C#] nêu đúng trường hợp đó; hai trường
  hợp được dùng chung một [Q#] khi chính câu đó nêu cả hai. Với dữ kiện là con số hay ngày (doanh
  thu, thu nhập tính thuế, kỳ tính thuế, ngày áp dụng), options=[].
"""
CASE_CLARIFICATION_GUIDE = (
    "\nKhi needs_clarification=true, điền clarification (khi không hỏi thì clarification=null):"
    + CLARIFICATION_FIELDS_GUIDE)
# The checker that marks a decisive fact unknown asks for it itself, in the same checked shape.
CHECK_CLARIFICATION_GUIDE = (
    "\nNếu case_checks có condition unknown, điền clarification để hỏi đúng dữ kiện của condition unknown"
    " đầu tiên; ngược lại clarification=null:" + CLARIFICATION_FIELDS_GUIDE)
FACT_FIELD_GUIDE = (
    "\nFIELD_GUIDE v1 cho facts: field đúng nghĩa của dữ kiện:\n"
    + _glossary(FACT_MEANINGS)
    + "\nMột câu USER nêu nhiều dữ kiện thì tách thành nhiều fact, mỗi fact một đại lượng và một kỳ."
    " period chỉ chép đúng chữ chỉ kỳ có trong quote của fact đó (ví dụ \"quý 3\"), không thêm năm hay kỳ lấy từ"
    " lượt trước; quote không có chữ chỉ kỳ thì period rỗng."
    " fact_ids chỉ gồm ID dạng F# đã có trong CONVERSATION_MEMORY.facts; fact mới trong facts không có ID,"
    " không tự đặt ID cho chúng.\n"
)

QUESTIONS: dict[str, str] = {
    "tax_method": "Anh/chị đang áp dụng phương pháp tính thuế nào cho loại thuế đang hỏi?",
    "revenue": "Doanh thu năm của hộ hoặc doanh nghiệp là bao nhiêu?",
    "taxable_income": "Thu nhập tính thuế của kỳ tính thuế đang hỏi là bao nhiêu? "
                      "Số này khác với doanh thu và lợi nhuận kế toán.",
    "related_party": "Doanh nghiệp có phải là công ty con hoặc có quan hệ liên kết với doanh nghiệp khác không?",
    "business_type": "Anh/chị đang hỏi cho doanh nghiệp hay hộ, cá nhân kinh doanh?",
    "industry": "Ngành nghề hoặc lĩnh vực hoạt động liên quan là gì?",
    "product": "Hàng hóa hoặc dịch vụ cụ thể cần tra cứu là gì?",
    "product_form": "Sản phẩm này ở dạng nguyên liệu/thô, chỉ sơ chế, hay đã chế biến thành sản phẩm khác "
                    "hoặc đồ uống pha sẵn? Anh/chị mô tả dạng hàng và cách chế biến giúp em.",
    "product_composition": "Thành phần chính và công dụng của sản phẩm này là gì? "
                           "Anh/chị có thể cung cấp thông tin trên nhãn hoặc mô tả của nhà sản xuất không?",
    "purpose": "Hàng hóa hoặc tài sản được sử dụng vào mục đích gì?",
    "tax_period": "Anh/chị đang hỏi về kỳ tính thuế nào?",
    "application_date": "Anh/chị muốn tra cứu quy định tại ngày nào (ngày/tháng/năm)?",
    "transaction_type": "Khoản tiền hoặc giao dịch đang hỏi thuộc loại nào?",
    "performance_status": "Hàng hóa đã được bàn giao hoặc dịch vụ đã hoàn thành chưa, và vào thời điểm nào?",
    "document": "Anh/chị cần tra cứu văn bản hoặc điều khoản cụ thể nào?",
    "seller_type": "Bên bán trực tiếp sản xuất/đánh bắt/thu nhặt, bán tài sản cá nhân, hay mua hàng để bán lại?",
    "seller_invoice": "Bên bán cung cấp hóa đơn bán hàng, hóa đơn GTGT hay chưa có hóa đơn nào?",
    "accounting_regime": "Doanh nghiệp đang áp dụng chế độ kế toán theo văn bản nào?",
    "unit_accounting": "Địa điểm hoặc chi nhánh đang hạch toán phụ thuộc hay độc lập, và có kê khai thuế riêng không?",
    "recipient_residency": "Người nhận thu nhập đang xét là cá nhân cư trú hay không cư trú tại Việt Nam?",
    "details": "Anh/chị có thể bổ sung thông tin về trường hợp cần tra cứu không?",
}


def justified_field(
    needs_clarification: bool,
    field: str | None,
    label: str | None,
    branches: list[str],
    labels: set[str],
    conclusion_changes: bool,
) -> str | None:
    """The field to ask about, or None. A request to ask back is honoured only if it is justified:
    a specific field, a passage that holds the condition, and two conclusions that really differ.
    Without that the detector is guessing, and a wrong question costs the user more than an answer."""
    if not (needs_clarification and conclusion_changes) or field in (None, "details") or label not in labels:
        return None
    distinct = {" ".join(b.lower().split()) for b in branches if b.strip()}
    return field if len(distinct) >= 2 else None


def clarification_for(field: str | None) -> str:
    return QUESTIONS.get(field or "", QUESTIONS["details"])


def asking(field: str) -> dict[str, str]:
    """Response fields of a clarification: the text shown and the field it waits for. The field, not the text, is
    the conversation state, so the wording can change (or be written per case) without breaking later turns."""
    return {"clarification": clarification_for(field), "clarification_field": field}


def asked_field(message: dict) -> str | None:
    """The field an assistant message waits for. Saved task frames are authoritative; the template match only
    reads sessions saved before frames carried the field."""
    requests = (message.get("conversation_state") or {}).get("requests") or []
    if requests and "task" in requests[-1]:
        field = (requests[-1].get("task") or {}).get("pending_field")
        return field if field in QUESTIONS else None
    if field := message.get("clarification_field"):
        return field if field in QUESTIONS else None
    text = message.get("clarification") or message.get("content", "")
    return next((field for field, question in QUESTIONS.items() if question in text), None)


def clarification_answer(field: str | None) -> str:
    """Explain why a fact matters without making an unverified legal conclusion."""
    if field == "business_type":
        return (
            "Em cần xác nhận loại hình kinh doanh để tra cứu đúng quy định và thủ tục áp dụng. "
            "Việc kinh doanh một cửa hàng chưa cho biết cửa hàng đăng ký theo hình thức doanh nghiệp "
            "hay hộ, cá nhân kinh doanh."
        )
    return CLARIFICATION_ANSWER
