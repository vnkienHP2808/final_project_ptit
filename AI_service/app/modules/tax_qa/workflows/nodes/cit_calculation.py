"""Node cit_calculate (plan 2026-11-12-cit-calculator-chat): before the agent's first model turn, code computes the CIT
amount from the user's checked facts with the calculator module and pins the passages its steps rest on. No model
call. Any failure leaves the turn as without the flag: a broken calculator never breaks the chat."""

import asyncio
import json
import time
from typing import Any

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.cit_calculation import (
    assumed_revenue,
    calculation_view,
    cit_applies,
    cit_facts,
    cit_tax_year,
    part_of_year_asked,
)
from app.modules.tax_qa.workflows.agent_answer import passage_entry
from app.modules.tax_qa.workflows.state import TaxQAState
from app.shared.tracing import TraceContext


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    settings = deps.settings

    def record(payload: dict, started: float) -> None:
        if trace is not None:
            trace.record("cit_calculation", started, output_excerpt=json.dumps(payload, ensure_ascii=False))

    async def pin(state: TaxQAState, bases: list) -> tuple[list[dict], list[str | None]]:
        """The context label of each legal basis: the passage already in context (itself or inside its parent
        article), else the passage read by path and appended as pinned, within its own token budget."""
        context = list(state.get("context_chunks", []))
        have = {(c.get("document_number"), c.get("structure_path")): c["label"] for c in context}
        by_id = {c.get("chunk_id"): c["label"] for c in context}
        lookup = getattr(deps.retrieval, "passages_by_path", None)
        found = []
        if lookup is not None:
            found = await asyncio.wait_for(lookup({(b.document_number, b.structure_path) for b in bases},
                                                  state.get("on_date")), timeout=settings.tax_qa_cit_calculator_seconds)
        by_path = {(p.document_number, p.structure_path): p for p in found}
        added, labels, budget = [], [], settings.tax_qa_cit_calculator_max_tokens
        for basis in bases:
            key = (basis.document_number, basis.structure_path)
            passage = by_path.get(key)
            label = have.get(key) or by_id.get(basis.chunk_id) or (
                passage and (by_id.get(passage.chunk_id) or by_id.get(passage.parent_chunk_id)))
            if label is None and passage is not None and passage.token_count <= budget:
                budget -= passage.token_count
                label = f"C{len(context) + len(added) + 1}"
                entry = passage_entry(label, passage)
                entry.pop("quotes")
                entry.update(effective_from=passage.effective_from, effective_to=passage.effective_to,
                             document_type=passage.document_type, context_role="pinned")
                added.append(entry)
                have[key] = label
            labels.append(label)
        return added, labels

    async def cit_calculate(state: TaxQAState) -> dict[str, Any]:
        if not (settings.tax_qa_cit_calculator_enabled and deps.cit_calculator is not None and cit_applies(state)):
            return {}
        started = time.perf_counter()
        facts = cit_facts(state)
        current = state["on_date"].year
        year = cit_tax_year(facts, state["on_date"])

        async def compute(given: list) -> object:
            return await asyncio.wait_for(deps.cit_calculator.compute(given, year, current_year=current),
                                          timeout=settings.tax_qa_cit_calculator_seconds)

        assumed = None
        try:
            result = await compute(facts)
            # an undated revenue ("doanh thu năm … 5 tỷ"): computed again as the prior year's, on a stated condition
            alternative = assumed_revenue(facts, year, current) if "revenue" in result.missing_fields else None
            if alternative is not None:
                second = await compute(alternative[0])
                if "revenue" not in second.missing_fields and second.status != "not_applicable":
                    result, assumed = second, alternative[1]
        except Exception as exc:  # noqa: BLE001 - CalculatorUnavailable, a timeout or a rule data error: no number
            record({"unavailable": type(exc).__name__, "tax_year": year}, started)
            return {}
        # a turn about a quarter or a month also gets the provisional-payment passage (phase 2 step 5b), pinned last
        bases = list(result.legal_basis)
        if result.provisional_basis is not None and part_of_year_asked(state):
            bases.append(result.provisional_basis)
        try:
            added, labels = await pin(state, bases)
        except Exception as exc:  # noqa: BLE001 - the result stands; its steps are shown without a citable label
            added, labels = [], [None] * len(bases)
            record({"pin_failed": type(exc).__name__}, started)
        count = len(result.legal_basis)
        view = calculation_view(result, year, labels[:count], assumed, labels[count] if len(bases) > count else None)
        record({**view, "facts": [f["fact_id"] for f in facts], "pinned": [c["label"] for c in added]}, started)
        return {"cit_calculation": view,
                **({"context_chunks": [*state.get("context_chunks", []), *added]} if added else {})}

    return {"cit_calculate": cit_calculate}
