"""Evidence bindings and verifier failures, using no provider calls."""

import json

import httpx
import pytest
import respx
from pydantic import ValidationError

from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.citations import check_quotes, split_claims
from app.modules.tax_qa.domain.query import focused_request
from app.modules.tax_qa.domain.request_profiles import select_referenced_outputs
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes.verification import make_nodes
from app.modules.tax_qa.workflows.statement_answer import (
    StatementAnswerResult,
    render_statement_answer,
    retain_statement_evidence,
    statement_evidence_cards,
)
from app.modules.tax_qa.workflows.support_contract import StatementSupportResult, statement_support_schema
from app.shared.errors import LLMUnavailableError
from tests.conftest import TEST_BASE_URL, chat_completion_json
from tests.eval.request_routing import measure_case
from tests.unit.test_request_profiles import configured
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps

SOURCE = "Mức thuế suất là 17% cho doanh nghiệp thuộc nhóm này. Một số trường hợp ưu đãi cũng áp dụng 17%."
CONTEXT = [{"label": "C1", "content": SOURCE, "document_number": "TEST", "structure_path": "Điều 10",
            "document_title": "Luật thử nghiệm"}]


def statement(text, index=1):
    return {"text": text, "evidence": [{"label": "C1", "quote_index": index}]}


def answer():
    result = StatementAnswerResult.model_validate({
        "statements": [statement("Nhóm này áp dụng thuế suất 17%."),
                       statement("Một số trường hợp ưu đãi cũng là 17%.", 2)],
        "caveats": [statement("Mọi đối tượng ưu đãi đều không áp dụng mức 17%.", 1)], "confidence": 0.9,
    })
    return render_statement_answer(result, CONTEXT)


def verdict():
    return {"checked_claims": [1, 2], "unsupported_claims": [], "unsupported": [],
            "unsupported_caveats": [1], "source_conflicts": [], "unresolved_conditions": [],
            "omitted_conditions": [],
            "claim_evidence": [{"item_id": 1, "supported": True, "citation_indices": [1]},
                               {"item_id": 2, "supported": True, "citation_indices": [2]}],
            "caveat_evidence": [{"item_id": 1, "supported": False, "citation_indices": []}]}


def state():
    return {"question": "Thuế suất là bao nhiêu?", "intent": "tax_question", "answer": answer(),
            "context_chunks": CONTEXT}


def test_render_preserves_individual_bindings_and_exact_quotes():
    rendered = answer()
    assert len(split_claims(rendered["answer"])) == 2
    assert all("[C1]" in part for part in split_claims(rendered["answer"]))
    assert rendered["evidence_bindings"] == {"claims": [[1], [2]], "caveats": [[1]]}
    assert check_quotes(rendered["citations"], CONTEXT).ok


async def test_invalid_quote_selection_is_rejected_before_checker():
    raw = StatementAnswerResult.model_validate({"statements": [statement("Một quy định.", 99)], "confidence": 0.9})
    d = deps(base_gateway(), FakeRetrieval([]))
    out = await make_nodes(d, None)["validate_answer"]({
        "intent": "tax_question", "answer": render_statement_answer(raw, CONTEXT), "context_chunks": CONTEXT,
    })
    assert out["validation_error"] is not None
    assert d.gateway.calls == []


def test_checker_provider_schema_is_strict_and_requires_all_fields():
    schema = response_format_for(StatementSupportResult)["json_schema"]
    assert schema["strict"] is True
    for item in [schema["schema"], *schema["schema"]["$defs"].values()]:
        if item.get("type") == "object":
            assert item["additionalProperties"] is False
            assert set(item["required"]) == set(item["properties"])


def test_formula_answer_cannot_ask_for_unspecified_details():
    with pytest.raises(ValidationError, match="specific decisive"):
        StatementAnswerResult.model_validate({"statements": [statement("Công thức có căn cứ.")],
                                             "confidence": 0.8, "needs_clarification": True,
                                             "missing_field": "details"})


@respx.mock
async def test_checker_claim_text_in_label_is_repaired_at_provider_boundary(gateway):
    bad, good = verdict(), verdict()
    bad["unsupported"] = [{"label": "A whole claim [C1]", "reason": "Unsupported"}]
    route = respx.post(TEST_BASE_URL + "/chat/completions").mock(side_effect=[
        httpx.Response(200, json=chat_completion_json(json.dumps(bad))),
        httpx.Response(200, json=chat_completion_json(json.dumps(good))),
    ])
    schema = statement_support_schema(((1,), (2,)), ((1,),), ("C1",))
    result = await gateway.structured_completion("verify", "Check", "Same answer", schema)
    assert not result.unsupported and route.call_count == 2


