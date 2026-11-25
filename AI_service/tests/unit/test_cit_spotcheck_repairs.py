"""Regressions for corrupted inputs, leaked source indexes and checker identity."""

import json
from pathlib import Path

import httpx
import pytest
import respx
from pydantic import ValidationError

from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.domain.citations import check_quotes, resolve_quote_selections, split_claims
from app.modules.tax_qa.workflows.support_contract import support_schema
from tests.conftest import TEST_BASE_URL, chat_completion_json
from tests.eval.chat_spotcheck import prepare_cases, run_cases, validate_question


def verdict(ids):
    return {"checked_claims": ids, "unsupported_claims": [], "unsupported": [], "unsupported_caveats": [],
            "source_conflicts": [], "unresolved_conditions": [], "omitted_conditions": []}


def test_real_utf8_questions_survive_transport_and_expected_answers_are_not_sent():
    path = Path(__file__).resolve().parents[1] / "eval/cit_2025_spotcheck.json"
    cases = prepare_cases(path, ["cit25_sci_fund_cap"], "2026-10-27")
    question = cases[0]["request"]["question"]
    assert "thu nhập tính thuế" in question and "20%" not in question
    assert "expected_points" not in cases[0]["request"]
    assert json.loads(json.dumps(cases[0]["request"], ensure_ascii=False).encode("utf-8"))["question"] == question


@pytest.mark.parametrize("question", ["Theo Lu?t Thu? TNDN", "Doanh nghi?p ???c tr?ch", "Lỗi \ufffd dữ liệu"])
def test_corrupted_input_is_rejected_before_any_api_call(question):
    with pytest.raises(ValueError, match="encoding"):
        validate_question(question)


def test_ordinary_punctuation_is_allowed():
    validate_question("Tỷ lệ tối đa là bao nhiêu? Có khác không??")


def test_response_is_saved_before_broken_stdout_and_post_is_not_repeated(tmp_path, monkeypatch):
    posts = []
    def respond(request):
        posts.append(request)
        return httpx.Response(200, json={"status": "answered", "answer": "Trích lập Quỹ"})
    def broken_print(*args, **kwargs):
        raise UnicodeEncodeError("ascii", "ế", 0, 1, "display encoding")
    monkeypatch.setattr("builtins.print", broken_print)
    report = {"results": []}
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        run_cases([{"id": "case", "request": {"session_id": "s", "question": "Quỹ được trích bao nhiêu?"}}],
                  client, "test-token", report, tmp_path / "result.json")
    assert len(posts) == 1
    saved = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert saved["results"][0]["response"]["answer"] == "Trích lập Quỹ"


def test_internal_q_reference_does_not_become_a_phantom_claim():
    source = "Doanh nghiệp được trích theo mức tối đa luật định."
    raw = {"answer": source + " [C1][Q1]", "citations": [{"label": "C1", "quote_index": 1}],
           "caveats": ["Cần đáp ứng điều kiện [C1][Q1]."]}
    contexts = [{"label": "C1", "content": source}]
    resolved = resolve_quote_selections(raw, contexts)
    assert len(split_claims(resolved["answer"])) == 1
    assert resolved["answer"] == source + " [C1]"
    assert resolved["caveats"] == ["Cần đáp ứng điều kiện [C1]."]
    assert raw["answer"].endswith("[Q1]")
    assert check_quotes(resolved["citations"], contexts).ok


def test_unknown_source_label_is_still_rejected_after_q_normalization():
    resolved = resolve_quote_selections({"answer": "Unsupported [C99][Q1].", "citations": [
        {"label": "C99", "quote_index": 1}]}, [{"label": "C1", "content": "A real source with enough text."}])
    assert "[C99]" in resolved["answer"]
    assert not check_quotes(resolved["citations"], []).ok


def test_ordered_list_markers_do_not_count_as_legal_claims():
    assert split_claims("1. First provision [C1].\n2. Second provision [C2].") == [
        "First provision [C1].", "Second provision [C2]."]
    assert split_claims("17.") == ["17."]


@pytest.mark.parametrize("ids", [[], [1], [1, 1], [1, 3], [1, 2, 3]])
def test_checker_cannot_skip_duplicate_or_invent_claim_ids(ids):
    with pytest.raises(ValidationError):
        support_schema(2).model_validate(verdict(ids))


