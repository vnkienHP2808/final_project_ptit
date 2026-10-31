"""Offline regressions from the saved real failure; fake gateways test wiring only."""

import json
from pathlib import Path

import pytest

from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.citations import check_quotes, split_claims
from app.modules.tax_qa.domain.polarity import polarity_risks, revenue_focuses
from app.modules.tax_qa.workflows.cit_rate_answer import (
    CITRateAnswerResult,
    is_cit_rate_question,
    render_cit_rate,
    section_coverage,
)
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes.generation import make_nodes as generation_nodes
from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
from app.modules.tax_qa.workflows.schemas import IntentResult, RewriteResult
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved

SAVED = Path(__file__).resolve().parents[2] / "docs/verification/CIT_EXPLANATION_V10_LIVE_20261026_193951.json"
RECORD = json.loads(SAVED.read_text(encoding="utf-8"))
REVENUE_QUOTE = RECORD["response"]["citations"][-1]["quote"]


def context():
    return [
        {
            "label": "C2",
            "content": REVENUE_QUOTE,
            "document_number": "19/VBHN-BTC",
            "document_title": "Saved source",
            "structure_path": "Điều 11",
        }
    ]


def revenue_answer(text):
    return {"answer": text + " [C2]", "citations": [{"label": "C2", "quote": REVENUE_QUOTE}], "confidence": 0.98}


def saved_internal_answer():
    # Public responses strip inline labels. Restore C2 on the final sentence,
    # using its saved source citation; do not change any words of the response.
    return {**RECORD["response"], "answer": RECORD["response"]["answer"].rstrip(".") + " [C2]."}


def test_saved_real_false_positive_now_fails_locally_despite_real_quotes_and_passing_models():
    answer = saved_internal_answer()
    assert RECORD["response"]["citation_check"]["claims_failed"] == 0
    risks = polarity_risks(answer, context())
    assert {r.term for r in risks} == {"doanh thu từ hoạt động tài chính", "thu nhập khác"}
    assert {r.item_id for r in risks} == {2}


@pytest.mark.parametrize(
    "text",
    [
        REVENUE_QUOTE,
        "Doanh thu không bao gồm các khoản giảm trừ doanh thu, "
        "nhưng bao gồm doanh thu từ hoạt động tài chính và thu nhập khác.",
        "Doanh thu không bao gồm các khoản giảm trừ doanh thu; "
        "doanh thu từ hoạt động tài chính và thu nhập khác được tính.",
        "Doanh thu gồm doanh thu từ hoạt động tài chính và thu nhập khác.",
        "Doanh thu không bao gồm các khoản giảm trừ doanh thu.",
    ],
)
def test_correct_inclusion_and_bounded_exclusion_are_not_blocked(text):
    assert polarity_risks(revenue_answer(text), context()) == []


@pytest.mark.parametrize("term", ["doanh thu từ hoạt động tài chính", "thu nhập khác"])
def test_each_wrong_component_is_detected_independently(term):
    risks = polarity_risks(revenue_answer(f"Doanh thu không bao gồm {term}."), context())
    assert [r.term for r in risks] == [term]


def test_guard_requires_a_real_cited_quote_attached_to_this_claim():
    answer = revenue_answer("Doanh thu không bao gồm thu nhập khác.")
    assert not polarity_risks(answer, [])
    assert not polarity_risks({**answer, "answer": answer["answer"].replace("[C2]", "[C9]")}, context())
    assert not polarity_risks(answer, [{**context()[0], "content": "Nguồn không chứa câu được trích."}])


async def test_saved_failure_is_blocked_before_any_checker_call():
    gateway = base_gateway()
    nodes = verification_nodes(deps(gateway, FakeRetrieval([])), None)
    state = {
        "question": RECORD["request"]["question"],
        "answer": saved_internal_answer(),
        "context_chunks": context(),
        "intent": "tax_question",
    }
    # Include all quoted source sentences so quote validation itself passes.
    state["context_chunks"] = [
        {"label": label, "content": "\n".join(c["quote"] for c in state["answer"]["citations"] if c["label"] == label)}
        for label in ("C1", "C2")
    ]
    result = await nodes["validate_answer"](state)
    assert "Sai phạm vi phủ định" in result["validation_error"]
    assert result["failed_claims"] == [2]
    assert result["citation_check"]["quotes_failed"] == 0
    assert gateway.calls == []
    # Neither the pruning path nor a later passing model may bypass this gate.
    final = await nodes["verify_kept"](state)
    assert final["answer"]["insufficient_context"]
    assert gateway.calls == []


