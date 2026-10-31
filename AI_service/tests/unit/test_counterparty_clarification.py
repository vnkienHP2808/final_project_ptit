from app.modules.tax_qa.domain.applicability import confirmed_company_context
from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.schemas import AnswerResult
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved


def test_supplier_type_reply_does_not_change_the_buyers_company_profile():
    state = {
        "company_context": {"business_type": "Doanh nghiệp"},
        "question": "Hộ kinh doanh",
        "history": [{"role": "assistant", "content": clarification_for("seller_type")}],
    }
    assert confirmed_company_context(state)["business_type"] == "Doanh nghiệp"


async def test_asking_for_supplier_facts_is_not_suppressed_by_known_buyer_type():
    draft = AnswerResult(answer="", confidence=0.3, needs_clarification=True, missing_field="seller_invoice")
    req = request("Công ty mua của hộ không có hóa đơn VAT thì hồ sơ thế nào?")
    req["company_context"] = {"business_type": "Doanh nghiệp"}
    result = await run_tax_qa(req, deps(base_gateway(answer=draft), FakeRetrieval([retrieved("a", 0.8)])))
    assert result["status"] == "needs_clarification"
    assert result["clarification"] == clarification_for("seller_invoice")
