from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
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
    product_ids: list[Annotated[int, Field(strict=True, gt=0)]] = Field(default_factory=list, max_length=3)
    as_of_date: date | None = Field(
        default=None,
        description="Ngày áp dụng quy định (câu hỏi về kỳ trong quá khứ); mặc định là ngày hiện tại",
    )
    use_memory: bool = Field(default=True, description="false: trò chuyện tạm, không dùng và không tạo bộ nhớ")


class ChatResponse(BaseModel):
    session_id: str
    message_id: str
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    confidence: float
    needs_expert: bool
    clarification: str | None = None
    # Choices of a case-written clarification: a short name, a rate read from its source sentence, its [C#].
    clarification_options: list[dict[str, Any]] | None = None
    caveats: list[str] = Field(default_factory=list)
    status: Literal["answered", "needs_clarification", "insufficient_evidence", "out_of_scope", "error"] = "answered"
    error_code: str | None = None
    citation_check: dict[str, Any] | None = None  # diagnosis of the citation checks (see spec 4.3.3)
    intent: str
    trace_id: str
    product_resolution: dict[str, Any] | None = None
    # memory v2: what this turn saved/forgot and which memories it used (null without memory)
    memory: dict[str, Any] | None = None


class ExpertReviewRequest(BaseModel):
    message_id: UUID
    reviewed_answer: str = ""
    approved: bool = True
    reason: str | None = Field(default=None, max_length=4000)
    citations: list[Citation] = Field(default_factory=list)

    @model_validator(mode="after")
    def rejection_requires_reason(self):
        if not self.approved and not (self.reason or "").strip():
            raise ValueError("A rejection reason is required")
        return self


class MemorySettingsRequest(BaseModel):
    """Turn this account's assistant memory on or off (research 2026-11-17 §4.4)."""
    enabled: bool


class MemoryEditRequest(BaseModel):
    content: str = Field(min_length=1, max_length=500)


class ChatFeedbackRequest(BaseModel):
    is_correct: bool
    note: str | None = Field(default=None, max_length=4000)


class ChatSessionSummary(BaseModel):
    id: str
    title: str | None
    status: str
    updated_at: datetime
    last_message_excerpt: str | None = None


class ChatSessionPage(BaseModel):
    items: list[ChatSessionSummary]
    page: int
    size: int


class ReviewQueueItem(BaseModel):
    message_id: str
    session_id: str
    asked_by: int | None
    question: str | None
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    review_status: str
    needs_expert: bool
    created_at: datetime


class ReviewQueuePage(BaseModel):
    items: list[ReviewQueueItem]
    page: int
    size: int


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
    replaces: list[UUID] = Field(default_factory=list, max_length=50)
    uploaded_by: int | None = Field(
        default=None, gt=0, description="Ignored: the uploader is taken from the JWT sub"
    )

    @model_validator(mode="after")
    def validate_effectivity(self):
        if self.effective_from and self.effective_to and self.effective_to <= self.effective_from:
            raise ValueError("effective_to must be after effective_from (exclusive end date)")
        if self.document_id and self.document_id in self.replaces:
            raise ValueError("A document cannot replace itself")
        return self


class DocumentJobCreated(BaseModel):
    document_id: str
    job_id: str
    version_id: str | None = None  # the draft version; publish it with POST .../versions/{version_id}/publish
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


# ---------------------------------------------------------------- legal corpus admin (spec legal admin 5)

DocumentStatus = Literal["pending", "in_review", "active", "superseded", "expired", "failed", "rejected", "withdrawn"]
# GET /ai/documents?status= filters by the computed status, which can also be not_yet_effective, or by
# awaiting_review: documents with a draft version still ingesting or waiting for the reviewer.
DocumentStatusFilter = Literal[DocumentStatus, "not_yet_effective", "awaiting_review"]
VersionStatus = Literal["ingesting", "in_review", "published", "rejected", "failed"]
ChunkStatus = Literal["staged", "active", "superseded", "archived"]
AuditAction = Literal["upload", "upload_version", "update_metadata", "update_relations", "publish", "reject",
                      "restore_version", "withdraw", "reinstate", "delete_draft"]
RelationType = Literal["replaces", "amends", "repeals"]


