"""Node pin_vat_rules (spec 2026-11-02-vat-reduction-catalog-design §4): for a turn about an ERP product, code pins
the passages that decide a VAT rate into the agent's context, before its first model turn. No model call."""

import asyncio
import json
import time
from typing import Any

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.vat_rules import PINNED_RULES
from app.modules.tax_qa.workflows.agent_answer import passage_entry
from app.modules.tax_qa.workflows.state import TaxQAState
from app.shared.errors import RetrievalError
from app.shared.tracing import TraceContext

UNAVAILABLE = {"vat_rules": {"status": "unavailable"}}


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    settings = deps.settings

    def record(payload: dict, started: float) -> None:
        if trace is not None:
            trace.record("pin_vat_rules", started, output_excerpt=json.dumps(payload, ensure_ascii=False))

    async def pin_vat_rules(state: TaxQAState) -> dict[str, Any]:
        if not state.get("selected_products"):
            return {}
        started = time.perf_counter()
        context = list(state.get("context_chunks", []))
        have = {(c.get("document_number"), c.get("structure_path")): c["label"] for c in context}
        by_id = {c.get("chunk_id"): c["label"] for c in context}
        # All five are read even when some look present: a passage's parent article (NĐ 174 Điều 1, Phụ lục II) is
        # what expand_context usually keeps, and only the read passage knows its parent id.
        wanted = {(document, path) for document, path, _ in PINNED_RULES}
        lookup = getattr(deps.retrieval, "passages_by_path", None)
        if lookup is None:
            record({"unavailable": "no_lookup"}, started)
            return UNAVAILABLE
        try:
            found = await asyncio.wait_for(lookup(wanted, state.get("on_date")),
                                           timeout=settings.tax_qa_vat_rules_lookup_seconds)
        except (RetrievalError, OSError, TimeoutError) as exc:
            record({"unavailable": type(exc).__name__}, started)
            return UNAVAILABLE
        by_path = {(p.document_number, p.structure_path): p for p in found}
        labels: dict[str, Any] = {"reduction": None, "excise": [], "rates": None, "exempt": None}
        added, budget, cut = [], settings.tax_qa_vat_rules_max_tokens, []
        for document, path, role in PINNED_RULES:
            passage = by_path.get((document, path))
            # Already in context as itself or inside its parent article: point to that chunk, never a second copy.
            label = have.get((document, path)) or (passage and (by_id.get(passage.chunk_id)
                                                                 or by_id.get(passage.parent_chunk_id)))
            if label is None and passage is not None:
                if cut or passage.token_count > budget:
                    cut.append(path)  # pinning stops in order: nothing after the first passage that does not fit
                    continue
                budget -= passage.token_count
                label = f"C{len(context) + len(added) + 1}"
                entry = passage_entry(label, passage)
                entry.pop("quotes")
                # The dates the context shows as "Hiệu lực từ / Hết hiệu lực từ", as expand_context keeps them: the
                # 8% reduction ends on 31/12/2026, and the passage text alone does not say so.
                # "pinned" is what keeps the passage out of the agent's search room, whatever repository read it.
                entry.update(effective_from=passage.effective_from, effective_to=passage.effective_to,
                             document_type=passage.document_type, context_role="pinned")
                added.append(entry)
            if label is None:
                continue
            if role == "excise":
                if label not in labels["excise"]:  # three annex parts inside one article: one label
                    labels["excise"].append(label)
            else:
                labels[role] = label
        if not (labels["reduction"] or labels["excise"] or labels["rates"] or labels["exempt"]):
            # No passage is valid on this date (or none fits the budget): the turn runs as without the flag.
            record({"unavailable": "no_valid_passage", "budget_cut": cut}, started)
            return UNAVAILABLE
        vat_rules: dict[str, Any] = {"labels": labels}
        if labels["reduction"] is None and (ended := await reduction_ended(state.get("on_date"))):
            vat_rules["reduction_ended"] = ended
        record({"labels": labels, "pinned": [c["label"] for c in added], "budget_cut": cut,
                **({"reduction_ended": vat_rules["reduction_ended"]} if "reduction_ended" in vat_rules else {})},
               started)
        return {"context_chunks": [*context, *added], "vat_rules": vat_rules}

    async def reduction_ended(on_date: Any) -> dict | None:
        """plan 2026-11-22 item 4: after the reduction, the block says since when it stopped applying, read from the
        corpus (the passage's own effective_to). Best effort: a failed lookup only leaves the note out."""
        lookup = getattr(deps.retrieval, "ended_passages", None)
        if lookup is None:
            return None
        targets = {(document, path) for document, path, role in PINNED_RULES if role == "reduction"}
        try:
            ended = await asyncio.wait_for(lookup(targets, on_date), timeout=settings.tax_qa_vat_rules_lookup_seconds)
        except (RetrievalError, OSError, TimeoutError):
            return None
        dates = sorted(p.effective_to for p in ended if p.effective_to)
        if not dates:
            return None
        return {"document_number": ended[0].document_number, "effective_to": str(dates[-1])}

    return {"pin_vat_rules": pin_vat_rules}
