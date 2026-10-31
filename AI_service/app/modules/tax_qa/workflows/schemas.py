"""Structured outputs of the tax Q&A nodes (sent to the LLM as JSON schema)."""

import re
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.tax_qa.domain.answer_requirements import AnswerRequirement
from app.modules.tax_qa.domain.clarification import MissingField
from app.modules.tax_qa.domain.request_profiles import RequestedOutputKind, RequestType

Intent = Literal["tax_question", "accounting_question", "system_action", "out_of_scope", "conversation"]
TaxType = Literal["VAT", "CIT", "PIT", "SCT", "FEE", "INVOICE", "TAX_ADMIN", "PENALTY", "HKD", "ACCOUNTING", "OTHER"]


class IntentResult(BaseModel):
    intent: Intent
    tax_type: TaxType | None = None
    confidence: float = Field(ge=0, le=1)


class ConversationResult(BaseModel):
    route: Literal["reply", "tax_question", "accounting_question", "system_action", "out_of_scope"]
    answer: str = Field(default="", max_length=3000)
    tax_type: TaxType | None = None

    @model_validator(mode="after")
    def require_dialogue_without_fabricated_citations(self):
        if self.route == "reply":
            if not self.answer.strip():
                raise ValueError("A conversation reply must not be empty")
            if re.search(r"\[C\d+\]", self.answer, re.IGNORECASE):
                raise ValueError("Conversation replies cannot invent legal citation labels")
        return self


class RewriteResult(BaseModel):
    query: str
    keywords: list[str] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list, max_length=2)


class ExplanationRewriteResult(RewriteResult):
    answer_requirements: list[AnswerRequirement] = Field(default_factory=list, max_length=4)


class RequestAwareRewriteResult(RewriteResult):
    request_types: list[RequestType] = Field(
        default_factory=lambda: ["general"],
        max_length=4,
        description="Các loại yêu cầu người dùng thực sự hỏi, theo thứ tự ưu tiên; không suy từ sắc thuế",
    )


class RequestedOutput(BaseModel):
    kind: RequestedOutputKind = Field(
        description="Đầu ra người dùng yêu cầu, không suy từ dữ kiện đầu vào: rate_or_threshold = mức/tỷ lệ/ngưỡng "
        "(kể cả ngưỡng bằng tiền); monetary_amount = số tiền cần tính; formula = công thức/phương pháp tính; "
        "steps/documents/deadline = thủ tục/hồ sơ/hạn; eligibility = có được/có phải; explanation = giải thích"
    )
    evidence: str = Field(
        min_length=1,
        max_length=240,
        description="Cụm nguyên văn thể hiện yêu cầu đầu ra trong câu hỏi người dùng hiện tại hoặc "
        "yêu cầu đang chờ trong lịch sử; ví dụ 'bao nhiêu phần trăm', không chỉ trích số doanh thu",
    )


class GoalAwareRewriteResult(RewriteResult):
    requested_outputs: list[RequestedOutput] = Field(
        default_factory=list,
        max_length=8,
        description="Các đầu ra thực sự được yêu cầu, theo thứ tự hỏi; [] nếu chưa rõ. "
        "Hỏi phần trăm chỉ chọn rate_or_threshold, hỏi tiền phải nộp mới chọn monetary_amount. "
        "Có doanh thu trong câu không đủ để chọn monetary_amount hoặc formula.",
    )


class ReferencedRequestOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    kind: RequestedOutputKind = Field(description="Loại đầu ra được hỏi; document_effectivity là thông tin hiệu lực, "
                                      "kỳ áp dụng, văn bản thay thế; deadline là hạn thực hiện nghĩa vụ")
    source_id: int = Field(ge=1, description="ID câu người dùng trong REQUEST_SOURCES; chỉ chọn ID có thật")


class ReferencedRewriteResult(RewriteResult):
    """Opt-in strict provider contract; historical rewrite schemas remain replayable."""

    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True

    query: str = Field(min_length=1, description="Truy vấn độc lập giữ đúng câu hỏi và dữ kiện người dùng")
    keywords: list[str] = Field(max_length=5, description="Từ khóa tìm kiếm; luôn trả field, dùng [] nếu không có")
    search_queries: list[str] = Field(max_length=2, description="Truy vấn phụ khác khía cạnh; câu đơn giản trả []")
    requested_outputs: list[ReferencedRequestOutput] = Field(
        max_length=8,
        description="Đầu ra được yêu cầu và ID câu người dùng chứa yêu cầu. Luôn trả field này; "
        "[] chỉ khi thật sự chưa rõ. Không trả evidence hoặc JSON Schema.",
    )


