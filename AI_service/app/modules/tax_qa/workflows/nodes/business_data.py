"""Node business_data (spec 2026-12-08-store-figures-design §2): the first node of the graph. A question that asks the
shop's own figures is answered here from the ERP; any other question passes through unchanged.

A local comparison of meaning picks the questions worth reading, one small model call says which figures of the declared
table are asked, and code checks that, the role and the names, reads the ERP, computes and writes the answer.
"""

import asyncio
import json
import logging
import time
from typing import Any

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.business_answer import (
    CANNOT,
    EMPTY,
    ERP_UNAVAILABLE,
    PART_UNCLEAR,
    PERIOD_UNCLEAR,
    Comparison,
    Part,
    PeriodFigures,
    Scope,
    cannot,
    debt_answer,
    denied,
    example,
    low_stock_answer,
    not_found,
    period_answer,
    scope_of,
    split_by,
    stock_answer,
)
from app.modules.tax_qa.domain.business_catalog import (
    MEASURES,
    NAMED_FILTERS,
    TIMES,
    FiguresQuestion,
    asks_tax,
    catalog_text,
    cleaned,
    left_out,
    match_names,
    near_names,
    unsupported,
    viewable,
    widened,
)
from app.modules.tax_qa.domain.business_periods import (
    Span,
    Window,
    align,
    last_year_span,
    narrowed,
    one_step,
    previous_span,
    resolve,
    vn_today,
)
from app.modules.tax_qa.workflows.nodes.common import response
from app.modules.tax_qa.workflows.state import TaxQAState
from app.prompts.registry import render_prompt
from app.shared.errors import LLMError
from app.shared.tracing import TraceContext

log = logging.getLogger(__name__)
PROMPT_VERSION = "v2"
INTENT = "business_data"
FOLLOW_UP_CHARS = 80
PAYMENTS = {"cash": "CASH", "transfer": "TRANSFER"}
OTHER_KIND = {"product": "category", "category": "product"}


def enabled(deps: TaxQADeps) -> bool:
    return bool(deps.settings.tax_qa_business_data_enabled and deps.figures_reader is not None
                and deps.business_screen is not None)


def last_data_turn(state: dict) -> dict | None:
    """What the previous answer was about, when it was one of this node's."""
    last = next((m for m in reversed(state.get("history") or []) if m.get("role") in {"assistant", "expert"}), {})
    return (last.get("conversation_state") or {}).get("business_data")


