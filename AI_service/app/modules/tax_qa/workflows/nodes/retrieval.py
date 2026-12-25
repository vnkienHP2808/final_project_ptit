"""Retrieval steps of the tax Q&A workflow."""

import asyncio
import hashlib
import json
import time
from dataclasses import replace
from typing import Any

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.answer_requirements import explanation_queries
from app.modules.tax_qa.domain.query import pending_question
from app.modules.tax_qa.domain.retrieval import relevance_decision
from app.modules.tax_qa.domain.source_integrity import exclude_reviewed_rows
from app.modules.tax_qa.domain.unit_retrieval import context_branches, context_units, fair_context
from app.modules.tax_qa.workflows.case_plan import settle_plan, without_search
from app.modules.tax_qa.workflows.nodes.common import (
    RETRIEVAL_FAILED_ANSWER,
    response,
)
from app.modules.tax_qa.workflows.state import TaxQAState
from app.shared.errors import IncompleteLegalContext, JevUnavailableError, LLMError, RetrievalError
from app.shared.tracing import TraceContext, timed_phase


def relevance_gate(ranked: list, settings) -> tuple[str, float]:
    """The scale and threshold of the ranking that produced these passages: JEV's 0..3 when JEV ranked them, cosine
    otherwise, including a turn whose JEV ranking failed and fell back to the local ranking (13/11 retail_044)."""
    if settings.enable_jev and not any(getattr(c, "jev_fallback", False) for c in ranked):
        return "jev", settings.jev_rerank_min_score
    return "cosine", settings.relevance_threshold


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    retrieval, settings = deps.retrieval, deps.settings

    async def unit_search(state, units, *, repair=False, claim_queries=()):
        batch_started = time.perf_counter()

        async def search_lane(index, unit):
            pool_budget = settings.rerank_candidates // len(units) + (index < settings.rerank_candidates % len(units))
            query = unit["fallback_query"] if repair else unit["query"]
            primary_query = unit["query"]
            if "rate_or_threshold" in unit.get("requested_kinds", []):
                # A statutory rate request must not drift into tax-base/formula
                # passages merely because the follow-up omitted the word "rate".
                facet = "Mức thuế suất, ngưỡng và điều kiện áp dụng"
                if unit.get("tax_type") == "VAT":
                    facet += "; phạm vi chịu thuế và không chịu thuế giá trị gia tăng"
                primary_query += "\n" + facet
                query += "\n" + facet
            candidates = await retrieval.hybrid_search(
                primary_query, unit.get("keywords", []),
                tax_types=[unit["tax_type"]] if unit["tax_type"] else None,
                on_date=state.get("on_date"), source_type=state.get("source_type", "legal"),
                top_k=settings.retrieve_top_k,
                **({"additional_queries": [query, *claim_queries]} if repair else {}),
                **({"separate_queries": [legal]} if settings.tax_qa_rewrite_legal_query
                   and (legal := unit.get("legal_query")) else {}),
                **({"memory_chunk_ids": state["memory_chunk_ids"]} if state.get("memory_chunk_ids") else {}))
            ranking_query = primary_query + "\nHồ sơ đã xác nhận: " + json.dumps(
                state.get("company_context", {}), ensure_ascii=False)
            if claim_queries:  # rank for the passage a failed claim needs, not again for the question alone
                ranking_query += "\nNhận định cần căn cứ: " + " | ".join(claim_queries)
            # Each lane may fill the whole context; fair_context takes lanes in turn up to rerank_top_k. A fixed
            # two per lane left a one-part question 2 of 5 passages (live 30/10: 022 lost the sibling point a, 027's
            # three parts shared one passage).
            ranked = (await retrieval.rerank(ranking_query, candidates[:pool_budget],
                                             top_k=settings.rerank_top_k)) if pool_budget else []
            method, threshold = relevance_gate(ranked, settings)
            qualified = [replace(c, unit_ids=[unit["unit_id"]]) for c in ranked
                         if relevance_decision([c], method=method, threshold=threshold)["passed"]]
            report = {"unit_id": unit["unit_id"], "request_quote": unit["request_quote"],
                      "query": query, "repair": repair, "candidate_count": len(candidates),
                      **({"legal_query": unit["legal_query"]} if settings.tax_qa_rewrite_legal_query
                         and unit.get("legal_query") else {}),
                      **({"claim_queries": list(claim_queries)} if claim_queries else {}),
                      "scored_count": min(len(candidates), pool_budget,
                                          settings.jev_rerank_candidates if settings.enable_jev else pool_budget),
                      "ranked_ids": [c.chunk_id for c in qualified]}
            if trace is not None:
                trace.record("unit_retrieval", time.perf_counter(),
                             output_excerpt=json.dumps(report, ensure_ascii=False))
            return qualified, report

        concurrency = settings.tax_qa_retrieval_concurrency if settings.tax_qa_latency_optimization_enabled else 1
        if concurrency > 1 and len(units) > 1:
            semaphore = asyncio.Semaphore(concurrency)

            async def bounded_lane(index, unit):
                async with semaphore:
                    return await search_lane(index, unit)

            tasks = [asyncio.create_task(bounded_lane(i, unit)) for i, unit in enumerate(units)]
            try:
                results = await asyncio.gather(*tasks)
            except BaseException:
                # A failed/cancelled request must not leave sibling API calls
                # running or queued behind the shared local inference lock.
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                raise
        else:
            results = [await search_lane(i, unit) for i, unit in enumerate(units)]
        lanes = [rows for rows, _ in results]
        reports = [report for _, report in results]
        if trace is not None and settings.tax_qa_latency_optimization_enabled:
            trace.record("unit_retrieval_batch", batch_started, output_excerpt=json.dumps({
                "concurrency": min(concurrency, len(units)), "units": len(units),
                "scored_total": sum(r["scored_count"] for r in reports),
                "result_order": [r["unit_id"] for r in reports]}))
        # the areas of the agent's checklist are separate questions: each keeps its own passages
        return fair_context(lanes, settings.rerank_top_k * (len(units) if state.get("lane_limits") else 1)), reports

    async def retrieve(state: TaxQAState) -> dict[str, Any]:
        if units := state.get("request_units"):
            try:
                ranked, reports = await unit_search(state, units)
                if not ranked and any(unit["tax_type"] for unit in units):
                    # A rule may be filed under another tax than the turn's (17/12: late-payment interest of VAT as a
                    # CIT expense): search once without the filter before saying nothing was found.
                    ranked, again = await unit_search(state, [{**unit, "tax_type": None} for unit in units])
                    reports = again if ranked else reports
            except JevUnavailableError:
                raise
            except (LLMError, RetrievalError, OSError):
                return {"response": response(state, answer=RETRIEVAL_FAILED_ANSWER,
                                             status="error", error_code="retrieval_unavailable")}
            return {"candidates": ranked, "unit_retrieval": reports,
                    "retrieval_relevance": {"passed": bool(ranked), "method": "per_unit"}}
        tax_type = state.get("tax_type")
        source_type = state.get("source_type", "legal")
        tax_types = [tax_type] if tax_type and source_type == "legal" else None
        queries = list(
            dict.fromkeys(
                [
                    *explanation_queries(tax_type, state.get("answer_requirements", [])),
                    *state.get("search_queries", []),
                ]
            )
        )[:2]
        try:
            candidates = await retrieval.hybrid_search(
                state["rewritten_query"],
                state.get("keywords", []),
                tax_types=tax_types,
                on_date=state.get("on_date"),
                source_type=source_type,
                alt_query=pending_question(state) if settings.retrieve_with_original_question else None,
                **({"additional_queries": queries} if queries else {}),
                **({"memory_chunk_ids": state["memory_chunk_ids"]} if state.get("memory_chunk_ids") else {}),
            )
            if trace is not None and state.get("conversation_resolution"):
                trace.record("conversation_retrieval", time.perf_counter(), output_excerpt=json.dumps({
                    "requested_memory_ids": state.get("memory_chunk_ids", [])[:6],
                    "candidate_count": len(candidates),
                }))
                trace.record("conversation_resolved_query", time.perf_counter(),
                             output_excerpt=state["rewritten_query"])
            with timed_phase("retrieval_rerank"):
                ranked = await retrieval.rerank(state["rewritten_query"], candidates)
        except JevUnavailableError:
            # Keep the decision-provider failure distinct from embedding or database failures.
            raise
        except (LLMError, RetrievalError, OSError):
            # Embedding provider or database unavailable: end on the safe branch (spec 4.6.1).
            return {
                "candidates": [],
                "response": response(
                    state, answer=RETRIEVAL_FAILED_ANSWER, status="error", error_code="retrieval_unavailable"
                ),
            }
        checked_at = time.perf_counter()
        method, threshold = relevance_gate(ranked, settings)
        check = relevance_decision(ranked, method=method, threshold=threshold)
        if trace is not None:
            trace.record("retrieval_relevance", checked_at, output_excerpt=json.dumps(check))
        return {"candidates": ranked, "retrieval_relevance": check}

    def context_entries(expanded, candidates, start: int = 1) -> tuple[list[dict], list[dict]]:
        """Passages as state context, labelled from C{start}, after the source-integrity exclusion."""
        warnings, context = [], []
        for i, passage in enumerate(expanded, start=start):
            safe_content, rejected = exclude_reviewed_rows(passage.content)
            if rejected:
                warning = {"chunk_id": passage.chunk_id, "document": passage.document_number,
                           "row_hashes": rejected, "reason": "verified_missing_formula_grouping"}
                warnings.append(warning)
                if trace is not None:
                    trace.record("source_integrity_exclusion", time.perf_counter(),
                                 output_excerpt=json.dumps(warning))
            c = replace(passage, content=safe_content)
            context.append({
                "label": f"C{i}",
                "chunk_id": c.chunk_id,
                "document_number": c.document_number,
                "document_title": c.document_title,
                "structure_path": c.structure_path,
                "content": c.content,
                "context_role": c.context_role,
                "amends_document_number": c.amends_document_number,
                "effective_from": c.effective_from,
                "effective_to": c.effective_to,
                "document_type": c.document_type,
                "tax_types": c.tax_types,
                "reference_documents": c.reference_documents,
                "reading_copy_of": c.reading_copy_of,
                "unit_ids": context_units(c, candidates),
                "branch_ids": context_branches(c, candidates),
                "token_count": passage.token_count,  # what the case-plan branch search may still add
            })
        if trace is not None:
            # One bounded event per chunk survives the DB's excerpt truncation.
            # Store identity/content hashes, not a second full copy of legal text.
            for item in context:
                trace.record(
                    "retrieval_context_chunk",
                    time.perf_counter(),
                    output_excerpt=json.dumps(
                        {
                            "label": item["label"],
                            "chunk_id": item["chunk_id"],
                            "document_number": item["document_number"][:48],
                            "structure_path": item["structure_path"][:120],
                            "role": item["context_role"],
                            "sha256": hashlib.sha256(item["content"].encode("utf-8")).hexdigest(),
                        },
                        ensure_ascii=False,
                    ),
                )
        return context, warnings

    def unit_coverage(state: TaxQAState, context: list[dict]) -> dict[str, Any]:
        reports = []
        for unit in state.get("request_units", []):
            previous = next((r for r in state.get("unit_retrieval", []) if r["unit_id"] == unit["unit_id"]), {})
            reports.append({**previous, "unit_id": unit["unit_id"],
                            "request_quote": unit["request_quote"],
                            "context_labels": [c["label"] for c in context if unit["unit_id"] in c["unit_ids"]]})
        if reports and trace is not None:
            trace.record("unit_context_coverage", time.perf_counter(),
                         output_excerpt=json.dumps(reports, ensure_ascii=False))
        return {"unit_retrieval": reports} if reports else {}

    async def expand_context(state: TaxQAState) -> dict[str, Any]:
        try:
            with timed_phase("retrieval_expand_context"):
                expanded = await retrieval.expand_context(
                    state.get("candidates", []), settings.max_context_tokens, on_date=state.get("on_date")
                )
                if settings.tax_qa_statement_grounding_enabled and state.get("source_type", "legal") == "legal":
                    if augment := getattr(retrieval, "augment_requested_articles", None):
                        expanded = await augment(expanded, pending_question(state), on_date=state.get("on_date"),
                                                 max_tokens=settings.max_context_tokens)
                if augment := getattr(retrieval, "augment_forms", None):
                    expanded = await augment(
                        expanded,
                        pending_question(state),
                        state.get("keywords", []),
                        on_date=state.get("on_date"),
                        max_tokens=settings.max_context_tokens,
                    )
        except IncompleteLegalContext as exc:
            if trace is not None:
                trace.record("retrieval_context_rejected", time.perf_counter(), output_excerpt=str(exc))
            return {
                "context_chunks": [],
                "response": response(
                    state,
                    status="insufficient_evidence",
                    needs_expert=True,
                    answer="Chưa đủ ngữ cảnh để đối chiếu đầy đủ văn bản gốc và văn bản sửa đổi đang có hiệu lực. "
                    "Câu hỏi cần chuyên gia kiểm tra trước khi áp dụng.",
                    caveats=["Chưa xác minh đầy đủ chuỗi sửa đổi của căn cứ pháp lý."],
                ),
            }
        except (LLMError, RetrievalError, OSError):
            return {
                "context_chunks": [],
                "response": response(
                    state, answer=RETRIEVAL_FAILED_ANSWER, status="error", error_code="retrieval_unavailable"
                ),
            }
        if settings.tax_qa_explanation_enabled and state.get("tax_type") == "CIT":
            if augment := getattr(retrieval, "augment_tax_basis", None):
                try:
                    expanded = await asyncio.wait_for(
                        augment(expanded, on_date=state.get("on_date"), max_tokens=settings.max_context_tokens),
                        timeout=2.0,
                    )
                except (IncompleteLegalContext, RetrievalError, OSError, LLMError):
                    # The core context is already complete. Optional reading
                    # failure must not turn a supported rate answer into an error.
                    if trace is not None:
                        trace.record(
                            "explanation_context_unavailable",
                            time.perf_counter(),
                            output_excerpt="Optional explanation evidence unavailable; core context preserved",
                        )
        if trace is not None:
            trace.record(
                "retrieval_context",
                time.perf_counter(),
                output_excerpt=json.dumps(
                    {
                        "documents": sorted({c.document_number for c in expanded}),
                        "policy_documents": sorted({c.document_number for c in expanded if c.context_role == "policy"}),
                        "chunk_count": len(expanded),
                    }
                ),
            )
        context, integrity_warnings = context_entries(expanded, state.get("candidates", []))
        return {"context_chunks": context, "source_integrity_warnings": integrity_warnings,
                **unit_coverage(state, context)}

    async def repair_retrieval(state):
        ids = state.get("retrieval_repair_units", [])
        units = [u for u in state.get("request_units", []) if u["unit_id"] in ids]
        claims = state.get("retrieval_repair_claims", [])
        update = {"retrieval_repair_count": state.get("retrieval_repair_count", 0) + 1,
                  "retrieval_repair_units": [], "retrieval_repair_claims": []}
        if not units:
            return update
        try:
            fresh, reports = await unit_search(state, units, repair=True, claim_queries=claims)
            if claims:
                # Searching for an unsupported claim adds passages; it must not drop the ones already verified.
                kept = [c for c in state.get("candidates", []) if any(u["unit_id"] in c.unit_ids for u in units)
                        and c.chunk_id not in {f.chunk_id for f in fresh}]
                fresh = [*fresh, *kept]
            lanes = [[c for c in fresh if u["unit_id"] in c.unit_ids] for u in units]
            lanes.extend([[c for c in state.get("candidates", []) if u["unit_id"] in c.unit_ids]
                          for u in state.get("request_units", []) if u["unit_id"] not in ids])
            # Keep the existing lane if the supplemental search found nothing.
            lanes.extend([[c for c in state.get("candidates", []) if u["unit_id"] in c.unit_ids]
                          for u in units if not any(u["unit_id"] in c.unit_ids for c in fresh)])
            ranked = fair_context(lanes, settings.rerank_top_k)
            # Passages found for a planned case stay through a repair: the plan and the answer may cite them.
            tagged = {c.chunk_id: c for c in state.get("candidates", []) if c.branch_ids}
            # A repair may find the same passage again, untagged: keep the tag rather than the duplicate.
            ranked = [replace(r, branch_ids=tagged[r.chunk_id].branch_ids) if r.chunk_id in tagged else r
                      for r in ranked]
            ranked += [c for c in tagged.values() if c.chunk_id not in {r.chunk_id for r in ranked}]
            updated_reports = [r for r in state.get("unit_retrieval", []) if r["unit_id"] not in ids] + reports
            update.update(candidates=ranked, unit_retrieval=updated_reports)
            expanded = await expand_context({**state, **update})
            if state.get("case_plan"):
                update["case_plan"] = settle_plan(state["case_plan"], expanded.get("context_chunks", []))
            return {**update, **expanded}
        except JevUnavailableError:
            raise
        except (LLMError, RetrievalError, OSError):
            # Existing verified source context remains available on supplemental failure.
            if trace is not None:
                trace.record("unit_repair_unavailable", time.perf_counter(), output_excerpt=json.dumps(ids))
            return update

    async def retrieve_branches(state):
        """Spec case-planning §4: one bounded search for each planned case that has no source yet, and for each
        related consequence (its `probe`). The search runs before the answer, so it costs no answer-model retry;
        existing passages are never pushed out."""
        plan = state.get("case_plan")
        searches = [(unit, b) for unit in (plan or {}).get("units", []) for b in unit["branches"]
                    if b["search"] or b.get("probe")]
        if not searches:
            return {}

        def skipped(reason):
            if trace is not None:
                trace.record("case_branch_retrieval", time.perf_counter(),
                             output_excerpt=json.dumps({"skipped": reason}))
            return {"case_plan": without_search(plan)}

        started = state.get("graph_started_at")
        if started is not None and time.perf_counter() - started > settings.tax_qa_case_planning_retrieval_cutoff_s:
            return skipped("time_budget")
        units = {u["unit_id"]: u for u in state.get("request_units", [])}
        lanes = []
        for unit, b in searches:
            base = units.get(unit["unit_id"])
            if base is None:
                continue
            search = b["search"] or b["probe"]
            query = search["query"] + "\n" + base["request_quote"]
            # a branch searches its own case: the unit's legal_query would give half its pool to the whole unit
            lanes.append({**base, "unit_id": b["id"], "query": query, "fallback_query": query, "keywords": [],
                          "legal_query": None,
                          "tax_type": search["tax_type"] or base.get("tax_type"), "requested_kinds": []})
        try:
            found, _ = await unit_search(state, lanes)
        except JevUnavailableError:
            raise
        except (LLMError, RetrievalError, OSError):
            return skipped("unavailable")
        owner = {b["id"]: unit["unit_id"] for unit, b in searches}
        have = {c.chunk_id for c in state.get("candidates", [])}
        added, per_branch = [], {}
        for chunk in found:
            branch = chunk.unit_ids[0]
            if chunk.chunk_id in have or per_branch.get(branch, 0) >= 2 or len(added) >= 3:
                continue
            per_branch[branch] = per_branch.get(branch, 0) + 1
            added.append(replace(chunk, unit_ids=[owner[branch]], branch_ids=[branch]))
            have.add(chunk.chunk_id)
        if not added:
            return skipped("nothing_found")
        # The verified context stays exactly as it is. Expanding old and new seeds together let the budget reserved
        # for the new ones shrink an old article to one clause, so the old passage "left" and every search was
        # dropped (step 1 run 4, 30/10). Each new seed is expanded on its own, in the budget the old context left
        # plus a reserve of its own, since the asked part's context often fills max_context_tokens.
        old = state.get("context_chunks", [])
        room = (settings.max_context_tokens + settings.tax_qa_case_planning_extra_context_tokens
                - sum(c.get("token_count") or len(c["content"]) // 3 for c in old))
        known = {c["chunk_id"] for c in old}
        fitted, seeds = [], []
        for seed in added:
            try:
                passages = await retrieval.expand_context([seed], room, on_date=state.get("on_date"))
            except (IncompleteLegalContext, RetrievalError, OSError):
                continue
            passages = [p for p in passages if p.chunk_id not in known]
            cost = sum(p.token_count for p in passages)
            if not passages or cost > room:
                continue  # already in the context through its article, or too long for what is left
            room -= cost
            known.update(p.chunk_id for p in passages)
            fitted.extend(passages)
            seeds.append(seed)
        if not fitted:
            return skipped("context_budget")
        candidates = [*state.get("candidates", []), *seeds]
        new, warnings = context_entries(fitted, candidates, start=len(old) + 1)
        context = [*old, *new]
        if trace is not None:
            trace.record("case_branch_retrieval", time.perf_counter(), output_excerpt=json.dumps({
                "added": [{"chunk_id": c.chunk_id, "branch_ids": c.branch_ids} for c in seeds]}))
        return {"candidates": candidates, "context_chunks": context,
                "source_integrity_warnings": [*state.get("source_integrity_warnings", []), *warnings],
                **unit_coverage(state, context), "case_plan": settle_plan(plan, context)}

    return {"retrieve": retrieve, "expand_context": expand_context, "repair_retrieval": repair_retrieval,
            "retrieve_branches": retrieve_branches}
