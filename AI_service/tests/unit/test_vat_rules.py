"""Pinning the VAT rate and reduction rules for a turn about an ERP product (spec 2026-11-02)."""

import asyncio
import time
from dataclasses import replace

import pytest

from app.modules.tax_qa.domain.vat_rules import PINNED_RULES, VAT_RULES_CAVEAT, rules_block
from app.modules.tax_qa.retrieval import RetrievalService
from app.modules.tax_qa.workflows.agent_answer import AgentTurn, verify_statements
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.nodes.agent import company
from app.modules.tax_qa.workflows.nodes.jev import JevRetrieval
from app.shared.errors import RetrievalError
from tests.conftest import FakeLLMGateway
from tests.unit.test_agent_answer import (
    ANSWER,
    CHUNKS,
    GOOD,
    SEARCH,
    TEA,
    SearchRetrieval,
    agent_deps,
    agent_state,
    agent_turn_for,
    chunk,
    turn,
    verdicts,
)
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, request, retrieved


class PinRepo:
    def __init__(self):
        self.asked = None

    async def passages_by_path(self, targets, on_date):
        self.asked = (targets, on_date)
        return ["passage"]


async def test_retrieval_service_reads_passages_by_path_from_its_repository():
    repo = PinRepo()
    service = RetrievalService(repo, None)
    assert await service.passages_by_path({("D", "Điều 1")}, "day") == ["passage"]
    assert repo.asked == ({("D", "Điều 1")}, "day")
    assert await RetrievalService(object(), None).passages_by_path({("D", "Điều 1")}, "day") == []


async def test_retrieval_service_and_the_jev_wrapper_forward_ended_passages():
    class Repo:
        async def ended_passages(self, targets, on_date):
            return [("ended", on_date)]
    assert await RetrievalService(Repo(), None).ended_passages({("D", "Điều 1")}, "day") == [("ended", "day")]
    assert await RetrievalService(object(), None).ended_passages({("D", "Điều 1")}, "day") == []
    wrapper = JevRetrieval(RetrievalService(Repo(), None), None, None, None)
    assert await wrapper.ended_passages({("D", "Điều 1")}, "day") == [("ended", "day")]
    assert await JevRetrieval(object(), None, None, None).ended_passages({("D", "Điều 1")}, "day") == []


async def test_the_jev_wrapper_forwards_passages_by_path():
    wrapper = JevRetrieval(RetrievalService(PinRepo(), None), None, None, None)
    assert await wrapper.passages_by_path({("D", "Điều 1")}, "day") == ["passage"]
    assert await JevRetrieval(object(), None, None, None).passages_by_path({("D", "Điều 1")}, "day") == []


# --- node pin_vat_rules (spec §4)
SIZES = {"Điều 1 > Khoản 1–2": 708, "Phụ lục II (phần 1/3)": 550, "Phụ lục II (phần 2/3)": 504,
         "Phụ lục II (phần 3/3)": 829, "Điều 9": 2361,
         "Điều 5 > Khoản 1–5": 511}
RULE_TEXT = "Nội dung quy định mẫu để ghim."


class Pins:
    """passages_by_path for a fake retrieval: every pinned rule, or a failure, or some missing."""

    def setup_pins(self, fail=False, missing=()):
        self.pin_fail, self.missing, self.asked = fail, set(missing), None
        return self

    async def passages_by_path(self, targets, on_date):
        self.asked = targets
        if self.pin_fail:
            raise RetrievalError("down")
        return [replace(retrieved(f"{document}|{path}", .9, path=path, content=f"{path}. {RULE_TEXT}"),
                        document_number=document, token_count=SIZES[path], context_role="pinned",
                        parent_chunk_id=parent(document, path), document_type="nghi_dinh",
                        effective_from="2025-07-01" if document.startswith("174") else None,
                        effective_to="2027-01-01" if document.startswith("174") else None)
                for document, path in targets if path not in self.missing]

    async def ended_passages(self, targets, on_date):
        # what the date filter dropped, with the date it stopped applying (plan 2026-11-22 item 4)
        self.ended_asked = (targets, on_date)
        return [replace(retrieved(f"{document}|{path}", .9, path=path), document_number=document,
                        effective_from="2025-07-01", effective_to="2027-01-01")
                for document, path in targets if path in self.missing and document.startswith("174")]


