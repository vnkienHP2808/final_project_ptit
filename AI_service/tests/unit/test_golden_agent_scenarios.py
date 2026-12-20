"""Golden questions as one-turn scenarios for scripts/run_multiturn_chat.py (0 USD)."""

import json

from tests.eval.golden_agent_scenarios import scenario_for, write_scenarios

ROW = {"id": "gqa_001", "query": "Công ty tôi mua dây chuyền...", "as_of_date": "2026-10-16",
       "category": "single_clause"}


def test_scenario_has_one_turn_with_question_and_date():
    s = scenario_for(ROW)
    assert s["name"] == "ragas_agent_gqa_001"
    assert s["company_context"] == {"business_type": "Doanh nghiệp"}
    assert s["turns"] == [{"id": "gqa_001", "question": ROW["query"], "as_of_date": "2026-10-16"}]


def test_write_scenarios_one_file_per_row(tmp_path):
    rows = [ROW, {**ROW, "id": "gqa_002"}]
    paths = write_scenarios(rows, tmp_path)
    assert [p.name for p in paths] == ["gqa_001.json", "gqa_002.json"]
    assert json.loads(paths[1].read_text(encoding="utf-8"))["turns"][0]["id"] == "gqa_002"


def test_a_household_asker_is_not_given_a_company_profile():
    row = {**ROW, "query": "Tôi có một hộ kinh doanh bán hàng, có được thuê đại lý thuế không?"}
    assert scenario_for(row)["company_context"] == {"business_type": "Hộ, cá nhân kinh doanh"}
