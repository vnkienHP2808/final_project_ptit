"""Retail regressions: no invented absence of a duty and no weak missing-fact block."""

from datetime import date

import pytest

from app.config import Settings
from app.infrastructure.persistence.policy_links import reviewed_policy_links
from app.modules.tax_qa.application.jev_guard import JevGuard
from app.modules.tax_qa.domain.policies import required_policy_targets
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
from app.modules.tax_qa.workflows.schemas import AnswerResult, SupportResult
from tests.unit.test_jev_guard import FakeDecisions, context_state
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved


@pytest.mark.parametrize("field_conf,evidence_conf", [(0.32, 0.9), (0.9, 0.23)])
async def test_missing_fact_precheck_requires_confident_field_and_source(field_conf, evidence_conf):
    class WeakField(FakeDecisions):
        async def ask(self, *args, **kwargs):
            result = await super().ask(*args)
            result["field"]["confidence"] = field_conf
            result["evidence"]["confidence"] = evidence_conf
            return result

    guard = JevGuard(WeakField(missing=True), Settings(_env_file=None))
    assert not (await guard.jev_route_and_guard(context_state()))["needs_clarification"]


def test_current_vat_rate_context_requires_temporary_policy_only_in_its_effective_period():
    seed = retrieved("rate", 0.8, path="Điều 9 > Khoản 2")
    seed.document_number = "114/VBHN-VPQH"
    links = reviewed_policy_links()
    assert required_policy_targets([seed], date(2026, 10, 26), links) == {("174/2025/NĐ-CP", "Điều 1")}
    assert required_policy_targets([seed], date(2025, 6, 30), links) == set()
    assert required_policy_targets([seed], date(2027, 1, 1), links) == set()
    seed.structure_path = "Điều 10"
    assert required_policy_targets([seed], date(2026, 10, 26), links) == set()


def test_inventory_reading_link_is_content_specific_and_does_not_encode_a_checklist():
    seed = retrieved("inventory", 0.8, path="Điều 22 > Khoản 1", content="Phương pháp bình quân gia quyền.")
    seed.document_number = "133/2016/TT-BTC"
    expected = {("41/VBHN-VPQH", "Điều 18"), ("41/VBHN-VPQH", "Điều 24")}
    assert required_policy_targets([seed], date(2026, 10, 26), reviewed_policy_links()) == expected
    seed.content = "Nội dung khác trong cùng điều."
    assert not required_policy_targets([seed], date(2026, 10, 26), reviewed_policy_links())


async def test_source_about_household_cannot_prove_absence_of_company_registration_duty():
    source = "Hộ kinh doanh có địa điểm khác phải thông báo cho cơ quan thuế."
    answer = AnswerResult(
        answer="Không có quy định bắt buộc công ty đăng ký kho thành địa điểm kinh doanh [C1].",
        citations=[{"label": "C1", "quote": source}],
        confidence=0.99,
    )
    gateway = base_gateway(answer=answer)
    result = await run_tax_qa(
        request("Công ty có phải đăng ký kho không?"),
        deps(gateway, FakeRetrieval([retrieved("a", 0.8, content=source)])),
    )
    assert result["status"] == "insufficient_evidence" and not result["citations"]
    assert "Không có quy định bắt buộc" not in result["answer"]


async def test_explicit_negative_rule_in_the_source_can_still_be_answered():
    source = "Không có quy định bắt buộc sử dụng mẫu tổng hợp riêng trong trường hợp thử nghiệm này."
    answer = AnswerResult(answer=source + " [C1].", citations=[{"label": "C1", "quote": source}], confidence=0.9)
    result = await run_tax_qa(
        request(), deps(base_gateway(answer=answer), FakeRetrieval([retrieved("a", 0.8, content=source)]))
    )
    assert result["status"] == "answered"


@pytest.mark.parametrize("retry", [0, 1])
async def test_uncited_supplemental_policy_omission_triggers_retry_or_withholding(retry):
    policy = "Chính sách tạm thời chỉ áp dụng với hàng hóa đáp ứng các điều kiện nêu trong văn bản này."
    context = [
        {"label": "C1", "content": "Quy định thông thường áp dụng theo nhóm hàng.", "document_number": "BASE",
         "document_title": "Quy định nền", "structure_path": "Điều 1"},
        {"label": "C2", "content": policy, "document_number": "POLICY", "document_title": "Chính sách liên quan",
         "structure_path": "Điều 2", "context_role": "policy"},
    ]
    gateway = base_gateway(verify=SupportResult(checked_claims=[1], omitted_exceptions=[policy]))
    state = {
        "question": "Áp dụng quy định nào vào hôm nay?", "retry_count": retry, "context_chunks": context,
        "answer": {"answer": "Áp dụng quy định thông thường [C1].",
                   "citations": [{"label": "C1", "quote": context[0]["content"]}]},
    }
    result = await verification_nodes(deps(gateway, FakeRetrieval([])), None)["verify_support"](state)
    assert result["validation_error"] and result["conditional_retry_pending"]
    assert result["citation_check"]["omitted_exceptions"] == 1
    prompt = gateway.calls[0]["user"]
    assert "NGUỒN BỔ SUNG CẦN ĐỐI CHIẾU:" in prompt and policy in prompt
    if retry:
        assert result["failed_claims"] == [1]
