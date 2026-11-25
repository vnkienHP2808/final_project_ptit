"""Legal corpus admin use cases (spec 5.2, 6): drafts, publish, reject, rollback, withdraw, relations, reads.

No SQL and no transport here: lifecycle rules come from domain/, persistence from the LegalAdminUnitOfWork port.
"""

import hashlib
import logging
import re
from datetime import UTC, datetime, timedelta
from pathlib import PurePosixPath
from uuid import uuid4

from app import tax_codes
from app.modules.ingestion.domain.lifecycle import (
    DELETABLE_DOCUMENT_STATUSES,
    EDITABLE_FIELDS,
    as_date,
    check_dates,
    document_status_after_ingestion,
    follow_document_dates,
    json_ready,
    next_document_status,
    next_version_status,
    require_reason,
    version_snapshot,
)
from app.modules.ingestion.domain.relations import RelationRequest, RelationSpec, pick_target, validate_relations
from app.modules.ingestion.ports import Actor, CorpusEventPublisher, LegalAdminUnitOfWorkFactory, ObjectStorage
from app.modules.ingestion.service import check_file_type
from app.shared.errors import Conflict, InvalidInput, NotFound

log = logging.getLogger(__name__)
# Objects this service stored itself (upload, new version). Keys registered by Java belong to Java.
OWN_OBJECT_KEY = re.compile(r"^legal/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/[^/]+$")


def check_tax_types(codes: list[str] | None) -> list[str] | None:
    if codes is None:
        return None
    unknown = sorted(set(codes) - set(tax_codes.ALL_CODES))
    if unknown:
        raise InvalidInput(f"Unknown tax types: {', '.join(unknown)}", code="invalid_input")
    return list(dict.fromkeys(codes))


