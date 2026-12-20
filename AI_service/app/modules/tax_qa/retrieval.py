"""Retrieval orchestration independent of SQL and the vector-store implementation."""

import asyncio
import logging
import math
from dataclasses import replace
from datetime import date

from app.config import Settings, get_settings
from app.modules.tax_qa.application.ports import ChunkRepository, Embedder, Reranker
from app.modules.tax_qa.domain.answer_requirements import tax_basis_targets
from app.modules.tax_qa.domain.document_reading import reading_targets, verified_reading_passages
from app.modules.tax_qa.domain.forms import FORM_CODE, FormLookup, form_lookup
from app.modules.tax_qa.domain.retrieval import (
    RetrievedChunk,
    expand_with_parents,
    fuse_searches,
    reciprocal_rank_fusion,
)
from app.modules.tax_qa.domain.search_terms import legal_action_terms
from app.modules.tax_qa.domain.unit_retrieval import fair_context
from app.shared.errors import IncompleteLegalContext
from app.shared.tracing import timed_phase

log = logging.getLogger(__name__)

_ACCOUNTING_RETRIEVAL_CUES = (
    "giá vốn",
    "hàng tồn kho",
    "nhập xuất tồn",
    "nhập - xuất - tồn",
    "phương pháp bình quân",
    "hạch toán",
    "sổ kế toán",
    "chứng từ kế toán",
    "chế độ kế toán",
    "bút toán",
    "ghi nhận kế toán",
)  # 11/12 (Báo cáo 9.122): removed 3 phrases written from supermarket failures of 24–26/10


def _effective_tax_types(query: str, keywords: list[str], tax_types: list[str] | None):
    """Add the accounting corpus only when the question asks an accounting facet."""
    if not tax_types:
        return tax_types
    codes = list(tax_types)
    lowered = " ".join([query, *keywords]).casefold()
    if any(code.upper() == "CIT" for code in codes) and any(cue in lowered for cue in _ACCOUNTING_RETRIEVAL_CUES):
        if not any(code.upper() == "ACCOUNTING" for code in codes):
            codes.append("ACCOUNTING")
    return codes


