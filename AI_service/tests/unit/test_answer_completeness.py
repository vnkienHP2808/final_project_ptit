"""Verify explanation coverage without turning supported partial answers into invented advice."""

from dataclasses import replace

import pytest

from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.answer_requirements import explanation_queries
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes.verification import make_nodes
from app.modules.tax_qa.workflows.schemas import (
    AnswerResult,
    ExplanationRewriteResult,
    ExplanationSupportResult,
    IntentResult,
    SupportResult,
)
from tests.conftest import all_claims_supported
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved

SOURCE = "Căn cứ tính thuế là thu nhập tính thuế và thuế suất."
PARTIAL = "Mức thuế suất được xác định theo doanh thu năm trước [C1]."
COMPLETE = PARTIAL + " " + SOURCE + " [C1]."


class RecordingRetrieval(FakeRetrieval):
    async def hybrid_search(self, *args, additional_queries=None, **kwargs):
        self.additional_queries = additional_queries
        return await super().hybrid_search(*args, **kwargs)


def answer(text):
    return AnswerResult(answer=text, citations=[{"label": "C1", "quote": SOURCE}], confidence=0.9)


def verdict(user, status="covered", quote=SOURCE):
    return {
        **all_claims_supported(user),
        "answer_part_checks": [
            {"requirement": "rate_basis", "status": "covered"},
            {
                "requirement": "tax_base",
                "status": status,
                "label": "C1" if status == "missing" else None,
                "quote": quote if status == "missing" else "",
            },
        ],
    }


def scenario(answers, check):
    gateway = base_gateway(
        intent=IntentResult(intent="tax_question", tax_type="CIT", confidence=0.9),
        rewrite=ExplanationRewriteResult(
            query="thuế suất TNDN theo doanh thu năm trước", answer_requirements=["rate_basis", "tax_base"]
        ),
        answer=answers,
        verify=check,
    )
    retrieval = RecordingRetrieval([retrieved("a", 0.9, content=SOURCE)])
    workflow_deps = replace(deps(gateway, retrieval), prompts=PromptVersions(rewrite="v8", answer="v9", support="v9"))
    return gateway, retrieval, workflow_deps


async def test_incomplete_rate_explanation_retried_with_evidence_and_no_new_model_stage():
    checked = []

    def check(user):
        checked.append(user)
        return verdict(user, "missing" if len(checked) == 1 else "covered")

    gateway, retrieval, workflow_deps = scenario([answer(PARTIAL), answer(COMPLETE)], check)
    result = await run_tax_qa(
        request("Doanh nghiệp có doanh thu năm trước thì chọn thuế suất TNDN thế nào?"), workflow_deps
    )
    assert result["status"] == "answered" and SOURCE in result["answer"]
    assert result["citation_check"]["completeness_checked"]
    assert result["citation_check"]["missing_answer_parts"] == []
    assert not result["needs_expert"]
    assert retrieval.additional_queries == explanation_queries("CIT", ["rate_basis", "tax_base"])
    answer_calls = [c for c in gateway.calls if c["task"] == "answer"]
    assert len(answer_calls) == 2 and "tax_base" in answer_calls[1]["user"]
    assert SOURCE in answer_calls[1]["user"]
    assert set(c["task"] for c in gateway.calls) <= {"intent", "rewrite", "missing_info", "answer", "verify"}


@pytest.mark.parametrize("status,expected_answers", [("missing", 2), ("source_missing", 1)])
async def test_persistently_missing_or_unavailable_explanation_is_visible_without_discarding_verified_rate(
    status, expected_answers
):
    gateway, _, workflow_deps = scenario(answer(PARTIAL), lambda user: verdict(user, status))
    result = await run_tax_qa(
        request("Doanh nghiệp có doanh thu năm trước thì chọn thuế suất TNDN thế nào?"), workflow_deps
    )
    assert result["status"] == "answered" and result["answer"] == PARTIAL
    assert result["needs_expert"] and result["confidence"] < 0.6
    assert any("Phần giải thích còn thiếu" in c for c in result["caveats"])
    assert len([c for c in gateway.calls if c["task"] == "answer"]) == expected_answers
    field = "missing_answer_parts" if status == "missing" else "unavailable_answer_parts"
    assert result["citation_check"][field] == ["tax_base"]


