"""Opt-in checker contract: every omission must affect an identified claim.

The legacy SupportResult remains the workflow representation. Provider schemas
constrain the exact supplied claim IDs; the gateway's existing bounded schema
repair fixes malformed judge output without rewriting the user's answer.
"""

from functools import lru_cache
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model, model_validator

from app.modules.tax_qa.workflows.schemas import (
    SourceConflict,
    SupportResult,
    UnresolvedCondition,
    UnsupportedCitation,
)


class StrictConflict(SourceConflict):
    model_config = ConfigDict(extra="forbid", strict=True)


class StrictUnresolvedCondition(UnresolvedCondition):
    model_config = ConfigDict(extra="forbid", strict=True)


class StrictUnsupportedCitation(UnsupportedCitation):
    model_config = ConfigDict(extra="forbid", strict=True)


class OmittedCondition(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    claim_id: int = Field(ge=1)
    label: str = Field(min_length=1)
    quote: str = Field(min_length=12)
    reason: str = Field(min_length=1, description="How this missing condition changes the identified conclusion; "
                        "a paraphrased condition already stated is not omitted")


class GroundedSupportResult(SupportResult):
    """Internal normalized result, not the provider schema."""

    omission_checks: list[OmittedCondition] = Field(default_factory=list)
    claim_evidence: list[dict] = Field(default_factory=list)
    caveat_evidence: list[dict] = Field(default_factory=list)
    request_checks: list[dict] = Field(default_factory=list)
    case_checks: list[dict] = Field(default_factory=list)
    case_clarification: dict | None = None


class ProviderSupportResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True

    checked_claims: list[int]
    unsupported_claims: list[int]
    unsupported: list[StrictUnsupportedCitation]
    unsupported_caveats: list[int]
    source_conflicts: list[StrictConflict]
    unresolved_conditions: list[StrictUnresolvedCondition]
    omitted_conditions: list[OmittedCondition] = Field(max_length=3)

    @model_validator(mode="after")
    def consistent_claim_ids(self):
        checked = set(self.checked_claims)
        if len(checked) != len(self.checked_claims):
            raise ValueError("Each supplied claim ID must be checked exactly once")
        reported = set(self.unsupported_claims) | {
            item.claim_id for item in [*self.source_conflicts, *self.unresolved_conditions, *self.omitted_conditions]
        }
        if not reported <= checked:
            raise ValueError("Reported issue refers to a claim ID outside checked_claims")
        return self

    def to_workflow_result(self) -> GroundedSupportResult:
        data = self.model_dump(exclude={"omitted_conditions"})
        return GroundedSupportResult(
            **data,
            omitted_exceptions=[item.quote for item in self.omitted_conditions],
            omission_checks=self.omitted_conditions,
        )


@lru_cache(maxsize=64)
def support_schema(claim_count: int) -> type[ProviderSupportResult]:
    if claim_count < 1:
        raise ValueError("At least one supplied claim is required")
    allowed = Literal[tuple(range(1, claim_count + 1))]
    return create_model(
        f"ClaimSupport{claim_count}",
        __base__=ProviderSupportResult,
        checked_claims=(list[allowed], Field(min_length=claim_count, max_length=claim_count,
                                           description="Exactly all supplied claim IDs, each once")),
    )


class EvidenceVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    item_id: int = Field(ge=1)
    supported: bool
    citation_indices: list[int] = Field(description="Số thứ tự citation thực sự hỗ trợ ý này")


class StatementSupportResult(ProviderSupportResult):
    claim_evidence: list[EvidenceVerdict]
    caveat_evidence: list[EvidenceVerdict]

    def to_workflow_result(self) -> GroundedSupportResult:
        data = self.model_dump(exclude={"omitted_conditions", "claim_evidence", "caveat_evidence"})
        return GroundedSupportResult(
            **data,
            omitted_exceptions=[item.quote for item in self.omitted_conditions],
            omission_checks=self.omitted_conditions,
            claim_evidence=[item.model_dump() for item in self.claim_evidence],
            caveat_evidence=[item.model_dump() for item in self.caveat_evidence],
        )


@lru_cache(maxsize=128)
def statement_support_schema(claim_bindings: tuple[tuple[int, ...], ...],
                             caveat_bindings: tuple[tuple[int, ...], ...],
                             source_labels: tuple[str, ...] = ()) -> type[StatementSupportResult]:
    """Repair malformed checker evidence in the gateway, never regenerate an answer for it."""
    count = len(claim_bindings)
    if count < 1:
        raise ValueError("At least one bound claim is required")
    allowed = Literal[tuple(range(1, count + 1))]

    def validate_bindings(self):
        if source_labels:
            issues = [*self.unsupported, *self.source_conflicts, *self.unresolved_conditions, *self.omitted_conditions]
            if any(issue.label not in source_labels for issue in issues):
                raise ValueError(f"Issue label must be one source ID from {list(source_labels)}; "
                                 "never use claim text, document numbers, or multiple joined labels")
        affected = {v.claim_id for v in [*self.source_conflicts, *self.unresolved_conditions, *self.omitted_conditions]}
        if not affected <= set(self.unsupported_claims):
            raise ValueError("Claim IDs affected by conflicts, unresolved or omitted conditions must be unsupported")
        for surface, verdicts, bindings, failed in (
            ("claim", self.claim_evidence, claim_bindings, self.unsupported_claims),
            ("caveat", self.caveat_evidence, caveat_bindings, self.unsupported_caveats),
        ):
            if sorted(v.item_id for v in verdicts) != list(range(1, len(bindings) + 1)):
                raise ValueError(f"{surface} verdicts must cover every supplied item ID once")
            for v in verdicts:
                assigned = bindings[v.item_id - 1]
                if (len(set(v.citation_indices)) != len(v.citation_indices)
                        or not set(v.citation_indices) <= set(assigned)):
                    raise ValueError(f"{surface} {v.item_id} allows citation_indices {list(assigned)} only; "
                                     "if these selected quotes do not support the whole item, mark it unsupported")
                if v.supported and not v.citation_indices:
                    raise ValueError(f"{surface} {v.item_id}: supported=true requires assigned citation evidence")
                if v.supported == (v.item_id in failed):
                    raise ValueError(f"{surface} {v.item_id}: supported must agree with unsupported IDs")
        return self

    return create_model(
        f"BoundStatementSupport{count}_{len(caveat_bindings)}",
        __base__=StatementSupportResult,
        __validators__={"validate_bindings": model_validator(mode="after")(validate_bindings)},
        checked_claims=(list[allowed], Field(min_length=count, max_length=count)),
        claim_evidence=(list[EvidenceVerdict], Field(min_length=count, max_length=count)),
        caveat_evidence=(list[EvidenceVerdict], Field(
            min_length=len(caveat_bindings), max_length=len(caveat_bindings)
        )),
    )