class CitationOut(BaseModel):
    label: str = Field(description="Nhãn đoạn văn bản, ví dụ C1")
    quote: str = Field(default="", description="Trích nguyên văn; v6 có thể để rỗng khi chọn quote_index")
    quote_index: int | None = Field(default=None, description="Số Q của câu nguồn trong đoạn có label, bắt đầu từ1")


class AnswerResult(BaseModel):
    answer: str
    citations: list[CitationOut] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    caveats: list[str] = Field(default_factory=list)
    insufficient_context: bool = False
    needs_clarification: bool = False
    missing_field: MissingField | None = Field(default=None, description="Mã dữ kiện còn thiếu, không viết lời khuyên")
    clarification_question: str | None = Field(
        default=None, description="MỘT câu hỏi ngắn cần người dùng bổ sung; chỉ điền khi needs_clarification=true"
    )


class MissingInfoResult(BaseModel):
    needs_clarification: bool = False
    missing_field: MissingField | None = None
    label: str | None = Field(default=None, description="Nhãn đoạn chứa điều kiện, ví dụ C2")
    branches: list[str] = Field(
        default_factory=list, description="Các kết luận khác nhau tùy dữ kiện còn thiếu (ít nhất 2)"
    )
    conclusion_changes: bool = Field(
        default=False, description="True chỉ khi các nhánh dẫn tới kết quả pháp lý cuối cùng khác nhau"
    )
    reason: str = ""  # logged only, never shown


class ClarificationResult(BaseModel):
    clarification: str = ""  # legacy field; model-authored text is never displayed
    missing_field: MissingField | None = None


class UnsupportedCitation(BaseModel):
    label: str
    reason: str


class SourceConflict(BaseModel):
    claim_id: int
    label: str = Field(description="Chỉ nhãn C1, C2... của nguồn mâu thuẫn; không dùng số văn bản hoặc tên điều")
    quote: str = Field(description="Trích nguyên văn câu sửa đổi/điều kiện làm nhận định không còn đủ căn cứ")
    reason: str


class UnresolvedCondition(BaseModel):
    claim_id: int
    label: str
    quote: str = Field(description="Nguyên văn điều kiện trong nguồn làm kết luận phụ thuộc dữ kiện chưa có")
    missing_field: MissingField
    branches: list[str] = Field(description="Ít nhất hai kết luận khác nhau tùy dữ kiện còn thiếu")


class AnswerPartCheck(BaseModel):
    requirement: AnswerRequirement
    status: Literal["covered", "missing", "source_missing"]
    label: str | None = None
    quote: str = Field(default="", description="Với missing: nguyên văn căn cứ cho ý có thể bổ sung")


class SupportResult(BaseModel):
    unresolved_conditions: list[UnresolvedCondition] = Field(default_factory=list)
    source_conflicts: list[SourceConflict] = Field(default_factory=list)
    checked_claims: list[int] = Field(
        default_factory=list, description="Tất cả ID nhận định đã kiểm tra, mỗi ID đúng một lần"
    )
    unsupported_claims: list[int] = Field(
        default_factory=list, description="ID nhận định sai, không đủ căn cứ hoặc nhận định pháp lý thiếu nhãn"
    )
    unsupported: list[UnsupportedCitation] = Field(default_factory=list)
    unsupported_caveats: list[int] = Field(
        default_factory=list, description="Số thứ tự (từ 1) của các lưu ý không có trong đoạn nào"
    )
    omitted_exceptions: list[str] = Field(
        default_factory=list,
        description="Điều kiện hoặc ngoại lệ có trong nguồn mà phản hồi bỏ sót, chép nguyên văn (tối đa 3)",
    )


class ExplanationSupportResult(SupportResult):
    answer_part_checks: list[AnswerPartCheck] = Field(default_factory=list, max_length=4)
