"""Fingerprint legal retrieval inputs in one PostgreSQL read-only snapshot."""

import hashlib
import json

from sqlalchemy import Text, cast, func, select, text

from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentRelation


async def corpus_snapshot(session_factory, required_chunk_ids=(), *, exclude_document_ids=()) -> dict:
    tables = {
        "documents": select(
            LegalDocument.id,
            LegalDocument.document_number,
            LegalDocument.title,
            LegalDocument.status,
            LegalDocument.source_type,
            LegalDocument.effective_from,
            LegalDocument.effective_to,
            LegalDocument.tax_types,
        ).order_by(LegalDocument.id),
        "chunks": select(
            LegalChunk.id,
            LegalChunk.document_id,
            LegalChunk.document_version_id,
            LegalChunk.parent_chunk_id,
            LegalChunk.structure_path,
            LegalChunk.level,
            LegalChunk.order_no,
            LegalChunk.status,
            LegalChunk.effective_from,
            LegalChunk.effective_to,
            LegalChunk.token_count,
            LegalChunk.tax_types,
            LegalChunk.embedding_model,
            func.md5(LegalChunk.content),
            func.md5(cast(LegalChunk.embedding, Text)),
        ).order_by(LegalChunk.id),
        "relations": select(
            LegalDocumentRelation.id,
            LegalDocumentRelation.document_id,
            LegalDocumentRelation.related_document_id,
            LegalDocumentRelation.relation_type,
            LegalDocumentRelation.effective_from,
            LegalDocumentRelation.affected_paths,
            LegalDocumentRelation.note,
        ).order_by(LegalDocumentRelation.id),
    }
    signatures, counts = {}, {}
    if exclude_document_ids:
        tables["documents"] = tables["documents"].where(LegalDocument.id.not_in(exclude_document_ids))
        tables["chunks"] = tables["chunks"].where(LegalChunk.document_id.not_in(exclude_document_ids))
        tables["relations"] = tables["relations"].where(
            LegalDocumentRelation.document_id.not_in(exclude_document_ids),
            LegalDocumentRelation.related_document_id.not_in(exclude_document_ids),
        )
    ids = set()
    async with session_factory() as session:
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        for name, query in tables.items():
            rows = [tuple(row) for row in await session.execute(query)]
            if name == "chunks":
                ids = {row[0] for row in rows}
            signatures[name] = hashlib.sha256(json.dumps(rows, ensure_ascii=False, default=str).encode()).hexdigest()
            counts[name] = len(rows)
    missing = set(required_chunk_ids) - ids
    if missing:
        raise ValueError(f"Reference chunks missing from corpus: {sorted(missing)}")
    return {
        "sha256": hashlib.sha256(json.dumps(signatures, sort_keys=True).encode()).hexdigest(),
        "tables": signatures,
        "counts": counts,
    }
