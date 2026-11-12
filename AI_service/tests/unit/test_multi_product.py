"""Turns about several ERP products (09/11 runs ERP_VAT_THREE_SELECTED / ERP_VAT_LIVE): every product is answered."""

from app.modules.tax_qa.domain.products import product_identity, product_snapshot
from app.modules.tax_qa.workflows.agent_answer import AgentTurn, quoted_chunks, verify_statements
from app.modules.tax_qa.workflows.nodes import make_nodes
from tests.conftest import FakeLLMGateway
from tests.unit.test_agent_answer import CONTENT, INVOICE_Q, agent_deps, agent_state, chunk, st, turn, verdicts

CARD = product_snapshot({"id": 7, "name": "Thẻ điện thoại", "description": "Thẻ cào trả trước", "category": "Thẻ",
                         "rate": "10.00", "variants": [{"id": 9, "sku": "CARD-100", "variant_name": "Thẻ 100.000đ"}]})
CHUNKS = quoted_chunks([chunk()])
CARD_LINE = st("Đối với Thẻ điện thoại (Thẻ 100.000đ): được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))
INVENTED = st("Đối với Thẻ điện thoại: được khấu trừ tới 250.000 đồng khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))


# --- fix 1: an amount that names the selected product is not an invented amount
def test_product_identity_holds_names_descriptions_and_variant_names_only():
    text = product_identity({"selected_products": [CARD]})
    assert "Thẻ điện thoại" in text and "Thẻ cào trả trước" in text and "Thẻ 100.000đ" in text and "CARD-100" in text
    assert "10.00" not in text  # the ERP rate is a declaration, never a known amount
    assert product_identity({}) == ""


def test_an_amount_from_the_product_name_is_kept_and_an_invented_one_is_still_dropped():
    current = AgentTurn.model_validate(turn(statements=[CARD_LINE, INVENTED]))
    assert "100.000" not in CONTENT
    kept, dropped = verify_statements(current, CHUNKS, "Thuế của sản phẩm này?")
    assert not kept and [d["reason"] for d in dropped] == ["amount_not_in_quotes"] * 2
    kept, dropped = verify_statements(current, CHUNKS, "Thuế của sản phẩm này?",
                                      known=product_identity({"selected_products": [CARD]}))
    assert [k["text"] for k in kept] == [CARD_LINE["text"]] and [d["reason"] for d in dropped] == [
        "amount_not_in_quotes"]


async def test_the_agent_keeps_a_statement_naming_the_product_variant():
    gateway = FakeLLMGateway({"verify": verdicts(True)})
    nodes = make_nodes(agent_deps(gateway), None)
    state = agent_state(selected_products=[CARD], agent_chunks=CHUNKS, agent_turn=turn(statements=[CARD_LINE]),
                        agent_turns=[turn(statements=[CARD_LINE])])
    out = await nodes["agent_check"](state)
    assert [k["text"] for k in out["agent_kept"]] == [CARD_LINE["text"]] and out["agent_dropped"] == []


# --- fix 2: a product turn whose search finds nothing still gets the pinned VAT rules (09/11: "Bánh quy bơ" stopped
# with insufficient_evidence before pinning, though the pinned rules alone can answer a rate question)
import pytest  # noqa: E402

from app.graphs.tax_qa.schemas import IntentResult  # noqa: E402
from app.modules.tax_qa.workflows.graph import run_tax_qa  # noqa: E402
from tests.unit.test_agent_answer import TEA, qi  # noqa: E402
from tests.unit.test_tax_qa_graph import base_gateway, request  # noqa: E402
from tests.unit.test_vat_rules import RULE_TEXT, GraphRulesRetrieval  # noqa: E402

PINNED_FIRST = f"Điều 1 > Khoản 1–2. {RULE_TEXT}"


def cites_the_first_pin(_user):
    return turn(statements=[st("Áp dụng theo nội dung quy định mẫu để ghim.", ("C1", qi(PINNED_FIRST, "Nội dung")))])


def product_turn(question="Sản phẩm này chịu thuế GTGT bao nhiêu?", products=(TEA,)):
    return {**request(question), "selected_products": list(products)}


async def test_an_empty_search_on_a_product_rate_question_answers_from_the_pinned_rules():
    gateway = base_gateway(answer=cites_the_first_pin, verify=verdicts(True))
    retrieval = GraphRulesRetrieval([])
    result = await run_tax_qa(product_turn(), agent_deps(gateway, retrieval, tax_qa_vat_rules_enabled=True))
    assert retrieval.asked and result["status"] == "answered"
    assert result["citations"][0]["structure_path"] == "Điều 1 > Khoản 1–2"


async def test_an_empty_search_with_no_pinned_rule_still_asks_back():
    gateway = base_gateway(answer=cites_the_first_pin, verify=verdicts(True))
    retrieval = GraphRulesRetrieval([])
    retrieval.pin_fail = True
    result = await run_tax_qa(product_turn(), agent_deps(gateway, retrieval, tax_qa_vat_rules_enabled=True))
    assert retrieval.asked and result["status"] != "answered"
    assert not [c for c in gateway.calls if c["schema"] == "AgentTurn"]


@pytest.mark.parametrize("case", ["flag_off", "no_product", "other_tax"])
async def test_an_empty_search_stays_as_before_outside_a_product_vat_turn(case):
    intent = IntentResult(intent="tax_question", tax_type="CIT" if case == "other_tax" else "VAT", confidence=0.95)
    gateway = base_gateway(answer=cites_the_first_pin, verify=verdicts(True), intent=intent)
    retrieval = GraphRulesRetrieval([])
    d = agent_deps(gateway, retrieval, tax_qa_vat_rules_enabled=case != "flag_off")
    result = await run_tax_qa(request() if case == "no_product" else product_turn(), d)
    assert retrieval.asked is None and result["status"] != "answered"


# --- fix 3: with several products, code checks that every one is answered (09/11: the phone card was left out and the
# turn still came back "answered")
from app.modules.tax_qa.domain.products import product_context, uncovered_products  # noqa: E402
from tests.unit.test_tax_qa_graph import retrieved  # noqa: E402

PLAIN = product_snapshot({"id": 7, "name": "The dien thoai", "variants": [{"id": 9, "sku": "CARD-100"}]})
COOKIE = product_snapshot({"id": 4, "name": "Banh quy bo", "variants": [{"id": 3, "sku": "TEST-COOKIE-001"}]})
TWO = [TEA, PLAIN]


def test_a_product_counts_as_answered_by_its_name_without_accents_or_by_its_sku():
    assert uncovered_products({"selected_products": TWO}, ["Trà xanh đóng chai chịu 10%.",
                                                           "Thẻ điện thoại thuộc viễn thông."]) == []
    assert uncovered_products({"selected_products": TWO}, ["Trà xanh đóng chai chịu 10%.", "CARD-100 là thẻ."]) == []
    assert uncovered_products({"selected_products": [*TWO, COOKIE]}, ["Trà xanh đóng chai chịu 10%."]) == [
        "The dien thoai", "Banh quy bo"]


def test_one_product_is_never_reported_missing():
    # "Sản phẩm này" answers a single product; only a turn with several must name each one.
    assert uncovered_products({"selected_products": [TEA]}, ["Sản phẩm này chịu 10%."]) == []


def test_the_product_block_asks_for_one_answer_per_product_only_with_several():
    assert "trả lời riêng cho từng sản phẩm" in product_context({"selected_products": TWO})
    assert "trả lời riêng cho từng sản phẩm" not in product_context({"selected_products": [TEA]})


TEA_LINE = st("Trà xanh đóng chai: được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))
CARD_PLAIN = st("Thẻ điện thoại: được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))


async def test_the_check_records_a_product_no_statement_names():
    gateway = FakeLLMGateway({"verify": verdicts(True)})
    nodes = make_nodes(agent_deps(gateway), None)
    one = turn(statements=[TEA_LINE])
    out = await nodes["agent_check"](agent_state(selected_products=TWO, agent_chunks=CHUNKS, agent_turn=one,
                                                 agent_turns=[one]))
    assert out["agent_review"]["uncovered"] == ["The dien thoai"] and out["agent_review"]["flagged"] == []
    both = turn(statements=[TEA_LINE, CARD_PLAIN])
    out = await nodes["agent_check"](agent_state(selected_products=TWO, agent_chunks=CHUNKS, agent_turn=both,
                                                 agent_turns=[both]))
    assert not out["agent_review"].get("uncovered")


async def test_a_product_asked_about_in_the_question_back_is_covered():
    gateway = FakeLLMGateway({"verify": verdicts(True)})
    nodes = make_nodes(agent_deps(gateway), None)
    asks = turn(statements=[TEA_LINE], clarification="Thẻ điện thoại là thẻ viễn thông hay thẻ quà tặng?")
    out = await nodes["agent_check"](agent_state(selected_products=TWO, agent_chunks=CHUNKS, agent_turn=asks,
                                                 agent_turns=[asks]))
    assert not out["agent_review"].get("uncovered")


async def test_the_revision_is_told_which_product_is_missing_and_rechecked():
    gateway = FakeLLMGateway({"answer": [turn(statements=[TEA_LINE])]})
    nodes = make_nodes(agent_deps(gateway), None)
    review = {"verdicts": [], "flagged": [], "revised": False, "uncovered": ["The dien thoai"]}
    one = turn(statements=[TEA_LINE])
    out = await nodes["agent_revise"](agent_state(selected_products=TWO, agent_chunks=CHUNKS, agent_turn=one,
                                                  agent_turns=[one], agent_review=review))
    assert "Chưa có statement nào nói riêng về sản phẩm: The dien thoai" in gateway.calls[0]["user"]
    assert out["agent_review"]["uncovered"] == ["The dien thoai"] and out["agent_review"]["revised"] is True


async def test_a_product_still_missing_is_named_in_the_answer_and_needs_an_expert():
    nodes = make_nodes(agent_deps(FakeLLMGateway({})), None)
    one = turn(statements=[TEA_LINE])
    kept = verify_statements(AgentTurn.model_validate(one), CHUNKS, "Q?")[0]
    state = agent_state(selected_products=TWO, agent_chunks=CHUNKS, agent_turn=one, agent_kept=kept,
                        agent_dropped=[], agent_searches=[],
                        agent_review={"verdicts": [], "flagged": [], "revised": True, "uncovered": ["The dien thoai"]})
    out = (await nodes["agent_respond"](state))["response"]
    assert out["status"] == "answered" and out["answer"].endswith("Chưa có kết luận cho: The dien thoai.")
    assert out["needs_expert"] is True and out["confidence"] < 0.8


async def test_the_graph_revises_once_when_a_product_is_left_out():
    content = retrieved("chunk-a", .8).content
    zero = qi(content, "Thuế suất 0%")
    first = turn(statements=[st("Trà xanh đóng chai xuất khẩu áp dụng thuế suất 0%.", ("C1", zero))])
    second = turn(statements=[st("Trà xanh đóng chai xuất khẩu áp dụng thuế suất 0%.", ("C1", zero)),
                              st("Thẻ điện thoại xuất khẩu áp dụng thuế suất 0%.", ("C1", zero))])
    gateway = base_gateway(answer=[first, second], verify=verdicts(True, True))
    retrieval = GraphRulesRetrieval([retrieved("chunk-a", .8)])
    result = await run_tax_qa({**request(), "selected_products": TWO},
                              agent_deps(gateway, retrieval, tax_qa_vat_rules_enabled=True))
    agent_calls = [c["user"] for c in gateway.calls if c["schema"] == "AgentTurn"]
    assert len(agent_calls) == 2 and "sản phẩm: The dien thoai" in agent_calls[1]  # research, then one revision
    assert "Thẻ điện thoại" in result["answer"] and "Chưa có kết luận cho" not in result["answer"]