def parent(document, path):
    """The article a pinned passage is cut from, as in the corpus: Điều 1 for its khoản, Phụ lục II for its parts."""
    head = path.split(" > ")[0].split(" (")[0]
    return f"{document}|{head}" if head != path else None


class RulesRetrieval(Pins, SearchRetrieval):
    def __init__(self, fail=False, missing=()):
        SearchRetrieval.__init__(self)
        self.setup_pins(fail, missing)


class GraphRulesRetrieval(Pins, FakeRetrieval):
    def __init__(self, chunks):
        FakeRetrieval.__init__(self, chunks)
        self.setup_pins()


def rules_state(context=None, **extra):
    return agent_state(selected_products=[TEA], context_chunks=context or [chunk("C1"), chunk("C2", chunk_id="k2")],
                       **extra)


async def pin(retrieval, state=None, **settings):
    nodes = make_nodes(agent_deps(FakeLLMGateway({}), retrieval, tax_qa_vat_rules_enabled=True, **settings), None)
    return await nodes["pin_vat_rules"](state or rules_state())


def test_the_pinned_rules_are_the_spec_passages_in_order():
    assert PINNED_RULES == (
        ("174/2025/NĐ-CP", "Điều 1 > Khoản 1–2", "reduction"),
        ("174/2025/NĐ-CP", "Phụ lục II (phần 1/3)", "excise"),
        ("174/2025/NĐ-CP", "Phụ lục II (phần 2/3)", "excise"),
        ("174/2025/NĐ-CP", "Phụ lục II (phần 3/3)", "excise"),
        ("114/VBHN-VPQH", "Điều 9", "rates"),
        ("114/VBHN-VPQH", "Điều 5 > Khoản 1–5", "exempt"),
    )


async def test_the_five_rules_are_pinned_in_order_after_the_old_context():
    state = rules_state()
    out = await pin(RulesRetrieval(), state)
    assert out["context_chunks"][:2] == state["context_chunks"]  # the old context is untouched
    added = out["context_chunks"][2:]
    assert [(c["label"], c["structure_path"]) for c in added] == [
        (f"C{i}", p) for i, (_, p, _) in enumerate(PINNED_RULES, 3)]
    assert all(c["context_role"] == "pinned" and "quotes" not in c for c in added)
    assert out["vat_rules"] == {"labels": {"reduction": "C3", "excise": ["C4", "C5", "C6"], "rates": "C7",
                                            "exempt": "C8"}}


async def test_a_pinned_rule_shows_when_it_stops_applying():
    out = await pin(RulesRetrieval())
    reduction = out["context_chunks"][2]
    assert (reduction["effective_from"], reduction["effective_to"]) == ("2025-07-01", "2027-01-01")
    assert reduction["document_type"] == "nghi_dinh"
    gateway = FakeLLMGateway({"answer": [ANSWER]})
    await make_nodes(agent_deps(gateway), None)["agent_research"]({**rules_state(), **out})
    assert "Hết hiệu lực từ: 2027-01-01." in gateway.calls[0]["user"]  # the 8% ends after 31/12/2026


async def test_a_rule_already_in_context_is_not_pinned_again():
    have = {**chunk("C1"), "document_number": "114/VBHN-VPQH", "structure_path": "Điều 9"}
    retrieval = RulesRetrieval()
    out = await pin(retrieval, rules_state(context=[have]))
    assert "114/VBHN-VPQH|Điều 9" not in [c["chunk_id"] for c in out["context_chunks"]]
    assert out["vat_rules"]["labels"] == {"reduction": "C2", "excise": ["C3", "C4", "C5"], "rates": "C1",
                                          "exempt": "C6"}
    assert len(out["context_chunks"]) == 6


