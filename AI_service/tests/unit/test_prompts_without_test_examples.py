"""intent v5 / rewrite v20: intent v4 / rewrite v19 without the examples written from test questions (Báo cáo 9.123).
Behind TAX_QA_PROMPTS_WITHOUT_TEST_EXAMPLES (on by default since 12/12);
v20 takes every code path of v19, only the prompt text differs."""

from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.config import Settings
from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.application.ports import PromptVersions, rewrite_logic
from app.modules.tax_qa.domain.legal_query import LEGAL_QUERY_RULE
from app.modules.tax_qa.workflows.case_plan import quote_contexts
from app.modules.tax_qa.workflows.nodes import current_prompt_versions
from app.modules.tax_qa.workflows.nodes.understanding import FACT_FIELD_GUIDE, TASK_CONTEXT_INSTRUCTIONS, rewrite_prompt
from app.modules.tax_qa.workflows.nodes.understanding import make_nodes as understanding_nodes
from app.modules.tax_qa.workflows.state import TaxQAState
from app.prompts.registry import render_prompt
from tests.unit.test_legal_query import TURN, v19_payload
from tests.unit.test_request_units import state
from tests.unit.test_tax_qa_graph import SETTINGS, deps

RUNTIME = {"tax_qa_case_resolution_enabled": True, "tax_qa_latency_optimization_enabled": True,
           "tax_qa_per_part_decision_enabled": True}


def test_the_flag_is_on_by_default_and_swaps_only_intent_v4_and_rewrite_v19():
    assert Settings(_env_file=None).tax_qa_prompts_without_test_examples is True
    base = Settings(_env_file=None, **RUNTIME)
    off, on = (current_prompt_versions(base.model_copy(update={"tax_qa_prompts_without_test_examples": flag}))
               for flag in (False, True))
    assert (off.intent, off.rewrite) == ("v4", "v19")
    assert (on.intent, on.rewrite) == ("v5", "v20")
    assert {**vars(on), "intent": "v4", "rewrite": "v19"} == vars(off)
    older = current_prompt_versions(Settings(_env_file=None, tax_qa_prompts_without_test_examples=True))
    assert older.rewrite == "v6"  # a profile before v19 keeps its own rewrite


def test_v20_follows_the_code_paths_of_v19_and_nothing_else_does():
    assert rewrite_logic("v20") == "v19"
    assert [rewrite_logic(v) for v in ("v6", "v18", "v19")] == ["v6", "v18", "v19"]
    contexts = [{"content": "1. Khoản một.\n2. Khoản hai."}]
    assert quote_contexts(contexts, "v20") == quote_contexts(contexts, "v19")


def test_rewrite_v20_sends_the_same_user_message_and_task_context_as_v19():
    s = state()
    system19, user19, focus19 = rewrite_prompt(s, SETTINGS, "v19")
    system20, user20, focus20 = rewrite_prompt(s, SETTINGS, "v20")
    assert user20 == user19 and focus20 == focus19
    tail = "\n" + TASK_CONTEXT_INSTRUCTIONS + FACT_FIELD_GUIDE
    assert system19.endswith(tail) and system20.endswith(tail) and system20 != system19


def test_intent_v5_keeps_the_scope_rule_without_the_test_question():
    v4, v5 = (render_prompt("intent_classify", v, history="", question="x")[0] for v in ("v4", "v5"))
    assert "góp vốn 50%" in v4 and "góp vốn 50%" not in v5
    assert "doanh nghiệp dịch vụ kế toán là accounting_question" in v5


async def test_the_rewrite_node_on_v20_uses_the_v19_schema_and_the_legal_query_lane():
    seen = {}

    async def complete(task, system, user, schema, **kw):
        seen[kw.get("prompt_version")] = (system, response_format_for(schema)["json_schema"]["schema"])
        return schema.model_validate(v19_payload(True))

    for version in ("v19", "v20"):
        d = deps(SimpleNamespace(structured_completion=AsyncMock(side_effect=complete)), None)
        d.settings = SETTINGS.model_copy(update={"tax_qa_rewrite_legal_query": True})
        d.prompts = PromptVersions(rewrite=version, answer="v19", support="v18")
        update = await understanding_nodes(d, None)["rewrite_query"](TaxQAState(**TURN, on_date=date(2026, 12, 11)))
        assert all(u["legal_query"] for u in update["request_units"])
    (system19, schema19), (system20, schema20) = seen["v19+legal_query.v1"], seen["v20+legal_query.v1"]
    assert schema20 == schema19
    assert system20.endswith(LEGAL_QUERY_RULE)
    assert "góp vốn/chứng chỉ" in system19 and "góp vốn/chứng chỉ" not in system20
