"""Read-only ERP/task-binding trace. Semantic decisions are fixtures, never model accuracy scores."""

import asyncio
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.infrastructure.erp.reader import ERPDataTool, get_erp_engine
from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.domain.conversation_memory import completed_memory, resolve_conversation
from app.modules.tax_qa.workflows.nodes.task_context import make_nodes
from app.shared.tracing import TraceContext


async def main():
    reader = ERPDataTool()
    products = await reader.products({"product_ids": [2, 4]})
    by_id = {p["id"]: p for p in products}
    trace = TraceContext(flow="offline_task_binding", session_id="fixture-local")
    dependencies = TaxQADeps(None, None, get_settings(), product_reader=reader)
    cases = [
        ("u1", "Trà xanh bên anh bán thì thuế GTGT bao nhiêu?", "new_topic", [], [2], "tax_method"),
        ("u2", "Khấu trừ", "clarification", ["u1"], [], "product_form"),
        ("u3", "Đồ uống đóng chai đã chế biến.", "clarification", ["u2"], [], None),
        ("u4", "Thế còn nhập khẩu?", "follow_up", ["u3"], [], None),
        ("u5", "Thuế TNDN tính theo công thức nào?", "new_topic", [], [], None),
        ("u6", "Bánh quy bơ thuế GTGT bao nhiêu?", "new_topic", [], [4], None),
        ("u7", "Quay lại trà xanh, xuất khẩu thì sao?", "follow_up", ["u4"], [], None),
        ("u8", "Còn hàng đó?", "follow_up", ["u4", "u6"], [], None),
    ]
    history, memory, rows = [], {}, []
    try:
        for turn_id, question, mode, related, selected, field in cases:
            state = {"current_turn_id": turn_id, "question": question, "history": history,
                "conversation_memory": memory, "on_date": date(2026, 10, 28), "intent": "tax_question",
                "selected_products": [by_id[n] for n in selected], "trace_id": trace.trace_id}
            plan = {"mode": mode, "related_turn_ids": related, "fact_ids": [], "facts": [],
                    "tax_type": "CIT" if turn_id == "u5" else "VAT", "inherit_date_from": None}
            state["conversation_resolution"] = resolve_conversation(state, plan)
            state.update(await make_nodes(dependencies, trace)["bind_task_context"](state))
            result = state.get("response") or {"status": "needs_clarification" if field else "answered",
                "clarification": clarification_for(field) if field else None, "citations": []}
            memory = completed_memory(state, result)
            ids = [p["id"] for p in state.get("selected_products", [])]
            expected = [] if turn_id in {"u5", "u8"} else [4] if turn_id == "u6" else [2]
            assert ids == expected, (turn_id, ids, expected)
            rows.append({"turn_id": turn_id, "question": question, "fixture_mode": mode,
                "fixture_related_turn_ids": related, "bound_product_ids": ids,
                "task": memory["requests"][-1]["task"], "binding_status": result["status"], "passed": True})
            history += [{"role": "user", "message_id": turn_id, "content": question},
                {"role": "assistant", "content": result.get("clarification") or "Synthetic binding result",
                 "conversation_state": memory}]
        output = {"kind": "offline_task_binding_with_real_erp", "semantic_decisions": "fixed fixtures",
            "legal_answers_evaluated": False, "provider_calls": 0, "cost_usd": 0, "cases": rows,
            "trace": [{"node_name": e.node_name, "prompt_version": e.prompt_version,
                       "output_excerpt": e.output_excerpt} for e in trace.events]}
        path = Path("docs/verification/TASK_CONTEXT_OFFLINE_20261028.json")
        path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"passed": len(rows), "provider_calls": 0, "cost_usd": 0, "artifact": str(path)}))
    finally:
        await get_erp_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
