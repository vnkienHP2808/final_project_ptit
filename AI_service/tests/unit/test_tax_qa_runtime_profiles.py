"""Keep the known-working Q&A profile isolated from optional explanation experiments."""

import json
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from app.config import Settings
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import current_prompt_versions, make_nodes
from app.modules.tax_qa.workflows.nodes.decision import make_nodes as decision_nodes
from app.modules.tax_qa.workflows.schemas import (
    AnswerResult,
    ExplanationRewriteResult,
    ExplanationSupportResult,
    GoalAwareRewriteResult,
    IntentResult,
    ReferencedRewriteResult,
    RequestAwareRewriteResult,
    RewriteResult,
    SupportResult,
)
from app.shared.tracing import TraceContext
from tests.eval.manifest import replay_manifest, require_same_manifest
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved


def test_default_profile_matches_the_successful_saved_chat_and_dataclass_defaults():
    saved = Path(__file__).resolve().parents[2] / "tests/fixtures/regression/cit_rate_single_retry.json"
    record = json.loads(saved.read_text(encoding="utf-8"))
    assert record["response"]["status"] == "answered"
    prompts = {t["node"]: t["prompt"] for t in record["traces"]}
    versions = current_prompt_versions(Settings(_env_file=None))
    assert versions.rewrite == prompts["rewrite_query"]
    assert versions.answer == prompts["generate_with_citation"]
    assert versions.support == prompts["verify_citation_support"]
    # intent v5 by default since 12/12 (TAX_QA_PROMPTS_WITHOUT_TEST_EXAMPLES, Báo cáo 9.123); off gives the dataclass
    assert versions == replace(PromptVersions(), intent="v5")
    off = Settings(_env_file=None, tax_qa_prompts_without_test_examples=False)
    assert current_prompt_versions(off) == PromptVersions()


def test_experiment_is_explicit_and_not_added_to_stable_model_schemas():
    stable = current_prompt_versions(Settings(_env_file=None))
    experimental = current_prompt_versions(Settings(_env_file=None, tax_qa_explanation_enabled=True))
    changed = {k for k, value in asdict(stable).items() if value != asdict(experimental)[k]}
    assert changed == {"answer", "rewrite", "support"}
    assert (experimental.rewrite, experimental.answer, experimental.support) == ("v14", "v14", "v13")
    assert "request_types" not in RewriteResult.model_json_schema()["properties"]
    assert "request_types" in RequestAwareRewriteResult.model_json_schema()["properties"]
    assert "requested_outputs" in GoalAwareRewriteResult.model_json_schema()["properties"]
    assert "request_types" not in GoalAwareRewriteResult.model_json_schema()["properties"]
    assert "requested_outputs" in ReferencedRewriteResult.model_json_schema()["required"]
    assert "answer_requirements" not in RewriteResult.model_json_schema()["properties"]
    assert "answer_part_checks" not in SupportResult.model_json_schema()["properties"]
    assert "answer_requirements" in ExplanationRewriteResult.model_json_schema()["properties"]
    assert "answer_part_checks" in ExplanationSupportResult.model_json_schema()["properties"]


async def test_default_cit_answer_uses_stable_schema_without_explanation_gate():
    source = "Thuế suất áp dụng được xác định theo doanh thu của kỳ tính thuế trước liền kề."
    gateway = base_gateway(
        intent=IntentResult(intent="tax_question", tax_type="CIT", confidence=0.9),
        rewrite=RewriteResult(query="thuế suất TNDN theo doanh thu"),
        answer=AnswerResult(answer=source + " [C1].", citations=[{"label": "C1", "quote": source}], confidence=0.9),
    )
    retrieval = FakeRetrieval([retrieved("rate", 0.9, content=source)])
    result = await run_tax_qa(request("Doanh nghiệp áp dụng thuế suất TNDN thế nào?"), deps(gateway, retrieval))
    assert result["status"] == "answered" and result["confidence"] == 0.9
    assert "completeness_checked" not in result["citation_check"]
    assert next(c for c in gateway.calls if c["task"] == "rewrite")["schema"] == "RewriteResult"
    assert next(c for c in gateway.calls if c["task"] == "verify")["schema"] == "SupportResult"
    assert len([c for c in gateway.calls if c["task"] == "answer"]) == 1


async def test_flag_is_snapshotted_per_workflow_without_changing_other_workflows():
    gateway = base_gateway()
    workflow_deps = deps(gateway, FakeRetrieval([]))
    stable_trace, extended_trace = TraceContext(), TraceContext()
    stable_nodes = make_nodes(workflow_deps, stable_trace)
    experimental_nodes = make_nodes(
        replace(workflow_deps, settings=workflow_deps.settings.model_copy(update={"tax_qa_explanation_enabled": True})),
        extended_trace,
    )
    state = {"question": "Thuế TNDN?", "tax_type": "CIT", "context_chunks": []}
    await stable_nodes["generate_with_citation"](state)
    await experimental_nodes["generate_with_citation"](state)
    assert stable_trace.events[0].prompt_version == "v7"
    assert next(e for e in extended_trace.events if e.node_name == "generate_with_citation").prompt_version == "v14"
    assert [c["schema"] for c in gateway.calls] == ["AnswerResult", "AnswerResult"]


def test_evaluation_manifest_cannot_mix_stable_and_experimental_settings(tmp_path):
    frozen = tmp_path / "frozen.json"
    frozen.write_text('{"questions":{}}', encoding="utf-8")
    baseline = Settings(_env_file=None)
    experimental = baseline.model_copy(update={"tax_qa_explanation_enabled": True})
    stable_manifest = replay_manifest(["test/model"], ["v7"], "dev", frozen, baseline)
    extended_manifest = replay_manifest(["test/model"], ["v12"], "dev", frozen, experimental)
    assert not stable_manifest["settings"]["tax_qa_explanation_enabled"]
    assert extended_manifest["runtime_prompt_versions"]["support"] == "v13"
    assert extended_manifest["runtime_prompt_versions"]["rewrite"] == "v14"
    with pytest.raises(ValueError, match="snapshot"):
        require_same_manifest({"manifest": stable_manifest, "outcomes": [{}]}, extended_manifest)


async def test_malformed_checker_output_is_reported_as_technical_error_not_missing_rag_data():
    state = {
        "question": "Thuế suất TNDN?",
        "answer": {"answer": "Unverified draft", "insufficient_context": True, "force_expert": True},
        "citation_check": {"quotes_checked": 3, "quotes_failed": 0, "support_contract_error": "invalid source label"},
    }
    result = await decision_nodes(deps(base_gateway(), FakeRetrieval([])), None)["escalation_check"](state)
    response = result["response"]
    assert response["status"] == "error" and response["error_code"] == "verification_unavailable"
    assert not response["citations"] and not response["needs_expert"]
    assert "thiếu" not in response["answer"] and "Unverified draft" not in response["answer"]