async def test_a_rule_whose_parent_article_is_in_context_points_to_that_article():
    article = {**chunk("C2"), "chunk_id": "174/2025/NĐ-CP|Điều 1", "document_number": "174/2025/NĐ-CP",
               "structure_path": "Điều 1", "token_count": 1713}
    annex = {**chunk("C3"), "chunk_id": "174/2025/NĐ-CP|Phụ lục II", "document_number": "174/2025/NĐ-CP",
             "structure_path": "Phụ lục II", "token_count": 1725}
    out = await pin(RulesRetrieval(), rules_state(context=[chunk(), article, annex]))
    # no second copy of the articles
    assert [c["structure_path"] for c in out["context_chunks"][3:]] == ["Điều 9", "Điều 5 > Khoản 1–5"]
    assert out["vat_rules"]["labels"] == {"reduction": "C2", "excise": ["C3"], "rates": "C4", "exempt": "C5"}


async def test_pinning_stops_in_order_when_the_budget_runs_out():
    out = await pin(RulesRetrieval(), tax_qa_vat_rules_max_tokens=1500)
    assert [c["structure_path"] for c in out["context_chunks"][2:]] == ["Điều 1 > Khoản 1–2", "Phụ lục II (phần 1/3)"]
    assert out["vat_rules"]["labels"] == {"reduction": "C3", "excise": ["C4"], "rates": None, "exempt": None}


async def test_outside_the_reduction_period_only_the_rates_are_pinned():
    out = await pin(RulesRetrieval(missing=[p for _, p, role in PINNED_RULES if role not in ("rates", "exempt")]))
    assert out["vat_rules"]["labels"] == {"reduction": None, "excise": [], "rates": "C3", "exempt": "C4"}


async def test_after_the_reduction_ended_the_block_says_since_when_from_the_corpus():
    # AGENT_ACTIONS_20261122 act_04–06 (as_of 2027-01-15): only Điều 9 was pinned, so the model saw 10% but "no basis
    # that the 8% ended" and proposed nothing. The end date is the reduction passage's own effective_to.
    retrieval = RulesRetrieval(missing=[p for _, p, role in PINNED_RULES if role != "rates"])
    out = await pin(retrieval, rules_state(on_date="2027-01-15"))
    assert out["vat_rules"]["reduction_ended"] == {"document_number": "174/2025/NĐ-CP", "effective_to": "2027-01-01"}
    assert retrieval.ended_asked == ({("174/2025/NĐ-CP", "Điều 1 > Khoản 1–2")}, "2027-01-15")
    block = rules_block(out["vat_rules"])
    assert "174/2025/NĐ-CP" in block and "2027-01-01" in block and "mức thuế suất [C3]" in block


async def test_during_the_reduction_nothing_is_said_to_have_ended():
    retrieval = RulesRetrieval()
    out = await pin(retrieval)
    assert "reduction_ended" not in out["vat_rules"] and not hasattr(retrieval, "ended_asked")
    assert "hết hiệu lực" not in rules_block(out["vat_rules"])


@pytest.mark.parametrize("retrieval", [RulesRetrieval(fail=True), SearchRetrieval(), RulesRetrieval(missing=SIZES)])
async def test_a_failed_or_empty_lookup_leaves_the_turn_as_without_the_flag(retrieval):
    assert await pin(retrieval) == {"vat_rules": {"status": "unavailable"}}


async def test_without_a_product_nothing_is_pinned():
    retrieval = RulesRetrieval()
    assert await pin(retrieval, agent_state()) == {}
    assert retrieval.asked is None


