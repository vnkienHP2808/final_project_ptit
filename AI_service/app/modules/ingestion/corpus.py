"""Load the legal corpus catalog into the `ai` database, incrementally.

The catalog (`catalog.json`, built by scripts/build_catalog.py and checked by scripts/audit_corpus.py) is the
source of truth. Each run compares it with the database and only does the work that changed:

- add       a document that is not in the database yet;
- reindex   a document whose file changed (stored under a content-addressed key), that failed before, that was
            embedded by another model, or every document with `force`;
- metadata  a document whose file is unchanged but whose metadata changed (often an end date derived from a
            newly added replacing law): update the document and its active chunks, without re-embedding;
- retire    a corpus document that left the catalog (e.g. now covered by a consolidated text);
- unchanged nothing to do.
- (reviewer-managed) a document a reviewer has acted on through the legal admin is left alone.

Relations (`replaces`, `amends`) between corpus documents are synchronised afterwards. Expired documents stay
`active` with their `effective_to`: retrieval filters by date, so they still answer questions about the past
(the API path `IngestionPipeline.run(replaces=...)` marks replaced documents `superseded` instead).
"""

import hashlib
import json
import logging
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from sqlalchemy import delete, exists, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.persistence import legal_repository as legal_repo
from app.infrastructure.persistence.models import LegalAdminAudit, LegalChunk, LegalDocument, LegalDocumentRelation

log = logging.getLogger(__name__)

# Fixed namespace: the same catalog key always maps to the same document id.
CORPUS_NAMESPACE = uuid.UUID("6f1c9f3e-2b7a-4c55-9a0e-5d3b8c1e7a42")
KEY_PREFIX = "corpus/"
METADATA_FIELDS = (
    "document_number",
    "title",
    "document_type",
    "issuer",
    "issued_date",
    "effective_from",
    "effective_to",
    "tax_types",
)
DATE_FIELDS = {"issued_date", "effective_from", "effective_to"}
BLOCKING_AUDIT_CODES_KEY = "blocking"
# A reviewer write on a catalog document hands it to the legal admin (spec legal corpus admin, plan Task 10).
REVIEWER_ACTIONS = (
    "upload_version", "publish", "restore_version", "update_metadata", "update_relations", "withdraw", "reinstate",
)

Action = Literal["add", "reindex", "metadata", "retire", "unchanged"]


class CorpusError(Exception):
    pass


def document_id_for(key: str) -> str:
    return str(uuid.uuid5(CORPUS_NAMESPACE, key))


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def object_key_for(file: str, sha: str) -> str:
    """Content-addressed: a changed file gets a new key, which is how a run detects it."""
    return f"{KEY_PREFIX}{sha[:16]}/{PurePosixPath(file).name}"


def desired_fields(entry: dict[str, Any]) -> dict[str, Any]:
    db = entry["db"]
    fields = {name: db.get(name) for name in METADATA_FIELDS}
    for name in DATE_FIELDS:
        if fields[name]:
            fields[name] = date.fromisoformat(fields[name])
    fields["tax_types"] = sorted(fields["tax_types"] or [])
    return fields


def current_fields(document: LegalDocument) -> dict[str, Any]:
    values = {name: getattr(document, name) for name in METADATA_FIELDS}
    values["tax_types"] = sorted(values["tax_types"] or [])
    return values


# ----------------------------------------------------------------------------- gate


def check_audit(catalog: dict[str, Any], audit: list[dict[str, Any]] | None, blocking: set[str]) -> None:
    """Refuse to load documents that the audit did not pass (or did not see)."""
    if audit is None:
        raise CorpusError("audit.json không tồn tại: chạy scripts/audit_corpus.py trước")
    audited = {r["key"]: r for r in audit}
    keys = [e["key"] for e in catalog["entries"] if e["ingest"]]
    missing = [k for k in keys if k not in audited]
    if missing:
        raise CorpusError(f"{len(missing)} văn bản chưa được kiểm định (ví dụ {missing[0]}): chạy lại audit")
    failing = [k for k in keys if any(i["code"] in blocking for i in audited[k]["issues"])]
    if failing:
        raise CorpusError(f"{len(failing)} văn bản còn lỗi chặn trong audit (ví dụ {failing[0]})")


# ----------------------------------------------------------------------------- plan


