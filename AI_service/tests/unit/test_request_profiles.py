"""Verify routing/grounding wiring offline; canned decisions do not score the LLM."""

import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from app.modules.tax_qa.application.jev_guard import JevGuard
from app.modules.tax_qa.domain.request_profiles import (
    PROFILES,
    normalize_request_types,
    request_contract,
    review_criteria,
)
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import current_prompt_versions, make_nodes
from app.modules.tax_qa.workflows.schemas import AnswerResult, ConversationResult, IntentResult, SupportResult
from app.shared.errors import LLMOutputError
from app.shared.tracing import TraceContext
from tests.eval.request_profile_review import prepare_review
from tests.unit.test_jev_guard import FakeDecisions
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved

CASES_PATH = Path(__file__).resolve().parents[1] / "eval/request_profiles.cases.json"
CASES = json.loads(CASES_PATH.read_text(encoding="utf-8"))["questions"]
SOURCE = "Đây là một nguyên tắc được trình bày trong văn bản nguồn tổng hợp."
REPLY = "Đây là một nguyên tắc được trình bày trong văn bản nguồn tổng hợp [C1]."


def configured(types=None, *, question="Một câu hỏi nghiệp vụ?", tax_type="VAT", answer=None, **overrides):
    kinds = {
        "rate": "rate_or_threshold",
        "calculation": "formula",
        "procedure": "steps",
        "eligibility": "eligibility",
        "general": "explanation",
    }
    gateway = base_gateway(
        intent=IntentResult(intent="tax_question", tax_type=tax_type, confidence=0.9),
        rewrite={
            "query": question,
            "keywords": [],
            "search_queries": [],
            "requested_outputs": [{"kind": kinds[t], "source_id": 1} for t in (types or ["general"])],
        },
        answer=answer or AnswerResult(answer=REPLY, citations=[{"label": "C1", "quote_index": 1}], confidence=0.9),
        **overrides,
    )
    d = deps(gateway, FakeRetrieval([retrieved("source", 0.9, content=SOURCE)]))
    d.settings = d.settings.model_copy(update={"tax_qa_explanation_enabled": True})
    return d


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
async def test_profile_decisions_use_the_same_graph_and_do_not_create_extra_model_calls(case):
    d = configured(case["expected_types"], question=case["question"], tax_type=case["tax_type"])
    trace = TraceContext()
    result = await run_tax_qa(
        {**request(case["question"]), "on_date": date(2026, 10, 26), "history": case.get("history", [])}, d, trace
    )
    assert result["status"] == "answered"
    assert [c["task"] for c in d.gateway.calls] == ["intent", "rewrite", "answer", "verify"]
    assert [c["schema"] for c in d.gateway.calls] == [
        "IntentResult",
        "ReferencedRewriteResult",
        "AnswerResult",
        "ClaimSupport1",
    ]
    contract = request_contract(case["expected_types"])
    answer_call = next(c for c in d.gateway.calls if c["task"] == "answer")
    checker_call = next(c for c in d.gateway.calls if c["task"] == "verify")
    assert contract in answer_call["system"] and contract in checker_call["system"]
    assert case["question"] in answer_call["user"]
    assert len(d.retrieval.search_calls) == 1  # Classification does not manufacture searches.
    profile = next(e for e in trace.events if e.node_name == "answer_profile")
    assert json.loads(profile.output_excerpt)["actual_answer"] == "v14"
    assert json.loads(profile.output_excerpt)["request_types"] == case["expected_types"]
    assert not any(e.node_name == "cit_rate_section" for e in trace.events)
    assert "request_types" not in result and "section_coverage_checked" not in result["citation_check"]
    assert "missing_sections" not in result["citation_check"]
    assert result["answer"] == REPLY  # No paragraph/definition appended after generation.
    assert REPLY in checker_call["user"]  # The displayed text is what is checked.


