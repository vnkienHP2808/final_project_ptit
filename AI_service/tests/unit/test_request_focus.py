"""Test clarification focus and semantic regression measurement without paid calls."""

import json
from pathlib import Path

import pytest

from app.config import Settings
from app.modules.tax_qa.domain.applicability import explicit_business_type_choice
from app.modules.tax_qa.domain.query import focused_request, pending_question
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.nodes.understanding import rewrite_prompt
from app.shared.tracing import TraceContext
from tests.eval.request_routing import measure_case, prepare_case
from tests.unit.test_request_profiles import configured

SERVICE = Path(__file__).resolve().parents[2]
CASES = {
    c["id"]: c
    for c in json.loads((SERVICE / "tests/eval/request_routing.cases.json").read_text(encoding="utf-8"))["questions"]
}
LIVE = json.loads(
    (SERVICE / "docs/verification/REQUEST_ROUTING_V11_LIVE_OTHER_20261026_231830.json").read_text(encoding="utf-8")
)
FAILURES = [r for r in LIVE["outcomes"] if not r["matches_expected"]]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Cho doanh nghiệp", "corporate"),
        ("Là công ty.", "corporate"),
        ("Bên tôi là hộ kinh doanh!", "household"),
        ("Doanh nghiệp cần hồ sơ gì?", None),
        ("Cho công ty thì có được trừ không?", None),
        ("Doanh nghiệp hay hộ kinh doanh?", None),
        ("Cho doanh nghiệp?", None),
    ],
)
def test_slot_parser_does_not_consume_new_tax_requests(text, expected):
    assert explicit_business_type_choice(text) == expected


@pytest.mark.parametrize("case_id", ["rr_followup_rate", "rr_followup_amount"])
async def test_field_answer_cannot_be_selected_as_a_new_goal_or_replace_pending_query(case_id):
    case = CASES[case_id]
    focus = focused_request(case)
    assert focus["context_mode"] == "clarification_answer"
    assert focus["sources"] == [{"source_id": 1, "text": case["history"][0]["content"]}]
    assert case["question"] in focus["question"] and case["history"][0]["content"] in focus["question"]
    kind = "rate_or_threshold" if case_id == "rr_followup_rate" else "monetary_amount"
    d = configured()
    d.gateway.set(
        "rewrite",
        {
            "query": "Cho doanh nghiệp",
            "keywords": [],
            "search_queries": [],
            "requested_outputs": [{"kind": kind, "source_id": 1}],
        },
    )
    trace = TraceContext()
    result = await make_nodes(d, trace)["rewrite_query"](case)
    assert result["request_types"] == case["expected_types"]
    assert result["rewritten_query"] == " ".join(pending_question(case).split())
    detail = json.loads(next(e.output_excerpt for e in trace.events if e.node_name == "request_profile_selection"))
    assert detail["context_mode"] == "clarification_answer" and detail["clarification_field"] == "business_type"


@pytest.mark.parametrize("case_id", ["rr_followup_rate", "rr_followup_amount"])
async def test_saved_fact_only_source_id_is_now_rejected_without_inventing_a_correct_kind(case_id):
    raw = next(r for r in FAILURES if r["id"] == case_id)
    response = json.loads(next(e["output_excerpt"] for e in raw["traces"] if e["node_name"] == "rewrite_query"))
    d = configured()
    d.gateway.set("rewrite", response)
    result = await measure_case(CASES[case_id], d.gateway, Settings(_env_file=None))
    assert not result["classification_valid"] and not result["matches_expected"]
    assert result["selection"]["rejected_outputs"]
    assert all(r["source_id"] == 2 for r in result["selection"]["rejected_outputs"])


@pytest.mark.parametrize("question", ["Cho công ty thì cần hồ sơ gì?", "Giờ hỏi công thức tính thuế nhé."])
def test_explicit_new_question_is_not_forced_into_the_pending_task(question):
    state = {**CASES["rr_followup_rate"], "question": question}
    focus = focused_request(state)
    assert focus["question"] == question and not focus["preserve_pending_query"]
    assert focus["context_mode"] == "current_request"


def test_a_standalone_business_type_without_a_pending_slot_is_not_a_continuation():
    focus = focused_request({"question": "Cho doanh nghiệp", "history": []})
    assert not focus["preserve_pending_query"] and focus["context_mode"] == "current_request"


def test_clause_sources_keep_all_requests_but_do_not_split_decimal_revenue():
    question = "Doanh thu 2,5 tỷ; áp dụng mức nào và công thức tính ra sao?"
    focus = focused_request({"question": question}, segment=True)
    assert focus["question"] == question
    assert [s["text"] for s in focus["sources"]] == ["Doanh thu 2,5 tỷ;", "áp dụng mức nào", "công thức tính ra sao?"]
    assert all(s["text"] in question for s in focus["sources"])
    assert [s["source_id"] for s in focus["sources"]] == [1, 2, 3]


def test_multiple_goal_clauses_have_distinct_ids_without_assigning_classes_in_code():
    question = "Khoản chi có được trừ không và cần chứng từ gì?"
    sources = focused_request({"question": question}, segment=True)["sources"]
    assert [s["text"] for s in sources] == ["Khoản chi có được trừ không", "cần chứng từ gì?"]
    assert all("kind" not in s for s in sources)


@pytest.mark.parametrize("failure", FAILURES, ids=lambda r: r["id"])
async def test_evaluator_does_not_turn_saved_wrong_semantics_into_a_pass(failure):
    raw = json.loads(next(e["output_excerpt"] for e in failure["traces"] if e["node_name"] == "rewrite_query"))
    d = configured()
    d.gateway.set("rewrite", raw)
    result = await measure_case(CASES[failure["id"]], d.gateway, Settings(_env_file=None))
    assert not result["matches_expected"]


@pytest.mark.parametrize("case_id", CASES)
def test_offline_preparation_and_runtime_use_identical_prompts_and_source_ids(case_id):
    case = CASES[case_id]
    settings = Settings(_env_file=None)
    prepared = prepare_case(case, version="v12", settings=settings)
    system, user, focus = rewrite_prompt(case, settings, "v12")
    assert (prepared["system"], prepared["user"], prepared["request_focus"]) == (system, user, focus)
    assert prepared["question"] == case["question"] and prepared["expected_types"] == case["expected_types"]