class RelationIn(BaseModel):
    relation_type: RelationType
    target_document_id: UUID | None = None
    target_document_number: str | None = Field(default=None, min_length=1, max_length=100,
                                               description="Must match exactly one document")
    effective_from: date | None = Field(default=None, description="Required for replaces and repeals")
    affected_paths: list[Annotated[str, Field(min_length=1, max_length=512)]] = Field(
        default_factory=list, max_length=200,
        description='Required for a new amends, e.g. ["Điều 3"]; an existing path-less amends may be saved again empty')
    note: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def exactly_one_target(self):
        if (self.target_document_id is None) == (self.target_document_number is None):
            raise ValueError("Give exactly one of target_document_id or target_document_number")
        return self


class RelationOut(BaseModel):
    target_document_id: str
    relation_type: RelationType
    effective_from: date | None
    affected_paths: list[str]
    note: str | None


class RelationsUpdate(BaseModel):
    relations: list[RelationIn] = Field(default_factory=list, max_length=50)
    reason: str | None = Field(default=None, max_length=4000)


class RelationsUpdated(BaseModel):
    document_id: str
    applied: bool  # false: stored on the pending draft, applied when it is published
    relations: list[RelationOut]


class DocumentMetadataPatch(BaseModel):
    document_number: str | None = Field(default=None, min_length=1, max_length=100)
    title: str | None = Field(default=None, min_length=1)
    document_type: str | None = Field(default=None, min_length=1, max_length=50)
    issuer: str | None = Field(default=None, max_length=255)
    issued_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    tax_types: list[str] | None = Field(default=None, max_length=20)
    reason: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def required_fields_stay_set(self):
        for name in ("document_number", "title", "document_type"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be cleared")
        return self


class MetadataUpdated(BaseModel):
    document_id: str
    updated: list[str]


class PublishRequest(BaseModel):
    expected_active_version_id: UUID | None = Field(
        description="The version the reviewer saw as active (null for a document never published); 409 if it changed"
    )


class RestoreRequest(PublishRequest):
    reason: str = Field(min_length=1, max_length=4000)


class ReasonRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=4000)


class VersionActionResult(BaseModel):
    document_id: str
    version_id: str | None = None
    status: DocumentStatus
    active_version_id: str | None = None
    related_document_ids: list[str] = Field(default_factory=list)


class PendingVersionRef(BaseModel):
    version_id: str
    version_no: int
    review_status: VersionStatus


class LegalDocumentSummary(BaseModel):
    document_id: str
    document_number: str
    title: str
    document_type: str
    issuer: str | None
    issued_date: date | None
    effective_from: date | None
    effective_to: date | None
    status: DocumentStatus
    effective_status: str  # status on today's date (validity_status)
    tax_types: list[str]
    chunk_count: int
    active_version_id: str | None
    pending_version: PendingVersionRef | None
    updated_at: datetime


class LegalDocumentPage(BaseModel):
    items: list[LegalDocumentSummary]
    page: int
    size: int
    total: int


class LegalVersionView(BaseModel):
    version_id: str
    version_no: int
    review_status: VersionStatus
    file_hash: str | None
    minio_key: str
    uploaded_by: int | None
    created_at: datetime
    published_at: datetime | None
    published_by: int | None
    ingest_report: dict[str, Any]
    pending_relations: list[dict[str, Any]]


class LegalRelationView(BaseModel):
    relation_id: str
    relation_type: RelationType
    document_id: str  # the other side of the relation
    document_number: str
    title: str
    status: DocumentStatus
    effective_from: date | None
    affected_paths: list[str]
    note: str | None


class LegalRelations(BaseModel):
    outgoing: list[LegalRelationView]
    incoming: list[LegalRelationView]


class LegalDocumentDetail(LegalDocumentSummary):
    error: str | None
    uploaded_by: int | None
    created_at: datetime
    versions: list[LegalVersionView]
    relations: LegalRelations
    chunk_counts: dict[str, int]


class ChunkReplacement(BaseModel):
    version_id: str | None  # newer active version of the same document
    documents: list[dict[str, Any]]  # incoming replaces/repeals, or amends covering this path


class LegalChunkView(BaseModel):
    chunk_id: str
    document_version_id: str | None
    structure_path: str
    level: str
    order_no: int
    status: ChunkStatus
    effective_from: date | None
    effective_to: date | None
    tax_types: list[str]
    token_count: int
    content: str
    replaced_by: ChunkReplacement | None


class LegalChunkPage(BaseModel):
    items: list[LegalChunkView]
    page: int
    size: int
    total: int


class ReadingAmendment(BaseModel):
    document_id: str
    document_number: str
    relation_type: RelationType
    effective_from: date | None


