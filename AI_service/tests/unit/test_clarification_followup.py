"""A user field reply must survive storage, routing, retrieval and answer validation."""

from dataclasses import replace

import pytest

from app.modules.tax_qa.domain.applicability import business_type, confirmed_company_context
from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.domain.query import introduces_entity, pending_question
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.schemas import AnswerResult, RewriteResult
from tests.unit.test_jev_guard import FakeDecisions, configured
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved


def followup(question="Cho doanh nghiệp"):
    return {
        **request(question),
        "company_context": {},
        "history": [
            {"role": "user", "content": "Quán ăn muốn mở thêm chi nhánh ở quận khác, cần thông báo thuế không?"},
            {"role": "assistant", "content": "Cần thêm thông tin.\n" + clarification_for("business_type")},
        ],
    }


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("Cho doanh nghiệp", "corporate"),
        ("Doanh nghiệp", "corporate"),
        ("Công ty.", "corporate"),
        ("Cho hộ kinh doanh", "household"),
        ("Cá nhân kinh doanh", "household"),
        ("Doanh nghiệp là gì?", None),
        ("Không phải doanh nghiệp", None),
        ("Doanh nghiệp hay hộ kinh doanh?", None),
        ("Nếu là doanh nghiệp thì sao?", None),
        ("Chưa biết", None),
    ],
)
def test_pending_business_type_accepts_only_an_explicit_choice(reply, expected):
    assert business_type(followup(reply)) == expected


def test_assistant_options_and_unrelated_historical_facts_do_not_become_user_confirmation():
    state = followup("Chào bạn")
    assert business_type(state) is None
    state["history"].append({"role": "assistant", "content": "Bạn cần giúp gì khác?"})
    state["question"] = "Doanh nghiệp"
    assert business_type(state) is None


def test_confirming_a_type_does_not_erase_a_more_specific_profile():
    state = followup()
    state["company_context"] = {"business_type": "Công ty TNHH", "industry": "Dịch vụ"}
    assert confirmed_company_context(state) == state["company_context"]


class WrongMissingType(FakeDecisions):
    async def ask(self, state, questions, trace, node_name):
        result = await super().ask(state, questions, trace, node_name)
        if node_name == "jev_route_and_guard" and state["contexts"]:
            result["needs"] = {"noul": 0.99}
            result["field"] = {"choice": "business_type", "confidence": 0.99}
            result["evidence"] = {"choice": "C1", "confidence": 0.99}
        return result


async def test_confirmed_field_reaches_jev_and_generator_even_when_guard_wrongly_asks_again():
    provider = WrongMissingType()
    dependencies = configured(provider=provider)
    result = await run_tax_qa(followup(), dependencies)
    assert result["status"] == "answered" and result["clarification"] is None
    for state, _, node in provider.calls:
        if node == "jev_route_and_guard":
            assert state["company_context"]["business_type"] == "Doanh nghiệp"
            assert clarification_for("business_type") in state["history"][-1]["content"]
    answer = next(c for c in dependencies.gateway.calls if c["task"] == "answer")
    assert "Loại hình: Doanh nghiệp" in answer["user"]
    alt = dependencies.retrieval.search_calls[0]["alt_query"]
    assert "mở thêm chi nhánh" in alt and "Cho doanh nghiệp" in alt


async def test_baseline_missing_detector_cannot_reask_a_known_type():
    from app.modules.tax_qa.workflows.schemas import MissingInfoResult

    gateway = base_gateway(
        missing_info=MissingInfoResult(
            needs_clarification=True,
            missing_field="business_type",
            label="C1",
            branches=["Nhánh doanh nghiệp", "Nhánh hộ"],
            conclusion_changes=True,
        )
    )
    dependencies = deps(gateway, FakeRetrieval([retrieved("a", 0.8)]))
    dependencies = replace(
        dependencies, settings=dependencies.settings.model_copy(update={"detect_missing_info": True})
    )
    assert (await run_tax_qa(followup(), dependencies))["status"] == "answered"


async def test_generator_requesting_known_type_twice_is_withheld_instead_of_looping():
    gateway = base_gateway(
        answer=AnswerResult(
            answer="",
            confidence=0.3,
            needs_clarification=True,
            missing_field="business_type",
        )
    )
    result = await run_tax_qa(followup(), configured(gateway=gateway))
    assert result["status"] == "insufficient_evidence"
    assert result["clarification"] is None and result["needs_expert"] is True
    assert sum(c["task"] == "answer" for c in gateway.calls) == 2