def test_rules_block_names_only_what_was_pinned():
    full = rules_block({"labels": {"reduction": "C3", "excise": ["C4", "C5"], "rates": "C7"}})
    assert full.startswith("\n") and "CĂN CỨ ĐÃ ĐƯA SẴN" in full
    assert "mức thuế suất [C7]" in full and "[C3]" in full and "[C4][C5]" in full
    partial = rules_block({"labels": {"reduction": None, "excise": [], "rates": "C1"}})
    assert "[C1]" in partial and "8%" not in partial and "tiêu thụ đặc biệt" not in partial
    assert rules_block({"status": "unavailable"}) == "" and rules_block(None) == ""
    assert rules_block({"labels": {"reduction": None, "excise": [], "rates": None}}) == ""


def test_rules_block_names_the_goods_not_subject_to_vat():
    block = rules_block({"labels": {"reduction": None, "excise": [], "rates": "C1", "exempt": "C2"}})
    assert "không chịu thuế GTGT [C2]" in block


def test_company_carries_the_block_only_when_rules_were_pinned():
    plain = agent_state()
    assert company(plain) == company({**plain, "vat_rules": {"status": "unavailable"}})
    assert "mức thuế suất [C7]" in company({**plain, "vat_rules": {"labels": {"reduction": None, "excise": [],
                                                                             "rates": "C7"}}})


async def test_the_answer_says_how_the_product_was_matched():
    nodes = make_nodes(agent_deps(FakeLLMGateway({})), None)
    good = turn(statements=[GOOD])
    kept = verify_statements(AgentTurn.model_validate(good), CHUNKS, "Q?")[0]
    base = agent_state(agent_chunks=CHUNKS, agent_turn=good, agent_kept=kept, agent_dropped=[], agent_searches=[],
                       agent_review={"verdicts": [], "flagged": [], "revised": False})
    pinned = await nodes["agent_respond"]({**base, "vat_rules": {"labels": {"reduction": "C3", "excise": [],
                                                                            "rates": None}}})
    assert VAT_RULES_CAVEAT in pinned["response"]["caveats"] and pinned["response"]["needs_expert"] is False
    plain = await nodes["agent_respond"]({**base, "vat_rules": {"status": "unavailable"}})
    assert VAT_RULES_CAVEAT not in plain["response"]["caveats"]


async def test_pinned_rules_do_not_use_the_agent_search_budget():
    pinned = [{**chunk(f"C{i}", chunk_id=f"p{i}"), "token_count": 2000, "context_role": "pinned"} for i in (2, 3, 4)]
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH]), ANSWER]})
    nodes = make_nodes(agent_deps(gateway, SearchRetrieval(), max_context_tokens=1000,
                                  tax_qa_agent_extra_context_tokens=100), None)
    out = await nodes["agent_research"](agent_state(context_chunks=[chunk(), *pinned]))
    assert out["agent_searches"][0]["added"]  # 6000 pinned tokens left the 1060-token search room intact


async def test_the_graph_pins_before_the_agent_only_for_a_product_turn():
    gateway = base_gateway(answer=agent_turn_for, verify=verdicts(True))
    retrieval = GraphRulesRetrieval([retrieved("chunk-a", .8)])
    on = agent_deps(gateway, retrieval, tax_qa_vat_rules_enabled=True)
    result = await run_tax_qa({**request("Sản phẩm này chịu thuế GTGT bao nhiêu?"), "selected_products": [TEA]}, on)
    assert retrieval.asked and result["status"] == "answered" and VAT_RULES_CAVEAT in result["caveats"]
    agent_user = next(c["user"] for c in gateway.calls if c["schema"] == "AgentTurn")
    assert "CĂN CỨ ĐÃ ĐƯA SẴN" in agent_user and RULE_TEXT in agent_user

    retrieval.asked = None
    no_product = await run_tax_qa(request(), on)
    assert retrieval.asked is None and VAT_RULES_CAVEAT not in no_product["caveats"]

    off = agent_deps(base_gateway(answer=agent_turn_for, verify=verdicts(True)), retrieval)
    await run_tax_qa({**request(), "selected_products": [TEA]}, off)
    assert retrieval.asked is None


# --- 02/11 measurement: pinned turns ran out of time on the third model turn, so they get fewer search rounds
PINNED = {"labels": {"reduction": "C2", "excise": [], "rates": None}}


