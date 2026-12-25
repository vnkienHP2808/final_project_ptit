"""One authoritative verdict per item; derive redundant workflow lists in code."""

from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, create_model, model_validator

from app.modules.tax_qa.workflows.support_contract import (
    EvidenceVerdict,
    GroundedSupportResult,
    OmittedCondition,
    StrictConflict,
    StrictUnresolvedCondition,
)


class ReasonedVerdict(EvidenceVerdict):
    reason: str = Field(default="", description="Lý do cụ thể nếu supported=false; rỗng nếu đạt")


class PartVerdict(ReasonedVerdict):
    # Flat flags on the existing verdict: a new nested structure made Anthropic reject the schema as too large.
    depends_on_unknown: bool = Field(default=False, description="true nếu ý dựa vào dữ kiện còn unknown")
    application_valid: bool | None = Field(default=None, description=(
        "Chỉ cho ý có application: tình huống đủ mọi dấu hiệu, không bị ngoại lệ loại ra, đúng sắc thuế/đối tượng"))


class UnitProviderSupport(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True
    provider_compact_schema: ClassVar[bool] = True
    derive_request_coverage: ClassVar[bool] = True
    claim_evidence: list[ReasonedVerdict]
    caveat_evidence: list[ReasonedVerdict]
    source_conflicts: list[StrictConflict]
    unresolved_conditions: list[StrictUnresolvedCondition]
    omitted_conditions: list[OmittedCondition] = Field(max_length=3)

    @property
    def unsupported_claims(self):
        return sorted({v.item_id for v in self.claim_evidence if not v.supported} | {
            v.item_id for v in self.claim_evidence
            if getattr(v, "depends_on_unknown", False) or getattr(v, "application_valid", None) is False} | {
            c.claim_id for c in [*self.source_conflicts, *self.unresolved_conditions, *self.omitted_conditions]})

    def to_workflow_result(self):
        failed = self.unsupported_claims
        return GroundedSupportResult(
            checked_claims=[v.item_id for v in self.claim_evidence], unsupported_claims=failed, unsupported=[],
            unsupported_caveats=[v.item_id for v in self.caveat_evidence if not v.supported],
            source_conflicts=self.source_conflicts, unresolved_conditions=self.unresolved_conditions,
            omitted_exceptions=[v.quote for v in self.omitted_conditions], omission_checks=self.omitted_conditions,
            claim_evidence=[{**v.model_dump(), "supported": v.item_id not in failed} for v in self.claim_evidence],
            caveat_evidence=[v.model_dump() for v in self.caveat_evidence],
            request_checks=self.model_dump().get("request_checks", []),
            case_checks=self.model_dump().get("case_checks", []))


def unit_support_schema(claim_bindings, caveat_bindings, source_labels, *, part_flags: bool = False):
    keyed = {"claim_evidence": ("claim", len(claim_bindings)), "caveat_evidence": ("caveat", len(caveat_bindings))}

    def from_keyed(cls, value):
        # The wire carries one required key per ID (see gateway.keyed_list_schema); validate it as the list.
        if not isinstance(value, dict):
            return value
        value = dict(value)
        for field, (prefix, _count) in keyed.items():
            entries = value.get(field)
            if isinstance(entries, dict):
                verdicts = []
                for key, body in entries.items():
                    if not (isinstance(key, str) and key.startswith(prefix + "_") and key[len(prefix) + 1:].isdigit()):
                        raise ValueError(f"{field}: keys must be {prefix}_<ID>, got {key!r}")
                    verdicts.append({"item_id": int(key[len(prefix) + 1:]), **(body if isinstance(body, dict) else {})})
                value[field] = verdicts
        return value

    def valid_bindings(self):
        for surface, verdicts, bindings in (("claim", self.claim_evidence, claim_bindings),
                                            ("caveat", self.caveat_evidence, caveat_bindings)):
            got = sorted(v.item_id for v in verdicts)
            if got != list(range(1, len(bindings) + 1)):
                # Say what was expected and what came back, so a schema repair (and the trace) can fix it.
                raise ValueError(f"{surface}: each supplied item ID must have exactly one verdict; expected IDs "
                                 f"{list(range(1, len(bindings) + 1))}, got {got} (one {surface}_evidence entry "
                                 f"per {surface}, no duplicates, none missing)")
            for verdict in verdicts:
                indices = verdict.citation_indices
                assigned = bindings[verdict.item_id - 1]
                if (len(set(indices)) != len(indices) or not set(indices) <= set(assigned)
                        or (verdict.supported and not indices)):
                    raise ValueError(f"{surface} {verdict.item_id}: use only assigned direct citation indices")
                if not verdict.supported and not verdict.reason.strip():
                    raise ValueError(f"{surface} {verdict.item_id}: explain why the selected quotes do not support it")
        for issue in [*self.source_conflicts, *self.unresolved_conditions, *self.omitted_conditions]:
            if not 1 <= issue.claim_id <= len(claim_bindings) or issue.label not in source_labels:
                raise ValueError("Source issues must reference existing claim IDs and source labels")
        return self
    overrides = {"claim_evidence": (list[PartVerdict], ...)} if part_flags else {}
    model = create_model("UnitBoundSupport", __base__=UnitProviderSupport, __validators__={
        "from_keyed": model_validator(mode="before")(classmethod(from_keyed)),
        "valid_bindings": model_validator(mode="after")(valid_bindings)}, **overrides)
    model.keyed_lists = keyed
    return model