class NotFound(Exception):
    """A name the user typed that the ERP does not have; the text says so."""


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    if not enabled(deps):
        return {}
    reader, seconds = deps.figures_reader, deps.settings.tax_qa_business_data_seconds

    def record(payload: dict, started: float) -> None:
        if trace is not None:
            trace.record("business_data_answer", started, output_excerpt=json.dumps(payload, ensure_ascii=False))

    async def worth_reading(state: TaxQAState) -> bool:
        question = state["question"].strip()
        if state.get("attached_files") or state.get("selected_products") or asks_tax(question):
            return False
        if len(question) <= FOLLOW_UP_CHARS and last_data_turn(state):
            return True
        started = time.perf_counter()
        try:
            result = await deps.business_screen.screen(question)
        except Exception as exc:  # noqa: BLE001 - without the screen the question goes on as before
            result = {"figures": False, "failed": type(exc).__name__}
        if trace is not None:
            trace.record("business_screen", started, output_excerpt=json.dumps(result))
        return result["figures"]

    async def read_question(state: TaxQAState, previous: dict | None, asked_before: str) -> FiguresQuestion:
        system, user = render_prompt(
            "business_data_read", PROMPT_VERSION, catalog=catalog_text(), question=state["question"],
            previous_question=asked_before or "(không có)",
            previous=json.dumps(previous, ensure_ascii=False) if previous else "(không có)")
        return await deps.gateway.structured_completion(
            "business_data", system, user, FiguresQuestion, trace=trace, node_name="business_data",
            prompt_version=PROMPT_VERSION)

    async def names_of(read: FiguresQuestion) -> tuple[dict[str, list[dict]], dict[str, str], list[dict]]:
        """The ERP items each typed name means, the names as typed, and the products (for units and slow sellers)."""
        found, asked = {}, {k: v for k in NAMED_FILTERS if (v := getattr(read, k))}
        products = await reader.names("product") if read.by == "product" or "product" in asked else []
        for kind, name in list(asked.items()):
            items = products if kind == "product" else await reader.names(kind)
            matched, used = match_names(name, items), kind
            other = OTHER_KIND.get(kind)
            if not matched and other and other not in asked:  # "đồ uống" may be read as a product, "bia" as a group
                others = products if other == "product" and products else await reader.names(other)
                matched, used = match_names(name, others), other
            if not matched:
                raise NotFound(not_found(kind, name, near_names(name, items)))
            found[used], asked[used] = matched, name
        return found, asked, products

    async def period_part(source: str, read: FiguresQuestion, measures: list[str], span: Span, other: Span | None,
                          filters: dict, scope: Scope, products: list[dict]) -> Part:
        today = vn_today()
        payment = {"payment": PAYMENTS[read.payment]} if read.payment and source == "sales" else {}
        by, note = split_by(read.by, span) if read.limit is None else (read.by, None)

        async def rows(days: tuple, split: str) -> list[dict]:
            return await getattr(reader, source)(*days, split, filters, **payment)

        async def total(days: tuple) -> dict | None:
            return next(iter(await rows(days, "none")), None)

        async def days_of(period: Span) -> dict:
            return await reader.data_days(source, period.first, min(period.last, today))

        async def compared(how: str, period: Span) -> Comparison:
            window = align(span, known["last"], period, (await days_of(period))["last"], known["first"], today,
                           "phiếu nhập" if source == "purchases" else "hóa đơn")
            if isinstance(window, str):
                return Comparison(how, period, window)
            groups = [await rows(days, by) for days in (window.a, window.b)] if by not in {"none", *TIMES} else []
            return Comparison(how, period, window, await total(window.a) or EMPTY, await total(window.b) or EMPTY,
                              *groups)

        known = await days_of(span)
        facts = {"source": source, "measures": measures, "span": span, "first_day": known["first"],
                 "last_day": known["last"], "by": by, "order": read.order, "limit": read.limit,
                 "assumed": read.period is None}
        if span.first > today or known["last"] is None:
            return period_answer(PeriodFigures(total=None, **facts), scope, today)
        whole = (span.first, min(span.last, today))
        comparisons = []
        if other is not None:
            comparisons.append(await compared(read.compare, other))
            before = previous_span(span)
            if read.compare == "last_year" and isinstance(comparisons[0].window, str) and before != other:
                # no data a year ago: the period right before still says up or down
                comparisons += [c for c in [await compared("previous", before)] if isinstance(c.window, Window)]
        groups = await rows(whole, by) if by != "none" else []
        unsold = []
        if source == "sales" and by == "product" and read.order == "lowest":
            sold, wanted = {r["key"] for r in groups}, filters.get("category")
            only = set(filters.get("product") or ())
            live = {p["product_id"]: p["name"] for p in products if p["live"] and p["product_id"] not in sold
                    and (not wanted or p["category_id"] in wanted) and (not only or p["id"] in only)}
            unsold = [{**EMPTY, "key": key, "label": name} for key, name in live.items()]
        answer, caveats = period_answer(PeriodFigures(total=await total(whole), groups=groups, comparisons=comparisons,
                                                      unsold=unsold, **facts), scope, today)
        return answer, [*([note] if note else []), *caveats]

    async def stock_parts(read: FiguresQuestion, measures: list[str], filters: dict, scope: Scope) -> list[Part]:
        parts = []
        if held := [m for m in measures if m != "low_stock"]:
            by = "product" if read.by == "none" and "product" in filters else read.by
            parts.append(stock_answer(held, await reader.stock(by, filters), by, scope, read.order, read.limit,
                                      ranking=read.by != "none"))
        if "low_stock" in measures:
            parts.append(low_stock_answer(await reader.stock("product", filters, low=True), scope))
        return parts

    async def figures(read: FiguresQuestion, measures: list[str], span: Span,
                      other: Span | None) -> tuple[str, list[str], FiguresQuestion]:
        """The answer, its caveats and the reading it was written for."""
        found, asked, products = await names_of(read)
        one_name = read.by in found and len({i.get("product_id", i["id"]) for i in found[read.by]}) == 1
        if one_name or (span and one_step(read.by, span)):  # one row: the figure itself, not a ranking
            read = read.model_copy(update={"by": "none", "order": "highest", "limit": None})
        filters = {kind: [i["id"] for i in items] for kind, items in found.items()}
        scope = scope_of(found, asked, PAYMENTS.get(read.payment), products)
        sources: dict[str, list[str]] = {}
        for name in measures:
            sources.setdefault(MEASURES[name].source, []).append(name)
        parts: list[Part] = []
        for source, chosen in sources.items():
            if source == "stock":
                parts += await stock_parts(read, chosen, filters, scope)
            elif source == "debts":
                parts.append(debt_answer(await reader.debts(vn_today(), filters), read.by, scope, read.overdue,
                                         read.order, read.limit))
            else:
                parts.append(await period_part(source, read, chosen, span, other, filters, scope, products))
        caveats = list(dict.fromkeys(c for _, notes in parts for c in notes))
        return "\n\n".join(text for text, _ in parts), caveats, read

    async def business_data(state: TaxQAState) -> dict[str, Any]:
        if not await worth_reading(state):
            return {}
        started = time.perf_counter()
        continued = last_data_turn(state)
        previous = (continued or {}).get("question")
        asked_before = next((m.get("content", "") for m in reversed(state.get("history") or [])
                             if m.get("role") == "user"), "") if continued else ""
        try:
            raw = await read_question(state, previous, asked_before)
        except LLMError as exc:  # not known to ask figures: it goes on as before
            record({"outcome": "unread", "error": type(exc).__name__}, started)
            return {}
        if raw.kind == "other":
            record({"outcome": "other"}, started)
            return {}
        read = cleaned(raw, [state["question"], asked_before], previous)
        today, roles = vn_today(), state.get("user_roles")
        span = resolve(read.period, today) if read else None
        span = narrowed(span, state["question"]) if span else None

        def reply(outcome: str, answer: str, label: str | None = None, about: str | None = None, **fields) -> dict:
            """`outcome` and `about` are what scripts/list_unanswered_figures.py groups the questions by."""
            record({"outcome": outcome, "about": about, "question": state["question"], "read": raw.saved(),
                    "label": label}, started)
            kept = read.saved() if read and outcome != "cannot" else None
            return {"intent": INTENT, "tax_type": None, "business_data": {"question": kept, "label": label},
                    "response": response(state, answer=answer, intent=INTENT, confidence=1.0, **fields)}

        def refuse(about: str, text: str | None = None) -> dict:
            """What is missing, and the closest question this user could ask instead."""
            near = raw.model_copy(update={"measures": viewable(raw.measures, roles), "by": "none"})
            asked = example(near, span.label if span and span.first <= today else None)
            return reply("cannot", cannot(text or CANNOT[about], asked), about=about)

        dated = any(MEASURES[m].source in {"sales", "purchases"} for m in raw.measures)
        past = bool(raw.measures and not dated and span and read.period is not None and span.last < today)
        if raw.kind == "missing" or not raw.measures:
            return refuse("past" if past and raw.missing in {None, "other"} else raw.missing or "other")
        if not (allowed := viewable(raw.measures, roles)):
            return reply("denied", denied(raw.measures))
        if read is None:
            return reply("unclear", PERIOD_UNCLEAR)
        if missed := left_out(state["question"], read):
            return reply("unclear", PART_UNCLEAR) if missed == "part" else refuse(missed)
        if gap := unsupported(read):
            return refuse("split", f"Em chưa xem được {gap[0]} {gap[1]}.")
        if past:
            return refuse("past")
        other = None
        if dated and span is not None and read.compare != "none":
            other = (previous_span(span) if read.compare == "previous" else
                     last_year_span(span) if read.compare == "last_year" else
                     resolve(read.compare_period, today, near=span.first) if read.compare_period else None)
            other = narrowed(other, state["question"], 1) if other and read.compare == "named" else other
        if dated and (span is None or (other is None and read.compare != "none")):
            return reply("unclear", PERIOD_UNCLEAR)
        what = MEASURES[allowed[0]].label + (f" {span.label}" if dated else "")
        try:
            answer, caveats, read = await asyncio.wait_for(figures(read, allowed, span, other), timeout=seconds)
        except NotFound as exc:
            return reply("not_found", str(exc))
        except Exception as exc:  # noqa: BLE001 - ERP down, slow or unconfigured: say so, a law search cannot help
            log.warning("figures not read", exc_info=True)  # a bug here must not look like a slow ERP
            return reply("unavailable", ERP_UNAVAILABLE, what, type(exc).__name__, status="error",
                         error_code="erp_unavailable")
        if hidden := [m for m in read.measures if m not in allowed]:
            caveats = [denied(hidden), *caveats]
        if name := widened(read, previous):
            caveats = [f"Số trên là của cả cửa hàng, không riêng {name} như câu trước.", *caveats]
        return reply("answered", answer, what, caveats=caveats)

    return {"business_data": business_data}