class ReadingBlock(BaseModel):
    """chapter/section: label + title; article: one whole article (path "Điều N"); text: a document without
    articles, in order."""

    kind: Literal["chapter", "section", "article", "text"]
    chunk_id: str | None = None
    path: str | None = None
    label: str | None = None
    title: str | None = None
    content: str | None = None
    amended_by: list[ReadingAmendment] = []


class ReadingAppendix(BaseModel):
    chunk_id: str
    label: str
    title: str
    is_form: bool
    length: int  # characters; the text itself: GET /chunks?chunk_id=


class ReadingVersion(BaseModel):
    version_id: str
    version_no: int
    review_status: VersionStatus
    is_active: bool
    published_at: datetime | None
    file_ext: str | None


class ReadingFocus(BaseModel):
    """The cited chunk: inside block_chunk_id at [start, end) when found there; version_id differs from the one
    read when it was cited from another version."""

    chunk_id: str
    version_id: str | None
    block_chunk_id: str | None
    start: int | None
    end: int | None
    status: ChunkStatus
    replaced_by: ChunkReplacement | None


class LegalReading(BaseModel):
    document: LegalDocumentSummary
    relations: LegalRelations
    version: ReadingVersion
    preamble: list[str]
    blocks: list[ReadingBlock]
    appendices: list[ReadingAppendix]
    references: dict[str, str]  # document number cited in the text -> document_id in the corpus
    focus: ReadingFocus | None
    outline_available: bool  # False: no Chương/Mục and no preamble known for this version


class VersionDiff(BaseModel):
    added: list[str]
    removed: list[str]
    changed: list[str]


class LegalVersionPreview(BaseModel):
    document_id: str
    version_id: str
    version_no: int
    review_status: VersionStatus
    ingest_report: dict[str, Any]
    pending_relations: list[dict[str, Any]]
    against_version_id: str | None
    diff: VersionDiff
    structure: LegalChunkPage


class AuditEntry(BaseModel):
    id: str
    actor_id: int
    actor_roles: list[str]
    action: AuditAction
    document_id: str
    version_id: str | None
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    reason: str | None
    created_at: datetime


class AuditPage(BaseModel):
    items: list[AuditEntry]
    page: int
    size: int
    total: int


# ------------------------------------------------------------------ calculator rules (calculator spec 9)

RuleStatus = Literal["active", "needs_reverification", "retired"]
RuleUnit = Literal["rate", "vnd", "none"]
RuleAuditAction = Literal["create", "confirm", "retire", "flag"]


class RuleValidity(BaseModel):
    ok: bool
    problems: list[str] = Field(description="Layer-a codes for the period asked (or the current year)")


class CalculatorRuleOut(BaseModel):
    id: str
    tax_type: str
    rule_key: str
    value: str | None = Field(description="Decimal as a string")
    unit: RuleUnit
    conditions: dict[str, Any]
    period_from: int
    period_to: int | None
    legal_document_id: str
    document_number: str
    structure_path: str
    chunk_id: str
    source_quote: str
    status: RuleStatus
    review_reason: str | None
    verified_version_id: str
    verified_by: int | None
    verified_at: datetime | None
    created_by: int | None
    created_at: datetime
    updated_at: datetime
    validity: RuleValidity


class CalculatorRuleList(BaseModel):
    items: list[CalculatorRuleOut]


class CalculatorRuleAuditEntry(BaseModel):
    id: str
    actor_id: int
    actor_roles: list[str]
    action: RuleAuditAction
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    reason: str | None
    created_at: datetime


class CalculatorRuleDetail(CalculatorRuleOut):
    chunk_content: str | None
    audit: list[CalculatorRuleAuditEntry]


class CalculatorRuleCreate(BaseModel):
    rule_key: str = Field(pattern=r"^cit\.[a-z0-9_.]+$", max_length=80)
    value: Decimal | None
    unit: RuleUnit
    conditions: dict[str, Any] = Field(default_factory=dict)
    period_from: int = Field(ge=2000, le=2100)
    period_to: int | None = None
    legal_document_id: UUID
    structure_path: str = Field(min_length=1, max_length=512)
    source_quote: str = Field(min_length=1, max_length=2000)
    reason: str = Field(min_length=1, max_length=4000)
    supersedes_rule_id: UUID | None = None


class CalculatorRuleConfirm(BaseModel):
    expected_updated_at: datetime = Field(description="updated_at the reviewer saw; 409 stale_rule if it changed")
    reason: str | None = Field(default=None, max_length=4000)
