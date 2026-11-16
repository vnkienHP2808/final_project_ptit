"""Node period_tax_calculate (spec 2026-11-16-period-tax-calculation §7): after cit_calculate and before the agent's
first model turn, code computes the VAT and PIT of the period asked from the ERP and pins the passages its steps rest
on. No model call. Only OWNER/ADMIN/ACCOUNTANT figures are read; any ERP failure leaves the turn as with the flag off.
"""

import asyncio
import json
import time
from decimal import Decimal
from typing import Any

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.cit_calculation import erp_revenue, may_view_revenue
from app.modules.tax_qa.domain.period_tax import (
    denied_reply,
    label,
    period_facts,
    period_requested,
    taxes_asked,
    texts_of,
)
from app.modules.tax_qa.workflows.agent_answer import passage_entry
from app.modules.tax_qa.workflows.nodes.common import INSUFFICIENT_CONFIDENCE_CAP, response
from app.modules.tax_qa.workflows.state import TaxQAState
from app.shared.tracing import TraceContext


def applies(deps: TaxQADeps, state: dict) -> bool:
    return bool(deps.settings.tax_qa_period_tax_enabled and deps.period_reader is not None
                and deps.period_calculator is not None and period_requested(state))


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    settings = deps.settings
    seconds = settings.tax_qa_period_tax_seconds

    def record(payload: dict, started: float) -> None:
        if trace is not None:
            trace.record("period_tax", started, output_excerpt=json.dumps(payload, ensure_ascii=False))

    async def pin(state: TaxQAState, keys: list[str]) -> tuple[list[dict], dict[str, str]]:
        """The context label of each basis: the passage already in context, else read by path and appended as
        pinned within the calculator's token budget (as cit_calculate does)."""
        context = list(state.get("context_chunks", []))
        have = {(c.get("document_number"), c.get("structure_path")): c["label"] for c in context}
        lookup = getattr(deps.retrieval, "passages_by_path", None)
        bases = deps.period_calculator.bases()
        wanted = {(bases[k].document_number, bases[k].structure_path) for k in keys}
        found = await asyncio.wait_for(lookup(wanted, state.get("on_date")), timeout=seconds) if lookup else []
        by_path = {(p.document_number, p.structure_path): p for p in found}
        added, labels, budget = [], {}, settings.tax_qa_period_tax_max_tokens
        for key in keys:
            path = (bases[key].document_number, bases[key].structure_path)
            passage = by_path.get(path)
            if path not in have and passage is not None and passage.token_count <= budget:
                budget -= passage.token_count
                entry = passage_entry(f"C{len(context) + len(added) + 1}", passage)
                entry.pop("quotes")  # remade from the content for the agent, as for the CIT calculator's passages
                entry.update(effective_from=passage.effective_from, effective_to=passage.effective_to,
                             document_type=passage.document_type, context_role="pinned")
                added.append(entry)
                have[path] = entry["label"]
            if path in have:
                labels[key] = have[path]
        return added, labels

    async def period_tax_calculate(state: TaxQAState) -> dict[str, Any]:
        if not applies(deps, state):
            return {}
        started = time.perf_counter()
        taxes, (year, months) = period_requested(state)
        span = label(year, months)
        if not may_view_revenue(state.get("user_roles")):
            asked = taxes | (taxes_asked(texts_of(state)) & {"CIT"})
            answer, question = denied_reply(asked, span)
            record({"denied": True, "span": span, "taxes": sorted(asked)}, started)
            return {"period_tax": {"denied": True, "span": span, "taxes": {}}, "response": response(
                state, answer=answer, status="needs_clarification", clarification=question,
                clarification_field="details", confidence=INSUFFICIENT_CONFIDENCE_CAP)}
        calculator = deps.period_calculator
        keys = calculator.months(year, *months)
        try:
            figures = await asyncio.wait_for(deps.period_reader.period_figures(year, *months), timeout=seconds)
            prior = None
            if "VAT" in taxes:
                row = await asyncio.wait_for(deps.period_reader.annual_revenue(year - 1), timeout=seconds)
                summary = erp_revenue(row, year - 1)
                prior = Decimal(summary["amount"]) if summary and not summary["partial"] else None
        except Exception as exc:  # noqa: BLE001 - ERP down, slow or unconfigured: the turn goes on without it
            record({"unavailable": type(exc).__name__, "span": span}, started)
            return {}
        results = {}
        if "VAT" in taxes:
            results["VAT"] = calculator.vat(figures, keys, prior, span)
        if "PIT" in taxes:
            results["PIT"] = calculator.pit(figures, keys, span)
        # the figures the user added (the "cần bổ sung" block, feedback 16/11): of the period asked, or of the months
        # the system has data for; computed again with them
        spans = [months] + [(int(r["data_months"][0][5:]), int(r["data_months"][-1][5:]))
                            for r in results.values() if r.get("data_months")]
        inputs, unclear = calculator.user_inputs(period_facts(state), year, spans, state["on_date"].year)
        if "VAT" in results and {"vat_input_other", "vat_carried"} & inputs.keys():
            results["VAT"] = calculator.vat(figures, keys, prior, span, inputs)
        if "PIT" in results and "pit_other" in inputs:
            results["PIT"] = calculator.pit(figures, keys, span, inputs)
        bases = list(dict.fromkeys(
            [s["basis"] for r in results.values() for s in r["steps"] if s["basis"]]
            + [k for r in results.values() if r.get("filing") for k in (r["filing"]["basis"],
                                                                         r["filing"].get("quarterly_basis")) if k]))
        try:
            added, labels = await pin(state, bases)
        except Exception as exc:  # noqa: BLE001 - the steps are shown without a citable label
            added, labels = [], {}
            record({"pin_failed": type(exc).__name__}, started)
        quotes = {key: calculator.bases()[key].source_quote for key in labels}  # what a code statement cites
        view = {"span": span, "year": year, "months": list(months), "taxes": results, "labels": labels,
                "quotes": quotes}
        record({"span": span, "taxes": {t: {"status": r["status"], "amount": r.get("amount")}
                                        for t, r in results.items()},
                "inputs": {k: v["value"] for k, v in inputs.items()}, "unclear": unclear,
                "labels": labels, "pinned": [c["label"] for c in added]}, started)
        return {"period_tax": view,
                **({"context_chunks": [*state.get("context_chunks", []), *added]} if added else {})}

    return {"period_tax_calculate": period_tax_calculate}