class RetrievalService:
    def __init__(
        self,
        repository: ChunkRepository | None,
        embedder: Embedder | None,
        reranker: Reranker | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.repository = repository
        self.embedder = embedder
        self.reranker = reranker
        self.settings = settings or get_settings()

    reciprocal_rank_fusion = staticmethod(reciprocal_rank_fusion)
    expand_with_parents = staticmethod(expand_with_parents)

    async def hybrid_search(
        self,
        query: str,
        keywords: list[str],
        tax_types: list[str] | None = None,
        on_date: date | None = None,
        source_type: str = "legal",
        top_k: int | None = None,
        alt_query: str | None = None,
        additional_queries: list[str] | None = None,
        memory_chunk_ids: list[str] | None = None,
        separate_queries: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        """Hybrid search on the rewritten query; `alt_query` (the user's own words) is searched too and the
        two rankings are fused. A rewrite can drop the very words a condition or threshold is phrased with.
        Every chunk's `similarity` is measured against the REWRITTEN query, so the relevance gate keeps its
        meaning whichever search found the chunk.
        `separate_queries` (the request in the law's words, domain/legal_query.py) are searched alone and
        interleaved with the fused ranking, not fused by RRF: a passage only that search finds would sink below
        the passages both rankings share (9.116, CANDIDATES_20261210 law_words_probe)."""
        top_k = top_k or self.settings.retrieve_top_k
        assert self.embedder is not None
        search_tax_types = _effective_tax_types(query, keywords, tax_types)
        with timed_phase("query_embedding", model_name=getattr(self.embedder, "model_name", None)):
            rewrite_vector = await self.embedder.embed_query(query)
        primary = await self._search_once(
            query, keywords, search_tax_types, on_date, source_type, top_k, query_vector=rewrite_vector
        )
        rankings = [primary]
        seen = {query.strip()}
        others = ([alt_query] if alt_query else []) + list(additional_queries or [])[:2]
        for other in others:
            other = other.strip()
            if not other or other in seen:
                continue
            seen.add(other)
            rankings.append(
                await self._search_once(other, [], search_tax_types, on_date, source_type, top_k, rewrite_vector)
            )
        fused = primary if len(rankings) == 1 else fuse_searches(rankings, top_k, self.settings.rrf_k)
        lanes = [fused]
        for other in separate_queries or []:
            other = other.strip()
            if not other or other in seen:
                continue
            seen.add(other)
            lanes.append(await self._search_once(other, [], search_tax_types, on_date, source_type, top_k,
                                                 rewrite_vector))
        if len(lanes) > 1:
            fused = fair_context(lanes, top_k)
        if self.settings.tax_qa_statement_grounding_enabled and source_type == "legal":
            links = getattr(self.repository, "document_reading_links", lambda: [])()
            targets = reading_targets(alt_query or query, on_date or date.today(), links)
            if targets and (lookup := getattr(self.repository, "referenced_search", None)):
                direct = await lookup(targets, rewrite_vector, on_date or date.today(),
                                      getattr(self.embedder, "model_name", None), top_k=min(6, top_k))
                # The candidate lane shares the original embedding. Normal reranking
                # still grades relevance; a name match never fabricates confidence.
                by_id = {}
                for candidate in [*direct, *fused]:
                    by_id.setdefault(candidate.chunk_id, candidate)
                fused = list(by_id.values())[:top_k]
        if memory_chunk_ids and source_type == "legal" and (lookup := getattr(self.repository, "memory_search", None)):
            remembered = await lookup(memory_chunk_ids[:12], rewrite_vector, on_date or date.today(),
                                      getattr(self.embedder, "model_name", None), search_tax_types, top_k=min(6, top_k))
            by_id = {}
            for candidate in [*remembered, *fused]:
                by_id.setdefault(candidate.chunk_id, candidate)
            fused = list(by_id.values())[:top_k]
        return fused

    async def _search_once(
        self,
        query: str,
        keywords: list[str],
        tax_types: list[str] | None,
        on_date: date | None,
        source_type: str,
        top_k: int,
        similarity_vector: list[float] | None = None,
        query_vector: list[float] | None = None,
    ) -> list[RetrievedChunk]:
        assert self.repository is not None and self.embedder is not None
        if query_vector is None:
            with timed_phase("query_embedding", model_name=getattr(self.embedder, "model_name", None)):
                query_vector = await self.embedder.embed_query(query)
        with timed_phase("retrieval_sql"):
            return await self.repository.search(
                query,
                keywords,
                query_vector,
                similarity_vector or query_vector,
                tax_types,
                on_date or date.today(),
                source_type,
                getattr(self.embedder, "model_name", None),
                top_k,
                self.settings.rrf_k,
            )

    async def rerank(
        self, query: str, candidates: list[RetrievedChunk], top_k: int | None = None, local: bool = True
    ) -> list[RetrievedChunk]:
        """local=False keeps the fused order without the cross-encoder (JEV fallback, jev_fallback_local_rerank)."""
        top_k = top_k or self.settings.rerank_top_k
        if not candidates:
            return []
        actions = legal_action_terms(query)

        def select(rows):
            # An explicit requested legal action must survive generic background similarity.
            # This only orders existing valid candidates; cosine and the relevance gate stay unchanged.
            if actions:
                rows = sorted(
                    rows,
                    key=lambda c: sum(term in " ".join(c.content.lower().split()) for term in actions),
                    reverse=True,
                )
            return rows[:top_k]

        if self.reranker is None or not local:
            return select(candidates)
        pool = candidates[: self.settings.rerank_candidates]
        try:
            scores = await asyncio.wait_for(
                self.reranker.score(query, [c.content for c in pool]), timeout=self.settings.rerank_timeout_s
            )
            if len(scores) != len(pool) or any(not math.isfinite(float(s)) for s in scores):
                raise ValueError("Incomplete or non-finite reranker scores")
        except Exception:  # includes the timeout: the fused order is still a usable answer
            log.exception("reranker failed or timed out; keeping fused order")
            return select(candidates)
        # The reranker only orders the chunks. `score` (what the relevance gate reads) stays the cosine similarity the
        # threshold was calibrated on; the reranker's own scale (0 to 1, different distribution) is kept apart.
        rescored = [replace(c, rerank_score=float(s)) for c, s in zip(pool, scores, strict=True)]
        return select(sorted(rescored, key=lambda c: c.rerank_score or 0.0, reverse=True))

    async def passages_by_path(self, targets: set[tuple[str, str]], on_date):
        """Passages pinned by path (spec 2026-11-02 §3); none when the repository cannot read them."""
        lookup = getattr(self.repository, "passages_by_path", None)
        return await lookup(targets, on_date) if lookup else []

    async def ended_passages(self, targets: set[tuple[str, str]], on_date):
        """Pinned passages that stopped applying by the date (plan 2026-11-22 item 4); none without the method."""
        lookup = getattr(self.repository, "ended_passages", None)
        return await lookup(targets, on_date) if lookup else []

    async def article_parts(self, document_number: str, path: str, on_date):
        """An article and the passages under it (read_article, spec 2026-11-18); none without a repository method."""
        lookup = getattr(self.repository, "article_parts", None)
        return await lookup(document_number, path, on_date) if lookup else []

    async def passages_by_id(self, chunk_ids: list[str], on_date):
        """The passages an expert case cited, in force on the date (agent, CASE_STORE_20261127); none without a
        repository method."""
        lookup = getattr(self.repository, "passages_by_id", None)
        return await lookup(chunk_ids, on_date) if lookup else []

    def consolidated_copies(self) -> dict:
        """Originals the corpus keeps only as a consolidated copy (read_article reads the copy)."""
        lookup = getattr(self.repository, "consolidated_copies", None)
        return lookup() if lookup else {}

    async def known_documents(self, numbers: set[str]) -> set[str]:
        """The document numbers the corpus holds (search_web, spec 2026-11-20); none without a repository method."""
        lookup = getattr(self.repository, "known_documents", None)
        return await lookup(numbers) if lookup else set()

    async def documents_in_force(self, on_date):
        """(number, title, effective_from) of the documents in force (read_article resolves a document by name)."""
        lookup = getattr(self.repository, "documents_in_force", None)
        return await lookup(on_date) if lookup else []

    async def companion_tokens(self, chunks: list[RetrievedChunk], on_date: date | None, held: set[str]) -> int:
        """The tokens of the passages required with `chunks` (their amendments) that `held` already lists."""
        assert self.repository is not None
        companions = await self.repository.legal_companions(chunks, on_date or date.today())
        return sum(c.token_count for c in companions if c.chunk_id in held)

    async def expand_context(
        self, chunks: list[RetrievedChunk], max_tokens: int | None = None, on_date: date | None = None
    ) -> list[RetrievedChunk]:
        assert self.repository is not None
        if not chunks:
            return []
        on_date = on_date or date.today()
        budget = self.settings.max_context_tokens if max_tokens is None else max_tokens
        seeds = list({c.chunk_id: c for c in chunks}.values())
        companions = await self.repository.legal_companions(seeds, on_date)
        if sum(c.token_count for c in [*seeds, *companions]) > budget:
            # Keep the reranked order, but admit a candidate only together with
            # its complete current-law closure. This avoids both unsafe
            # amendment truncation and a total failure caused by one low-ranked
            # legacy/case-specific passage.
            selected: list[RetrievedChunk] = []
            selected_companions: list[RetrievedChunk] = []
            for seed in seeds:
                trial = [*selected, seed]
                trial_companions = await self.repository.legal_companions(trial, on_date)
                if sum(c.token_count for c in [*trial, *trial_companions]) <= budget:
                    selected = trial
                    selected_companions = trial_companions
            if not selected:
                raise IncompleteLegalContext("Required legal context exceeds token budget")
            seeds, companions = selected, selected_companions
        required = {c.chunk_id: c for c in companions}
        seeds = [c for c in seeds if c.chunk_id not in required]
        # Reserve the amendment budget before optional parent expansion. If even
        # the original clauses plus their legal closure do not fit, do not drop
        # the amendments and let the answer rely on superseded wording.
        available = budget - sum(c.token_count for c in required.values())
        if sum(c.token_count for c in seeds) > available:
            raise IncompleteLegalContext("Required legal context exceeds token budget")
        parent_ids = {c.parent_chunk_id for c in chunks if c.parent_chunk_id}
        parents = await self.repository.parents(parent_ids, on_date) if parent_ids else {}
        for parent_id, parent in parents.items():
            copies = {c.reading_copy_of for c in seeds if c.parent_chunk_id == parent_id and c.reading_copy_of}
            parent.reading_copy_of = next(iter(copies)) if len(copies) == 1 else None
            parent.reference_documents = sorted(
                {
                    number
                    for child in seeds
                    if child.parent_chunk_id == parent_id
                    for number in child.reference_documents
                }
            )
        # Reserve room for later seeds too; the greedy legacy helper could spend
        # it all on the first parent and omit a later retrieved clause.
        expanded: list[RetrievedChunk] = []
        covered: set[str] = set()
        partial_parents: set[str] = set()
        used = 0
        for index, child in enumerate(seeds):
            if child.parent_chunk_id in covered:
                continue
            reserve = sum(c.token_count for c in seeds[index + 1 :] if c.parent_chunk_id not in covered)
            chosen = self.expand_with_parents(
                [child],
                {} if child.parent_chunk_id in partial_parents else parents,
                available - used - reserve,
            )
            if not chosen:
                raise IncompleteLegalContext("Required retrieved clause omitted")
            expanded.extend(chosen)
            covered.add(chosen[0].chunk_id)
            if chosen[0].chunk_id == child.chunk_id and child.parent_chunk_id:
                partial_parents.add(child.parent_chunk_id)
            used += chosen[0].token_count
        if partial_parents and (preambles := getattr(self.repository, "article_preambles", None)):
            first_clauses = await preambles(partial_parents, on_date)
            present = {c.chunk_id for c in [*expanded, *required.values()]}
            for child in seeds:
                preamble = first_clauses.get(child.parent_chunk_id)
                if not preamble or preamble.chunk_id in present:
                    continue
                if used + preamble.token_count <= available:
                    expanded.append(preamble)
                    present.add(preamble.chunk_id)
                    used += preamble.token_count
        return [*expanded, *required.values()]

    async def augment_requested_articles(self, chunks, question, on_date=None, max_tokens=None):
        """Retain explicit requested articles with their complete legal companions."""
        if not self.settings.tax_qa_statement_grounding_enabled:
            return chunks
        day = on_date or date.today()
        links = getattr(self.repository, "document_reading_links", lambda: [])()
        targets = reading_targets(question, day, links)
        # Without an article number, rely on the bounded candidate lane, not
        # an arbitrary expansion of every reviewed article of the named law.
        if not targets or not any(t.path.casefold() in question.casefold() for t in targets):
            return chunks
        lookup = getattr(self.repository, "explanation_passages", None)
        if lookup is None:
            return chunks
        passages = verified_reading_passages(await lookup({(t.document, t.path) for t in targets}, day), targets)
        output, seen = list(chunks), {c.chunk_id for c in chunks}
        budget = self.settings.max_context_tokens if max_tokens is None else max_tokens
        used = sum(c.token_count for c in chunks)
        by_key = {(t.document, t.path): t for t in targets}
        requested_ids = set()
        for passage in passages:
            target = by_key[(passage.document_number, passage.structure_path)]
            passage = replace(passage, context_role="requested", reading_copy_of=target.requested_document
                              if target.document != target.requested_document else None)
            if passage.chunk_id in seen:
                output = [replace(p, context_role="requested", reading_copy_of=passage.reading_copy_of)
                          if p.chunk_id == passage.chunk_id else p for p in output]
                requested_ids.add(passage.chunk_id)
                continue
            companions = await self.repository.legal_companions([passage], day)
            additions = {c.chunk_id: c for c in [passage, *companions] if c.chunk_id not in seen}
            cost = sum(c.token_count for c in additions.values())
            if used + cost <= budget:
                output.extend(additions.values())
                seen.update(additions)
                used += cost
                requested_ids.add(passage.chunk_id)
        # The explicitly requested provision is the reading focus. Keep every
        # admitted companion, but do not let a similarly numbered decree lead
        # the model into attributing its details to the requested law.
        return [p for p in output if p.chunk_id in requested_ids] + [
            p for p in output if p.chunk_id not in requested_ids
        ]

    async def augment_forms(self, chunks, query, keywords, on_date=None, max_tokens=None):
        """Append valid form evidence within the existing budget; preserve all legal clauses."""
        # Exact codes already named by retrieved, valid sources can locate the
        # appendix even when the user only asked for supporting documents.
        source_lookups = []
        if any(term in query.lower() for term in ("hồ sơ", "chứng từ", "bảng kê", "mẫu")):
            source_lookups = [
                FormLookup((m[0].replace(" ", "").lower(),), (c.document_number,))
                for c in chunks
                if c.document_type != "cong_van"
                for m in FORM_CODE.finditer(c.content)
            ]
        lookup = form_lookup(query, keywords)
        search = getattr(self.repository, "form_search", None)
        if not chunks or (not lookup.terms and not source_lookups) or search is None:
            return chunks
        day = on_date or date.today()
        budget = self.settings.max_context_tokens if max_tokens is None else max_tokens
        remaining = budget - sum(c.token_count for c in chunks)
        output, seen = list(chunks), {c.chunk_id for c in chunks}
        forms = []
        for bound in list(dict.fromkeys(source_lookups))[:4]:
            if not lookup.documents or bound.documents[0] in lookup.documents:
                forms.extend(await search(bound, day, top_k=1))
        bound_codes = {term for bound in source_lookups for term in bound.terms}
        unbound = tuple(term for term in lookup.terms if term not in bound_codes)
        if unbound:
            forms.extend(await search(FormLookup(unbound, lookup.documents), day, top_k=4))
        for form in forms:
            if form.chunk_id in seen:
                continue
            companions = await self.repository.legal_companions([form], day)
            additions = {c.chunk_id: c for c in [form, *companions] if c.chunk_id not in seen}
            needed = sum(c.token_count for c in additions.values())
            if needed <= remaining:
                output.extend(additions.values())
                seen.update(additions)
                remaining -= needed
        return output

    async def augment_tax_basis(self, chunks, on_date=None, max_tokens=None):
        """Append complete explanation evidence without removing/reordering verified core sources."""
        lookup = getattr(self.repository, "explanation_passages", None)
        targets = tax_basis_targets(chunks)
        if not chunks or not targets or lookup is None:
            return chunks
        day = on_date or date.today()
        budget = self.settings.max_context_tokens if max_tokens is None else max_tokens
        output, seen = list(chunks), {c.chunk_id for c in chunks}
        used = sum(c.token_count for c in output)
        for passage in await lookup(targets, day):
            if passage.chunk_id in seen:
                continue
            companions = await self.repository.legal_companions([passage], day)
            additions = {c.chunk_id: c for c in [passage, *companions] if c.chunk_id not in seen}
            needed = sum(c.token_count for c in additions.values())
            if used + needed <= budget:
                output.extend(additions.values())
                seen.update(additions)
                used += needed
        return output
