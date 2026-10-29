"""Rehydrate the resolved task's business entities before retrieval/generation."""

import json
import time

from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.domain.product_resolution import references
from app.modules.tax_qa.domain.products import product_snapshot
from app.modules.tax_qa.domain.task_context import TASK_CONTEXT_VERSION
from app.modules.tax_qa.workflows.nodes.common import response
from app.shared.errors import ServiceUnavailable


def make_nodes(deps, trace):
    async def bind_task_context(state):
        decision = state.get("conversation_resolution") or {}
        task = decision.get("task") or {}
        refs = task.get("entity_refs", [])
        if trace is not None:
            trace.record("task_context_binding", time.perf_counter(), prompt_version=TASK_CONTEXT_VERSION,
                output_excerpt=json.dumps({"mode": decision.get("mode"),
                    "root_turn_ids": task.get("root_turn_ids", []), "entity_refs": refs,
                    "pending_request_turn_ids": task.get("pending_request_turn_ids", []),
                    "ambiguous": task.get("ambiguous", False)}, ensure_ascii=False))
        if task.get("ambiguous"):
            return {"selected_products": [], "response": response(state, status="needs_clarification",
                answer="Cuộc trao đổi đang có nhiều sản phẩm khác nhau.",
                clarification=clarification_for("product"))}
        ids = list(dict.fromkeys(ref["id"] for ref in refs if ref["kind"] == "product"))
        if not ids or state.get("selected_products"):
            return {}
        if deps.product_reader is None:
            return {"response": response(state, status="error", error_code="erp_unavailable",
                answer="Chưa thể đọc lại dữ liệu sản phẩm đang được hỏi. Anh/chị vui lòng thử lại sau.")}
        try:
            rows = await deps.product_reader.products({"product_ids": ids})
        except ServiceUnavailable:
            return {"response": response(state, status="error", error_code="erp_unavailable",
                answer="Chưa thể đọc lại dữ liệu sản phẩm đang được hỏi. Anh/chị vui lòng thử lại sau.")}
        by_id = {row["id"]: row for row in rows}
        if set(by_id) != set(ids):
            return {"selected_products": [], "response": response(state, status="needs_clarification",
                answer="Sản phẩm trong trao đổi trước không còn khả dụng. Anh/chị vui lòng chọn lại.",
                clarification=clarification_for("product"))}
        products = [product_snapshot(by_id[n]) for n in ids]
        return {"selected_products": products, "product_resolution": {
            "status": "matched", "matched_by": "follow_up", "products": [references(p) for p in products],
            "candidates": []}}
    return {"bind_task_context": bind_task_context}