def structured_result(**updates):
    def statement(text, quote):
        return {"text": text, "citations": [{"label": "C1", "quote": quote}]}

    data = {
        "conclusion": [statement("Mức áp dụng có điều kiện là 15%", "Thuế suất 15% áp dụng khi đáp ứng điều kiện.")],
        "rate_basis": [statement("Xét doanh thu năm trước", "Xét doanh thu năm trước.")],
        "eligibility": [statement("Có ngoại lệ với công ty liên kết", "Có ngoại lệ với công ty liên kết.")],
        "tax_base": [
            statement(
                "Căn cứ tính thuế là thu nhập tính thuế và thuế suất",
                "Căn cứ tính thuế là thu nhập tính thuế và thuế suất.",
            )
        ],
        "confidence": 0.9,
    }
    return CITRateAnswerResult.model_validate({**data, **updates})


def structured_context():
    return [
        {
            "label": "C1",
            "document_number": "TEST",
            "structure_path": "Điều 1",
            "content": "Thuế suất 15% áp dụng khi đáp ứng điều kiện.\nXét doanh thu năm trước.\n"
            "Có ngoại lệ với công ty liên kết.\nCăn cứ tính thuế là thu nhập tính thuế và thuế suất.",
        },
        *context(),
    ]


def test_renderer_preserves_four_parts_and_copies_definition_from_source_not_model_quote():
    result = structured_result(revenue_definition=[{"label": "C2", "quote_index": 1, "quote": "FAKE"}])
    answer = render_cit_rate(result, structured_context())
    assert REVENUE_QUOTE.rstrip(".") in answer["answer"] and "FAKE" not in answer["answer"]
    assert check_quotes(answer["citations"], structured_context()).ok
    assert len(split_claims(answer["answer"])) == 5
    assert section_coverage(answer)["missing_sections"] == []
    assert polarity_risks(answer, structured_context()) == []
    assert revenue_focuses(answer, structured_context()) == {3: ["doanh thu từ hoạt động tài chính", "thu nhập khác"]}


def test_invalid_definition_selection_cannot_become_an_unchecked_quote():
    answer = render_cit_rate(
        structured_result(revenue_definition=[{"label": "C2", "quote_index": 99}]), structured_context()
    )
    assert not check_quotes(answer["citations"], structured_context()).ok


def test_section_coverage_recomputes_after_pruning_and_does_not_claim_semantic_accuracy():
    answer = render_cit_rate(structured_result(), structured_context())
    answer["answer"] = "\n".join(answer["answer"].splitlines()[:-1])
    assert section_coverage(answer) == {"section_coverage_checked": True, "missing_sections": ["tax_base"]}


@pytest.mark.parametrize(
    "question,tax_type,wanted",
    [
        (RECORD["request"]["question"], None, True),
        ("Doanh thu 3 tỷ, thuế suất TNDN bao nhiêu?", "OTHER", True),
        ("Thuế suất TNDN và số tiền thuế phải nộp là bao nhiêu?", "CIT", False),
        ("Thuế suất GTGT?", "VAT", False),
        ("Chi phí nào được trừ?", "CIT", False),
    ],
)
def test_structured_route_is_limited_to_cit_rate_questions(question, tax_type, wanted):
    assert is_cit_rate_question({"question": question, "tax_type": tax_type}) is wanted


async def test_retry_contains_previous_draft_and_specific_error():
    gateway = base_gateway()
    previous = {"answer": "KEEP_THE_TAX_BASE [C1].", "citations": [], "caveats": []}
    await generation_nodes(deps(gateway, FakeRetrieval([])), None)["generate_with_citation"](
        {"question": "Thuế?", "answer": previous, "validation_error": "FIX_ONLY_EXCEPTION"}
    )
    prompt = gateway.calls[0]["user"]
    assert "KEEP_THE_TAX_BASE" in prompt and "FIX_ONLY_EXCEPTION" in prompt
    assert "không phải nguồn luật" in prompt