@respx.mock
async def test_unbound_checker_evidence_repairs_checker_output_without_regenerating_answer(gateway):
    bad, good = verdict(), verdict()
    bad["claim_evidence"][0]["citation_indices"] = [1, 2]
    route = respx.post(TEST_BASE_URL + "/chat/completions").mock(side_effect=[
        httpx.Response(200, json=chat_completion_json(json.dumps(bad))),
        httpx.Response(200, json=chat_completion_json(json.dumps(good))),
    ])
    schema = statement_support_schema(((1,), (2,)), ((1,),))
    result = await gateway.structured_completion("verify", "Check statements", "The same answer", schema)
    assert result.claim_evidence[0].citation_indices == [1] and route.call_count == 2
    requests = [json.loads(call.request.content) for call in route.calls]
    assert requests[0]["messages"][1] == requests[1]["messages"][1]


@pytest.mark.parametrize("bad", [{"text": "Thiếu nguồn.", "evidence": []},
                                  statement("Tự gắn nhãn [C1].")])
def test_invalid_statements_are_rejected(bad):
    with pytest.raises(ValidationError):
        StatementAnswerResult.model_validate({"statements": [bad], "confidence": 0.9})


def test_grouped_sentences_are_checked_individually_under_explicit_model_binding():
    raw = StatementAnswerResult.model_validate({"statements": [statement("Câu đầu. Câu sau.")], "confidence": 0.9})
    rendered = render_statement_answer(raw, CONTEXT)
    assert split_claims(rendered["answer"]) == ["Câu đầu. [C1]", "Câu sau. [C1]"]
    assert rendered["evidence_bindings"]["claims"] == [[1], [1]]


def test_checker_cards_only_include_evidence_assigned_to_that_item():
    cards = statement_evidence_cards(answer())
    assert [c["citation_index"] for c in cards[0]["selected_quotes"]] == [1]
    assert [c["citation_index"] for c in cards[1]["selected_quotes"]] == [2]
    assert cards[0]["selected_quotes"][0]["quote"] != cards[1]["selected_quotes"][0]["quote"]


def test_pruned_claim_ids_and_citations_are_remapped_together():
    original = answer()
    retained = retain_statement_evidence(original, [2], [])
    assert retained["answer"] == split_claims(original["answer"])[1]
    assert retained["evidence_bindings"] == {"claims": [[1]], "caveats": []}
    assert retained["citations"] == [original["citations"][1]]
    assert original["evidence_bindings"]["claims"] == [[1], [2]]


async def test_retry_exhaustion_keeps_evidence_of_only_retained_claims():
    d = deps(base_gateway(), FakeRetrieval([]))
    d.prompts = PromptVersions(support="v14")
    out = await make_nodes(d, None)["low_confidence"]({
        **state(), "failed_claims": [1], "failed_labels": [], "retry_count": 1,
    })
    assert out["answer"]["evidence_bindings"]["claims"] == [[1]]
    # Caveat 1 still has its own original quote, now index 2.
    assert out["answer"]["evidence_bindings"]["caveats"] == [[2]]
    assert len(split_claims(out["answer"]["answer"])) == 1


def test_checker_cannot_call_a_claim_supported_while_reporting_a_decisive_condition():
    raw = verdict()
    raw["omitted_conditions"] = [{"claim_id": 1, "label": "C1", "quote": "A real decisive condition in this source.",
                                  "reason": "The conclusion changes."}]
    with pytest.raises(ValidationError, match="must be unsupported"):
        statement_support_schema(((1,), (2,)), ((1,),)).model_validate(raw)


async def test_unsupported_caveat_is_removed_even_if_main_claims_pass():
    d = deps(base_gateway(verify=verdict()), FakeRetrieval([]))
    d.prompts = PromptVersions(support="v14")
    out = await make_nodes(d, None)["verify_support"](state())
    assert out["validation_error"] is None
    assert out["answer"]["caveats"] == [] and out["caveats_removed"]
    assert out["answer"]["evidence_bindings"]["caveats"] == []
    assert out["citation_check"]["claims_checked"] == 2
    assert len(d.gateway.calls) == 1


