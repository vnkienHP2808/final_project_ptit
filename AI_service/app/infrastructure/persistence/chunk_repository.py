"""PostgreSQL full-text and pgvector chunk-store adapter."""

import re
from datetime import date
from functools import wraps

from sqlalchemy import ColumnElement, case, func, or_, select, text, tuple_
from sqlalchemy.exc import SQLAlchemyError

from app import tax_codes
from app.infrastructure.persistence.consolidated_copies import consolidated_copies
from app.infrastructure.persistence.document_reading_links import reviewed_document_reading_links
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentRelation
from app.infrastructure.persistence.policy_links import reviewed_policy_links
from app.modules.ingestion.domain.lifecycle import HIDDEN_DOCUMENT_STATUSES
from app.modules.tax_qa.domain.amendments import amendment_targets, select_amendments
from app.modules.tax_qa.domain.document_reading import verified_reading_passages
from app.modules.tax_qa.domain.policies import matching_policy_links, required_policy_targets
from app.modules.tax_qa.domain.retrieval import RetrievedChunk, reciprocal_rank_fusion, reserve_keyword_coverage
from app.modules.tax_qa.domain.search_terms import legal_search_terms
from app.shared.errors import IncompleteLegalContext, RetrievalError

WORD = re.compile(r"\w+", re.UNICODE)


def storage_errors(method):
    @wraps(method)
    async def wrapped(*args, **kwargs):
        try:
            return await method(*args, **kwargs)
        except SQLAlchemyError as exc:
            raise RetrievalError("Legal chunk store unavailable") from exc

    return wrapped


def build_tsquery(keywords: list[str]) -> str | None:
    """OR of keyword phrases for to_tsquery('simple', ...); words inside a phrase are joined with <->."""
    parts: list[str] = []
    for keyword in keywords:
        words = WORD.findall(keyword.lower())
        if words:
            parts.append("(" + " <-> ".join(words) + ")")
    return " | ".join(parts) if parts else None


def build_filters(
    tax_types: list[str] | None,
    on_date: date,
    source_type: str = "legal",
    embedding_model: str | None = None,
) -> list[ColumnElement[bool]]:
    filters: list[ColumnElement[bool]] = [
        *validity_filters(on_date),
        LegalChunk.level == "khoan",
        LegalDocument.source_type == source_type,
    ]
    codes = tax_codes.retrieval_codes(tax_types)
    if codes:
        # A tax question also retrieves cross-cutting rules (invoices, tax administration, penalties, OTHER).
        filters.append(LegalChunk.tax_types.overlap(codes))
    if embedding_model:
        # Only chunks embedded by the same model as the query are comparable (and a corpus mid-re-embed stays safe).
        filters.append(LegalChunk.embedding_model == embedding_model)
    return filters


def validity_filters(on_date: date) -> list[ColumnElement[bool]]:
    """Apply the same document/chunk validity to search, parents and companions."""
    return [
        LegalChunk.status == "active",
        LegalDocument.status == "active",
        or_(LegalChunk.effective_from.is_(None), LegalChunk.effective_from <= on_date),
        or_(LegalChunk.effective_to.is_(None), LegalChunk.effective_to > on_date),
        or_(LegalDocument.effective_from.is_(None), LegalDocument.effective_from <= on_date),
        or_(LegalDocument.effective_to.is_(None), LegalDocument.effective_to > on_date),
    ]


def ended_filters(on_date: date) -> list[ColumnElement[bool]]:
    """Active passages of active documents that had stopped applying by the date (validity_filters' status rules,
    the end date reversed): what may be said to have ended, never a staged draft."""
    return [
        LegalChunk.status == "active",
        LegalDocument.status == "active",
        or_(LegalChunk.effective_to <= on_date, LegalDocument.effective_to <= on_date),
    ]


def as_passage(chunk: LegalChunk, document: LegalDocument, **fields) -> RetrievedChunk:
    starts = [d for d in (chunk.effective_from, document.effective_from) if d is not None]
    ends = [d for d in (chunk.effective_to, document.effective_to) if d is not None]
    return RetrievedChunk(
        chunk_id=chunk.id,
        document_id=document.id,
        document_number=document.document_number,
        document_title=document.title,
        structure_path=chunk.structure_path,
        content=chunk.content,
        token_count=chunk.token_count,
        parent_chunk_id=chunk.parent_chunk_id,
        effective_from=max(starts).isoformat() if starts else None,
        effective_to=min(ends).isoformat() if ends else None,
        document_type=getattr(document, "document_type", None),
        tax_types=list(getattr(chunk, "tax_types", None) or []),
        **fields,
    )


