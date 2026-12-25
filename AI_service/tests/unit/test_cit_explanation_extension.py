"""The repaired extension appends sourced explanation without changing the core retrieval/guard."""

from dataclasses import replace
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.config import Settings
from app.modules.tax_qa.domain.answer_requirements import tax_basis_targets
from app.modules.tax_qa.retrieval import RetrievalService
from app.modules.tax_qa.workflows.nodes.retrieval import make_nodes
from app.shared.errors import IncompleteLegalContext, RetrievalError
from app.shared.tracing import TraceContext
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, retrieved


def source_pair():
    core = replace(retrieved("core", 0.9, path="Điều 10"), document_number="113/VBHN-VPQH", token_count=100)
    basis = replace(
        retrieved("basis", 0.0, path="Điều 6"),
        document_number="113/VBHN-VPQH",
        content="Căn cứ tính thuế là thu nhập tính thuế và thuế suất.",
        token_count=39,
        context_role="explanation",
    )
    return core, basis


def test_tax_multiplication_reads_definition_of_its_tax_base_not_just_rate():
    core, _ = source_pair()
    formula = replace(core, structure_path="Điều 11 > Khoản 1–2")
    assert tax_basis_targets([formula]) == {("113/VBHN-VPQH", "Điều 7")}
    assert tax_basis_targets([replace(formula, document_number="UNREVIEWED")]) == set()


@pytest.mark.parametrize("remaining", [0, 38, 39])
async def test_optional_basis_never_displaces_core_sources_or_changes_their_scores(remaining):
    core, basis = source_pair()
    repository = SimpleNamespace(
        explanation_passages=AsyncMock(return_value=[basis]), legal_companions=AsyncMock(return_value=[])
    )
    service = RetrievalService(repository, None, settings=Settings(_env_file=None))
    day = date(2026, 10, 26)
    result = await service.augment_tax_basis([core], day, max_tokens=100 + remaining)
    assert result[0] is core and result[0].score == 0.9
    assert [c.chunk_id for c in result] == (["core", "basis"] if remaining >= 39 else ["core"])
    repository.explanation_passages.assert_awaited_once_with({("113/VBHN-VPQH", "Điều 6")}, day)


@pytest.mark.parametrize("budget", [139, 159])
async def test_explanation_is_only_appended_with_its_complete_required_legal_context(budget):
    core, basis = source_pair()
    amendment = replace(basis, chunk_id="amendment", token_count=20, context_role="amendment")
    repository = SimpleNamespace(
        explanation_passages=AsyncMock(return_value=[basis]), legal_companions=AsyncMock(return_value=[amendment])
    )
    result = await RetrievalService(repository, None).augment_tax_basis([core], max_tokens=budget)
    assert [c.chunk_id for c in result] == (["core", "basis", "amendment"] if budget == 159 else ["core"])


async def test_no_lookup_for_unrelated_context_and_no_retrieval_model_is_needed():
    core, _ = source_pair()
    repository = SimpleNamespace(explanation_passages=AsyncMock(return_value=[]))
    service = RetrievalService(repository, None)
    result = await service.augment_tax_basis([replace(core, document_number="OTHER")])
    assert len(result) == 1
    repository.explanation_passages.assert_not_awaited()


@pytest.mark.parametrize("error", [RetrievalError("storage"), IncompleteLegalContext("budget"), TimeoutError()])
async def test_failed_optional_lookup_keeps_the_successful_core_context(error):
    core, _ = source_pair()

    class OptionalFailure(FakeRetrieval):
        async def augment_tax_basis(self, *args, **kwargs):
            raise error

    retrieval = OptionalFailure([core])
    workflow_deps = deps(base_gateway(), retrieval)
    workflow_deps.settings = workflow_deps.settings.model_copy(update={"tax_qa_explanation_enabled": True})
    trace = TraceContext()
    result = await make_nodes(workflow_deps, trace)["expand_context"](
        {"tax_type": "CIT", "candidates": [core], "question": "Thuế suất?"}
    )
    assert "response" not in result
    assert result["context_chunks"][0]["chunk_id"] == "core"
    assert result["context_chunks"][0]["content"] == core.content
    assert any(e.node_name == "explanation_context_unavailable" for e in trace.events)


async def test_feature_off_never_invokes_optional_lookup():
    core, _ = source_pair()

    class WithOptional(FakeRetrieval):
        augment_tax_basis = AsyncMock()

    retrieval = WithOptional([core])
    await make_nodes(deps(base_gateway(), retrieval), None)["expand_context"](
        {"tax_type": "CIT", "candidates": [core], "question": "Thuế suất?"}
    )
    retrieval.augment_tax_basis.assert_not_awaited()