class LegalAdminService:
    def __init__(
        self,
        uow_factory: LegalAdminUnitOfWorkFactory,
        storage: ObjectStorage,
        events: CorpusEventPublisher | None,
        max_upload_bytes: int,
        stale_after: timedelta = timedelta(minutes=30),
    ) -> None:
        self.uow_factory = uow_factory
        self.storage = storage
        self.events = events
        self.max_upload_bytes = max_upload_bytes
        self.stale_after = stale_after

    def check_upload(self, filename: str | None, content: bytes) -> str:
        name = PurePosixPath(filename or "document").name
        check_file_type(name)
        if not content:
            raise InvalidInput("The file is empty", code="empty_file")
        if len(content) > self.max_upload_bytes:
            raise InvalidInput(f"The file is larger than {self.max_upload_bytes} bytes", code="file_too_large")
        return name

    # ------------------------------------------------------------------ drafts (spec 6.1)

    async def upload(self, actor: Actor, filename, content: bytes, metadata: dict,
                     relations: list[RelationRequest] = (), tax_types: list[str] | None = None) -> dict:
        name = self.check_upload(filename, content)
        return await self._draft(actor, None, f"legal/{uuid4()}/{name}", hashlib.sha256(content).hexdigest(),
                                 metadata, list(relations), tax_types, content=content, must_exist=False)

    async def upload_version(self, actor: Actor, document_id: str, filename, content: bytes, changes: dict,
                             relations: list[RelationRequest] | None = None,
                             tax_types: list[str] | None = None) -> dict:
        name = self.check_upload(filename, content)
        return await self._draft(actor, document_id, f"legal/{uuid4()}/{name}", hashlib.sha256(content).hexdigest(),
                                 changes, relations or [], tax_types, content=content, must_exist=True)

    async def register_stored(self, actor: Actor, document_id: str | None, minio_key: str, metadata: dict,
                              replaces: list[str]) -> dict:
        """POST /ai/documents: Java already stored the file; it goes through the same draft flow."""
        check_file_type(minio_key)
        # Fields Java left empty must not erase what is stored for an existing document.
        metadata = {name: value for name, value in metadata.items() if value is not None}
        starts = as_date(metadata.get("effective_from"))
        relations = [RelationRequest("replaces", target_document_id=target, effective_from=starts)
                     for target in dict.fromkeys(replaces)]
        return await self._draft(actor, document_id, minio_key, None, metadata, relations, None,
                                 content=None, must_exist=False)

    async def _draft(self, actor: Actor, document_id: str | None, key: str, file_hash: str | None, metadata: dict,
                     relations: list[RelationRequest], tax_types: list[str] | None, *, content: bytes | None,
                     must_exist: bool) -> dict:
        tax_types = check_tax_types(tax_types)
        async with self.uow_factory() as uow:
            document = await uow.lock_document(document_id) if document_id else None
            if document is None and must_exist:
                raise NotFound("Document not found")
            if document is not None:
                if await uow.pending_version(document.id) is not None:
                    raise Conflict("The document already has a version waiting for review",
                                   code="pending_version_exists")
                status = next_document_status(document.status, "upload_version")
                target_id = document.id
                snapshot = {**document.metadata, **version_snapshot(metadata, tax_types)}
            else:
                status = "pending"
                target_id = document_id or str(uuid4())
                snapshot = version_snapshot(metadata, tax_types)
            starts = as_date(snapshot.get("effective_from"))
            check_dates(starts, as_date(snapshot.get("effective_to")))
            if file_hash:
                await self._refuse_duplicate(uow, file_hash)
            specs = await self._resolve(uow, target_id, starts, relations)
            relations_json = [spec.to_json() for spec in specs]
            if content is not None:
                await self.storage.put(key, content)
            try:
                if document is None:
                    await uow.create_document(target_id, snapshot, key, actor.user_id)
                elif status != document.status:
                    await uow.set_document_status(target_id, status)
                version = await uow.create_version(target_id, key, file_hash, snapshot, relations_json,
                                                   actor.user_id)
                before = None if document is None else {"status": document.status,
                                                        "active_version_id": document.active_version_id}
                after = {"status": status, "version_no": version.version_no, "minio_key": key, "file_hash": file_hash,
                         "metadata": snapshot, "relations": relations_json}
                action = "upload" if document is None else "upload_version"
                await uow.add_audit(actor, action, target_id, version.id, before, after, None)
                await uow.commit()
            except BaseException as exc:  # BaseException: a cancelled request must not leak the stored object
                await uow.rollback()
                if content is not None:
                    await self._delete_object(key)
                if isinstance(exc, Conflict) and exc.code == "duplicate_file" and file_hash and not exc.extra:
                    # Lost the race on the unique index: point at the upload that won it.
                    found = await uow.find_file(file_hash)
                    if found is not None:
                        raise Conflict(str(exc) or "This file is already stored", code="duplicate_file",
                                       extra={"document_id": found[0], "version_id": found[1]}) from exc
                raise
            job_id = await self._enqueue(uow, target_id, version.id, actor.user_id)
        return {"document_id": target_id, "version_id": version.id, "job_id": job_id, "status": "queued"}

    async def _resolve(self, uow, source_id: str, source_effective_from, requests: list[RelationRequest],
                       existing_targets: set[str] | frozenset[str] = frozenset()):
        specs: list[RelationSpec] = []
        for request in requests:
            if request.target_document_id:
                target_id = request.target_document_id
            elif request.target_document_number:
                candidates = await uow.targets_by_number(request.target_document_number)
                target_id = pick_target(request.target_document_number, candidates, source_id)
            else:
                raise InvalidInput("A relation needs target_document_id or target_document_number",
                                   code="invalid_relation")
            paths = tuple(path.strip() for path in request.affected_paths)
            specs.append(RelationSpec(target_id, request.relation_type, request.effective_from, paths, request.note))
        if specs:
            targets = await uow.relation_targets([spec.target_document_id for spec in specs])
            validate_relations(source_id, source_effective_from, specs, targets, await uow.replaces_edges(),
                               existing_targets)
            for spec in specs:
                if spec.relation_type == "amends" and spec.affected_paths:  # path-less only if kept (validated)
                    missing = await uow.unmatched_paths(spec.target_document_id, list(spec.affected_paths))
                    if missing:
                        raise InvalidInput(f"Not found in the target document: {', '.join(missing)}",
                                           code="invalid_relation")
        return specs

    @staticmethod
    async def _refuse_duplicate(uow, file_hash: str) -> None:
        found = await uow.find_file(file_hash)
        if found is not None:
            raise Conflict("This file is already stored", code="duplicate_file",
                           extra={"document_id": found[0], "version_id": found[1]})

    @staticmethod
    async def _enqueue(uow, document_id: str, version_id: str, created_by: int) -> str:
        try:
            return await uow.enqueue_ingestion(document_id, version_id, created_by)
        except Exception:
            # The draft is committed; without a job it would stay `ingesting` and block every new version.
            await uow.rollback()
            await uow.mark_version_failed(version_id, "queue_unavailable")
            await uow.commit()
            raise

    async def _delete_object(self, key: str) -> None:
        if not OWN_OBJECT_KEY.match(key):
            return
        try:
            await self.storage.delete(key)
        except Exception:
            log.warning("could not delete stored object %s", key, exc_info=True)

    # ------------------------------------------------------------------ publish and rollback (spec 6.2, 6.3)

    async def publish(self, actor: Actor, document_id: str, version_id: str,
                      expected_active_version_id: str | None) -> dict:
        async with self.uow_factory() as uow:
            document, version = await self._locked(uow, document_id, version_id)
            next_version_status(version.review_status, "publish")
            status = next_document_status(document.status, "publish")
            self._expect(document, expected_active_version_id)
            specs = [RelationSpec.from_json(raw) for raw in version.pending_relations]
            if specs:
                # Checked at upload; the targets may have changed since (withdrawn, replaced, a new cycle).
                # Targets the document already relates to keep the PUT re-save allowances (e.g. a path-less amends).
                targets = await uow.relation_targets([spec.target_document_id for spec in specs])
                existing = {r["target_document_id"] for r in await uow.outgoing_relations(document_id)}
                validate_relations(document_id, as_date(version.metadata_snapshot.get("effective_from")), specs,
                                   targets, await uow.replaces_edges(), existing)
            relations_json = [spec.to_json() for spec in specs]
            activated = await uow.activate_version(document_id, version_id, actor.user_id, ("staged",))
            if not activated:  # leaving the unit of work without commit discards the swap (as restore does)
                raise Conflict("This version has no staged chunks to publish", code="invalid_state")
            related = await uow.apply_relations(document_id, relations_json)
            before = {"status": document.status, "active_version_id": document.active_version_id,
                      "metadata": document.metadata}
            after = {"status": status, "active_version_id": version_id, "metadata": version.metadata_snapshot,
                     "relations": relations_json}
            await uow.add_audit(actor, "publish", document_id, version_id, before, after, None)
            await uow.commit()
        await self._notify(document_id, version_id, "publish", related, self._tax_types(version, document))
        return {"document_id": document_id, "version_id": version_id, "status": status,
                "active_version_id": version_id, "related_document_ids": related}

    async def restore(self, actor: Actor, document_id: str, version_id: str,
                      expected_active_version_id: str | None, reason: str | None) -> dict:
        """Rollback to an earlier published version. Relations already applied are not reverted (spec 6.3)."""
        reason = require_reason(reason)
        async with self.uow_factory() as uow:
            document, version = await self._locked(uow, document_id, version_id)
            next_version_status(version.review_status, "restore")
            status = next_document_status(document.status, "restore")
            self._expect(document, expected_active_version_id)
            if version_id == document.active_version_id:
                raise Conflict("This version is already the active one", code="invalid_state")
            if version.metadata_snapshot.get("legacy"):
                # Migration 0004 linked every chunk generation of a pre-versioning document to this one version.
                raise Conflict("This is a migrated legacy version: its chunks mix several earlier ingests and "
                               "cannot be restored; upload the file again as a new version", code="invalid_state")
            restored = await uow.activate_version(document_id, version_id, actor.user_id, ("superseded", "archived"))
            if not restored:  # leaving the unit of work without commit discards the swap
                raise Conflict("This version has no stored chunks left to restore", code="invalid_state")
            before = {"active_version_id": document.active_version_id, "metadata": document.metadata}
            after = {"active_version_id": version_id, "metadata": version.metadata_snapshot}
            await uow.add_audit(actor, "restore_version", document_id, version_id, before, after, reason)
            await uow.commit()
        await self._notify(document_id, version_id, "restore_version", [], self._tax_types(version, document))
        return {"document_id": document_id, "version_id": version_id, "status": status,
                "active_version_id": version_id, "related_document_ids": []}

    # ------------------------------------------------------------------ other writes (spec 5.2, 6.3)

    async def reject(self, actor: Actor, document_id: str, version_id: str, reason: str | None) -> dict:
        reason = require_reason(reason)
        async with self.uow_factory() as uow:
            document, version = await self._locked(uow, document_id, version_id)
            if self._stale(version):
                return await self._fail_stale(uow, actor, document, version, reason)
            review = next_version_status(version.review_status, "reject")
            status = next_document_status(document.status, "reject")
            removed = await uow.delete_staged_chunks(version_id)  # never published, never cited; the file stays
            await uow.set_version_review(version_id, review)
            if status != document.status:
                await uow.set_document_status(document_id, status)
            await uow.add_audit(actor, "reject", document_id, version_id,
                                {"status": document.status, "review_status": version.review_status},
                                {"status": status, "review_status": review, "staged_chunks_deleted": removed}, reason)
            await uow.commit()
        return {"document_id": document_id, "version_id": version_id, "status": status,
                "active_version_id": document.active_version_id, "related_document_ids": []}

    def _stale(self, version) -> bool:
        """Plan deviation 14: an `ingesting` draft untouched for longer than LEGAL_INGEST_STALE_MINUTES."""
        return version.review_status == "ingesting" and datetime.now(UTC) - version.created_at > self.stale_after

    async def _fail_stale(self, uow, actor: Actor, document, version, reason: str) -> dict:
        await uow.mark_version_failed(version.id, "ingest_timeout")
        status = document_status_after_ingestion(document.status, False)
        await uow.add_audit(actor, "reject", document.id, version.id,
                            {"status": document.status, "review_status": "ingesting"},
                            {"status": status, "review_status": "failed", "error_code": "ingest_timeout"}, reason)
        await uow.commit()
        return {"document_id": document.id, "version_id": version.id, "status": status,
                "active_version_id": document.active_version_id, "related_document_ids": []}

    async def withdraw(self, actor: Actor, document_id: str, reason: str | None) -> dict:
        return await self._switch(actor, document_id, "withdraw", reason)

    async def reinstate(self, actor: Actor, document_id: str, reason: str | None) -> dict:
        return await self._switch(actor, document_id, "reinstate", reason)

    async def _switch(self, actor: Actor, document_id: str, event: str, reason: str | None) -> dict:
        """Spec 6.3: only legal_documents.status changes; chunks and relations stay as they are."""
        reason = require_reason(reason)
        async with self.uow_factory() as uow:
            document = await self._locked_document(uow, document_id)
            status = next_document_status(document.status, event)
            await uow.set_document_status(document_id, status)
            await uow.add_audit(actor, event, document_id, document.active_version_id, {"status": document.status},
                                {"status": status}, reason)
            await uow.commit()
        await self._notify(document_id, document.active_version_id, event, [], document.tax_types)
        return {"document_id": document_id, "version_id": document.active_version_id, "status": status,
                "active_version_id": document.active_version_id, "related_document_ids": []}

    async def update_metadata(self, actor: Actor, document_id: str, changes: dict, reason: str | None) -> dict:
        reason = require_reason(reason)
        unknown = sorted(set(changes) - set(EDITABLE_FIELDS))
        if unknown:
            raise InvalidInput(f"Not editable: {', '.join(unknown)}", code="invalid_input")
        if not changes:
            raise InvalidInput("Nothing to change", code="invalid_input")
        if "tax_types" in changes:
            changes = {**changes, "tax_types": check_tax_types(changes["tax_types"] or [])}
        stored = json_ready(changes)
        async with self.uow_factory() as uow:
            document = await self._locked_document(uow, document_id)
            merged = {**document.metadata, **stored}
            new_from, new_to = as_date(merged.get("effective_from")), as_date(merged.get("effective_to"))
            check_dates(new_from, new_to)
            pending = await uow.pending_version(document_id)
            if pending is not None:
                draft = {**pending.metadata_snapshot, **stored}
                draft_from = as_date(pending.metadata_snapshot.get("effective_from"))
                draft_to = as_date(pending.metadata_snapshot.get("effective_to"))
                draft_new_from, draft_new_to = as_date(draft.get("effective_from")), as_date(draft.get("effective_to"))
                check_dates(draft_new_from, draft_new_to)
            if document.active_version_id:
                updates = follow_document_dates(await uow.chunk_dates(document.active_version_id),
                                                document.effective_from, document.effective_to, new_from, new_to)
                await uow.set_chunk_dates(updates)
                if "tax_types" in stored:
                    await uow.set_chunk_tax_types(document.active_version_id, stored["tax_types"])
            # A draft's snapshot is applied on publish, so it must carry the edit too (published or not).
            if pending is not None:
                await uow.update_version_snapshot(pending.id, stored)
                if pending.review_status == "in_review":  # staged chunks copied the dates at staging
                    await uow.set_chunk_dates(follow_document_dates(
                        await uow.chunk_dates(pending.id, "staged"), draft_from, draft_to, draft_new_from,
                        draft_new_to))
                    if "tax_types" in stored:
                        await uow.set_chunk_tax_types(pending.id, stored["tax_types"], "staged")
            await uow.update_document_metadata(document_id, stored)
            await uow.add_audit(actor, "update_metadata", document_id, document.active_version_id,
                                {name: document.metadata.get(name) for name in stored}, stored, reason)
            await uow.commit()
        if document.active_version_id and {"effective_from", "effective_to", "tax_types"} & stored.keys():
            await self._notify(document_id, document.active_version_id, "update_metadata", [],
                               stored.get("tax_types", document.tax_types))
        return {"document_id": document_id, "updated": sorted(stored)}

    async def replace_relations(self, actor: Actor, document_id: str, relations: list[RelationRequest],
                                reason: str | None = None) -> dict:
        """Spec 5.2: with a draft, the list waits in pending_relations; otherwise it applies now (spec 6.2 step 4).
        Relations dropped from the list are deleted but their effects on the target are not reverted."""
        async with self.uow_factory() as uow:
            document = await self._locked_document(uow, document_id)
            pending = await uow.pending_version(document_id)
            if pending is None and document.status != "active":
                raise Conflict(f"Relations of a {document.status} document without a draft cannot change",
                               code="invalid_state")
            starts = as_date(pending.metadata_snapshot.get("effective_from")) if pending else document.effective_from
            existing = {r["target_document_id"] for r in await uow.outgoing_relations(document_id)}
            if pending is not None:  # a re-save keeps targets already waiting on the draft, even if withdrawn since
                existing |= {r["target_document_id"] for r in pending.pending_relations}
            specs = await self._resolve(uow, document_id, starts, relations, existing)
            relations_json = [spec.to_json() for spec in specs]
            related: list[str] = []
            if pending is not None:
                before = {"pending_relations": pending.pending_relations}
                await uow.set_pending_relations(pending.id, relations_json)
            else:
                before = {"relations": await uow.outgoing_relations(document_id)}
                await uow.remove_outgoing_relations(document_id)
                related = await uow.apply_relations(document_id, relations_json)
            version_id = pending.id if pending is not None else document.active_version_id
            await uow.add_audit(actor, "update_relations", document_id, version_id, before,
                                {"relations": relations_json, "applied": pending is None}, reason)
            await uow.commit()
        if pending is None:
            await self._notify(document_id, document.active_version_id, "update_relations", related,
                               document.tax_types)
        return {"document_id": document_id, "applied": pending is None, "relations": relations_json}

    async def delete_draft(self, actor: Actor, document_id: str) -> None:
        async with self.uow_factory() as uow:
            document = await self._locked_document(uow, document_id)
            if await uow.has_published_version(document_id):
                raise Conflict("A published document cannot be deleted; withdraw it instead",
                               code="document_published")
            status = document.status
            pending = await uow.pending_version(document_id)
            if status == "pending" and pending is not None and self._stale(pending):
                await uow.mark_version_failed(pending.id, "ingest_timeout")  # plan deviation 14
                status = "failed"
            if status not in DELETABLE_DOCUMENT_STATUSES:
                raise Conflict(f"Cannot delete a document in status {document.status}", code="invalid_state")
            keys = await uow.delete_document(document_id)
            await uow.add_audit(actor, "delete_draft", document_id, None,
                                {"status": document.status, "metadata": document.metadata, "minio_keys": keys},
                                None, None)
            await uow.commit()
        for key in keys:  # after the commit: a store error only leaves an orphan object, logged
            await self._delete_object(key)

    # ------------------------------------------------------------------ reads (spec 5.1)

    async def list_documents(self, *, q=None, tax_type=None, status=None, document_type=None, as_of=None,
                             page: int = 1, size: int = 20) -> dict:
        async with self.uow_factory() as uow:
            items, total = await uow.list_documents(q=q, tax_type=tax_type, status=status,
                                                    document_type=document_type, as_of=as_of,
                                                    offset=(page - 1) * size, limit=size)
        return {"items": items, "page": page, "size": size, "total": total}

    async def document(self, document_id: str) -> dict:
        async with self.uow_factory() as uow:
            detail = await uow.document_detail(document_id)
        if detail is None:
            raise NotFound("Document not found")
        return detail

    async def preview(self, document_id: str, version_id: str, page: int = 1, size: int = 50) -> dict:
        async with self.uow_factory() as uow:
            preview = await uow.version_preview(document_id, version_id, (page - 1) * size, size)
        if preview is None:
            raise NotFound("Version not found")
        preview["structure"].update(page=page, size=size)
        return preview

    async def chunks(self, document_id: str, *, structure_path=None, status=None, version_id=None, chunk_id=None,
                     reading: bool = False, page: int = 1, size: int = 50) -> dict:
        async with self.uow_factory() as uow:
            found = await uow.list_chunks(document_id, structure_path=structure_path, status=status,
                                          version_id=version_id, chunk_id=chunk_id, reading=reading,
                                          offset=(page - 1) * size, limit=size)
        if found is None:
            raise NotFound("Document not found")
        items, total = found
        return {"items": items, "page": page, "size": size, "total": total}

    async def reading(self, document_id: str, *, version_id: str | None = None, chunk_id: str | None = None) -> dict:
        """The whole text of a version for the reading page (spec 2026-11-19-legal-reader §3.2)."""
        async with self.uow_factory() as uow:
            view = await uow.reading_view(document_id, version_id, chunk_id)
        if view is None:
            raise NotFound("Document or version not found", code="version_not_found")
        return view

    async def original_file(self, document_id: str, version_id: str) -> tuple[bytes, str]:
        """(content, file extension) of the file a version was ingested from."""
        async with self.uow_factory() as uow:
            key = await uow.version_file(document_id, version_id)
        content = await self.storage.get(key, self.max_upload_bytes) if key else None
        if content is None:
            raise NotFound("File not found", code="file_not_found")
        return content, PurePosixPath(key).suffix.lstrip(".").lower()

    async def audit(self, *, document_id=None, actor_id=None, action=None, date_from=None, date_to=None,
                    page: int = 1, size: int = 50) -> dict:
        async with self.uow_factory() as uow:
            items, total = await uow.list_audit(document_id=document_id, actor_id=actor_id, action=action,
                                                date_from=date_from, date_to=date_to,
                                                offset=(page - 1) * size, limit=size)
        return {"items": items, "page": page, "size": size, "total": total}

    @staticmethod
    async def _locked_document(uow, document_id: str):
        document = await uow.lock_document(document_id)
        if document is None:
            raise NotFound("Document not found")
        return document

    async def _locked(self, uow, document_id: str, version_id: str):
        document = await self._locked_document(uow, document_id)
        version = await uow.get_version(document_id, version_id)
        if version is None:
            raise NotFound("Version not found")
        return document, version

    @staticmethod
    def _expect(document, expected_active_version_id: str | None) -> None:
        if (expected_active_version_id or None) != document.active_version_id:
            raise Conflict(
                f"The active version is {document.active_version_id}, not {expected_active_version_id}",
                code="stale_active_version",
            )

    @staticmethod
    def _tax_types(version, document) -> list[str]:
        return list(version.metadata_snapshot.get("tax_types") or version.ingest_report.get("tax_types")
                    or document.tax_types)

    async def _notify(self, document_id: str, version_id: str | None, action: str, related: list[str],
                      tax_types: list[str]) -> None:
        if self.events is None:
            return
        payload = {"document_id": document_id, "version_id": version_id, "action": action,
                   "related_document_ids": list(related), "tax_types": list(tax_types or [])}
        try:
            await self.events.corpus_changed(payload)
        except Exception:  # the change is committed; a lost event is recovered by re-reading /ai/documents
            log.exception("legal.corpus_changed for %s was not published", document_id)
