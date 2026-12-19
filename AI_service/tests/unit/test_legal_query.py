"""units[].legal_query: the request in the statutes' words, searched alone beside the unit's search
(LEGAL_QUERY_20261211). On by default since the two holdout runs (Báo cáo 9.121);
off, the rewrite prompt, its schema and the search are exactly as before."""

from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.legal_query import LEGAL_QUERY_RULE
from app.modules.tax_qa.retrieval import RetrievalService
from app.modules.tax_qa.workflows.nodes.retrieval import make_nodes as retrieval_nodes
from app.modules.tax_qa.workflows.nodes.understanding import make_nodes as understanding_nodes
from app.modules.tax_qa.workflows.request_units import bound_unit_schema
from app.modules.tax_qa.workflows.state import TaxQAState
from tests.unit.test_request_units import QUESTION, Lanes, rewrite, state
from tests.unit.test_retrieval import chunk
from tests.unit.test_tax_qa_graph import SETTINGS, base_gateway, deps

TURN = {"current_turn_id": "u0", "question": QUESTION}


def v19_payload(legal: bool) -> dict:
    value = rewrite()
    for i, unit in enumerate(value["units"]):
        unit.update(keywords=[], application_intent="general_rule")
        if legal:
            unit["legal_query"] = f"quy định pháp lý cho việc thứ {i + 1} của người nộp thuế"
    return value


def rewrite_node(flag: bool, legal: bool):
    seen = {}

    async def complete(task, system, user, schema, **kw):
        seen.update(system=system, schema=schema, prompt_version=kw.get("prompt_version"))
        return schema.model_validate(v19_payload(legal))

    d = deps(SimpleNamespace(structured_completion=AsyncMock(side_effect=complete)), None)
    d.settings = SETTINGS.model_copy(update={"tax_qa_rewrite_legal_query": flag})
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    return understanding_nodes(d, None)["rewrite_query"], seen


def test_the_flag_is_on_by_default():
    assert Settings(_env_file=None).tax_qa_rewrite_legal_query is True


async def test_off_the_rewrite_prompt_schema_and_units_are_unchanged():
    node, seen = rewrite_node(False, legal=False)
    update = await node(TaxQAState(**TURN, on_date=date(2026, 12, 11)))
    assert LEGAL_QUERY_RULE not in seen["system"] and seen["prompt_version"] == "v19"
    wire = response_format_for(seen["schema"])["json_schema"]["schema"]
    assert "legal_query" not in wire["$defs"]["SelectedUnit"]["properties"]
    assert all("legal_query" not in u for u in update["request_units"])


async def test_on_every_unit_must_carry_a_legal_query_and_keeps_its_query():
    node, seen = rewrite_node(True, legal=True)
    update = await node(TaxQAState(**TURN, on_date=date(2026, 12, 11)))
    assert seen["system"].endswith(LEGAL_QUERY_RULE) and seen["prompt_version"] == "v19+legal_query.v1"
    wire = response_format_for(seen["schema"])["json_schema"]["schema"]["$defs"]["SelectedUnit"]
    assert "legal_query" in wire["properties"] and "legal_query" in wire["required"]
    units = update["request_units"]
    expected = [f"quy định pháp lý cho việc thứ {i} của người nộp thuế" for i in (1, 2)]
    assert [u["legal_query"] for u in units] == expected
    assert [u["query"] for u in units] == [u["query"] for u in rewrite()["units"]]
    missing = v19_payload(legal=False)
    schema = bound_unit_schema(TURN, case_resolution=True, normalize_search_metadata=True, legal_query=True)
    with pytest.raises(ValidationError, match="legal_query"):
        schema.model_validate(missing)


async def test_the_legal_query_is_searched_alone_and_interleaved_with_the_fused_search():
    class Embedder:
        model_name = "synthetic"

        async def embed_query(self, query):
            return [float(len(query))]

    class Repository:
        calls = []

        async def search(self, query, keywords, query_vector, score_vector, tax_types, day, source, model, k, rrf):
            self.calls.append((query, keywords, score_vector))
            return [chunk(f"{query}-{i}") for i in range(k)]

    repository = Repository()
    service = RetrievalService(repository, Embedder(), settings=Settings(_env_file=None))
    rows = await service.hybrid_search("main", ["kw"], top_k=4, separate_queries=["law words", "main", " "])
    assert [c[0] for c in repository.calls] == ["main", "law words"]  # a repeat or blank is not searched again
    assert repository.calls[1][1] == [] and repository.calls[1][2] == [4.0]  # similarity stays on the rewrite
    assert [c.chunk_id for c in rows] == ["main-0", "law words-0", "main-1", "law words-1"]


async def test_the_retrieve_node_passes_a_units_legal_query_only_when_the_flag_is_on():
    observed = []

    class Search(Lanes):
        async def hybrid_search(self, query, keywords, **kwargs):
            observed.append(kwargs.get("separate_queries"))
            return await super().hybrid_search(query, keywords, **kwargs)

    current = state()
    current["request_units"][0]["legal_query"] = "câu theo chữ luật"
    for flag, expected in ((False, [None, None]), (True, [["câu theo chữ luật"], None])):
        observed.clear()
        d = deps(base_gateway(), Search())
        d.settings = SETTINGS.model_copy(update={"tax_qa_rewrite_legal_query": flag})
        result = await retrieval_nodes(d, None)["retrieve"](current)
        assert observed == expected
        report = result["unit_retrieval"][0]
        assert report.get("legal_query") == ("câu theo chữ luật" if flag else None)


async def test_a_case_branch_does_not_search_its_units_legal_query():
    observed = []

    class Search(Lanes):
        async def hybrid_search(self, query, keywords, **kwargs):
            observed.append(kwargs.get("separate_queries"))
            return await super().hybrid_search(query, keywords, **kwargs)

    current = state()
    current["request_units"][0]["legal_query"] = "câu theo chữ luật"
    branch = {"id": "U1.b1", "source": None, "search": {"query": "nhánh riêng của ca", "tax_type": None}}
    current["case_plan"] = {"units": [{"unit_id": "U1", "branches": [branch]}]}
    d = deps(base_gateway(), Search())
    d.settings = SETTINGS.model_copy(update={"tax_qa_rewrite_legal_query": True})
    await retrieval_nodes(d, None)["retrieve_branches"](current)
    assert observed == [None]


def test_the_rule_does_not_name_any_tax_question_or_phrase_from_a_test_set():
    # The rule must stay generic: no example term that would steer the model to one failing question.
    for term in ("doanh thu", "hộ kinh doanh", "nộp thừa", "tạp hóa", "siêu thị", "phí", "thẻ"):
        assert term not in LEGAL_QUERY_RULE.lower(), term