async def test_unavailable_checker_does_not_allow_a_verified_answer():
    def unavailable(_):
        raise LLMUnavailableError("offline")

    d = deps(base_gateway(verify=unavailable), FakeRetrieval([]))
    d.prompts = PromptVersions(support="v14")
    out = await make_nodes(d, None)["verify_support"](state())
    assert out["validation_error"] is not None
    assert out["conditional_retry_pending"] and out["failed_claims"] == [1, 2]


async def test_opt_in_graph_renders_and_checks_the_same_text():
    raw_answer = {"statements": [statement("Đây là một nguyên tắc được trình bày trong văn bản nguồn tổng hợp.")],
                  "caveats": [], "confidence": 0.9}
    raw_verdict = {"checked_claims": [1], "unsupported_claims": [], "unsupported": [],
                   "unsupported_caveats": [], "source_conflicts": [], "unresolved_conditions": [],
                   "omitted_conditions": [],
                   "claim_evidence": [{"item_id": 1, "supported": True, "citation_indices": [1]}],
                   "caveat_evidence": []}
    d = configured(["general"], answer=raw_answer, verify=raw_verdict)
    d.settings = d.settings.model_copy(update={"tax_qa_statement_grounding_enabled": True})
    result = await run_tax_qa({"session_id": "test", "question": "Nguyên tắc này là gì?",
                               "company_context": {}, "history": []}, d)
    assert result["status"] == "answered"
    assert result["answer"].endswith("[C1]")
    assert [call["schema"] for call in d.gateway.calls] == [
        "IntentResult", "ReferencedRewriteResult", "StatementAnswerResult", "BoundStatementSupport1_0"
    ]
    assert result["answer"] in d.gateway.calls[-1]["user"]
    assert "evidence_bindings" not in result


@pytest.mark.parametrize("mutation", ["missing", "unbound", "empty", "contradictory", "missing_caveat", "duplicate"])
async def test_invalid_verdict_never_becomes_a_pass(mutation):
    raw = verdict()
    if mutation == "missing":
        raw["claim_evidence"].pop()
    elif mutation == "unbound":
        raw["claim_evidence"][0]["citation_indices"] = [2]
    elif mutation == "empty":
        raw["claim_evidence"][0]["citation_indices"] = []
    elif mutation == "contradictory":
        raw["unsupported_claims"] = [1]
    elif mutation == "missing_caveat":
        raw["caveat_evidence"] = []
    else:
        raw["claim_evidence"][1]["item_id"] = 1
    d = deps(base_gateway(verify=StatementSupportResult.model_validate(raw)), FakeRetrieval([]))
    d.prompts = PromptVersions(support="v14")
    out = await make_nodes(d, None)["verify_support"](state())
    assert out["validation_error"] is not None
    assert out["citation_check"]["support_contract_error"]


def test_explanation_survives_mixed_classification_and_source_keeps_parent_context():
    question = "Quỹ khoa học và công nghệ là gì và cần giấy tờ nào?"
    sources = focused_request({"question": question}, segment=True)["sources"]
    assert all(item["parent_text"] == question for item in sources)
    selected = select_referenced_outputs([{"kind": "explanation", "source_id": 1},
                                          {"kind": "documents", "source_id": len(sources)}], sources)
    assert selected["request_types"] == ["general", "procedure"]
    assert all(item["evidence"] == question for item in selected["requested_outputs"])


def test_document_effectivity_and_obligation_deadline_remain_distinct():
    sources = [{"source_id": 1, "text": "Ngày hiệu lực?"}, {"source_id": 2, "text": "Hạn nộp?"}]
    selected = select_referenced_outputs([{"kind": "document_effectivity", "source_id": 1},
                                          {"kind": "deadline", "source_id": 2}], sources)
    assert selected["request_types"] == ["general", "procedure"]
    assert [item["kind"] for item in selected["requested_outputs"]] == ["document_effectivity", "deadline"]


async def test_v15_evaluation_does_not_count_invalid_reference_fallback_as_a_correct_general_label():
    d = configured()
    d.gateway.set("rewrite", {"query": "Thông tin về văn bản?", "keywords": [], "search_queries": [],
                              "requested_outputs": [{"kind": "document_effectivity", "source_id": 999}]})
    result = await measure_case({"id": "invalid", "question": "Thông tin về văn bản?",
                                 "expected_types": ["general"]}, d.gateway, d.settings, version="v15")
    assert result["actual_types"] == ["general"]
    assert result["classification_valid"] is False and result["matches_expected"] is False