async def test_a_turn_with_pinned_rules_gets_one_search_round_by_default():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH]), turn(searches=[SEARCH]), ANSWER]})
    nodes = make_nodes(agent_deps(gateway, SearchRetrieval()), None)
    out = await nodes["agent_research"](agent_state(vat_rules=PINNED))
    assert len(gateway.calls) == 2  # one search, then the model must answer
    assert "Số lượt tìm còn lại: 1" in gateway.calls[0]["user"]
    assert "Số lượt tìm còn lại: 0 (không còn lượt tìm: searches phải là [])" in gateway.calls[1]["user"]
    assert len(out["agent_searches"]) == 1


@pytest.mark.parametrize("vat_rules", [None, {"status": "unavailable"}])
async def test_a_turn_without_pinned_rules_keeps_both_search_rounds(vat_rules):
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH]), turn(searches=[SEARCH]), ANSWER]})
    nodes = make_nodes(agent_deps(gateway, SearchRetrieval()), None)
    await nodes["agent_research"](agent_state(vat_rules=vat_rules))
    assert len(gateway.calls) == 3


async def test_the_pinned_round_limit_is_a_setting():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH]), ANSWER]})
    nodes = make_nodes(agent_deps(gateway, SearchRetrieval(), tax_qa_vat_rules_search_rounds=0), None)
    await nodes["agent_research"](agent_state(vat_rules=PINNED))
    assert len(gateway.calls) == 1 and "searches phải là []" in gateway.calls[0]["user"]


# --- deferred minors (review 02/11), approved by the user
async def respond(vat_rules, statements=(GOOD,), **turn_fields):
    nodes = make_nodes(agent_deps(FakeLLMGateway({})), None)
    current = turn(statements=list(statements), **turn_fields)
    kept = verify_statements(AgentTurn.model_validate(current), CHUNKS, "Q?")[0]
    state = agent_state(agent_chunks=CHUNKS, agent_turn=current, agent_kept=kept, agent_dropped=[], agent_searches=[],
                        agent_review={"verdicts": [], "flagged": [], "revised": False}, vat_rules=vat_rules)
    return (await nodes["agent_respond"](state))["response"]


@pytest.mark.parametrize("labels", [{"reduction": None, "excise": ["C4"], "rates": None},
                                    {"reduction": "C3", "excise": [], "rates": "C7"}])
async def test_the_matching_caveat_comes_with_a_pinned_reduction_list(labels):
    assert VAT_RULES_CAVEAT in (await respond({"labels": labels}))["caveats"]


async def test_no_matching_caveat_when_only_the_rates_were_pinned():
    # Outside the reduction period only Điều 9 is valid: there is no list to match the product against.
    out = await respond({"labels": {"reduction": None, "excise": [], "rates": "C7"}})
    assert VAT_RULES_CAVEAT not in out["caveats"]


@pytest.mark.parametrize("statements,fields", [((), {"clarification": "Sản phẩm thuộc dạng nào?"}), ((), {})])
async def test_no_matching_caveat_on_a_question_back_or_no_basis(statements, fields):
    out = await respond({"labels": {"reduction": "C3", "excise": ["C4"], "rates": "C7"}}, statements, **fields)
    assert out["status"] != "answered" and VAT_RULES_CAVEAT not in out["caveats"]


class PlainRoleRetrieval(RulesRetrieval):
    """A repository that returns the pinned passages without marking them."""

    async def passages_by_path(self, targets, on_date):
        return [replace(p, context_role="retrieved") for p in await super().passages_by_path(targets, on_date)]


async def test_the_node_marks_what_it_pins_whatever_the_repository_says():
    out = await pin(PlainRoleRetrieval())
    assert [c["context_role"] for c in out["context_chunks"][2:]] == ["pinned"] * 6


class SlowRetrieval(RulesRetrieval):
    async def passages_by_path(self, targets, on_date):
        await asyncio.sleep(1)
        return await super().passages_by_path(targets, on_date)


