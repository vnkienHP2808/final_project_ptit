"""Node cit_calculate (plan 2026-11-12-cit-calculator-chat): before the agent's first model turn, code computes the CIT
amount from the user's checked facts with the calculator module and pins the passages its steps rest on. No model
call. Any failure leaves the turn as without the flag: a broken calculator never breaks the chat.

Without a prior-year revenue from the user, the revenue may come from the ERP invoices (spec
2026-11-15-cit-revenue-from-invoices): only for OWNER/ADMIN/ACCOUNTANT; a failed read only means the user is asked.
Without a taxable income from the user, code makes it for the period asked from its revenue and the deductible
costs the user gave (phase 2, domain/cit_income); a quarter or months give a provisional estimate."""

import asyncio
import json
import time
from typing import Any

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.cit_calculation import (
    FIGURES,
    amount_asked,
    assumed_revenue,
    calculation_view,
    cit_applies,
    cit_facts,
    cit_tax_year,
    erp_revenue,
    erp_revenue_fact,
    may_view_revenue,
    needs_erp_revenue,
    part_of_year_asked,
    rate_inputs_unasked,
    tax_year_asked,
)
from app.modules.tax_qa.domain.cit_income import (
    DERIVATION_BASIS,
    asked_span,
    denied_reply,
    derivation,
    income_fact,
)
from app.modules.tax_qa.workflows.agent_answer import passage_entry
from app.modules.tax_qa.workflows.nodes.common import INSUFFICIENT_CONFIDENCE_CAP, response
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

    async def invoices(state: TaxQAState, prior: int, started: float,
                       months: tuple[int, int] = (1, 12)) -> dict | None:
        """What the invoices of the prior year (or of those months) say (erp_revenue), {"denied": True} for a user
        who may not see the company's revenue (nothing is read then), or None when there is nothing to tell."""
        if not may_view_revenue(state.get("user_roles")):
            return {"denied": True}
        try:
            read = (deps.revenue_reader.annual_revenue(prior) if months == (1, 12)
                    else deps.revenue_reader.revenue_between(prior, *months))
            row = await asyncio.wait_for(read, timeout=settings.tax_qa_cit_calculator_seconds)
        except Exception as exc:  # noqa: BLE001 - ERP down, slow or unconfigured: the user is asked, as before
            record({"erp_revenue_failed": type(exc).__name__, "year": prior, "months": list(months)}, started)
            return None
        return erp_revenue(row, prior, months)

    def texts(state: TaxQAState) -> list[str]:
        units = state.get("request_units", [])
        return [t for t in (state.get("question"), *(u.get("query") for u in units),
                            *(u.get("request_quote") for u in units)) if t]

    async def cit_calculate(state: TaxQAState) -> dict[str, Any]:
        derive_on = settings.tax_qa_cit_income_parts_enabled
        if not (settings.tax_qa_cit_calculator_enabled and deps.cit_calculator is not None
                and (cit_applies(state) or (derive_on and amount_asked(state)))):
            return {}
        started = time.perf_counter()
        facts = cit_facts(state)
        current = state["on_date"].year
        user_income = any(f["field"] == "taxable_income" and not f["superseded"] for f in facts)
        derive = derive_on and not user_income
        # "thuế TNDN năm 2025 …": the year after the tax's name, read with phase 2 only (behaviour before it unchanged)
        year = cit_tax_year(facts, state["on_date"], tax_year_asked(texts(state), current) if derive else None)
        span = asked_span(texts(state), year) if derive else None
        if span is not None:
            year = span.year  # "quý 3/2025": the tax year is the span's

        async def compute(given: list) -> object:
            return await asyncio.wait_for(deps.cit_calculator.compute(given, year, current_year=current),
                                          timeout=settings.tax_qa_cit_calculator_seconds)

        assumed, erp, income = None, None, None
        try:
            result = await compute(facts)
            # an undated revenue ("doanh thu năm … 5 tỷ"): computed again as the prior year's, on a stated condition
            alternative = assumed_revenue(facts, year, current) if "revenue" in result.missing_fields else None
            if alternative is not None:
                second = await compute(alternative[0])
                if "revenue" not in second.missing_fields and second.status != "not_applicable":
                    result, assumed = second, alternative[1]
            if (settings.tax_qa_cit_erp_revenue_enabled and deps.revenue_reader is not None and assumed is None
                    and "revenue" in result.missing_fields and needs_erp_revenue(facts, year, current)):
                erp = await invoices(state, year - 1, started)
                if erp and not erp.get("denied"):
                    second = await compute([*facts, erp_revenue_fact(erp)])
                    used = "revenue" not in second.missing_fields and second.status != "not_applicable"
                    result, erp = (second if used else result), {**erp, "used": used}
            if span is not None and "taxable_income" in result.missing_fields:
                parts, unclear = deps.cit_calculator.income_parts(facts, span.year, span.months, current)
                period = None
                if ("revenue" not in parts and settings.tax_qa_cit_erp_revenue_enabled
                        and deps.revenue_reader is not None):
                    period = await invoices(state, span.year, started, span.months)
                    if period and not period.get("denied"):
                        period = {**period, "used": not period["partial"]}
                income = derivation(parts, unclear, span, period)
                if "income" not in income:  # asked once: also what the rate needs that the user never mentioned
                    income["also_asked"] = rate_inputs_unasked(result.missing_fields, facts, year, current)
                if "income" in income:
                    with_income = [*facts, *([erp_revenue_fact(erp)] if erp and erp.get("used") else []),
                                   income_fact(income, year)]
                    result = await compute(with_income)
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
        if income:  # Điều 7 (~670 tokens) gets its own budget: pinned after the rate rows it never fit (live 15/11);
            # also while its figures are asked for, so the question can cite the formula
            try:
                more, extra = await pin({**state, "context_chunks": [*state.get("context_chunks", []), *added]},
                                        [DERIVATION_BASIS])
            except Exception as exc:  # noqa: BLE001 - the derivation step is shown without a citable label
                more, extra = [], [None]
                record({"pin_failed": type(exc).__name__, "basis": "derivation"}, started)
            added, labels = [*added, *more], [*labels, *extra]
        count = len(result.legal_basis)
        provisional = labels[count] if len(bases) > count else None
        view = calculation_view(result, year, labels[:count], assumed, provisional, erp, income,
                                labels[-1] if income else None)
        if income and labels[-1]:
            view["income_derivation"] = {**income, "source": labels[-1]}
        record({**view, "facts": [f["fact_id"] for f in facts], "pinned": [c["label"] for c in added]}, started)
        if (income and "income" not in income and settings.tax_qa_cit_erp_revenue_enabled
                and deps.revenue_reader is not None and not may_view_revenue(state.get("user_roles"))
                and not any(f["field"] in FIGURES for f in facts)):
            # feedback 15/11: no right to the revenue and no figure yet: the denial and what to give, written by code
            answer, question = denied_reply(income)
            return {"cit_calculation": view, "response": response(
                state, answer=answer, status="needs_clarification", clarification=question,
                clarification_field="details", confidence=INSUFFICIENT_CONFIDENCE_CAP)}
        return {"cit_calculation": view,
                **({"context_chunks": [*state.get("context_chunks", []), *added]} if added else {})}

    return {"cit_calculate": cit_calculate}