@pytest.mark.parametrize("entity", ["Doanh nghiệp", "Hộ kinh doanh"])
async def test_rewrite_cannot_inject_unknown_entity_even_through_keywords(entity):
    state = {"question": "Quán ăn muốn mở thêm chi nhánh, có cần thông báo thuế không?", "company_context": {}}
    gateway = base_gateway(rewrite=RewriteResult(query=entity + " mở chi nhánh", keywords=[entity]))
    nodes = make_nodes(deps(gateway, FakeRetrieval([])), None)
    result = await nodes["rewrite_query"](state)
    assert result == {"rewritten_query": state["question"], "keywords": []}


def test_rewrite_fallback_keeps_pending_task_and_confirmed_entity():
    state = followup()
    assert "mở thêm chi nhánh" in pending_question(state)
    assert "Cho doanh nghiệp" in pending_question(state)
    assert introduces_entity(state, "Hộ kinh doanh mở địa điểm", [])
    assert not introduces_entity(state, "Doanh nghiệp mở địa điểm", [])


def test_old_sessions_with_repeated_clarifications_keep_the_original_task():
    state = followup()
    state["history"] += [
        {"role": "user", "content": "Cho doanh nghiệp"},
        {"role": "assistant", "content": clarification_for("details")},
    ]
    assert "mở thêm chi nhánh" in pending_question(state)


async def test_jev_cannot_block_generation_with_a_generic_details_request():
    class GenericDetails(WrongMissingType):
        async def ask(self, state, questions, trace, node_name):
            result = await super().ask(state, questions, trace, node_name)
            if node_name == "jev_route_and_guard" and state["contexts"]:
                result["field"] = {"choice": "details", "confidence": 0.99}
            return result

    assert (await run_tax_qa(request(), configured(provider=GenericDetails())))["status"] == "answered"


async def test_followup_precheck_cannot_start_an_indefinite_chain_of_different_fields():
    class AnotherField(WrongMissingType):
        async def ask(self, state, questions, trace, node_name):
            result = await super().ask(state, questions, trace, node_name)
            if node_name == "jev_route_and_guard" and state["contexts"]:
                result["field"] = {"choice": "industry", "confidence": 0.99}
            return result

    provider = AnotherField()
    assert (await run_tax_qa(followup(), configured(provider=provider)))["status"] == "answered"
    assert len([c for c in provider.calls if c[2] == "jev_route_and_guard"]) == 1


async def test_generator_cannot_end_in_a_generic_clarification_loop():
    gateway = base_gateway(
        answer=AnswerResult(
            answer="",
            confidence=0.3,
            needs_clarification=True,
            missing_field="details",
        )
    )
    result = await run_tax_qa(followup(), configured(gateway=gateway))
    assert result["status"] == "insufficient_evidence" and result["needs_expert"] is True
    assert result["clarification"] is None


async def test_routing_metadata_is_not_sent_to_legal_search_as_a_keyword():
    gateway = base_gateway(
        rewrite=RewriteResult(query="TAX_ADMIN khi mở chi nhánh", keywords=["TAX_ADMIN", "chi nhánh"])
    )
    result = await make_nodes(deps(gateway, FakeRetrieval([])), None)["rewrite_query"](followup())
    assert result == {"rewritten_query": "thủ tục thuế khi mở chi nhánh", "keywords": ["chi nhánh"]}


def test_accounting_route_code_is_not_used_as_a_legal_keyword():
    from app.modules.tax_qa.domain.query import clean_rewrite

    query, keywords = clean_rewrite(
        "ACCOUNTING hồ sơ chứng minh giá vốn bình quân", ["ACCOUNTING", "giá vốn", "bình quân"]
    )
    assert query == "kế toán hồ sơ chứng minh giá vốn bình quân"
    assert keywords == ["giá vốn", "bình quân"]


async def test_additional_search_facet_cannot_change_confirmed_company_into_household():
    gateway = base_gateway(
        rewrite=RewriteResult(
            query="Hồ sơ chứng minh giá vốn bình quân của siêu thị",
            keywords=["giá vốn"],
            search_queries=["Chứng từ hộ kinh doanh tính giá vốn", "Sổ kế toán hàng hóa nhập xuất tồn"],
        )
    )
    state = request("Siêu thị tính bình quân, cần hồ sơ gì?")
    result = await make_nodes(deps(gateway, FakeRetrieval([])), None)["rewrite_query"](state)
    assert result["search_queries"] == ["Sổ kế toán hàng hóa nhập xuất tồn"]