async def test_a_slow_lookup_is_cut_and_the_turn_runs_as_without_the_flag():
    started = time.perf_counter()
    out = await pin(SlowRetrieval(), tax_qa_vat_rules_lookup_seconds=0.05)
    assert out == {"vat_rules": {"status": "unavailable"}} and time.perf_counter() - started < 0.5


def test_the_lookup_limit_defaults_to_two_seconds():
    from app.config import Settings
    assert Settings.model_fields["tax_qa_vat_rules_lookup_seconds"].default == 2.0


# --- test gaps named by the review
async def test_the_graph_runs_as_without_the_flag_when_pinning_fails():
    gateway = base_gateway(answer=agent_turn_for, verify=verdicts(True))
    retrieval = GraphRulesRetrieval([retrieved("chunk-a", .8)])
    retrieval.pin_fail = True
    d = agent_deps(gateway, retrieval, tax_qa_vat_rules_enabled=True)
    result = await run_tax_qa({**request("Sản phẩm này chịu thuế GTGT bao nhiêu?"), "selected_products": [TEA]}, d)
    assert retrieval.asked and result["status"] == "answered"
    assert VAT_RULES_CAVEAT not in result["caveats"] and len(result["citations"]) == 1
    assert all("CĂN CỨ ĐÃ ĐƯA SẴN" not in c["user"] for c in gateway.calls if c["schema"] == "AgentTurn")


async def test_the_graph_pins_through_the_jev_wrapper():
    from tests.unit.test_jev_guard import configured

    gateway = base_gateway(answer=agent_turn_for, verify=verdicts(True))
    retrieval = GraphRulesRetrieval([retrieved("chunk-a", .8)])
    d = configured(gateway, retrieval=retrieval)
    d = replace(d, settings=d.settings.model_copy(update={"tax_qa_agent_answer_enabled": True,
                                                          "tax_qa_vat_rules_enabled": True}))
    result = await run_tax_qa({**request("Sản phẩm này chịu thuế GTGT bao nhiêu?"), "selected_products": [TEA]}, d)
    assert retrieval.asked and VAT_RULES_CAVEAT in result["caveats"]
    assert any(RULE_TEXT in c["user"] for c in gateway.calls if c["schema"] == "AgentTurn")


async def test_the_block_reaches_the_check_and_revise_prompts_too():
    review = {"verdicts": [], "flagged": [{"statement": 1, "text": GOOD["text"], "problem": "x"}], "revised": False}
    gateway = FakeLLMGateway({"answer": [turn(statements=[GOOD])], "verify": verdicts(True)})
    nodes = make_nodes(agent_deps(gateway), None)
    rules = {"labels": {"reduction": "C1", "excise": ["C2"], "rates": None}}
    kept_state = agent_state(agent_chunks=CHUNKS, agent_turn=turn(statements=[GOOD]),
                             agent_turns=[turn(statements=[GOOD])], vat_rules=rules)
    await nodes["agent_check"](kept_state)
    await nodes["agent_revise"]({**kept_state, "agent_review": review})
    assert [c["schema"] for c in gateway.calls] == ["CheckResult", "AgentTurn"]
    assert all("CĂN CỨ ĐÃ ĐƯA SẴN" in c["user"] and "[C1]" in c["user"] for c in gateway.calls)


async def test_after_a_budget_cut_a_rule_already_in_context_keeps_its_label():
    have = {**chunk("C1"), "document_number": "114/VBHN-VPQH", "structure_path": "Điều 9"}
    out = await pin(RulesRetrieval(), rules_state(context=[have]), tax_qa_vat_rules_max_tokens=1500)
    assert out["vat_rules"]["labels"] == {"reduction": "C2", "excise": ["C3"], "rates": "C1", "exempt": None}
    assert [c["structure_path"] for c in out["context_chunks"][1:]] == ["Điều 1 > Khoản 1–2", "Phụ lục II (phần 1/3)"]