class PgVectorChunkRepository:
    document_reading_links = staticmethod(reviewed_document_reading_links)
    consolidated_copies = staticmethod(consolidated_copies)

    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    @storage_errors
    async def memory_search(self, chunk_ids, vector, day, embedding_model, tax_types, top_k=6):
        """Reload cited passages (or children of cited articles); never trust old text/scores."""
        distance = LegalChunk.embedding.cosine_distance(vector)
        async with self.session_factory() as session:
            rows = (await session.execute(
                select(LegalChunk, LegalDocument, (1 - distance).label("similarity"))
                .join(LegalDocument)
                .where(*build_filters(tax_types, day, "legal", embedding_model),
                       or_(LegalChunk.id.in_(chunk_ids), LegalChunk.parent_chunk_id.in_(chunk_ids)),
                       LegalChunk.embedding.is_not(None))
                .order_by(distance, LegalChunk.id).limit(top_k)
            )).all()
        return [as_passage(c, d, similarity=float(score), score=float(score)) for c, d, score in rows]

    @storage_errors
    async def referenced_search(self, targets, vector, day, embedding_model, top_k=6) -> list[RetrievedChunk]:
        """Bounded exact-article lane; preserve date filters and real cosine scores."""
        articles = verified_reading_passages(
            await self.explanation_passages({(t.document, t.path) for t in targets}, day), targets
        )
        allowed = {(p.document_number, p.structure_path) for p in articles}
        by_key = {(t.document, t.path): t for t in targets}
        output = []
        async with self.session_factory() as session:
            for document, path in sorted(allowed):
                distance = LegalChunk.embedding.cosine_distance(vector)
                rows = (await session.execute(
                    select(LegalChunk, LegalDocument, (1 - distance).label("similarity"))
                    .join(LegalDocument)
                    .where(*build_filters(None, day, "legal", embedding_model),
                           LegalDocument.document_number == document,
                           or_(LegalChunk.structure_path == path,
                               LegalChunk.structure_path.startswith(path + " >")),
                           LegalChunk.embedding.is_not(None))
                    .order_by(distance, LegalChunk.id).limit(2)
                )).all()
                target = by_key[(document, path)]
                output.extend(as_passage(c, d, similarity=float(score), score=float(score),
                                         reading_copy_of=target.requested_document
                                         if target.document != target.requested_document else None)
                              for c, d, score in rows)
        return sorted(output, key=lambda p: p.score, reverse=True)[:top_k]

    @storage_errors
    async def explanation_passages(self, targets: set[tuple[str, str]], on_date: date) -> list[RetrievedChunk]:
        """Direct, date-filtered statutory reading references; no vector search or ranking changes."""
        if not targets:
            return []
        async with self.session_factory() as session:
            rows = (
                await session.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument)
                    .where(
                        tuple_(LegalDocument.document_number, LegalChunk.structure_path).in_(sorted(targets)),
                        LegalChunk.level == "dieu",
                        LegalDocument.source_type == "legal",
                        *validity_filters(on_date),
                    )
                    .order_by(LegalDocument.document_number, LegalChunk.structure_path, LegalChunk.id)
                )
            ).all()
        return [as_passage(c, d, context_role="explanation") for c, d in rows]

    @storage_errors
    async def passages_by_path(self, targets: set[tuple[str, str]], on_date: date) -> list[RetrievedChunk]:
        """Direct, date-filtered passages by (document, structure path), any level; used to pin the VAT rate and
        reduction rules for a product question (spec 2026-11-02 §3)."""
        if not targets:
            return []
        async with self.session_factory() as session:
            rows = (
                await session.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument)
                    .where(
                        tuple_(LegalDocument.document_number, LegalChunk.structure_path).in_(sorted(targets)),
                        LegalDocument.source_type == "legal",
                        *validity_filters(on_date),
                    )
                    .order_by(LegalDocument.document_number, LegalChunk.structure_path, LegalChunk.id)
                )
            ).all()
        return [as_passage(c, d, context_role="pinned") for c, d in rows]

    @storage_errors
    async def ended_passages(self, targets: set[tuple[str, str]], on_date: date) -> list[RetrievedChunk]:
        """The pinned passages that had stopped applying by the date (their chunk or document effective_to is on or
        before it), with that date: lets the VAT block say since when the reduction no longer applies (plan
        2026-11-22 item 4). Not context: nothing here is cited."""
        if not targets:
            return []
        async with self.session_factory() as session:
            rows = (
                await session.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument)
                    .where(
                        tuple_(LegalDocument.document_number, LegalChunk.structure_path).in_(sorted(targets)),
                        LegalDocument.source_type == "legal",
                        *ended_filters(on_date),
                    )
                    .order_by(LegalDocument.document_number, LegalChunk.structure_path, LegalChunk.id)
                )
            ).all()
        return [as_passage(c, d, context_role="pinned") for c, d in rows]

    @storage_errors
    async def article_parts(self, document_number: str, path: str, on_date: date) -> list[RetrievedChunk]:
        """An article and every passage under it ("Điều 9", "Điều 9 > Khoản 1 > …") of the document valid on the date,
        in order: what the agent's read_article tool reads (spec 2026-11-18-agent-tools)."""
        async with self.session_factory() as session:
            rows = (
                await session.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument)
                    .where(
                        LegalDocument.document_number == document_number,
                        or_(LegalChunk.structure_path == path, LegalChunk.structure_path.startswith(path + " >")),
                        LegalDocument.source_type == "legal",
                        *validity_filters(on_date),
                    )
                    .order_by(LegalChunk.order_no, LegalChunk.structure_path, LegalChunk.id)
                )
            ).all()
        return [as_passage(c, d) for c, d in rows]

    @storage_errors
    async def passages_by_id(self, chunk_ids: list[str], on_date: date) -> list[RetrievedChunk]:
        """The passages an expert cited for a case still in force on the date, in the order asked: the agent reads
        them as sources, the case itself is none (CASE_STORE_20261127)."""
        wanted = list(dict.fromkeys(chunk_ids))
        if not wanted:
            return []
        async with self.session_factory() as session:
            rows = (
                await session.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument)
                    .where(LegalChunk.id.in_(wanted), LegalDocument.source_type == "legal", *validity_filters(on_date))
                )
            ).all()
        found = {c.id: as_passage(c, d) for c, d in rows}
        return [found[i] for i in wanted if i in found]

    @storage_errors
    async def known_documents(self, numbers: set[str]) -> set[str]:
        """The numbers the corpus holds or is adding (any status but failed, rejected, withdrawn), plus the originals it
        keeps only as a consolidated copy: search_web suggests the rest (spec 2026-11-20-web-search §4.2)."""
        if not numbers:
            return set()
        async with self.session_factory() as session:
            held = set(await session.scalars(select(LegalDocument.document_number).where(
                LegalDocument.document_number.in_(numbers), LegalDocument.source_type == "legal",
                LegalDocument.status.not_in(("failed", "rejected", "withdrawn")))))
        return held | (numbers & set(consolidated_copies()))

    @storage_errors
    async def documents_in_force(self, on_date: date) -> list[tuple[str, str, date | None]]:
        """(document_number, title, effective_from) of the legal documents in force on the date: read_article
        resolves a reference that names a document by its title (spec 2026-11-18-agent-tools)."""
        async with self.session_factory() as session:
            rows = (
                await session.execute(
                    select(LegalDocument.document_number, LegalDocument.title, LegalDocument.effective_from).where(
                        LegalDocument.source_type == "legal",
                        LegalDocument.status == "active",
                        or_(LegalDocument.effective_from.is_(None), LegalDocument.effective_from <= on_date),
                        or_(LegalDocument.effective_to.is_(None), LegalDocument.effective_to > on_date),
                    )
                )
            ).all()
        return [(number, title, start) for number, title, start in rows]

    @storage_errors
    async def form_search(self, lookup, on_date: date, top_k: int = 4) -> list[RetrievedChunk]:
        from app.infrastructure.persistence.form_repository import search_forms

        return await search_forms(self.session_factory, lookup, on_date, top_k)

    @storage_errors
    async def search(
        self,
        query,
        keywords,
        query_vector,
        score_vector,
        tax_types,
        on_date,
        source_type,
        embedding_model,
        top_k,
        rrf_k,
    ) -> list[RetrievedChunk]:
        filters = build_filters(tax_types, on_date, source_type, embedding_model)
        keywords = legal_search_terms(query, keywords)
        tsquery = build_tsquery(keywords)

        async with self.session_factory() as session:
            # Filtered HNSW search: keep scanning the graph until enough rows pass the filters (pgvector >= 0.8).
            await session.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
            vector_ids = list(
                await session.scalars(
                    select(LegalChunk.id)
                    .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                    .where(*filters, LegalChunk.embedding.is_not(None))
                    .order_by(LegalChunk.embedding.cosine_distance(query_vector))
                    .limit(top_k)
                )
            )
            ts = func.to_tsquery("simple", tsquery) if tsquery else func.plainto_tsquery("simple", query)
            keyword_queries = [
                func.to_tsquery("simple", q)
                for keyword in dict.fromkeys(keywords[:5])
                if (q := build_tsquery([keyword]))
            ]
            matched_keywords = sum(case((LegalChunk.content_tsv.op("@@")(q), 1), else_=0) for q in keyword_queries)
            ordering = [matched_keywords.desc()] if keyword_queries else []
            ordering += [func.ts_rank_cd(LegalChunk.content_tsv, ts, 2).desc(), LegalChunk.id]
            text_ids = list(
                await session.scalars(
                    select(LegalChunk.id)
                    .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                    .where(*filters, LegalChunk.content_tsv.op("@@")(ts))
                    .order_by(*ordering)
                    .limit(top_k)
                )
            )
            # Each keyword gets a small independent lane; OR/term-frequency alone can let a long
            # accounting passage displace every match to a different legal action.
            keyword_rankings = []
            for keyword_query in keyword_queries:
                keyword_rankings.append(
                    list(
                        await session.scalars(
                            select(LegalChunk.id)
                            .join(LegalDocument)
                            .where(*filters, LegalChunk.content_tsv.op("@@")(keyword_query))
                            .order_by(
                                func.ts_rank_cd(LegalChunk.content_tsv, keyword_query, 2).desc(),
                                LegalChunk.id,
                            )
                            .limit(3)
                        )
                    )
                )
            keyword_hits = [ranking[i] for i in range(3) for ranking in keyword_rankings if i < len(ranking)]
            fused = reciprocal_rank_fusion([vector_ids, text_ids, *keyword_rankings], k=rrf_k)
            fused = reserve_keyword_coverage(fused, keyword_hits, top_k)
            if not fused:
                return []
            rows = await session.execute(
                select(
                    LegalChunk,
                    LegalDocument,
                    (1 - LegalChunk.embedding.cosine_distance(score_vector)).label("similarity"),
                )
                .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                .where(LegalChunk.id.in_(fused))
            )
            by_id = {
                row.LegalChunk.id: as_passage(
                    row.LegalChunk,
                    row.LegalDocument,
                    similarity=float(row.similarity or 0.0),
                    score=float(row.similarity or 0.0),
                    lexical_priority=row.LegalChunk.id in list(dict.fromkeys(keyword_hits))[: max(1, top_k // 2)],
                )
                for row in rows
            }
        return [by_id[i] for i in fused if i in by_id]

    @storage_errors
    async def parents(self, parent_ids: set[str], on_date: date) -> dict[str, RetrievedChunk]:
        parents: dict[str, RetrievedChunk] = {}
        if parent_ids:
            async with self.session_factory() as session:
                rows = await session.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                    .where(LegalChunk.id.in_(parent_ids), *validity_filters(on_date))
                )
                for row in rows:
                    parents[row.LegalChunk.id] = as_passage(row.LegalChunk, row.LegalDocument)
        return parents

    @storage_errors
    async def article_preambles(self, parent_ids: set[str], on_date: date) -> dict[str, RetrievedChunk]:
        """First valid clause of a retrieved article when its whole parent exceeds the context budget."""
        if not parent_ids:
            return {}
        ranked = (
            select(
                LegalChunk.id,
                func.row_number()
                .over(partition_by=LegalChunk.parent_chunk_id, order_by=(LegalChunk.order_no, LegalChunk.id))
                .label("position"),
            )
            .join(LegalDocument)
            .where(*validity_filters(on_date), LegalChunk.parent_chunk_id.in_(parent_ids), LegalChunk.level == "khoan")
        ).subquery()
        async with self.session_factory() as session:
            rows = (
                await session.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument)
                    .where(LegalChunk.id.in_(select(ranked.c.id).where(ranked.c.position == 1)))
                )
            ).all()
        return {c.parent_chunk_id: as_passage(c, d, context_role="article_preamble") for c, d in rows}

    @storage_errors
    async def legal_companions(self, chunks: list[RetrievedChunk], on_date: date) -> list[RetrievedChunk]:
        """Close incoming amendment edges and retain required operative/transitional clauses.

        Empty affected_paths is unknown scope, not 'nothing affected'. Never rely
        on embedding similarity to decide whether an amendment must be checked.
        Whole-document replacement/repeal needs curated validity, not guessed
        mappings between unrelated article numbers.
        """
        paths: dict[str, set[str]] = {}
        for chunk in chunks:
            # Optional parent expansion may expose any clause of this article.
            # Resolve amendments at that scope before deciding whether it fits.
            paths.setdefault(chunk.document_id, set()).add(chunk.structure_path.split(">", 1)[0].strip())
        frontier = set(paths)
        seen_edges: set[str] = set()
        companions: dict[str, RetrievedChunk] = {}
        numbers = {c.document_id: c.document_number for c in chunks}
        async with self.session_factory() as session:
            links = reviewed_policy_links()
            for seed in chunks:
                seed.reference_documents = sorted(
                    {
                        target["document"]
                        for link in matching_policy_links([seed], on_date, links)
                        if link.get("require_normative_citation")
                        for target in link["required"]
                    }
                )
            # Reviewed supplements can affect the current rule without legally
            # amending its text (e.g. temporary VAT reductions). Include them
            # before closing amendment edges so their own changes are checked.
            for document_number, prefix in sorted(required_policy_targets(chunks, on_date, links)):
                rows = (
                    await session.execute(
                        select(LegalChunk, LegalDocument)
                        .join(LegalDocument)
                        .where(
                            LegalDocument.document_number == document_number,
                            LegalChunk.level == "khoan",
                            or_(
                                LegalChunk.structure_path == prefix,
                                LegalChunk.structure_path.startswith(prefix + " >"),
                                LegalChunk.structure_path.startswith(prefix + " (phần "),
                            ),
                            *validity_filters(on_date),
                        )
                        .order_by(LegalChunk.order_no, LegalChunk.id)
                        .limit(101)
                    )
                ).all()
                if not rows or len(rows) > 100:
                    raise IncompleteLegalContext("Required supplemental legal context missing or too large")
                for chunk, document in rows:
                    passage = as_passage(chunk, document, context_role="policy")
                    companions[passage.chunk_id] = passage
                    paths.setdefault(passage.document_id, set()).add(prefix)
                    numbers[passage.document_id] = passage.document_number
                    frontier.add(passage.document_id)
                chunks = [*chunks, *(companions[c.id] for c, _ in rows)]
            # If the search returned an amendment's transitional clause, also
            # include its operative clauses. Narrowing would require its base.
            outgoing = (
                await session.execute(
                    select(LegalDocumentRelation, LegalDocument)
                    .join(LegalDocument, LegalDocument.id == LegalDocumentRelation.document_id)
                    .where(
                        # Withdrawn/unpublished documents never answer, so their relations must not either.
                        LegalDocument.status.not_in(HIDDEN_DOCUMENT_STATUSES),
                        LegalDocumentRelation.document_id.in_(frontier),
                        LegalDocumentRelation.relation_type == "amends",
                        or_(
                            LegalDocumentRelation.effective_from.is_(None),
                            LegalDocumentRelation.effective_from <= on_date,
                        ),
                    )
                )
            ).all()
            source_edges: dict[str, list] = {}
            for relation, document in outgoing:
                if document.effective_from and document.effective_from > on_date:
                    continue
                if not (relation.effective_from or document.effective_from):
                    raise IncompleteLegalContext("Unknown amendment effective date")
                source_edges.setdefault(document.id, []).append(relation)
            for source_id, relations in source_edges.items():
                if any(
                    passage.document_id == source_id and passage.context_role == "policy"
                    for passage in companions.values()
                ):
                    continue
                scope = set().union(*(paths.get(r.related_document_id, set()) for r in relations))
                if not scope and len(relations) == 1:
                    targets = [amendment_targets(c.content) for c in chunks if c.document_id == source_id]
                    if targets and all(target is not None for target in targets):
                        scope = {f"Điều {n}" for target in targets for n in target or []}
                passages = select_amendments(
                    await self._companion_passages(session, source_id, on_date),
                    scope,
                    numbers.get(relations[0].related_document_id) if len(relations) == 1 else None,
                )
                for passage in passages:
                    passage.context_role = "amendment"
                    companions[passage.chunk_id] = passage
                    paths.setdefault(source_id, set()).add(passage.structure_path)
            # Bounded traversal fails closed on cycles/large graphs rather than
            # returning a silently truncated amendment chain.
            for _ in range(8):
                if not frontier:
                    break
                rows = (
                    await session.execute(
                        select(LegalDocumentRelation, LegalDocument)
                        .join(LegalDocument, LegalDocument.id == LegalDocumentRelation.document_id)
                        .where(
                            # Withdrawn/unpublished documents never answer, so their relations must not either.
                            LegalDocument.status.not_in(HIDDEN_DOCUMENT_STATUSES),
                            LegalDocumentRelation.related_document_id.in_(frontier),
                            or_(
                                LegalDocumentRelation.effective_from.is_(None),
                                LegalDocumentRelation.effective_from <= on_date,
                            ),
                        )
                        .order_by(LegalDocumentRelation.effective_from, LegalDocumentRelation.id)
                    )
                ).all()
                following: set[str] = set()
                for relation, document in rows:
                    if document.effective_from and document.effective_from > on_date:
                        continue
                    if relation.id in seen_edges:
                        raise IncompleteLegalContext("Cyclic legal amendment relations")
                    seen_edges.add(relation.id)
                    if len(seen_edges) > 64:
                        raise IncompleteLegalContext("Legal amendment graph too large")
                    if not (relation.effective_from or document.effective_from):
                        raise IncompleteLegalContext("Unknown amendment effective date")
                    affected = relation.affected_paths or []
                    if not isinstance(affected, list) or not all(isinstance(a, str) for a in affected):
                        raise IncompleteLegalContext("Invalid amendment scope metadata")
                    base_paths = paths[relation.related_document_id]
                    if affected and not any(
                        a.casefold() == b.casefold()
                        or a.casefold().startswith(b.casefold() + " >")
                        or b.casefold().startswith(a.casefold() + " >")
                        for a in affected
                        for b in base_paths
                    ):
                        continue
                    if relation.relation_type != "amends":
                        raise IncompleteLegalContext("Retrieved document has an effective replacement/repeal")
                    # A reviewed supplemental link can name the exact operative
                    # provision in an amendment. Keep that bounded evidence
                    # instead of pulling every mechanically ambiguous clause
                    # from the same amending document.
                    if any(
                        passage.document_id == document.id and passage.context_role == "policy"
                        for passage in companions.values()
                    ):
                        continue
                    passages = select_amendments(
                        await self._companion_passages(session, document.id, on_date),
                        base_paths,
                        numbers.get(relation.related_document_id),
                    )
                    for passage in passages:
                        passage.context_role = "amendment"
                        passage.amends_document_number = numbers.get(relation.related_document_id)
                        numbers[document.id] = document.document_number
                        companions[passage.chunk_id] = passage
                        paths.setdefault(document.id, set()).add(passage.structure_path)
                    if passages:
                        following.add(document.id)
                frontier = following
            if frontier:
                raise IncompleteLegalContext("Legal amendment chain exceeds traversal limit")
        return list(companions.values())

    async def _companion_passages(self, session, document_id: str, on_date: date) -> list[RetrievedChunk]:
        rows = (
            await session.execute(
                select(LegalChunk, LegalDocument)
                .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                .where(LegalChunk.document_id == document_id, LegalChunk.level == "khoan", *validity_filters(on_date))
                .order_by(LegalChunk.order_no, LegalChunk.id)
                .limit(1001)
            )
        ).all()
        if not rows or len(rows) > 1000:
            raise IncompleteLegalContext("Required amendment passages missing or too large")
        return [as_passage(chunk, document) for chunk, document in rows]
