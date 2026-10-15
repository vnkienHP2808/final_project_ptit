"""Structured outputs of the tax Q&A nodes (sent to the LLM as JSON schema)."""

from typing import Literal

from pydantic import BaseModel, Field

Intent = Literal["tax_question", "accounting_question", "system_action", "out_of_scope"]
TaxType = Literal["VAT", "CIT", "PIT", "SCT", "FEE", "INVOICE", "TAX_ADMIN", "PENALTY", "HKD", "ACCOUNTING", "OTHER"]


class IntentResult(BaseModel):
    intent: Intent
    tax_type: TaxType | None = None
    confidence: float = Field(ge=0, le=1)


class RewriteResult(BaseModel):
    query: str
    keywords: list[str] = Field(default_factory=list)


class CitationOut(BaseModel):
    label: str = Field(description="Nhãn đoạn văn bản, ví dụ C1")
    quote: str = Field(description="Câu trích nguyên văn ngắn từ đoạn đó")


class AnswerResult(BaseModel):
    answer: str
    citations: list[CitationOut] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    caveats: list[str] = Field(default_factory=list)
    insufficient_context: bool = False


class ClarificationResult(BaseModel):
    clarification: str
