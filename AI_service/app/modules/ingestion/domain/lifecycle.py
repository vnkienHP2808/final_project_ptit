"""Legal corpus lifecycle (spec 4.4, 6.3): status tables, metadata/date rules and the version diff.

Pure: no I/O. Persistence and the admin use cases import these names so every status string is written once.
"""

import hashlib
from collections import defaultdict
from datetime import date

from app.shared.errors import Conflict, InvalidInput

DOCUMENT_STATUSES = ("pending", "in_review", "active", "superseded", "expired", "failed", "rejected", "withdrawn")
VERSION_STATUSES = ("ingesting", "in_review", "published", "rejected", "failed")
CHUNK_STATUSES = ("staged", "active", "superseded", "archived")
PENDING_VERSION_STATUSES = ("ingesting", "in_review")
# Chat reads chunks of these documents inside their effectivity window (see chunk_repository.validity_filters).
SEARCHABLE_DOCUMENT_STATUSES = ("active", "superseded", "expired")
# These documents never answer chat; their relations are ignored by the amendment traversal.
HIDDEN_DOCUMENT_STATUSES = ("pending", "in_review", "failed", "rejected", "withdrawn")
# Never published and not being ingested.
DELETABLE_DOCUMENT_STATUSES = ("in_review", "failed", "rejected")
RELATION_TYPES = ("replaces", "amends", "repeals")
AUDIT_ACTIONS = (
    "upload",
    "upload_version",
    "update_metadata",
    "update_relations",
    "publish",
    "reject",
    "restore_version",
    "withdraw",
    "reinstate",
    "delete_draft",
)
SNAPSHOT_FIELDS = (
    "document_number",
    "title",
    "document_type",
    "issuer",
    "issued_date",
    "effective_from",
    "effective_to",
    "source_type",
)
DATE_FIELDS = frozenset({"issued_date", "effective_from", "effective_to"})
EDITABLE_FIELDS = (
    "document_number",
    "title",
    "issuer",
    "issued_date",
    "effective_from",
    "effective_to",
    "tax_types",
    "document_type",
)

# event -> {current status: next status}; anything missing is a 409 invalid_state.
DOCUMENT_TRANSITIONS: dict[str, dict[str, str]] = {
    "upload_version": {"active": "active", "rejected": "pending", "failed": "pending"},
    "publish": {"in_review": "active", "active": "active"},
    # A draft uploaded while active can still be dropped after the document was withdrawn (it stays withdrawn).
    "reject": {"in_review": "rejected", "active": "active", "withdrawn": "withdrawn"},
    "restore": {"active": "active"},
    "withdraw": {"active": "withdrawn"},
    "reinstate": {"withdrawn": "active"},
}
VERSION_TRANSITIONS: dict[str, dict[str, str]] = {
    "publish": {"in_review": "published"},
    "reject": {"in_review": "rejected"},
    "restore": {"published": "published"},
}


def next_document_status(current: str, event: str) -> str:
    allowed = DOCUMENT_TRANSITIONS[event]
    if current not in allowed:
        raise Conflict(f"Cannot {event} a document in status {current}", code="invalid_state")
    return allowed[current]


def next_version_status(current: str, event: str) -> str:
    allowed = VERSION_TRANSITIONS[event]
    if current not in allowed:
        if current == "ingesting":
            raise Conflict("The version is still being ingested; try again when it is in review",
                           code="version_not_ready")
        raise Conflict(f"Cannot {event} a version in status {current}", code="invalid_state")
    return allowed[current]


def document_status_after_ingestion(current: str, succeeded: bool) -> str:
    """Worker outcome. Only a never-published document (`pending`) follows its draft; others keep their status."""
    if current != "pending":
        return current
    return "in_review" if succeeded else "failed"


def as_date(value: date | str | None) -> date | None:
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(value)


def json_ready(values: dict) -> dict:
    return {key: value.isoformat() if isinstance(value, date) else value for key, value in values.items()}


def check_dates(effective_from: date | None, effective_to: date | None) -> None:
    if effective_from and effective_to and effective_to <= effective_from:
        raise InvalidInput("effective_to must be after effective_from (exclusive end date)", code="invalid_dates")


def require_reason(reason: str | None) -> str:
    text = (reason or "").strip()
    if not text:
        raise InvalidInput("A reason is required for this action", code="reason_required")
    return text


def version_snapshot(metadata: dict, tax_types: list[str] | None = None) -> dict:
    """JSON metadata stored with a version and applied to the document when the version is published."""
    snapshot = json_ready({name: metadata[name] for name in SNAPSHOT_FIELDS if name in metadata})
    if tax_types:
        snapshot["tax_types"] = list(tax_types)
    return snapshot


def follow_document_dates(
    chunks: list[tuple[str, date | None, date | None]],
    old_from: date | None,
    old_to: date | None,
    new_from: date | None,
    new_to: date | None,
) -> dict[str, tuple[date | None, date | None]]:
    """Spec 6.3: a chunk follows each document bound it carries; bounds of its own (from `amends`) stay."""
    updates: dict[str, tuple[date | None, date | None]] = {}
    for chunk_id, starts, ends in chunks:
        new_start = new_from if starts == old_from else starts
        new_end = new_to if ends == old_to else ends
        if (new_start, new_end) == (starts, ends):
            continue
        if new_start is not None and new_end is not None and new_end <= new_start:
            raise InvalidInput(f"Chunk {chunk_id} would end on or before it starts", code="invalid_dates")
        updates[chunk_id] = (new_start, new_end)
    return updates


def effective_status(
    status: str, effective_from: date | None, effective_to: date | None, on: date, ended_by: str | None = None
) -> str:
    """Status shown to reviewers on day `on` (plan deviation 4).

    A replaced or repealed document stays `active` in storage with an exclusive effective_to, so retrieval keeps
    answering questions dated before its end; `ended_by` is the type of an incoming replaces/repeals relation that
    is in force on `on`.
    """
    if status != "active":
        return status
    if effective_from and on < effective_from:
        return "not_yet_effective"
    if ended_by == "replaces":
        return "superseded"
    if ended_by == "repeals" or (effective_to and on >= effective_to):
        return "expired"
    return "active"


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def diff_versions(active: list[tuple[str, str]], draft: list[tuple[str, str]]) -> dict[str, list[str]]:
    """(structure_path, content) of two versions -> paths added, removed and changed (by content hash)."""

    def index(rows: list[tuple[str, str]]) -> dict[str, list[str]]:
        grouped: dict[str, list[str]] = defaultdict(list)
        for path, content in rows:
            grouped[path].append(content_hash(content))
        return {path: sorted(hashes) for path, hashes in grouped.items()}

    old, new = index(active), index(draft)
    return {
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "changed": sorted(path for path in old.keys() & new.keys() if old[path] != new[path]),
    }
