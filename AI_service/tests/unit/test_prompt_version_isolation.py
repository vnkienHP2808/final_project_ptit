"""Legacy evaluation overrides and explicit configuration select the intended prompt."""

import asyncio
from types import SimpleNamespace

from app.config import Settings
from app.graphs.tax_qa import nodes
from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.workflows.schemas import AnswerResult
from app.shared.tracing import TraceContext
from tests.conftest import FakeLLMGateway


def gateway():
    return FakeLLMGateway({"answer": AnswerResult(answer="Example", confidence=0.9)})


async def test_legacy_prompt_override_is_preserved_and_concurrent_workflows_are_isolated(monkeypatch):
    deps = TaxQADeps(gateway(), SimpleNamespace(), Settings(_env_file=None))
    first_trace, second_trace = TraceContext(), TraceContext()
    monkeypatch.setattr(nodes, "ANSWER_PROMPT_VERSION", "v2")
    first = nodes.make_nodes(deps, first_trace)
    monkeypatch.setattr(nodes, "ANSWER_PROMPT_VERSION", "v3")
    second = nodes.make_nodes(deps, second_trace)
    state = {"session_id": "s", "question": "Example question"}
    await asyncio.gather(first["generate_with_citation"](state), second["generate_with_citation"](state))
    assert [event.prompt_version for event in first_trace.events] == ["v2"]
    assert [event.prompt_version for event in second_trace.events] == ["v3"]


async def test_explicit_prompt_configuration_takes_precedence_over_legacy_override(monkeypatch):
    monkeypatch.setattr(nodes, "ANSWER_PROMPT_VERSION", "v3")
    deps = TaxQADeps(gateway(), SimpleNamespace(), Settings(_env_file=None), prompts=PromptVersions(answer="v1"))
    trace = TraceContext()
    workflow_nodes = nodes.make_nodes(deps, trace)
    await workflow_nodes["generate_with_citation"]({"session_id": "s", "question": "Example question"})
    assert trace.events[0].prompt_version == "v1"