def test_omission_requires_claim_source_and_reason_and_normalizes_without_losing_failures():
    raw = verdict([1, 2])
    raw["omitted_conditions"] = [{"claim_id": 2, "label": "C2", "quote": "Chỉ áp dụng nếu điều kiện này được đáp ứng.",
                                  "reason": "The unconditional conclusion would change under this condition."}]
    parsed = support_schema(2).model_validate(raw).to_workflow_result()
    assert parsed.omitted_exceptions == [raw["omitted_conditions"][0]["quote"]]
    assert parsed.omission_checks[0].claim_id == 2
    raw["omitted_conditions"][0]["claim_id"] = 3
    with pytest.raises(ValidationError):
        support_schema(2).model_validate(raw)


def test_new_checker_schema_is_strict_and_has_no_implicit_defaults():
    provider = response_format_for(support_schema(2))["json_schema"]
    assert provider["strict"] is True
    for item in [provider["schema"], *provider["schema"]["$defs"].values()]:
        if item.get("type") == "object":
            assert item["additionalProperties"] is False
            assert set(item["required"]) == set(item["properties"])


@respx.mock
async def test_bad_checker_coverage_repairs_same_check_once_without_answer_call(gateway):
    route = respx.post(TEST_BASE_URL + "/chat/completions").mock(side_effect=[
        httpx.Response(200, json=chat_completion_json(json.dumps(verdict([1])))),
        httpx.Response(200, json=chat_completion_json(json.dumps(verdict([1, 2])))),
    ])
    result = await gateway.structured_completion("verify", "Verify supplied claims", "1. First\n2. Second",
                                               support_schema(2))
    assert result.checked_claims == [1, 2] and route.call_count == 2
    requests = [json.loads(call.request.content) for call in route.calls]
    assert requests[0]["messages"][1] == requests[1]["messages"][1]


async def test_checker_context_does_not_repeat_full_passage_per_selected_quote():
    from app.modules.tax_qa.application.ports import PromptVersions
    from app.modules.tax_qa.workflows.nodes.verification import make_nodes
    from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps

    d = deps(base_gateway(), FakeRetrieval([]))
    d.prompts = PromptVersions(support="v13")
    sentences = ["First supported provision.", "Second supported provision."]
    source = " ".join([*sentences, "Unique supplementary context."])
    state = {"question": "What is the rule?", "answer": {
        "answer": "The rule applies [C1].", "citations": [{"label": "C1", "quote": q} for q in sentences],
        "caveats": [], "confidence": 0.9}, "context_chunks": [{
        "label": "C1", "content": source, "document_number": "TEST", "structure_path": "Article 1",
        "document_title": "Test source"}]}
    result = await make_nodes(d, None)["verify_support"](state)
    assert result["validation_error"] is None
    prompt = d.gateway.calls[0]["user"]
    assert prompt.count("Unique supplementary context.") == 1
    assert all(f"Quote đã chọn: {q}" in prompt for q in sentences)


async def test_grounded_omission_with_wrong_quote_is_not_silently_accepted_or_ignored():
    from app.modules.tax_qa.application.ports import PromptVersions
    from app.modules.tax_qa.workflows.nodes.verification import make_nodes
    from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps

    raw = verdict([1])
    raw["omitted_conditions"] = [{"claim_id": 1, "label": "C1", "quote": "Invented condition absent from source.",
                                  "reason": "This condition would change the claim."}]
    d = deps(base_gateway(verify=support_schema(1).model_validate(raw)), FakeRetrieval([]))
    d.prompts = PromptVersions(support="v13")
    state = {"question": "What is the rule?", "answer": {
        "answer": "The rule applies [C1].", "citations": [{"label": "C1", "quote": "The rule applies here."}],
        "caveats": []}, "context_chunks": [{"label": "C1", "content": "The rule applies here.",
        "document_number": "TEST", "structure_path": "Article 1", "document_title": "Test"}]}
    result = await make_nodes(d, None)["verify_support"](state)
    assert result["citation_check"]["support_contract_error"]
    assert result["validation_error"] is not None
