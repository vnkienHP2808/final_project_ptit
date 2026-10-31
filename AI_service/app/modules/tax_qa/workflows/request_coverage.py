"""Check requested work separately from the truth of claims already written."""

import hashlib
import json
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.tax_qa.domain.citations import quote_in_source


class RequestCheck(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_quote: str = Field(min_length=2, max_length=500)
    status: Literal["answered", "missing", "source_missing", "unverified"]
    claim_ids: list[int]
    label: str
    quote: str


class UnitRequestCheck(RequestCheck):
    unit_id: str


INSTRUCTIONS = """
KIỂM TRA ĐỦ YÊU CẦU (request_checks), tách biệt với kiểm tra đúng nguồn:
Nếu có request_parts trong ngữ cảnh đã phân giải, kiểm tra đúng từng phần đó
(summary có thể trích các lượt người dùng liên quan); không tự gộp các phần.
Chia câu hỏi hiện tại thành các phần thực sự được hỏi; mỗi phần có request_quote
nguyên văn từ câu hỏi hiện tại. Không bỏ phần chỉ vì câu trả lời chưa đề cập.
Nếu một cụm hỏi nhiều chủ đề, kiểm tra từng chủ đề riêng. Với tóm tắt, chỉ kiểm
tra công việc thuộc phạm vi được yêu cầu, không kéo toàn bộ lịch sử vào đáp án.
answered: claim_ids trỏ các ý đã trả lời phần đó; label/quote để rỗng.
missing: nguồn hiện tại đủ nhưng câu trả lời bỏ sót; claim_ids=[], label là C#,
quote nguyên văn nguồn có thể dùng để bổ sung. Không bịa nguồn để ép trả đủ.
source_missing: chưa đủ nguồn cho phần đó; claim_ids=[], label/quote rỗng.
Luôn có ít nhất một phần; các request_quote không được trùng nhau. Không coi
câu nói thiếu nguồn là đã trả lời nghiệp vụ. Không kiểm tra kiến thức ngoài câu hỏi.
"""


def coverage_schema(base, question: str, context: list[dict], claim_count: int,
                    request_parts: tuple[str, ...] = (), units: tuple[tuple[str, str], ...] = ()):
    sources = {c["label"]: c["content"] for c in context}

    class CoveredSupport(base):
        request_checks: list[RequestCheck] = Field(min_length=1, max_length=8)

        @model_validator(mode="after")
        def valid_requests(self):
            if units:
                expected = dict(units)
                if (sorted(c.unit_id for c in self.request_checks) != sorted(expected)
                        or any(c.request_quote != expected.get(c.unit_id) for c in self.request_checks)):
                    raise ValueError("Check each supplied unit_id exactly once with its exact request_quote")
            elif request_parts and sorted(c.request_quote for c in self.request_checks) != sorted(request_parts):
                raise ValueError(f"Check each supplied request part exactly once, without merging: {request_parts}")
            seen = set()
            for part in self.request_checks:
                key = part.unit_id if units else part.request_quote
                if (not units and not request_parts and part.request_quote not in question) or key in seen:
                    raise ValueError("request_quote must be a distinct exact substring of the current question")
                seen.add(key)
                if len(set(part.claim_ids)) != len(part.claim_ids):
                    raise ValueError("Duplicate claim ID in request coverage")
                if part.status == "answered":
                    if not part.claim_ids or any(i < 1 or i > claim_count for i in part.claim_ids):
                        raise ValueError("answered requires existing claim IDs")
                    if part.label or part.quote:
                        raise ValueError("answered must use claim IDs, not new quotes")
                    if set(part.claim_ids) & set(self.unsupported_claims):
                        if getattr(self, "derive_request_coverage", False):
                            # The item's verdict is authoritative. Do not retry
                            # the entire checker because its aggregate coverage
                            # optimistically included an unsupported item.
                            part.status, part.claim_ids = "unverified", []
                        else:
                            raise ValueError("answered request cannot rely on unsupported claims")
                elif part.claim_ids:
                    raise ValueError("Missing parts must not have claim IDs")
                if part.status == "missing":
                    if (part.label not in sources or len(part.quote) < 12
                            or not quote_in_source(part.quote, sources[part.label])):
                        raise ValueError("missing requires a real source label and exact source quote")
                elif part.status in {"source_missing", "unverified"} and (part.label or part.quote):
                    raise ValueError("source_missing must not invent supporting quotes")
            return self

    if units:
        class UnitCoveredSupport(CoveredSupport):
            provider_compact_schema: ClassVar[bool] = True
            # The unit's quote is known here, so the model names the unit_id and the backend fills the quote
            # (gateway drops it from the wire): copying it verbatim only spent output tokens on every check.
            wire_omit_fields: ClassVar[dict[str, tuple[str, ...]]] = {"UnitRequestCheck": ("request_quote",)}
            request_checks: list[UnitRequestCheck] = Field(min_length=1, max_length=4)

            @model_validator(mode="before")
            @classmethod
            def fill_request_quotes(cls, value):
                if isinstance(value, dict) and isinstance(value.get("request_checks"), list):
                    expected = dict(units)
                    value = {**value, "request_checks": [
                        {**c, "request_quote": expected[c["unit_id"]]}
                        if isinstance(c, dict) and "request_quote" not in c and c.get("unit_id") in expected else c
                        for c in value["request_checks"]]}
                return value
        return UnitCoveredSupport
    return CoveredSupport


def answer_fingerprint(answer: dict) -> str:
    body = {key: answer.get(key) for key in ("answer", "citations")}
    body["claim_bindings"] = answer.get("evidence_bindings", {}).get("claims")
    if "case_assessments" in answer:
        body["case_assessments"] = answer["case_assessments"]
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def coverage_report(checks: list[dict]) -> dict:
    return {"request_coverage_checked": bool(checks), "request_checks": checks,
            "missing_requests": [c["request_quote"] for c in checks if c["status"] in {"missing", "unverified"}],
            "unavailable_requests": [c["request_quote"] for c in checks if c["status"] == "source_missing"]}