def test_mixed_profiles_share_common_criteria_and_have_no_tax_rate_or_amount_constants():
    assert normalize_request_types(["general", "rate", "rate", "calculation", "bogus"]) == [
        "general", "rate", "calculation"
    ]
    assert normalize_request_types([]) == ["general"]
    assert normalize_request_types(["bogus"]) == ["general"]
    criteria = review_criteria(["rate", "calculation"])
    assert len(criteria) == len(set(criteria))
    for profile in PROFILES.values():
        assert "15%" not in profile.instructions and "2,5" not in profile.instructions


async def test_jev_and_standard_routes_share_the_same_request_classifier_and_generator():
    question = "Hồ sơ này có hợp lệ không và cần bổ sung bước gì?"
    d = configured(["procedure", "eligibility"], question=question)
    provider = FakeDecisions()
    d.settings = d.settings.model_copy(update={"enable_jev": True})
    d.jev = JevGuard(provider, d.settings)
    result = await run_tax_qa(request(question), d)
    assert result["status"] == "answered" and result["citation_check"]["jev_checked"]
    assert [c["task"] for c in d.gateway.calls] == ["rewrite", "answer", "verify"]
    assert d.gateway.calls[0]["schema"] == "ReferencedRewriteResult"
    assert [c[2] for c in provider.calls] == [
        "jev_route_and_guard",
        "jev_rerank_chunks",
        "jev_route_and_guard",
        "jev_verify_citations",
    ]


async def test_rewrite_failure_falls_back_to_general_without_losing_pending_question():
    d = configured(["procedure"])

    def failed(_):
        raise LLMOutputError("Provider returned an unsupported request type")

    d.gateway.set("rewrite", failed)
    trace = TraceContext()
    case = next(c for c in CASES if c["id"] == "rp_followup")
    state = {"question": case["question"], "history": case["history"], "request_types": ["rate"]}
    out = await make_nodes(d, trace)["rewrite_query"](state)
    assert out["request_types"] == ["general"]
    assert case["history"][0]["content"] in out["rewritten_query"]
    assert case["question"] in out["rewritten_query"]
    assert json.loads(trace.events[-1].output_excerpt)["selected_by"] == "fallback"


async def test_bad_entity_rewrite_preserves_presentation_type_but_not_invented_business_facts():
    d = configured(["procedure"], question="Hộ kinh doanh phải nộp hồ sơ gì?")
    d.gateway.set(
        "rewrite",
        {
            "query": "Hộ kinh doanh phải nộp hồ sơ gì?",
            "keywords": [],
            "search_queries": [],
            "requested_outputs": [{"kind": "documents", "source_id": 1}],
        },
    )
    state = {"question": "Doanh nghiệp phải nộp hồ sơ gì?", "company_context": {"business_type": "doanh nghiệp"}}
    out = await make_nodes(d, None)["rewrite_query"](state)
    assert out["request_types"] == ["procedure"]
    assert out["rewritten_query"] == state["question"] and out["keywords"] == []


async def test_explicit_empty_classification_is_uncertain_not_a_schema_error():
    d = configured()
    d.gateway.set("rewrite", {"query": "Nguyên tắc?", "keywords": [], "search_queries": [], "requested_outputs": []})
    out = await make_nodes(d, None)["rewrite_query"]({"question": "Nguyên tắc?"})
    assert out["request_types"] == ["general"]
    assert out["request_classification_status"] == "uncertain"


async def test_known_polarity_failure_is_still_blocked_under_shared_profiles():
    from tests.unit.test_cit_rate_repair import saved_internal_answer

    answer = saved_internal_answer()
    context = [
        {"label": label, "content": "\n".join(c["quote"] for c in answer["citations"] if c["label"] == label)}
        for label in ("C1", "C2")
    ]
    d = configured(["rate"])
    result = await make_nodes(d, None)["validate_answer"](
        {
            "question": "Thuế suất?",
            "answer": answer,
            "context_chunks": context,
            "request_types": ["rate"],
        }
    )
    assert result["failed_claims"] == [2] and result["citation_check"]["polarity_guard"]
    assert d.gateway.calls == []


