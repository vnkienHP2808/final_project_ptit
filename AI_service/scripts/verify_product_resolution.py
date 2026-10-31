"""Read actual ERP candidates and reproduce the clarification contract offline."""

import asyncio
import json
from pathlib import Path

from pydantic import ValidationError

from app.infrastructure.erp.reader import ERPDataTool, get_erp_engine
from app.modules.tax_qa.domain.product_resolution import resolve_candidates, search_scope
from app.modules.tax_qa.domain.products import product_snapshot
from app.modules.tax_qa.workflows.statement_answer import StatementAnswerResult


async def main():
    reader = ERPDataTool()
    questions = ["Trà xanh bên anh bán thì thuế GTGT bao nhiêu?",
                 "TRA XANH bán trong nước áp dụng VAT gì?", "TEST-TEA-001 áp dụng VAT thế nào?",
                 "Thuế thu nhập doanh nghiệp tính thế nào?"]
    cases = []
    try:
        for question in questions:
            rows = [product_snapshot(row) for row in await reader.products(search_scope(question))]
            selected, resolution = resolve_candidates(question, rows)
            cases.append({"question": question, "candidate_ids": [p["id"] for p in rows],
                          "selected_ids": [p["id"] for p in selected], "resolution": resolution})
        assert all(case["selected_ids"] == [2] for case in cases[:3])
        assert cases[3]["selected_ids"] == [] and cases[3]["resolution"] is None
        # Minimal reproduction of the known failure, not a reconstructed draft:
        # the archived provider excerpt did not contain the complete JSON.
        old_payload = {"statements": [], "confidence": .2,
                       "needs_clarification": True, "missing_field": "details"}
        try:
            StatementAnswerResult.model_validate(old_payload)
            raise AssertionError("Generic details must remain invalid")
        except ValidationError:
            pass
        clarified = StatementAnswerResult.model_validate({**old_payload, "missing_field": "product_form"})
        field = StatementAnswerResult.model_json_schema()["properties"]["missing_field"]["anyOf"][0]["enum"]
        assert "details" not in field and "product_form" in field and clarified.needs_clarification
        result = {"paid_calls": 0, "all_checks_passed": True, "cases": cases,
                  "clarification_contract": {"generic_details_excluded_from_schema": True,
                      "typed_product_form_accepted": True,
                      "method": "Minimal reproducer using the documented validation failure, not full draft replay"}}
        path = Path("docs/verification/PRODUCT_NATURAL_RESOLUTION_OFFLINE_20261028.json")
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"artifact": str(path), "cases": len(cases), "passed": True, "paid_calls": 0}))
    finally:
        await get_erp_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
