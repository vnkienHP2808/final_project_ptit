from datetime import date
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class CompanyContext(BaseModel):
    business_type: str | None = None
    tax_method: str | None = None
    industry: str | None = None


class Citation(BaseModel):
    chunk_id: str
    document_number: str | None = None
    structure_path: str | None = None
    quote: str
    label: str | None = None


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    question: str = Field(min_length=1, max_length=8000)
    company_context: CompanyContext = Field(default_factory=CompanyContext)


class ChatResponse(BaseModel):
    session_id: str
    message_id: str
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    confidence: float
    needs_expert: bool
    clarification: str | None = None
    caveats: list[str] = Field(default_factory=list)
    intent: str
    trace_id: str


class ExpertReviewRequest(BaseModel):
    message_id: UUID
    reviewed_answer: str = ""
    reviewer_id: int = Field(gt=0)  # Spring Boot users.id
    approved: bool = True
    reason: str | None = Field(default=None, max_length=4000)
    citations: list[Citation] = Field(default_factory=list)

    @model_validator(mode="after")
    def rejection_requires_reason(self):
        if not self.approved and not (self.reason or "").strip():
            raise ValueError("A rejection reason is required")
        return self


class ChatFeedbackRequest(BaseModel):
    is_correct: bool
    note: str | None = Field(default=None, max_length=4000)


class DocumentIngestRequest(BaseModel):
    """Spring Boot has already stored the file in MinIO under `minio_key`."""

    document_id: UUID | None = None
    minio_key: str = Field(min_length=1, max_length=512)
    document_number: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1)
    document_type: str = Field(default="thong_tu", max_length=50)
    issuer: str | None = None
    issued_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    source_type: Literal["legal", "user_guide"] = "legal"
    replaces: list[str] = Field(default_factory=list)
    uploaded_by: int | None = Field(default=None, gt=0)  # Spring Boot users.id

    @model_validator(mode="after")
    def validate_effectivity(self):
        if self.effective_from and self.effective_to and self.effective_to <= self.effective_from:
            raise ValueError("effective_to must be after effective_from (exclusive end date)")
        if self.document_id and str(self.document_id) in self.replaces:
            raise ValueError("A document cannot replace itself")
        return self


class DocumentJobCreated(BaseModel):
    document_id: str
    job_id: str
    status: Literal["queued"] = "queued"


class ProductInput(BaseModel):
    id: int | None = None
    name: str
    description: str | None = None
    category: str | None = None
    hs_code: str | None = None
    tax_category_id: int | None = None


class TaxCheckRequest(BaseModel):
    product: ProductInput


class TaxCheckResponse(BaseModel):
    verdict: Literal["ok", "mismatch", "pending"]
    rule_code: str | None = None
    suggested_rate: float | None = None
    legal_basis: list[dict[str, Any]] = Field(default_factory=list)
    job_id: str | None = None


class JobCreated(BaseModel):
    job_id: str
    status: Literal["queued"] = "queued"