async def test_retry_keeps_profiles_and_draft_but_checks_the_whole_new_answer():
    question = "Quy định này áp dụng không?"
    bad = AnswerResult(
        answer=REPLY + " Một kết luận sai [C1].", citations=[{"label": "C1", "quote": SOURCE}], confidence=0.9
    )
    good = AnswerResult(answer=REPLY, citations=[{"label": "C1", "quote": SOURCE}], confidence=0.9)
    d = configured(
        ["eligibility"],
        question=question,
        answer=[bad, good],
        verify=[
            SupportResult(checked_claims=[1, 2], unsupported_claims=[2]),
            SupportResult(checked_claims=[1]),
        ],
    )
    result = await run_tax_qa(request(question), d)
    assert result["status"] == "answered" and result["answer"] == REPLY
    answers = [c for c in d.gateway.calls if c["task"] == "answer"]
    checks = [c for c in d.gateway.calls if c["task"] == "verify"]
    assert len(answers) == len(checks) == 2
    assert bad.answer in answers[1]["user"]
    assert request_contract(["eligibility"]) in answers[1]["system"]
    assert good.answer in checks[1]["user"]


async def test_style_profile_does_not_weaken_checker_contract_or_fake_a_completeness_score():
    d = configured(["rate"], verify=SupportResult(checked_claims=[]))
    result = await run_tax_qa(request("Thuế suất bao nhiêu?"), d)
    assert result["status"] == "error" and result["error_code"] == "verification_unavailable"
    assert not result["citations"]


async def test_conversation_does_not_enter_request_planning_or_retrieval():
    d = configured()
    d.gateway.set("intent", IntentResult(intent="conversation", confidence=0.9))
    d.gateway.set("conversation", ConversationResult(route="reply", answer="Chào anh, anh cần hỗ trợ gì?"))
    result = await run_tax_qa(request("Chào bạn"), d)
    assert result["status"] != "error"
    assert [c["task"] for c in d.gateway.calls] == ["intent", "conversation"]
    assert d.retrieval.search_calls == []


async def test_user_guide_and_explicit_historical_profiles_remain_isolated():
    d = configured(["procedure"])
    trace = TraceContext()
    nodes = make_nodes(d, trace)
    state = {"question": "Cách tạo sản phẩm?", "source_type": "user_guide", "intent": "system_action"}
    await nodes["generate_with_citation"](state)
    assert next(e for e in trace.events if e.node_name == "generate_with_citation").prompt_version == "v7"
    assert "TỔ CHỨC PHẢN HỒI THEO YÊU CẦU" not in d.gateway.calls[-1]["system"]
    stable = replace(d, prompts=replace(current_prompt_versions(d.settings), answer="v7", rewrite="v6", support="v7"))
    out = await make_nodes(stable, None)["rewrite_query"]({"question": "Thuế suất?"})
    assert "request_types" not in out  # Explicit historical replay overrides the active flag.


def test_manual_review_preserves_saved_answer_exactly_and_cannot_claim_a_pass(tmp_path):
    answer = "Một phản hồi [C1].\nKhông tự diễn đạt lại để gọi là nguyên văn."
    path = tmp_path / "run.json"
    path.write_text(
        json.dumps(
            {"request": {"question": "Câu hỏi?"}, "response": {"answer": answer, "status": "answered", "citations": []}}
        ),
        encoding="utf-8",
    )
    review = prepare_review(path, ["rate"])
    assert review["answer_verbatim"] == answer
    assert review["status"] == "pending_manual_review"
    assert all(check["verdict"] is None for check in review["checks"])
    assert review["selection_source"] == "reviewer" and review["external_calls"] == 0
    with pytest.raises(ValueError, match="Unknown"):
        prepare_review(path, ["invented"])
