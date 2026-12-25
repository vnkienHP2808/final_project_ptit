"""Relation declarations and their checks (spec 6.4). Pure: targets and existing edges are passed in."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from app.modules.ingestion.domain.lifecycle import RELATION_TYPES, as_date
from app.shared.errors import InvalidInput


@dataclass(frozen=True)
class RelationRequest:
    """As sent by the reviewer: the target is an id, or a document number that must match exactly one document."""

    relation_type: str
    target_document_id: str | None = None
    target_document_number: str | None = None
    effective_from: date | None = None
    affected_paths: tuple[str, ...] = ()
    note: str | None = None


@dataclass(frozen=True)
class RelationSpec:
    """A resolved relation, stored in legal_document_versions.pending_relations until publish."""

    target_document_id: str
    relation_type: str
    effective_from: date | None = None
    affected_paths: tuple[str, ...] = ()
    note: str | None = None

    def to_json(self) -> dict:
        return {
            "target_document_id": self.target_document_id,
            "relation_type": self.relation_type,
            "effective_from": self.effective_from.isoformat() if self.effective_from else None,
            "affected_paths": list(self.affected_paths),
            "note": self.note,
        }

    @classmethod
    def from_json(cls, raw: dict) -> "RelationSpec":
        return cls(
            raw["target_document_id"],
            raw["relation_type"],
            as_date(raw.get("effective_from")),
            tuple(raw.get("affected_paths") or ()),
            raw.get("note"),
        )


@dataclass(frozen=True)
class RelationTarget:
    id: str
    document_number: str
    title: str
    status: str
    effective_from: date | None


def _invalid(message: str) -> InvalidInput:
    return InvalidInput(message, code="invalid_relation")


def pick_target(number: str, candidates: list[RelationTarget], source_id: str) -> str:
    matches = [candidate for candidate in candidates if candidate.id != source_id]
    if not matches:
        raise _invalid(f"No document has number {number}")
    if len(matches) > 1:
        raise InvalidInput(
            f"Document number {number} matches {len(matches)} documents; send target_document_id",
            code="ambiguous_relation_target",
            extra={
                "candidates": [
                    {"document_id": c.id, "document_number": c.document_number, "title": c.title, "status": c.status}
                    for c in matches
                ]
            },
        )
    return matches[0].id


def validate_relations(
    source_id: str,
    source_effective_from: date | None,
    relations: list[RelationSpec],
    targets: dict[str, RelationTarget],
    replaces_edges: set[tuple[str, str]],
    existing_targets: set[str] | frozenset[str] = frozenset(),
) -> None:
    """Raise 422 invalid_relation for the first violation of spec 6.4.

    `existing_targets` already carry a relation from this source: re-saving it must not fail because the target
    was withdrawn since, nor because it is a path-less `amends` the catalog stored (kept, never applied to chunks).
    """
    seen: set[str] = set()
    for relation in relations:
        if relation.relation_type not in RELATION_TYPES:
            raise _invalid(f"Unknown relation type {relation.relation_type}")
        target_id = relation.target_document_id
        if target_id == source_id:
            raise _invalid("A document cannot relate to itself")
        if target_id in seen:
            raise _invalid(f"More than one relation to document {target_id}")
        seen.add(target_id)
        target = targets.get(target_id)
        if target is None:
            raise _invalid(f"Document {target_id} does not exist")
        if target.status != "active" and target_id not in existing_targets:
            raise _invalid(f"Document {target.document_number} is {target.status}; relations need an active target")
        if relation.relation_type in ("replaces", "repeals"):
            starts = relation.effective_from
            if starts is None:
                raise _invalid(f"{relation.relation_type} needs effective_from")
        else:
            # A legacy catalog amends (stored without paths) can be saved again as it is; a new one needs paths.
            kept_without_paths = not relation.affected_paths and target_id in existing_targets
            if not kept_without_paths and (
                not relation.affected_paths or not all(path.strip() for path in relation.affected_paths)
            ):
                raise _invalid("amends needs at least one affected path")
            starts = relation.effective_from or source_effective_from
            if starts is None:
                raise _invalid("amends needs effective_from (on the relation or on the document)")
        if target.effective_from and starts <= target.effective_from:
            raise _invalid(
                f"{relation.relation_type} must take effect after {target.document_number} ({target.effective_from})"
            )
    new_edges = {(source_id, r.target_document_id) for r in relations if r.relation_type == "replaces"}
    edges = {edge for edge in replaces_edges if edge[0] != source_id} | new_edges
    if _reaches(edges, {target for _, target in new_edges}, source_id):
        raise _invalid("The replaces relations would form a cycle")


def _reaches(edges: set[tuple[str, str]], starts: set[str], goal: str) -> bool:
    following: dict[str, set[str]] = defaultdict(set)
    for source, target in edges:
        following[source].add(target)
    stack, seen = list(starts), set()
    while stack:
        node = stack.pop()
        if node == goal:
            return True
        if node in seen:
            continue
        seen.add(node)
        stack.extend(following[node])
    return False
