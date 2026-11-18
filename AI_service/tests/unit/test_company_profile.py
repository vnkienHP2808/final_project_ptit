"""Đợt 1 (spec 2026-11-17-company-profile-design): the company's tax profile in the ERP is the one source of the
company context for every account; what a client sends as company_context is ignored once the ERP is connected."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.company_profile import company_labels, company_view
from app.modules.tax_qa.domain.period_tax import period_clarification
from tests.unit.test_chat_application import FakeUnitOfWork


@pytest.mark.parametrize(("code", "label", "group"), [
    ("COMPANY", "Công ty TNHH, cổ phần", "corporate"),
    ("SOLE_PROPRIETOR", "Doanh nghiệp tư nhân", "corporate"),
    ("HOUSEHOLD", "Hộ, cá nhân kinh doanh", "household"),
])
def test_erp_codes_become_the_labels_the_workflow_reads(code, label, group):
    from app.modules.tax_qa.domain.applicability import business_type
    context = company_labels({"business_type": code, "tax_method": "DEDUCTION", "industry": " Bán lẻ "})
    assert context == {"business_type": label, "tax_method": "Phương pháp khấu trừ", "industry": "Bán lẻ"}
    assert business_type({"company_context": context, "history": [], "question": "Thuế?"}) == group


def test_unknown_and_empty_fields_are_left_out_and_view_says_not_configured():
    assert company_labels({"business_type": "UNKNOWN", "tax_method": "UNKNOWN", "industry": "  "}) == {}
    assert company_labels({}) == {}
    view = company_view({"business_type": "COMPANY", "tax_method": "DIRECT"})
    assert view == {"business_type": "COMPANY", "business_type_label": "Công ty TNHH, cổ phần",
                    "vat_method": "DIRECT", "vat_method_label": "Phương pháp trực tiếp trên doanh thu",
                    "industry": None, "configured": False}
    assert company_view({"business_type": "HOUSEHOLD", "industry": "Ăn uống"})["configured"] is True


def chat_service(company: dict | Exception, saved: dict | None = None):
    session = SimpleNamespace(id="s", user_id=1, title="t", status="active", company_context=saved or {})
    repo = SimpleNamespace(
        get_or_create_session=AsyncMock(return_value=session),
        acquire_session_lock=AsyncMock(return_value=True),
        recent_history=AsyncMock(return_value=[]),
    )
    reader = SimpleNamespace(company_context=AsyncMock(side_effect=company) if isinstance(company, Exception)
                             else AsyncMock(return_value=company))
    service = ChatService(lambda: FakeUnitOfWork(repo), AsyncMock(), 4, company_reader=reader)
    service._answer = AsyncMock(return_value={"answer": "ok"})
    return service, repo


async def test_the_erp_profile_wins_over_what_the_client_sends():
    service, _ = chat_service({"business_type": "COMPANY", "tax_method": "DEDUCTION", "industry": "Bán lẻ"})
    await service.ask("s", "Thuế GTGT quý 3?", {"business_type": "Hộ kinh doanh", "industry": "Ăn uống"}, 1)
    context = service._answer.await_args.args[5]
    assert context == {"business_type": "Công ty TNHH, cổ phần", "tax_method": "Phương pháp khấu trừ",
                       "industry": "Bán lẻ"}


async def test_an_unreachable_erp_answers_without_a_company_context():
    service, _ = chat_service(OSError("erp down"))
    await service.ask("s", "Thuế GTGT quý 3?", {"business_type": "Hộ kinh doanh"}, 1)
    assert service._answer.await_args.args[5] == {}


async def test_company_profile_for_the_assistant_bar():
    service, _ = chat_service({"business_type": "SOLE_PROPRIETOR", "industry": "Bán lẻ"})
    assert (await service.company_profile())["business_type_label"] == "Doanh nghiệp tư nhân"
    service, _ = chat_service(OSError("erp down"))
    assert (await service.company_profile())["configured"] is False


def test_clarification_points_to_the_company_page_not_the_chat_bar():
    view = {"taxes": {}}
    text = period_clarification(view, None, {})
    assert "trang Doanh nghiệp" in text and "Đổi" not in text
    assert period_clarification(view, None, {"business_type": "Công ty TNHH, cổ phần", "industry": "Bán lẻ"}) is None
