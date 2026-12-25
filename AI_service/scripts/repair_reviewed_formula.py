"""Version the reviewed Article 7 extraction repair, preserving old cited rows.

Dry-run by default. Only changed passages are embedded, locally, on --apply.
The source PDF and exact bad row must match the reviewed hashes.
"""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select

from app.config import get_settings
from app.infrastructure.llm.embedding import EmbeddingService
from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.legal_repository import replace_chunks
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentVersion

REVIEW = Path("docs/verification/legal_sources_20261027/formula_extraction_review_20261027.json")
OUTPUT = Path("docs/verification/FORMULA_SOURCE_REPAIR_20261027.json")


def repaired_content(content, review):
    old, new = review["row"], review["visual_transcription"]
    digest = hashlib.sha256(" ".join(old.split()).casefold().encode()).hexdigest()
    if digest != review["row_sha256"] or content.count(old) != 1:
        raise ValueError("Reviewed equation precondition does not match")
    return content.replace(old, new)


async def main(apply=False):
    review = json.loads(REVIEW.read_text(encoding="utf-8"))
    source = review["evidence"][0]
    if hashlib.sha256(Path(source["path"]).read_bytes()).hexdigest() != source["sha256"]:
        raise ValueError("Source PDF differs from reviewed original")
    settings = get_settings()
    if settings.embedding_provider != "local":
        raise ValueError("This repair permits local embeddings only")
    async with get_session_factory()() as db:
        document = (await db.scalars(select(LegalDocument).where(
            LegalDocument.document_number == "113/VBHN-VPQH", LegalDocument.status == "active"))).one()
        rows = list(await db.scalars(select(LegalChunk).where(
            LegalChunk.document_id == document.id, LegalChunk.status == "active")
            .order_by(LegalChunk.order_no, LegalChunk.id)))
        changed = [c for c in rows if review["row"] in c.content]
        if not changed:
            if any(review["visual_transcription"] in c.content for c in rows):
                print("Already repaired; no new version or embedding needed")
                return
            raise ValueError("Reviewed equation absent; abort")
        if len(changed) != 2 or any(not c.structure_path.startswith("Điều 7") for c in changed):
            raise ValueError("Expected exactly the reviewed Article 7 parent and child")
        changed_text = {c.id: repaired_content(c.content, review) for c in changed}
        result = {"applied": apply, "document": document.document_number, "source": source,
                  "previous_versions": sorted({c.document_version_id for c in rows}),
                  "active_chunks": len(rows), "changed_chunks": [
                      {"old_id": c.id, "path": c.structure_path, "old_content": c.content,
                       "new_content": changed_text[c.id]} for c in changed],
                  "paid_provider_calls": 0}
        if not apply:
            print(json.dumps({"dry_run": True, "active_chunks": len(rows), "changed": len(changed)}))
            return
        if OUTPUT.exists():
            raise ValueError("Repair report exists; refusing overwrite")
        embedder = EmbeddingService(settings)
        embedded = [c for c in changed if c.embedding is not None]
        if any(c.embedding_model != embedder.model_name for c in embedded):
            raise ValueError("Embedding model differs from current corpus")
        vectors = dict(zip([c.id for c in embedded],
                           await embedder.embed_batch([changed_text[c.id] for c in embedded]), strict=True))
        ids = {c.id: str(uuid4()) for c in rows}
        copies = []
        fields = ("document_id", "structure_path", "level", "order_no", "tax_types", "embedding_model",
                  "effective_from", "effective_to")
        for c in rows:
            content = changed_text.get(c.id, c.content)
            copies.append(LegalChunk(id=ids[c.id], **{f: getattr(c, f) for f in fields},
                parent_chunk_id=ids.get(c.parent_chunk_id), content=content,
                token_count=c.token_count + (2 if c.id in changed_text else 0),
                embedding=vectors[c.id] if c.id in vectors else c.embedding, status="active"))
        await replace_chunks(db, document.id, copies)
        version = await db.get(LegalDocumentVersion, copies[0].document_version_id)
        version.metadata_snapshot = {**version.metadata_snapshot, "extraction_repair": {
            "review": str(REVIEW), "review_sha256": hashlib.sha256(REVIEW.read_bytes()).hexdigest(),
            "source_sha256": source["sha256"], "page": source["page"],
            "reason": "Restore visually verified equation grouping; legal text unchanged"}}
        result.update(new_version=version.id, new_version_no=version.version_no,
                      local_embeddings=len(vectors), chunk_id_mapping=ids)
        # Retain recoverable audit before commit; transaction outcome is explicit.
        OUTPUT.write_text(json.dumps({**result, "committed": False}, ensure_ascii=False, indent=2), encoding="utf-8")
        await db.commit()
        OUTPUT.write_text(json.dumps({**result, "committed": True}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"committed": True, "version": version.id, "changed": len(changed),
                          "local_embeddings": len(vectors)}))
    await get_engine().dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    asyncio.run(main(parser.parse_args().apply))