async def test_missing_explanation_does_not_remove_a_verified_answer_or_report_missing_corpus():
    model_result = structured_result(tax_base=[])
    gateway = base_gateway(
        intent=IntentResult(intent="tax_question", tax_type="CIT", confidence=0.9),
        rewrite=RewriteResult(query="Thuế suất TNDN?"),
        answer=[model_result, model_result],
    )
    source = structured_context()[0]["content"]
    d = deps(gateway, FakeRetrieval([retrieved("c", 0.9, content=source)]))
    d.settings = d.settings.model_copy(update={"tax_qa_explanation_enabled": True})
    d.prompts = PromptVersions(answer="v11")  # Historical replay, not the active shared profile.
    result = await run_tax_qa(request("Thuế suất TNDN?"), d)
    assert result["status"] == "answered" and "15%" in result["answer"]
    assert result["citation_check"]["missing_sections"] == ["tax_base"]
    assert any("chưa trình bày đủ" in c for c in result["caveats"])
    answer_calls = [c for c in gateway.calls if c["task"] == "answer"]
    assert len(answer_calls) == 2 and all(c["schema"] == "CITRateAnswerResult" for c in answer_calls)
    assert "cit_rate_sections" not in result  # Public API remains unchanged.


async def test_complete_structured_answer_needs_no_extra_generation_call():
    gateway = base_gateway(
        intent=IntentResult(intent="tax_question", tax_type="CIT", confidence=0.9),
        rewrite=RewriteResult(query="Thuế suất?"),
        answer=structured_result(),
    )
    d = deps(gateway, FakeRetrieval([retrieved("c", 0.9, content=structured_context()[0]["content"])]))
    d.settings = d.settings.model_copy(update={"tax_qa_explanation_enabled": True})
    d.prompts = PromptVersions(answer="v11")
    result = await run_tax_qa(request("Thuế suất TNDN?"), d)
    assert result["status"] == "answered"
    assert result["citation_check"]["missing_sections"] == []
    assert len([c for c in gateway.calls if c["task"] == "answer"]) == 1


async def test_original_cit_question_dispatches_structured_profile_even_without_classifier_tax_type():
    gateway = base_gateway(
        intent=IntentResult(intent="tax_question", tax_type=None, confidence=0.9),
        rewrite=RewriteResult(query="Thuế suất TNDN theo doanh thu?"),
        answer=structured_result(),
    )
    d = deps(gateway, FakeRetrieval([retrieved("c", 0.9, content=structured_context()[0]["content"])]))
    d.settings = d.settings.model_copy(update={"tax_qa_explanation_enabled": True})
    d.prompts = PromptVersions(answer="v11")
    trace = __import__("app.shared.tracing", fromlist=["TraceContext"]).TraceContext()
    result = await run_tax_qa(request(RECORD["request"]["question"]), d, trace)
    assert result["status"] == "answered"
    assert any(event.node_name == "cit_rate_section" for event in trace.events)
    assert next(event for event in trace.events if event.node_name == "generate_with_citation").prompt_version == "v11"


async def test_checker_receives_separate_revenue_component_instructions():
    gateway = base_gateway()
    answer = revenue_answer(REVENUE_QUOTE)
    await verification_nodes(deps(gateway, FakeRetrieval([])), None)["verify_support"](
        {"question": "Thuế suất?", "answer": answer, "context_chunks": context()}
    )
    prompt = gateway.calls[0]["user"]
    assert "Đối chiếu riêng thành phần «doanh thu từ hoạt động tài chính»" in prompt
    assert "Đối chiếu riêng thành phần «thu nhập khác»" in prompt


async def test_jev_component_failure_maps_back_to_parent_even_when_whole_claim_passes():
    from app.config import Settings
    from app.modules.tax_qa.application.jev_guard import JevGuard
    from tests.unit.test_jev_guard import FakeDecisions

    class ComponentFailure(FakeDecisions):
        async def ask(self, state, questions, trace, node_name):
            self.calls.append((state, questions, node_name))
            return {key: {"noul": 0.1 if key.endswith("_component_2") else 0.99} for key in questions}

    provider = ComponentFailure()
    guard = JevGuard(provider, Settings(_env_file=None))
    failed = await guard.jev_verify_citations(
        {"question": "Thuế suất?", "context_chunks": context()},
        {**revenue_answer(REVENUE_QUOTE), "cit_rate_draft": "INTERNAL_DUPLICATE"},
    )
    assert failed == {1}
    assert len(provider.calls) == 1
    assert set(provider.calls[0][1]) == {"claim_1", "claim_1_component_1", "claim_1_component_2"}
    assert "cit_rate_draft" not in provider.calls[0][0]["answer"]
