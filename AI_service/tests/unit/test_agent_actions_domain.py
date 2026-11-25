"""Confirmed agent actions, pure parts (spec 2026-11-21-agent-confirmed-actions §2, §3.3)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.config import Settings
from app.modules.tax_qa.domain.actions import (
    PRODUCT_KIND,
    PROFILE_KIND,
    action_card,
    category_label,
    shown_status,
    target_key,
)

NOW = datetime(2026, 11, 21, 9, tzinfo=UTC)


def row(**over):
    base = {"id": "11111111-1111-1111-1111-111111111111", "label": "A1", "kind": PRODUCT_KIND,
            "target": {"product_id": 12, "product_name": "Trà xanh 500ml"},
            "before": {"tax_category_id": 3, "label": "GTGT 8% (VAT8)"},
            "after": {"tax_category_id": 4, "label": "GTGT 10% (VAT10)"},
            "evidence": [{"label": "C1", "document_number": "48/2024/QH15", "structure_path": "Điều 9"}],
            "status": "proposed", "expires_at": NOW + timedelta(minutes=30), "undo_until": None,
            "result_detail": None}
    return {**base, **over}


def test_defaults_follow_the_erp_permissions_and_can_be_changed():
    settings = Settings()
    assert settings.agent_action_roles == {"set_product_tax_category": ["ACCOUNTANT", "OWNER"],
                                           "update_company_tax_profile": ["ADMIN", "OWNER"]}
    assert (settings.agent_action_ttl_minutes, settings.agent_action_undo_hours) == (30, 24)
    assert (settings.agent_action_max_per_turn, settings.agent_action_claim_lease_s) == (3, 120)
    changed = Settings(agent_action_roles={"set_product_tax_category": ["OWNER"],
                                           "update_company_tax_profile": ["OWNER"]})
    assert changed.agent_action_roles["set_product_tax_category"] == ["OWNER"]
    offered = Settings(tax_qa_agent_tools=["search_law", "propose_product_tax"]).tax_qa_agent_tools
    assert "propose_product_tax" in offered


@pytest.mark.parametrize(("category", "label"), [
    ({"rate": "10.00", "treatment": "TAXABLE", "code": "VAT10"}, "GTGT 10% (VAT10)"),
    ({"rate": "0", "treatment": "ZERO_RATED", "code": None}, "GTGT 0%"),
    ({"rate": "0", "treatment": "EXEMPT", "code": "KCT"}, "Không chịu thuế GTGT (KCT)"),
])
def test_a_tax_category_reads_as_its_rate(category, label):
    assert category_label(category) == label


def test_target_keys():
    assert target_key(PRODUCT_KIND, {"product_id": 12, "product_name": "x"}) == "product:12"
    assert target_key(PROFILE_KIND, {"company_id": 1}) == "company:1"


def test_a_proposal_past_its_time_reads_expired_and_others_keep_their_status():
    assert shown_status(row(), NOW) == "proposed"
    assert shown_status(row(expires_at=NOW - timedelta(seconds=1)), NOW) == "expired"
    assert shown_status(row(status="applied", expires_at=NOW - timedelta(hours=1)), NOW) == "applied"


def test_the_card_is_built_by_code_from_before_and_after():
    card = action_card(row(), NOW)
    assert card["title"] == "Đổi loại thuế sản phẩm Trà xanh 500ml"
    assert card["changes"] == [{"field": "tax_category", "label": "Loại thuế GTGT", "before": "GTGT 8% (VAT8)",
                                "after": "GTGT 10% (VAT10)"}]
    assert card["evidence"][0]["document_number"] == "48/2024/QH15"
    assert card["expires_at"] == (NOW + timedelta(minutes=30)).isoformat() and card["undo_until"] is None


def test_a_profile_card_shows_only_the_changed_fields_with_their_names():
    card = action_card(row(kind=PROFILE_KIND, target={"company_id": 1},
                           before={"vat_method": "DIRECT", "main_industry": None},
                           after={"vat_method": "DEDUCTION", "main_industry": "Bán lẻ"}), NOW)
    assert card["title"] == "Cập nhật hồ sơ thuế công ty"
    assert card["changes"] == [
        {"field": "vat_method", "label": "Phương pháp tính thuế GTGT", "before": "Trực tiếp trên doanh thu",
         "after": "Khấu trừ"},
        {"field": "main_industry", "label": "Ngành nghề chính", "before": "Chưa khai", "after": "“Bán lẻ”"}]