@pytest.mark.parametrize(
    "checks",
    [
        [],
        [{"requirement": "tax_base", "status": "covered"}] * 2,
        [{"requirement": "tax_base", "status": "missing", "label": "C1", "quote": "Câu không có trong nguồn"}],
        [{"requirement": "tax_base", "status": "missing", "label": "C99", "quote": SOURCE}],
    ],
)
async def test_checker_cannot_pass_without_complete_assessment_and_real_evidence(checks):
    gateway = base_gateway(verify=ExplanationSupportResult(checked_claims=[1], answer_part_checks=checks))
    workflow_deps = replace(deps(gateway, FakeRetrieval([])), prompts=PromptVersions(support="v9"))
    nodes = make_nodes(workflow_deps, None)
    result = await nodes["verify_support"](
        {
            "question": "Thuế suất TNDN?",
            "answer_requirements": ["tax_base"],
            "answer": answer(PARTIAL).model_dump(),
            "context_chunks": [
                {
                    "label": "C1",
                    "content": SOURCE,
                    "document_number": "TEST",
                    "document_title": "Test",
                    "structure_path": "Điều 1",
                }
            ],
        }
    )
    assert result["validation_error"] and result["citation_check"]["support_error"]


async def test_legacy_verifier_does_not_require_new_coverage_schema():
    workflow_deps = replace(deps(base_gateway(), FakeRetrieval([])), prompts=PromptVersions(support="v7"))
    result = await make_nodes(workflow_deps, None)["verify_support"](
        {
            "question": "Thuế suất TNDN?",
            "answer_requirements": ["tax_base"],
            "answer": answer(PARTIAL).model_dump(),
            "context_chunks": [
                {
                    "label": "C1",
                    "content": SOURCE,
                    "document_number": "TEST",
                    "document_title": "Test",
                    "structure_path": "Điều 1",
                }
            ],
        }
    )
    assert result["validation_error"] is None
    assert "completeness_checked" not in result["citation_check"]


@pytest.mark.parametrize("extra_status", ["covered", "missing", "source_missing"])
async def test_extra_optional_assessment_does_not_reject_an_otherwise_verified_answer(extra_status):
    def check(user):
        result = verdict(user)
        result["answer_part_checks"].append(
            {
                "requirement": "missing_inputs",
                "status": extra_status,
                "label": "C99",
                "quote": "Not a source for a requested explanation",
            }
        )
        return result

    gateway, _, workflow_deps = scenario(answer(COMPLETE), check)
    result = await run_tax_qa(
        request("Doanh nghiệp có doanh thu năm trước thì chọn thuế suất TNDN thế nào?"), workflow_deps
    )
    assert result["status"] == "answered" and result["answer"] == COMPLETE
    assert not result["needs_expert"]
    assert result["citation_check"]["missing_answer_parts"] == []
    assert result["citation_check"]["unavailable_answer_parts"] == []
    assert result["citation_check"]["ignored_extra_answer_parts"] == ["missing_inputs"]
    assert len([call for call in gateway.calls if call["task"] == "answer"]) == 1


def test_basis_search_is_scoped_to_cit_explanations():
    assert not explanation_queries("VAT", ["tax_base"])
    assert not explanation_queries("CIT", [])
    assert not explanation_queries("CIT", ["rate_basis"])


@pytest.mark.parametrize("variant", ["unique", "duplicate", "ambiguous", "fake_quote"])
async def test_document_path_reference_requires_real_unique_evidence_and_keeps_conflict(variant):
    policy = "Chính sách mới chỉ áp dụng khi đáp ứng điều kiện riêng trong nguồn này."
    context = [
        {
            "label": "C1",
            "document_number": "BASE",
            "document_title": "Base",
            "structure_path": "Điều 1",
            "content": SOURCE,
        },
        {
            "label": "C2",
            "document_number": "POLICY",
            "document_title": "Policy",
            "structure_path": "Điều 2",
            "content": policy,
        },
    ]
    if variant in {"duplicate", "ambiguous"}:
        context.append(
            {**context[1], "label": "C3", "content": policy + (" Nội dung khác." if variant == "ambiguous" else "")}
        )
    verdict = SupportResult(
        checked_claims=[1],
        unsupported_claims=[1],
        source_conflicts=[
            {
                "claim_id": 1,
                "label": "POLICY — Điều 2",
                "quote": policy if variant != "fake_quote" else "Một câu hoàn toàn không có trong nguồn.",
                "reason": "Kết luận cần xử lý điều kiện của chính sách.",
            }
        ],
    )
    gateway = base_gateway(verify=verdict)
    result = await make_nodes(deps(gateway, FakeRetrieval([])), None)["verify_support"](
        {
            "question": "Áp dụng quy định thế nào?",
            "answer": answer(PARTIAL).model_dump(),
            "context_chunks": context,
        }
    )
    assert result["validation_error"]
    if variant in {"ambiguous", "fake_quote"}:
        assert result["citation_check"]["support_error"]
    else:
        assert result["citation_check"]["source_conflicts"] == 1
        assert not result["citation_check"].get("support_error")
        assert "[C2]" not in result["validation_error"] or "nguồn mâu thuẫn" in result["validation_error"]
        assert "C2" in result["validation_error"]