@dataclass
class PlanItem:
    action: Action
    key: str
    document_id: str
    entry: dict[str, Any] | None = None
    object_key: str | None = None
    source: Path | None = None
    reasons: list[str] = field(default_factory=list)
    changes: dict[str, tuple[Any, Any]] = field(default_factory=dict)


@dataclass
class Plan:
    items: list[PlanItem]
    relations_add: list[tuple[str, str, str, date | None, list[str]]]
    relations_remove: list[str]  # relation ids

    def count(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for item in self.items:
            counts[item.action] = counts.get(item.action, 0) + 1
        counts["relations_add"] = len(self.relations_add)
        counts["relations_remove"] = len(self.relations_remove)
        return counts


async def _embedding_models(session: AsyncSession, document_id: str) -> set[str | None]:
    rows = await session.scalars(
        select(LegalChunk.embedding_model)
        .where(LegalChunk.document_id == document_id, LegalChunk.status == "active", LegalChunk.level == "khoan")
        .distinct()
    )
    return set(rows)


async def _incoming_sources(session: AsyncSession, document_id: str) -> set[str]:
    """Sources of the relations that end this document or some of its paths (replaces, repeals, amends)."""
    return set(
        await session.scalars(
            select(LegalDocumentRelation.document_id).where(
                LegalDocumentRelation.related_document_id == document_id,
                LegalDocumentRelation.relation_type.in_(("replaces", "repeals", "amends")),
            )
        )
    )


async def _reviewer_managed(session: AsyncSession, document: LegalDocument, wanted_ids: set[str]) -> bool:
    """The legal admin owns this catalog document now: a reviewer acted on it, or ended it (or some of its paths)
    through a relation from a document outside the catalog (the target stays `active` with an effective_to, plan
    deviation 4). The catalog must not re-ingest it, reset its dates or reactivate it. Targets of other
    reviewer-managed documents are added by `_managed_documents`."""
    if document.status == "withdrawn":
        return True
    acted = await session.scalar(
        select(exists().where(LegalAdminAudit.document_id == document.id,
                              LegalAdminAudit.action.in_(REVIEWER_ACTIONS)))
    )
    if acted:
        return True
    return any(source not in wanted_ids for source in await _incoming_sources(session, document.id))


async def _managed_documents(session: AsyncSession, wanted_ids: set[str]) -> tuple[set[str], set[str]]:
    """(reviewer-managed catalog documents, reviewer-managed corpus documents that left the catalog).

    A relation source counts as foreign when it is outside the catalog or reviewer-managed itself: a managed
    source's relations may have been changed by a reviewer, so its targets are protected too (to a fixed point)."""
    candidates = list(await session.scalars(select(LegalDocument).where(LegalDocument.id.in_(wanted_ids))))
    candidates += list(await session.scalars(select(LegalDocument).where(
        LegalDocument.minio_key.startswith(KEY_PREFIX), LegalDocument.id.not_in(wanted_ids),
        LegalDocument.status != "superseded")))
    managed = {d.id for d in candidates if await _reviewer_managed(session, d, wanted_ids)}
    sources = {d.id: await _incoming_sources(session, d.id) for d in candidates if d.id not in managed}
    grown = True
    while grown:
        grown = False
        for document_id, incoming in sources.items():
            if document_id not in managed and incoming & managed:
                managed.add(document_id)
                grown = True
    return managed & wanted_ids, managed - wanted_ids


async def build_plan(
    session: AsyncSession,
    catalog: dict[str, Any],
    corpus: Path,
    embedding_model: str,
    only: set[str] | None = None,
    force: bool = False,
) -> Plan:
    entries = [e for e in catalog["entries"] if e["ingest"]]
    selected = [e for e in entries if not only or e["key"] in only]
    wanted_ids = {document_id_for(e["key"]) for e in entries}
    # Reviewer-managed-ness is known for every catalog document, also those a `--only` run does not select:
    # their relations must stay out of the relation plan either way.
    # Managed documents that left the catalog keep their relations as well (computed even for `--only` runs).
    managed, managed_left = await _managed_documents(session, wanted_ids)
    items: list[PlanItem] = []

    for entry in selected:
        document_id = document_id_for(entry["key"])
        source = corpus / entry["file"]
        object_key = object_key_for(entry["file"], file_sha256(source))
        item = PlanItem("unchanged", entry["key"], document_id, entry, object_key, source)
        document = await session.get(LegalDocument, document_id)
        if document is None:
            item.action = "add"
            items.append(item)
            continue
        if document_id in managed:
            item.reasons.append(f"reviewer-managed ({document.status})")
            items.append(item)
            continue
        if force:
            item.reasons.append("force")
        if document.minio_key != object_key:
            item.reasons.append("file changed")
        if document.status != "active" or not document.chunk_count:
            item.reasons.append(f"status {document.status}")
        models = await _embedding_models(session, document_id)
        if models != {embedding_model}:
            item.reasons.append(f"embedding model {sorted(m or '-' for m in models)}")
        wanted, current = desired_fields(entry), current_fields(document)
        item.changes = {k: (current[k], wanted[k]) for k in METADATA_FIELDS if current[k] != wanted[k]}
        if item.reasons:
            item.action = "reindex"
        elif item.changes:
            item.action = "metadata"
        items.append(item)

    if not only:
        stored = await session.scalars(select(LegalDocument).where(LegalDocument.minio_key.startswith(KEY_PREFIX)))
        for document in stored:
            if document.id in wanted_ids or document.status == "superseded":
                continue
            if document.id in managed_left:
                reason = f"reviewer-managed ({document.status})"
                items.append(
                    PlanItem("unchanged", document.document_number, document.id, reasons=["not in catalog", reason])
                )
            else:
                items.append(PlanItem("retire", document.document_number, document.id, reasons=["not in catalog"]))

    # A relation can be stored once both documents are loaded: already active, or loaded by this run.
    active = set(
        await session.scalars(
            select(LegalDocument.id).where(LegalDocument.id.in_(wanted_ids), LegalDocument.status == "active")
        )
    )
    available = active | {i.document_id for i in items if i.action in ("add", "reindex")}
    relations_add, relations_remove = await _plan_relations(
        session, catalog, wanted_ids, available, managed, managed_left
    )
    return Plan(items, relations_add, relations_remove)


async def _plan_relations(
    session: AsyncSession,
    catalog: dict[str, Any],
    wanted_ids: set[str],
    available: set[str],
    managed: set[str],
    managed_left: set[str] = frozenset(),
) -> tuple[list[tuple[str, str, str, date | None, list[str]]], list[str]]:
    starts = {
        document_id_for(e["key"]): (date.fromisoformat(e["effective_from"]) if e["effective_from"] else None)
        for e in catalog["entries"]
        if e["ingest"]
    }
    desired: dict[tuple[str, str, str], tuple[date | None, list[str]]] = {}
    for relation in catalog["relations"]:
        if not relation["resolved"]:
            continue
        source, target = document_id_for(relation["source_key"]), document_id_for(relation["target_key"])
        if source in wanted_ids and target in wanted_ids and source != target:
            desired[(source, target, relation["relation_type"])] = (
                starts.get(source),
                sorted(set(relation.get("affected_paths") or [])),
            )
    # Only relations the catalog declared itself: their source is a corpus document the reviewer has not taken over.
    # Wanted documents that left the corpus namespace count as non-catalog too.
    foreign = set(
        await session.scalars(
            select(LegalDocument.id).where(
                LegalDocument.id.in_(wanted_ids), ~LegalDocument.minio_key.startswith(KEY_PREFIX)
            )
        )
    )
    desired = {key: value for key, value in desired.items() if key[0] not in managed and key[0] not in foreign}
    corpus_sources = select(LegalDocument.id).where(LegalDocument.minio_key.startswith(KEY_PREFIX))
    kept = managed | managed_left
    existing = list(
        await session.scalars(
            select(LegalDocumentRelation).where(
                LegalDocumentRelation.document_id.in_(wanted_ids)
                | LegalDocumentRelation.related_document_id.in_(wanted_ids),
                LegalDocumentRelation.document_id.in_(corpus_sources),
                LegalDocumentRelation.document_id.not_in(kept),
                # A managed document that left the catalog keeps the relations pointing at it as well.
                LegalDocumentRelation.related_document_id.not_in(managed_left),
            )
        )
    )
    have = {(r.document_id, r.related_document_id, r.relation_type): r for r in existing}
    changed = {
        key
        for key, (start, affected) in desired.items()
        if key in have
        and (have[key].effective_from != start or sorted(have[key].affected_paths or []) != affected)
    }
    add = [
        (s, t, kind, start, affected)
        for (s, t, kind), (start, affected) in desired.items()
        if ((s, t, kind) not in have or (s, t, kind) in changed) and s in available and t in available
    ]
    remove = [r.id for key, r in have.items() if key not in desired or key in changed]
    return add, remove


# ----------------------------------------------------------------------------- apply

Uploader = Callable[[Path, str], Awaitable[None]]


class _Pipeline:  # what apply_plan needs from IngestionPipeline
    async def run(self, document_id: str, tax_types: list[str] | None = None, **kwargs: Any) -> dict: ...


@dataclass
class ItemResult:
    key: str
    action: Action
    ok: bool
    detail: str = ""


async def _set_fields(document: LegalDocument, entry: dict[str, Any]) -> None:
    for name, value in desired_fields(entry).items():
        setattr(document, name, value)
    document.source_type = "legal"


async def _sync_chunk_metadata(session: AsyncSession, document: LegalDocument, changes: dict) -> None:
    active = select(LegalChunk.id).where(LegalChunk.document_id == document.id, LegalChunk.status == "active")
    chunk_ids = list(await session.scalars(active))
    await session.execute(
        update(LegalChunk)
        .where(LegalChunk.id.in_(chunk_ids))
        .values(
            effective_from=document.effective_from,
            effective_to=document.effective_to,
            tax_types=document.tax_types,
        )
    )
    if {"effective_from", "effective_to"} & changes.keys():
        # Answers that cited this document were checked against its old validity: send them back to review.
        await legal_repo.invalidate_citations(session, chunk_ids)


async def apply_plan(
    plan: Plan,
    session_factory: async_sessionmaker[AsyncSession],
    pipeline: _Pipeline,
    upload: Uploader,
    progress: Callable[[ItemResult], None] | None = None,
) -> list[ItemResult]:
    results: list[ItemResult] = []

    def done(result: ItemResult) -> None:
        results.append(result)
        if progress:
            progress(result)

    for item in [i for i in plan.items if i.action == "retire"]:
        async with session_factory() as session:
            document = await session.get(LegalDocument, item.document_id)
            chunk_ids = list(
                await session.scalars(select(LegalChunk.id).where(LegalChunk.document_id == item.document_id))
            )
            await legal_repo.invalidate_citations(session, chunk_ids)
            await session.execute(
                update(LegalChunk).where(LegalChunk.document_id == item.document_id).values(status="superseded")
            )
            document.status = "superseded"
            await session.commit()
        done(ItemResult(item.key, "retire", True))

    for item in [i for i in plan.items if i.action in ("add", "reindex")]:
        try:
            await upload(item.source, item.object_key)
            async with session_factory() as session:
                document = await session.get(LegalDocument, item.document_id)
                if document is None:
                    document = LegalDocument(id=item.document_id, status="pending")
                    session.add(document)
                await _set_fields(document, item.entry)
                document.minio_key = item.object_key
                await session.commit()
            summary = await pipeline.run(item.document_id, tax_types=item.entry["db"]["tax_types"])
            done(ItemResult(item.key, item.action, True, f"{summary['chunks']} chunk"))
        except Exception as exc:  # one bad document must not stop the corpus; the run reports it
            log.exception("ingestion failed for %s", item.key)
            done(ItemResult(item.key, item.action, False, f"{type(exc).__name__}: {exc}"[:300]))

    for item in [i for i in plan.items if i.action == "metadata"]:
        async with session_factory() as session:
            document = await session.get(LegalDocument, item.document_id)
            await _set_fields(document, item.entry)
            await session.flush()
            await _sync_chunk_metadata(session, document, item.changes)
            await session.commit()
        done(ItemResult(item.key, "metadata", True, ", ".join(item.changes)))

    async with session_factory() as session:
        present = set(await session.scalars(select(LegalDocument.id).where(LegalDocument.status == "active")))
        if plan.relations_remove:
            await session.execute(
                delete(LegalDocumentRelation).where(LegalDocumentRelation.id.in_(plan.relations_remove))
            )
            await session.flush()
        for source, target, kind, start, affected_paths in plan.relations_add:
            if source in present and target in present:
                session.add(
                    LegalDocumentRelation(
                        document_id=source,
                        related_document_id=target,
                        relation_type=kind,
                        effective_from=start,
                        affected_paths=affected_paths,
                    )
                )
        await session.commit()
    return results


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
