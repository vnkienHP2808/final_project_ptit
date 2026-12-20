"""Agent answer (spec 2026-10-31-agent-answer): one model researches and answers; a checker only gives feedback."""

import asyncio
import json
import time
from datetime import date

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.graphs.tax_qa.schemas import IntentResult
from app.infrastructure.llm.gateway import ToolCall, ToolStep, function_tool
from app.modules.tax_qa.domain.attachments import file_known, file_sources
from app.modules.tax_qa.domain.citations import quote_in_source, source_quote_blocks_v2
from app.modules.tax_qa.domain.clarification import QUESTIONS
from app.modules.tax_qa.domain.products import product_snapshot
from app.modules.tax_qa.domain.task_context import task_for_turn
from app.modules.tax_qa.workflows.agent_answer import (
    AMOUNT_LOST_NOTE,
    FIELD_GUIDE,
    AgentAnswer,
    AgentTurn,
    CheckResult,
    amount_lost,
    checked_options,
    has_time,
    numbered,
    passage_entry,
    point_lead,
    quote_blocks,
    quoted_chunks,
    readable,
    render_answer,
    verify_statements,
)
from app.modules.tax_qa.workflows.agent_tools import TOOLS, document_number
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.law_tools import consolidated_copy, covers, named_document, title_key
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.nodes.agent import (
    FLAGGED_KEPT_CAVEAT,
    FLAGGED_UNREVISED_CAVEAT,
    build_response_fields,
)
from app.modules.tax_qa.workflows.nodes.common import (
    INSUFFICIENT_CONFIDENCE_CAP,
    NO_BASIS_ANSWER,
    SUPPORT_UNCHECKED_CAVEAT,
)
from app.prompts.registry import load_prompt, render_prompt
from app.shared.errors import JevUnavailableError, LLMError, RetrievalError
from app.shared.tracing import TraceContext
from tests.conftest import FakeLLMGateway
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, request, retrieved
from tests.unit.test_tax_qa_graph import deps as graph_deps

SPIKE_OPENING = ("Bạn là trợ lý thuế/kế toán cho doanh nghiệp Việt Nam. Bạn tự nghiên cứu rồi trả lời, CHỈ dựa trên "
                 "NGUỒN.")


def turn(**fields):
    """An AgentTurn wire dict; every field is present, as strict JSON requires."""
    return {"cases": [], "searches": [], "statements": [], "clarification": None, "clarification_field": None,
            "clarification_options": [], "missing": [], **fields}


def test_flag_defaults_off_with_spike_limits():
    settings = Settings(_env_file=None)
    assert settings.tax_qa_agent_answer_enabled is False
    assert settings.tax_qa_agent_extra_context_tokens == 3000
    assert (settings.tax_qa_agent_call_seconds, settings.tax_qa_agent_search_seconds,
            settings.tax_qa_agent_check_seconds, settings.tax_qa_agent_revise_seconds) == (13.0, 2.5, 5.0, 10.0)


def test_agent_turn_accepts_a_question_with_options_and_rejects_unknown_fields():
    parsed = AgentTurn.model_validate(turn(
        clarification="Khoản giảm là loại nào?", clarification_field="transaction_type",
        clarification_options=[{"choice": "Chiết khấu thương mại", "evidence": {"label": "C1", "quote_index": 2}}]))
    assert parsed.clarification_options[0].evidence.label == "C1"
    with pytest.raises(ValidationError):
        AgentTurn.model_validate(turn(extra=1))
    with pytest.raises(ValidationError):
        AgentTurn.model_validate(turn(clarification_field="not_a_field"))


def test_check_result_is_one_verdict_per_statement():
    parsed = CheckResult.model_validate({"verdicts": [{"statement": 1, "supported": False, "problem": "sai"}]})
    assert parsed.verdicts[0].supported is False


def test_answer_prompt_keeps_the_spike_text_and_lists_every_field_from_the_table():
    system, user = render_prompt("agent_answer", "v1", fields=FIELD_GUIDE, on_date="2026-10-26", company="{}",
                                 question="Q?", rounds_left="2", previous="", context="[C1] ...")
    assert system.startswith(SPIKE_OPENING)
    assert "5. missing: phần của câu hỏi mà NGUỒN vẫn không có sau khi đã tìm; không có thì []." in system
    for name in QUESTIONS:
        assert f"- {name}: " in system
    assert user.startswith("Ngày áp dụng: 2026-10-26\nHồ sơ doanh nghiệp: {}\nCâu hỏi: Q?\nSố lượt tìm còn lại: 2")
    assert user.endswith("NGUỒN:\n[C1] ...")


def test_revise_prompt_has_the_same_system_as_the_answer_prompt():
    assert load_prompt("agent_revise", "v1")[0] == load_prompt("agent_answer", "v1")[0]
    assert load_prompt("agent_revise", "v2")[0] == load_prompt("agent_answer", "v2")[0]


UNCITED_RULE = ("   - Mỗi statement phải có ít nhất một [C#][Q#] trong evidence. Điều NGUỒN không có (kể cả câu kiểu "
                "\"nguồn không nêu …\") ghi vào missing, không viết thành statement.\n")


@pytest.mark.parametrize("name", ["agent_answer", "agent_revise"])
def test_v2_adds_only_the_uncited_statement_rule_to_v1(name):
    v1, v2 = load_prompt(name, "v1"), load_prompt(name, "v2")
    assert v2[1] == v1[1]  # same user template
    anchor = "   - Không nêu số tiền, mức, tỉ lệ, thời hạn nào không có trong câu nguồn được trích.\n"
    assert v2[0] == v1[0].replace(anchor, anchor + UNCITED_RULE)


def test_the_agent_prompt_defaults_to_v1():
    assert Settings(_env_file=None).tax_qa_agent_prompt_version == "v1"


@pytest.mark.parametrize("version", ["v1", "v2"])
async def test_research_and_revise_use_the_configured_prompt_version(version):
    gateway = FakeLLMGateway({"answer": [ANSWER, ANSWER]})
    await run("agent_research", gateway, agent_state(), tax_qa_agent_prompt_version=version)
    review = {"verdicts": [], "flagged": [{"statement": 1, "text": WIDE["text"], "problem": "x"}], "revised": False}
    await run("agent_revise", gateway, checked_state([WIDE], agent_review=review), tax_qa_agent_prompt_version=version)
    assert len(gateway.calls) == 2
    assert all((UNCITED_RULE in c["system"]) == (version == "v2") for c in gateway.calls)


def test_check_prompt_is_the_spike_checker():
    system, _ = load_prompt("agent_check", "v1")
    assert system.startswith("Bạn kiểm độc lập từng statement của một câu trả lời thuế/kế toán")
    assert system.endswith("Trả đúng một verdict cho mỗi statement.")


CONTENT = ("Điều 5. Khấu trừ thuế\nThuế GTGT đầu vào được khấu trừ khi có hóa đơn hợp pháp.\n"
           "Xe dưới 9 chỗ chỉ được khấu trừ phần giá đến 1,6 tỷ đồng.")
OTHER = "Điều 6. Hoàn thuế\nCơ sở kinh doanh được hoàn thuế khi số thuế đầu vào chưa khấu trừ hết."


def chunk(label="C1", content=CONTENT, chunk_id="k1", path="Điều 5"):
    return {"label": label, "chunk_id": chunk_id, "document_number": "99/2099/TT-TEST", "document_title": "Mẫu",
            "structure_path": path, "content": content, "token_count": 40}


def qi(content, needle):
    """1-based index of the source sentence holding `needle`, as the model would cite it."""
    return next(i for i, q in enumerate(source_quote_blocks_v2(content), 1) if needle in q)


def st(text, *refs):
    return {"text": text, "evidence": [{"label": lab, "quote_index": i} for lab, i in refs]}


CHUNKS = quoted_chunks([chunk(), chunk("C2", OTHER, "k2", "Điều 6")])
INVOICE_Q = qi(CONTENT, "hóa đơn hợp pháp")
CAR_Q = qi(CONTENT, "1,6 tỷ")


def test_numbered_writes_each_sentence_with_its_index():
    assert numbered(CHUNKS)[0]["content"].splitlines()[INVOICE_Q - 1].startswith(f"[Q{INVOICE_Q}] ")


def test_a_statement_keeps_its_verbatim_quote_and_bad_refs_are_dropped():
    kept, dropped = verify_statements(AgentTurn.model_validate(turn(statements=[
        st("Được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q)),
        st("Sai nhãn.", ("C9", 1)),
        st("Sai số câu.", ("C1", 99)),
        st("Một ref đúng, một ref sai.", ("C1", INVOICE_Q), ("C9", 1)),
    ])), CHUNKS, "Q?")
    assert [k["text"] for k in kept] == ["Được khấu trừ khi có hóa đơn hợp pháp."]
    assert kept[0]["refs"] == [["C1", INVOICE_Q]]
    assert kept[0]["quotes"] == [source_quote_blocks_v2(CONTENT)[INVOICE_Q - 1]]
    assert [d["reason"] for d in dropped] == ["citation_not_in_sources"] * 3


def test_an_amount_must_be_in_the_question_or_the_cited_quote():
    statements = [st("Chỉ khấu trừ phần giá đến 1,6 tỷ đồng.", ("C1", CAR_Q)),
                  st("Xe giá 2 tỷ đồng vượt ngưỡng.", ("C1", CAR_Q))]
    kept, dropped = verify_statements(AgentTurn.model_validate(turn(statements=statements)), CHUNKS, "Q?")
    assert [k["text"] for k in kept] == ["Chỉ khấu trừ phần giá đến 1,6 tỷ đồng."]
    assert dropped == [{"text": "Xe giá 2 tỷ đồng vượt ngưỡng.", "reason": "amount_not_in_quotes",
                        "amounts": [2_000_000_000]}]
    kept, _ = verify_statements(AgentTurn.model_validate(turn(statements=statements)), CHUNKS,
                                "Mua xe giá 2 tỷ đồng thì sao?")
    assert len(kept) == 2


# A point split at its semicolons (Nghị định 310/2025, Điều 1 khoản 14 điểm b, shortened): the fine in its first
# quote, the user's case in its last (g2_034, 18/12).
FINES = ("“3. Hành vi không lập hóa đơn theo quy định bị xử phạt như sau: a) Phạt cảnh cáo đối với hành vi không lập "
         "hóa đơn đối với hàng mẫu; xuất hàng cho vay 01 số hóa đơn;\n"
         "b) Phạt tiền từ 1.000.000 đồng đến 2.000.000 đồng trong trường hợp không lập hóa đơn đối với hàng mẫu;\n"
         "hàng hóa dùng để cho, biếu, tặng;\n"
         "xuất hàng cho vay từ 02 số hóa đơn đến dưới 10 số hóa đơn và trường hợp không lập hóa đơn khi bán hàng hóa, "
         "cung cấp dịch vụ theo quy định 01 số hóa đơn;\n"
         "c) Phạt tiền từ 2.000.000 đồng đến 10.000.000 đồng trong trường hợp không lập hóa đơn đối với hàng mẫu;\n"
         "xuất hàng cho vay từ 10 số hóa đơn đến dưới 50 số hóa đơn và trường hợp không lập hóa đơn khi bán hàng hóa, "
         "cung cấp dịch vụ theo quy định từ 02 số hóa đơn đến dưới 10 số hóa đơn;")
FINE_QUOTES = quote_blocks(FINES)


def fq(needle):
    return next(i for i, q in enumerate(FINE_QUOTES, 1) if needle in q)


def test_point_lead_finds_the_opening_quote_of_the_same_point_only():
    one, two = fq("dịch vụ theo quy định 01 số hóa đơn"), fq("từ 02 số hóa đơn đến dưới 10 số hóa đơn;")
    assert point_lead(FINE_QUOTES, one - 1) == fq("b) Phạt tiền") - 1
    assert point_lead(FINE_QUOTES, two - 1) == fq("c) Phạt tiền") - 1
    assert point_lead(FINE_QUOTES, fq("b) Phạt tiền") - 1) is None  # a point marker opens its own point
    assert point_lead(FINE_QUOTES, 0) is None


def test_an_item_of_a_split_point_reads_the_amounts_of_its_own_point():
    sources = quoted_chunks([chunk("C1", FINES)])
    one, lead = fq("dịch vụ theo quy định 01 số hóa đơn"), fq("b) Phạt tiền")
    right = st("Không lập 01 hóa đơn khi bán hàng bị phạt từ 1.000.000 đồng đến 2.000.000 đồng.", ("C1", one))
    other_point = st("Không lập 01 hóa đơn khi bán hàng bị phạt từ 2.000.000 đồng đến 10.000.000 đồng.", ("C1", one))
    kept, dropped = verify_statements(AgentTurn.model_validate(turn(statements=[right, other_point])), sources, "Q?")
    assert [k["text"] for k in kept] == [right["text"]]
    assert kept[0]["refs"] == [["C1", lead], ["C1", one]]  # the citation shows the fine with the case
    assert kept[0]["quotes"][0].startswith("b) Phạt tiền từ 1.000.000 đồng")
    assert dropped[0]["reason"] == "amount_not_in_quotes" and dropped[0]["amounts"] == [10_000_000]


def test_a_cited_quote_with_its_own_amount_or_its_lead_already_cited_is_not_doubled():
    sources = quoted_chunks([chunk("C1", FINES)])
    one, lead = fq("dịch vụ theo quy định 01 số hóa đơn"), fq("b) Phạt tiền")
    both = st("Mức phạt từ 1.000.000 đồng đến 2.000.000 đồng.", ("C1", lead), ("C1", one))
    alone = st("Mức phạt từ 1.000.000 đồng đến 2.000.000 đồng.", ("C1", lead))
    kept, _ = verify_statements(AgentTurn.model_validate(turn(statements=[both, alone])), sources, "Q?")
    assert [k["refs"] for k in kept] == [[["C1", lead], ["C1", one]], [["C1", lead]]]


def test_options_keep_only_valid_sources_and_need_at_least_two():
    def options(*refs):
        return AgentTurn.model_validate(turn(clarification="Loại nào?", clarification_field="purpose",
                                             clarification_options=[{"choice": f"O{n}", "evidence": {
                                                 "label": lab, "quote_index": i}} for n, (lab, i) in enumerate(refs)]))
    good = checked_options(options(("C1", INVOICE_Q), ("C2", 1), ("C9", 1)), CHUNKS)
    assert [(o["choice"], o["label"]) for o in good] == [("O0", "C1"), ("O1", "C2")]
    assert good[0]["quote"] == source_quote_blocks_v2(CONTENT)[INVOICE_Q - 1]
    assert checked_options(options(("C1", INVOICE_Q), ("C9", 1)), CHUNKS) == []
    many = checked_options(options(*[("C1", INVOICE_Q)] * 6), CHUNKS)
    assert len(many) == 4


def test_render_lists_statements_with_labels_and_the_missing_line_only():
    kept = [{"text": "A.", "refs": [["C1", 1], ["C1", 2], ["C2", 1]], "quotes": ["x", "y", "z"]}]
    assert render_answer(kept, ["phần B"]) == "A. [C1][C2]\n\nNguồn trong kho chưa có: phần B"
    assert render_answer(kept, []) == "A. [C1][C2]"


def test_time_budget_reads_the_graph_start():
    assert has_time({}, 55, 999) is True  # no start recorded: nothing to measure against
    assert has_time({"graph_started_at": time.perf_counter()}, 55, 30) is True
    assert has_time({"graph_started_at": time.perf_counter() - 40}, 55, 30) is False


FOUND = "Điều 9. Hồ sơ\nHồ sơ tiêu hủy gồm biên bản kiểm kê và quyết định tiêu hủy."


class SearchRetrieval:
    """Fake retrieval for the agent's searches: one new passage, or a failure."""

    def __init__(self, fail=False):
        self.fail, self.queries = fail, []

    async def hybrid_search(self, query, keywords, **kwargs):
        self.queries.append(query)
        if self.fail:
            raise RetrievalError("down")
        return [retrieved("k1", .9, content=CONTENT), retrieved("k9", .9, path="Điều 9", content=FOUND)]

    async def rerank(self, query, candidates, top_k=None):
        return candidates[:top_k]

    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        return chunks


def agent_deps(gateway, retrieval=None, **settings):
    d = graph_deps(gateway, retrieval or SearchRetrieval())
    d.settings = d.settings.model_copy(update={"tax_qa_agent_answer_enabled": True, "enable_jev": False,
                                               "relevance_threshold": 0.0, **settings})
    return d


def agent_state(**extra):
    return {"question": "Hàng hết hạn tiêu hủy cần hồ sơ gì?", "on_date": date(2026, 10, 26),
            "company_context": {"business_type": "Công ty TNHH"}, "context_chunks": [chunk()],
            "source_type": "legal", "graph_started_at": time.perf_counter(), **extra}


SEARCH = {"query": "hồ sơ tiêu hủy hàng hóa", "tax_type": "CIT"}
ANSWER = turn(statements=[st("Được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))])


async def research(gateway, retrieval=None, state=None, **settings):
    nodes = make_nodes(agent_deps(gateway, retrieval, **settings), None)
    return await nodes["agent_research"](state or agent_state())


async def test_one_turn_without_searches_answers_from_the_numbered_context():
    gateway = FakeLLMGateway({"answer": [ANSWER]})
    out = await research(gateway)
    assert len(gateway.calls) == 1 and gateway.calls[0]["schema"] == "AgentTurn"
    user = gateway.calls[0]["user"]
    assert "Số lượt tìm còn lại: 2" in user and f"[Q{INVOICE_Q}] " in user and "Thuế GTGT đầu vào được khấu trừ" in user
    assert out["agent_turn"]["statements"][0]["text"] == "Được khấu trừ khi có hóa đơn hợp pháp."
    assert [c["label"] for c in out["agent_chunks"]] == ["C1"] and out["agent_searches"] == []


async def test_a_search_appends_the_new_passage_and_asks_again_with_the_draft():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH]), ANSWER]})
    retrieval = SearchRetrieval()
    out = await research(gateway, retrieval)
    assert retrieval.queries and retrieval.queries[0].startswith("hồ sơ tiêu hủy hàng hóa")
    assert [(c["label"], c["chunk_id"]) for c in out["agent_chunks"]] == [("C1", "k1"), ("C2", "k9")]
    assert out["agent_chunks"][0]["content"] == CONTENT  # the old passage is untouched
    second = gateway.calls[1]["user"]
    assert "Số lượt tìm còn lại: 1" in second and "BẢN NHÁP LƯỢT TRƯỚC CỦA BẠN" in second and "[C2]" in second
    assert out["agent_searches"][0]["added"] and len(out["agent_turns"]) == 2


async def test_after_the_last_search_round_the_model_must_answer():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH]), turn(searches=[SEARCH]), ANSWER]})
    out = await research(gateway)
    assert len(gateway.calls) == 3
    assert "Số lượt tìm còn lại: 0 (không còn lượt tìm: searches phải là [])" in gateway.calls[2]["user"]
    assert out["agent_turn"] == ANSWER


async def test_a_late_turn_skips_the_search_and_keeps_the_current_turn():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH], statements=ANSWER["statements"])]})
    out = await research(gateway, state=agent_state(graph_started_at=time.perf_counter() - 40))  # 15 s < 2.5 + 13 + 5
    assert len(gateway.calls) == 1
    assert out["agent_searches"] == [{"round": 1, "skipped": "time_budget"}]
    assert out["agent_turn"]["statements"] == ANSWER["statements"]


async def test_a_search_round_also_leaves_time_for_the_check():
    """14/11 (406 saved Luna turns): a round started with 15-20 s left often timed out, and the check after it was
    skipped; the round now runs only if the search, the next turn and the check all fit."""
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH], statements=ANSWER["statements"])]})
    out = await research(gateway, state=agent_state(graph_started_at=time.perf_counter() - 37))  # 18 s < 20.5 s
    assert len(gateway.calls) == 1 and out["agent_searches"] == [{"round": 1, "skipped": "time_budget"}]
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH]), ANSWER]})
    out = await research(gateway, state=agent_state(graph_started_at=time.perf_counter() - 33))  # 22 s >= 20.5 s
    assert len(gateway.calls) == 2


class DiskFailRetrieval(SearchRetrieval):
    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        raise OSError("disk")


async def test_an_oserror_during_a_search_drops_the_round():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH], statements=ANSWER["statements"])]})
    out = await research(gateway, DiskFailRetrieval())
    assert "response" not in out and out["agent_searches"] == [{"round": 1, "failed": "retrieval"}]


async def test_a_failed_search_keeps_the_current_turn():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH], statements=ANSWER["statements"])]})
    out = await research(gateway, SearchRetrieval(fail=True))
    assert "response" not in out and out["agent_searches"] == [{"round": 1, "failed": "retrieval"}]
    assert out["agent_turn"]["statements"] == ANSWER["statements"]


def failing(_user):
    raise LLMError("provider down")


async def test_a_failed_first_turn_is_an_error_answer():
    out = await research(FakeLLMGateway({"answer": failing}))
    assert out["response"]["status"] == "error" and out["response"]["error_code"] == "answer_unavailable"


async def test_a_failed_turn_after_a_search_keeps_the_previous_turn():
    calls = iter([turn(searches=[SEARCH], statements=ANSWER["statements"])])

    def first_then_fail(_user):
        try:
            return next(calls)
        except StopIteration:
            raise LLMError("provider down") from None

    out = await research(FakeLLMGateway({"answer": first_then_fail}))
    assert "response" not in out and out["agent_turn"]["statements"] == ANSWER["statements"]


GOOD = st("Được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))
WIDE = st("Mọi khoản chi đều được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))


def checked_state(statements, **extra):
    return agent_state(agent_chunks=CHUNKS, agent_turn=turn(statements=statements),
                       agent_turns=[turn(statements=statements)], **extra)


def verdicts(*supported, problem="mở rộng quá câu nguồn"):
    return {"verdicts": [{"statement": n, "supported": ok, "problem": "" if ok else problem}
                         for n, ok in enumerate(supported, 1)]}


async def run(node, gateway, state, **settings):
    return await make_nodes(agent_deps(gateway, **settings), None)[node](state)


async def test_check_keeps_code_checked_statements_and_records_flags_without_deleting():
    gateway = FakeLLMGateway({"verify": verdicts(True, False)})
    out = await run("agent_check", gateway, checked_state([GOOD, WIDE, st("Sai nhãn.", ("C9", 1))]))
    assert [k["text"] for k in out["agent_kept"]] == [GOOD["text"], WIDE["text"]]
    assert out["agent_dropped"][0]["reason"] == "citation_not_in_sources"
    assert out["agent_review"]["flagged"] == [{"statement": 2, "text": WIDE["text"],
                                               "problem": "mở rộng quá câu nguồn"}]
    assert out["agent_review"]["dropped"] == [{"text": "Sai nhãn.", "reason": "citation_not_in_sources"}]
    checker_input = gateway.calls[0]["user"]
    assert "Sai nhãn." not in checker_input  # the checker sees only what code kept
    assert "Statement 2: Mọi khoản chi" in checker_input
    assert "- Điều 5. Khấu trừ thuế Thuế GTGT đầu vào được khấu trừ" in checker_input


async def test_check_ignores_a_verdict_for_a_statement_that_does_not_exist():
    out = await run("agent_check", FakeLLMGateway({"verify": verdicts(True, False, False)}), checked_state([GOOD]))
    assert out["agent_review"]["flagged"] == []


async def test_check_without_statements_does_not_call_the_checker():
    gateway = FakeLLMGateway({})
    out = await run("agent_check", gateway, checked_state([st("Sai nhãn.", ("C9", 1))]))
    assert out["agent_kept"] == [] and gateway.calls == []
    # Nothing was left to check: what the revision writes reaches the user as unchecked (SUPPORT_UNCHECKED_CAVEAT).
    assert out["agent_review"] == {"skipped": "no_statements", "flagged": [],
                                   "dropped": [{"text": "Sai nhãn.", "reason": "citation_not_in_sources"}]}


async def test_check_without_any_statement_has_no_review():
    out = await run("agent_check", FakeLLMGateway({}), checked_state([]))
    assert out["agent_review"] is None


async def test_a_statement_citing_nothing_is_not_sent_back():
    # "Nguồn không nêu …" with no [C#][Q#] (002, 012, 022, 044 on 11/11): a revision cannot ground it.
    uncited = st("Nguồn hiện có không nêu thời điểm kê khai.")
    out = await run("agent_check", FakeLLMGateway({"verify": verdicts(True)}), checked_state([GOOD, uncited]))
    assert out["agent_dropped"] == [{"text": uncited["text"], "reason": "citation_not_in_sources"}]
    assert "dropped" not in out["agent_review"]
    out = await run("agent_check", FakeLLMGateway({}), checked_state([uncited]))
    assert out["agent_review"] is None


async def test_check_without_a_dropped_statement_records_no_drop():
    out = await run("agent_check", FakeLLMGateway({"verify": verdicts(True)}), checked_state([GOOD]))
    assert "dropped" not in out["agent_review"]


async def test_revise_tells_the_model_which_statements_code_removed_and_why():
    computed = st("Phần vượt là 0,4 tỷ đồng.", ("C1", CAR_Q))
    dropped = [{"text": computed["text"], "reason": "amount_not_in_quotes"},
               {"text": "Sai nhãn.", "reason": "citation_not_in_sources"}]
    review = {"verdicts": [], "flagged": [], "revised": False, "dropped": dropped}
    gateway = FakeLLMGateway({"answer": [turn(statements=[GOOD])]})
    out = await run("agent_revise", gateway, checked_state([GOOD, computed], agent_review=review))
    user = gateway.calls[0]["user"]
    assert f"- Statement «{computed['text']}» đã bị code loại khỏi câu trả lời: " in user
    assert "số tiền không có trong câu hỏi hay trong câu nguồn được trích" in user
    assert "- Statement «Sai nhãn.» đã bị code loại khỏi câu trả lời: " in user
    assert "[C#][Q#] không có trong NGUỒN" in user
    assert out["agent_review"]["revised"] is True and [k["text"] for k in out["agent_kept"]] == [GOOD["text"]]


async def test_a_revision_after_an_unchecked_drop_is_answered_with_the_unchecked_caveat():
    review = {"skipped": "no_statements", "flagged": [], "revised": True,
              "dropped": [{"text": "Sai nhãn.", "reason": "citation_not_in_sources"}]}
    out = fields([GOOD], review)
    assert out["status"] == "answered" and out["caveats"] == [SUPPORT_UNCHECKED_CAVEAT] and out["needs_expert"]


async def test_the_graph_revises_once_when_code_removes_a_statement():
    content = retrieved("chunk-a", .8).content
    zero = qi(content, "Thuế suất 0%")
    rule = st("Hàng xuất khẩu áp dụng thuế suất 0%.", ("C1", zero))
    computed = st("Thuế phải nộp trên lô 2 tỷ đồng là 0 đồng.", ("C1", zero))
    gateway = base_gateway(answer=[turn(statements=[rule, computed]), turn(statements=[rule])], verify=verdicts(True))
    result = await run_tax_qa(request(), agent_deps(gateway, FakeRetrieval([retrieved("chunk-a", .8)])))
    agent_calls = [c["user"] for c in gateway.calls if c["schema"] == "AgentTurn"]
    assert len(agent_calls) == 2 and f"«{computed['text']}» đã bị code loại" in agent_calls[1]
    assert result["status"] == "answered" and "lô 2 tỷ" not in result["answer"]
    assert result["citation_check"]["agent"]["revised"] is True


async def test_a_failed_or_late_checker_keeps_the_statements():
    out = await run("agent_check", FakeLLMGateway({"verify": failing}), checked_state([GOOD]))
    assert out["agent_review"] == {"failed": True, "flagged": []} and len(out["agent_kept"]) == 1
    late = checked_state([GOOD], graph_started_at=time.perf_counter() - 50)  # 5 s < 8 s
    out = await run("agent_check", FakeLLMGateway({}), late)
    assert out["agent_review"] == {"skipped": "time_budget", "flagged": []}


async def test_revise_sends_the_notes_once_and_checks_the_new_answer_again():
    review = {"verdicts": [], "flagged": [{"statement": 1, "text": WIDE["text"], "problem": "mở rộng"}],
              "revised": False}
    revised = turn(statements=[GOOD, st("Sai nhãn.", ("C9", 1))])
    gateway = FakeLLMGateway({"answer": [revised]})
    out = await run("agent_revise", gateway, checked_state([WIDE], agent_review=review))
    user = gateway.calls[0]["user"]
    assert "GÓP Ý CỦA NGƯỜI KIỂM TRA ĐỘC LẬP (có thể đúng hoặc sai):" in user
    assert f"- Statement 1 «{WIDE['text']}»: mở rộng" in user and "Số lượt tìm còn lại: 0" in user
    assert [k["text"] for k in out["agent_kept"]] == [GOOD["text"]]
    assert out["agent_dropped"][0]["reason"] == "citation_not_in_sources"
    assert out["agent_review"]["revised"] is True and len(out["agent_turns"]) == 2


async def test_revise_failure_or_lateness_keeps_the_checked_answer():
    review = {"verdicts": [], "flagged": [{"statement": 1, "text": WIDE["text"], "problem": "x"}], "revised": False}
    out = await run("agent_revise", FakeLLMGateway({"answer": failing}), checked_state([WIDE], agent_review=review))
    assert out == {"agent_review": {**review, "revise_failed": True}}
    late = checked_state([WIDE], agent_review=review, graph_started_at=time.perf_counter() - 46)  # 9 s < 10 s
    out = await run("agent_revise", FakeLLMGateway({}), late)
    assert out == {"agent_review": {**review, "revise_skipped": "time_budget"}}


async def test_the_revision_has_its_own_threshold_not_the_research_turn():
    """A revision (median 8.5 s) is shorter than a research turn (median 10.6 s): 11 s left still revises."""
    review = {"verdicts": [], "flagged": [{"statement": 1, "text": WIDE["text"], "problem": "x"}], "revised": False}
    state = checked_state([WIDE], agent_review=review, graph_started_at=time.perf_counter() - 44)  # 11 s left
    gateway = FakeLLMGateway({"answer": [turn(statements=[GOOD])]})
    out = await run("agent_revise", gateway, state)
    assert len(gateway.calls) == 1 and out["agent_review"]["revised"] is True


QUESTION = {"clarification": "Giao dịch thuộc loại nào?", "clarification_field": "transaction_type",
            "clarification_options": [{"choice": "Hóa đơn", "evidence": {"label": "C1", "quote_index": INVOICE_Q}},
                                      {"choice": "Hoàn thuế", "evidence": {"label": "C2", "quote_index": 1}}]}


def fields(statements=(), review=None, **wire):
    current = AgentTurn.model_validate(turn(statements=list(statements), **wire))
    kept, dropped = verify_statements(current, CHUNKS, "Q?")
    return build_response_fields(current, kept, dropped, review, CHUNKS, [])


def test_an_answer_with_a_question_is_answered_and_carries_the_choices():
    out = fields([GOOD], {"verdicts": [], "flagged": [], "revised": False}, missing=["phần hoàn thuế"], **QUESTION)
    assert out["status"] == "answered"
    assert out["answer"] == f"{GOOD['text']} [C1]\n\nNguồn trong kho chưa có: phần hoàn thuế"
    assert out["clarification"] == "Giao dịch thuộc loại nào?" and out["clarification_field"] == "transaction_type"
    assert out["clarification_options"] == [{"choice": "Hóa đơn", "rate": None, "label": "C1"},
                                            {"choice": "Hoàn thuế", "rate": None, "label": "C2"}]
    assert {c["chunk_id"] for c in out["citations"]} == {"k1", "k2"}
    assert out["needs_expert"] is True and out["confidence"] == INSUFFICIENT_CONFIDENCE_CAP  # missing ⇒ expert


def test_a_clean_answer_has_full_confidence_and_no_caveat():
    out = fields([GOOD], {"verdicts": [], "flagged": [], "revised": False})
    assert (out["status"], out["confidence"], out["needs_expert"], out["caveats"]) == ("answered", 0.8, False, [])
    assert "clarification" not in out


def test_a_question_without_a_field_still_waits_for_a_reply():
    out = fields([GOOD], {"verdicts": [], "flagged": [], "revised": False}, clarification="Loại nào?")
    assert out["clarification_field"] == "details" and out["clarification_options"] is None


def test_no_statement_with_a_question_is_needs_clarification():
    out = fields([], None, **QUESTION)
    assert (out["status"], out["answer"]) == ("needs_clarification", "Giao dịch thuộc loại nào?")


def test_no_statement_and_no_question_is_insufficient_evidence():
    out = fields([], None, missing=["hồ sơ"])
    assert out["status"] == "insufficient_evidence"
    assert out["answer"] == NO_BASIS_ANSWER + "\n\nNguồn trong kho chưa có: hồ sơ"


@pytest.mark.parametrize(("review", "caveat"), [
    ({"failed": True, "flagged": []}, SUPPORT_UNCHECKED_CAVEAT),
    ({"skipped": "time_budget", "flagged": []}, SUPPORT_UNCHECKED_CAVEAT),
    ({"flagged": [{"statement": 1, "text": GOOD["text"], "problem": "x"}], "revised": True}, FLAGGED_KEPT_CAVEAT),
    ({"flagged": [{"statement": 1, "text": GOOD["text"], "problem": "x"}], "revised": False,
      "revise_skipped": "time_budget"}, FLAGGED_UNREVISED_CAVEAT),
])
def test_an_unchecked_or_still_flagged_answer_says_so(review, caveat):
    out = fields([GOOD], review)
    assert out["caveats"] == [caveat] and out["needs_expert"] is True


def test_a_flag_the_model_fixed_leaves_no_caveat():
    review = {"flagged": [{"statement": 1, "text": WIDE["text"], "problem": "x"}], "revised": True}
    assert fields([GOOD], review)["caveats"] == []


def test_the_answered_question_is_owed_to_the_next_turn():
    out = fields([GOOD], {"verdicts": [], "flagged": [], "revised": False}, **QUESTION)
    frame = task_for_turn("t1", [], {}, out)
    assert frame["pending_field"] == "transaction_type"
    assert frame["pending_options"] == ["Hóa đơn", "Hoàn thuế"] and frame["pending_request_turn_ids"] == ["t1"]


def agent_turn_for(user):
    """Cite the passage sentence the fake retrieval returns, whatever its index."""
    content = retrieved("chunk-a", .8).content
    return turn(statements=[st("Hàng xuất khẩu áp dụng thuế suất 0%.", ("C1", qi(content, "Thuế suất 0%")))])


async def test_graph_with_the_flag_on_answers_through_the_agent_nodes():
    gateway = base_gateway(answer=agent_turn_for, verify=verdicts(True))
    d = agent_deps(gateway, FakeRetrieval([retrieved("chunk-a", .8)]))
    result = await run_tax_qa(request(), d)
    assert result["status"] == "answered" and result["answer"].endswith("[C1]")
    assert result["citations"][0]["chunk_id"] == "chunk-a"
    assert [c["schema"] for c in gateway.calls if c["task"] in {"answer", "verify"}] == ["AgentTurn", "CheckResult"]


async def test_graph_with_the_flag_on_and_no_passage_asks_without_calling_the_agent():
    gateway = base_gateway(answer=agent_turn_for, verify=verdicts(True))
    result = await run_tax_qa(request(), agent_deps(gateway, FakeRetrieval([])))
    assert result["status"] != "answered"
    assert not [c for c in gateway.calls if c["schema"] == "AgentTurn"]


async def test_graph_with_the_flag_off_never_calls_the_agent():
    gateway = base_gateway()
    d = graph_deps(gateway, FakeRetrieval([retrieved("chunk-a", .8)]))
    result = await run_tax_qa(request(), d)
    assert result["status"] == "answered"
    assert not [c for c in gateway.calls if c["schema"] in {"AgentTurn", "CheckResult"}]


# ---- fix wave (final review) ----

HISTORY = [{"role": "user", "content": "Mua xe 2 tỷ đồng thì khấu trừ thế nào?"},
           {"role": "assistant", "content": "Xe dùng để làm gì?", "clarification_field": "purpose"}]


async def test_a_reply_to_a_clarification_keeps_the_owed_request_in_every_prompt():
    state = agent_state(question="Xe chở nhân viên", history=HISTORY)
    owed = "Mua xe 2 tỷ đồng thì khấu trừ thế nào?\nBổ sung của người dùng: Xe chở nhân viên"
    gateway = FakeLLMGateway({"answer": [ANSWER]})
    await research(gateway, state=state)
    assert f"Câu hỏi: {owed}" in gateway.calls[0]["user"]
    amount = st("Xe giá 2 tỷ đồng vượt ngưỡng.", ("C1", CAR_Q))
    gateway = FakeLLMGateway({"verify": verdicts(True, False)})
    out = await run("agent_check", gateway, checked_state([GOOD, amount], question="Xe chở nhân viên",
                                                          history=HISTORY))
    assert len(out["agent_kept"]) == 2  # the 2 tỷ comes from the earlier turn
    assert owed in gateway.calls[0]["user"]
    review = {"verdicts": [], "flagged": [{"statement": 1, "text": GOOD["text"], "problem": "x"}], "revised": False}
    gateway = FakeLLMGateway({"answer": [turn(statements=[amount])]})
    revised = await run("agent_revise", gateway, checked_state([GOOD], question="Xe chở nhân viên", history=HISTORY,
                                                               agent_review=review))
    assert owed in gateway.calls[0]["user"] and len(revised["agent_kept"]) == 1


async def test_the_search_lanes_carry_the_owed_request():
    state = agent_state(question="Xe chở nhân viên", history=HISTORY)
    retrieval = SearchRetrieval()
    await research(FakeLLMGateway({"answer": [turn(searches=[SEARCH]), ANSWER]}), retrieval, state)
    assert "Mua xe 2 tỷ đồng" in retrieval.queries[0] and "Xe chở nhân viên" in retrieval.queries[0]


class SlowGateway(FakeLLMGateway):
    """Calls from the `slow_from`-th (0-based) on take a full second."""

    def __init__(self, responses, slow_from=0):
        super().__init__(responses)
        self.slow_from = slow_from

    async def structured_completion(self, task, system, user, schema, *args, **kwargs):
        if len(self.calls) >= self.slow_from:
            await asyncio.sleep(1)
        return await super().structured_completion(task, system, user, schema, *args, **kwargs)


# remaining 2.5 s minus the 2 s margin leaves 0.5 s for each bounded step; thresholds 0 so only the bound acts
TIGHT = {"chat_deadline_seconds": 2.5, "tax_qa_agent_call_seconds": 0, "tax_qa_agent_check_seconds": 0,
         "tax_qa_agent_search_seconds": 0, "tax_qa_agent_revise_seconds": 0}


def test_the_margin_defaults_to_two_seconds():
    assert Settings(_env_file=None).tax_qa_agent_margin_seconds == 2.0


async def test_a_later_model_turn_that_overruns_keeps_the_previous_turn():
    gateway = SlowGateway({"answer": [turn(searches=[SEARCH], statements=ANSWER["statements"]), ANSWER]}, 1)
    started = time.perf_counter()
    out = await research(gateway, **TIGHT)
    assert time.perf_counter() - started < 1
    assert "response" not in out and out["agent_turn"]["statements"] == ANSWER["statements"]
    assert len(out["agent_turns"]) == 1


async def test_a_search_that_overruns_is_dropped():
    class SlowRetrieval(SearchRetrieval):
        async def hybrid_search(self, query, keywords, **kwargs):
            await asyncio.sleep(1)
            return await super().hybrid_search(query, keywords, **kwargs)

    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH], statements=ANSWER["statements"])]})
    out = await research(gateway, SlowRetrieval(), **TIGHT)
    assert out["agent_searches"] == [{"round": 1, "failed": "timeout"}]
    assert len(gateway.calls) == 1 and out["agent_turn"]["statements"] == ANSWER["statements"]


async def test_a_checker_that_overruns_counts_as_failed():
    started = time.perf_counter()
    out = await run("agent_check", SlowGateway({"verify": verdicts(True)}), checked_state([GOOD]), **TIGHT)
    assert time.perf_counter() - started < 1
    assert out["agent_review"] == {"failed": True, "flagged": []} and len(out["agent_kept"]) == 1


async def test_a_revision_that_overruns_keeps_the_checked_answer():
    review = {"verdicts": [], "flagged": [{"statement": 1, "text": WIDE["text"], "problem": "x"}], "revised": False}
    out = await run("agent_revise", SlowGateway({"answer": [turn(statements=[GOOD])]}),
                    checked_state([WIDE], agent_review=review), **TIGHT)
    assert out == {"agent_review": {**review, "revise_failed": True}}


async def test_a_jev_failure_during_a_search_drops_the_round():
    class JevDown(SearchRetrieval):
        async def hybrid_search(self, query, keywords, **kwargs):
            raise JevUnavailableError("jev down")

    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH], statements=ANSWER["statements"])]})
    out = await research(gateway, JevDown())
    assert out["agent_searches"] == [{"round": 1, "failed": "jev"}]
    assert out["agent_turn"]["statements"] == ANSWER["statements"]


async def test_trace_events_have_a_duration_and_a_search_round_records_its_seconds():
    class SlowRetrieval(SearchRetrieval):
        async def hybrid_search(self, query, keywords, **kwargs):
            await asyncio.sleep(0.05)
            return await super().hybrid_search(query, keywords, **kwargs)

    trace = TraceContext(flow="tax_qa", session_id="s")
    d = agent_deps(FakeLLMGateway({"answer": [turn(searches=[SEARCH]), ANSWER]}), SlowRetrieval())
    out = await make_nodes(d, trace)["agent_research"](agent_state())
    event = next(e for e in trace.events if e.node_name == "agent_research" and e.output_excerpt)
    assert event.duration_ms >= 50
    assert out["agent_searches"][0]["seconds"] >= 0.0 and set(out["agent_searches"][0]) >= {"round", "added", "seconds"}


class EmptyExpand(FakeRetrieval):
    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        return []


async def test_graph_asks_instead_of_calling_the_agent_when_the_context_is_empty():
    gateway = base_gateway(answer=agent_turn_for, verify=verdicts(True))
    d = agent_deps(gateway, EmptyExpand([retrieved("chunk-a", .8)]))
    result = await run_tax_qa(request(), d)
    assert result["status"] != "answered"
    assert not [c for c in gateway.calls if c["schema"] == "AgentTurn"]


async def test_graph_keeps_user_guide_questions_on_the_old_path_with_the_flag_on():
    gateway = base_gateway(intent=IntentResult(intent="system_action", tax_type=None, confidence=0.9))
    retrieval = FakeRetrieval([retrieved("guide-1", 0.7, "Toàn văn",
                                         content="Hướng dẫn: Vào Thuế > Bảng kê > Xuất Excel để tải bảng kê.")])
    await run_tax_qa(request("Làm sao xuất bảng kê bán ra?"), agent_deps(gateway, retrieval))
    assert retrieval.search_calls[0]["source_type"] == "user_guide"
    assert not [c for c in gateway.calls if c["schema"] in {"AgentTurn", "CheckResult"}]


# --- quote blocks: a list whose last item carries the clause shared by every item (DIAGNOSIS 31/10, group 1)
SHARED_TAIL = ("Điều 7. Hồ sơ khoản chi\n13. Hồ sơ của một số khoản chi được quy định như sau:\n"
               "a) Đối với trường hợp mua sản phẩm nông nghiệp của người sản xuất trực tiếp bán ra; "
               "mua phế liệu của người trực tiếp thu nhặt; mua hàng hóa của cá nhân có doanh thu dưới ngưỡng chịu "
               "thuế, hồ sơ gồm: chứng từ chi trả tiền cho người bán; bảng kê thu mua do người đại diện ký.")
PLAIN_LIST = ("Điều 8. Đối tượng áp dụng\nThông tư này áp dụng đối với các đối tượng sau đây: cơ sở kinh doanh "
              "nộp thuế theo phương pháp khấu trừ; cơ sở kinh doanh nộp thuế theo phương pháp trực tiếp; "
              "tổ chức, cá nhân có liên quan đến việc quản lý thuế.")


def test_a_list_sharing_its_last_clause_is_one_quote():
    split = source_quote_blocks_v2(SHARED_TAIL)
    assert any(q.startswith("mua phế liệu") for q in split)  # the plain splitter cuts the list apart
    quotes = quote_blocks(SHARED_TAIL)
    holder = next(q for q in quotes if "người sản xuất trực tiếp bán ra" in q)
    # the producers' item and the documents it needs are now read together
    assert "mua phế liệu" in holder and "hồ sơ gồm: chứng từ chi trả tiền cho người bán" in holder
    assert all(quote_in_source(q, SHARED_TAIL) for q in quotes)


def test_a_list_without_a_shared_clause_keeps_its_items():
    assert quote_blocks(PLAIN_LIST) == source_quote_blocks_v2(PLAIN_LIST)


def test_context_and_searched_passages_use_the_joined_quotes():
    assert quoted_chunks([chunk(content=SHARED_TAIL)])[0]["quotes"] == quote_blocks(SHARED_TAIL)
    found = retrieved("k7", .9, content=SHARED_TAIL)
    assert passage_entry("C2", found)["quotes"] == quote_blocks(SHARED_TAIL)


async def test_the_research_trace_keeps_every_model_turn_in_full():
    trace = TraceContext(flow="test")
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH]), ANSWER]})
    await make_nodes(agent_deps(gateway), trace)["agent_research"](agent_state())
    summary = next(e for e in trace.events if e.node_name == "agent_research" and e.output_excerpt
                   and e.output_excerpt.startswith('{"turns"'))
    assert json.loads(summary.output_excerpt)["turn_outputs"] == [turn(searches=[SEARCH]), ANSWER]




def test_agent_prompts_carry_no_wording_of_the_eval_rubric():
    """No 4-word run of an eval `check` may appear in an agent prompt: the dev set must stay unseen (review 01/11
    caught a rubric phrase in the aspects item)."""
    from pathlib import Path

    from app.modules.tax_qa.domain.citations import normalize
    rubric = json.loads(Path("tests/eval/supermarket_qa.v1.json").read_text(encoding="utf-8"))["questions"]
    versions = ("v1", "v2", "v4", "v5", "v6", "v7")
    for name, version in [(n, v) for n in ("agent_answer", "agent_revise") for v in versions] + [
            ("agent_check", "v1")]:
        system, user = load_prompt(name, version)
        prompt = normalize(system + "\n" + user)
        for item in rubric:
            words = normalize(item["check"]).replace(";", " ").replace(",", " ").split()
            for i in range(len(words) - 3):
                assert " ".join(words[i:i + 4]) not in prompt, (name, item["id"], " ".join(words[i:i + 4]))


# --- ERP product: the shared product block reaches every agent prompt; nothing changes without a product
TEA = product_snapshot({"id": 2, "name": "Trà xanh đóng chai", "category": "Đồ uống", "rate": "8.00",
                        "treatment": "UNCLASSIFIED", "variants": [{"id": 5, "sku": "TX-500"}]})
PRODUCT_BLOCK = "SẢN PHẨM NGƯỜI DÙNG CHỌN TỪ ERP"


async def test_every_agent_prompt_carries_the_selected_product():
    review = {"verdicts": [], "flagged": [{"statement": 1, "text": WIDE["text"], "problem": "x"}], "revised": False}
    gateway = FakeLLMGateway({"answer": [ANSWER, turn(statements=[GOOD])], "verify": verdicts(True)})
    nodes = make_nodes(agent_deps(gateway), None)
    await nodes["agent_research"](agent_state(selected_products=[TEA]))
    await nodes["agent_check"](checked_state([GOOD], selected_products=[TEA]))
    await nodes["agent_revise"](checked_state([WIDE], agent_review=review, selected_products=[TEA]))
    assert [c["schema"] for c in gateway.calls] == ["AgentTurn", "CheckResult", "AgentTurn"]
    for call in gateway.calls:
        assert PRODUCT_BLOCK in call["user"] and "Trà xanh đóng chai" in call["user"] and "TX-500" in call["user"]


async def test_without_a_product_the_prompt_is_unchanged():
    gateway = FakeLLMGateway({"answer": [ANSWER]})
    await make_nodes(agent_deps(gateway), None)["agent_research"](agent_state())
    user = gateway.calls[0]["user"]
    assert PRODUCT_BLOCK not in user
    assert 'Hồ sơ doanh nghiệp: {"business_type": "Công ty TNHH"}\nCâu hỏi:' in user


async def test_the_graph_hands_the_chosen_product_to_the_agent():
    gateway = base_gateway(answer=agent_turn_for, verify=verdicts(True))
    d = agent_deps(gateway, FakeRetrieval([retrieved("chunk-a", .8)]))
    result = await run_tax_qa({**request("Sản phẩm này chịu thuế GTGT bao nhiêu?"), "selected_products": [TEA]}, d)
    assert result["status"] == "answered"
    agent_calls = [c for c in gateway.calls if c["schema"] in {"AgentTurn", "CheckResult"}]
    assert agent_calls and all("Trà xanh đóng chai" in c["user"] for c in agent_calls)



# --- prompt v4 (step 2, 15/11): ReAct/IRCoT form, a turn that still searches writes no answer (Báo cáo 7.5)
DRAFT_RULE = "   - Khi đang còn tìm (searches khác []), statements có thể là bản nháp.\n"
REACT_RULE = ("   - Khi còn tìm (searches khác []): chỉ điền cases và searches; statements, clarification_options và "
              "missing là [], clarification và clarification_field là null. Câu trả lời viết ở lượt sau, khi đã đọc "
              "nguồn mới.\n")
V4 = {"tax_qa_agent_prompt_version": "v4"}
SEARCHING = turn(cases=[{"case": "Hàng tiêu hủy", "source": None}], searches=[SEARCH])


@pytest.mark.parametrize("name", ["agent_answer", "agent_revise"])
def test_v4_only_replaces_the_draft_rule_of_v2(name):
    v2, v4 = load_prompt(name, "v2"), load_prompt(name, "v4")
    assert v4[1] == v2[1] and v4[0] == v2[0].replace(DRAFT_RULE, REACT_RULE) and REACT_RULE in v4[0]


def test_v4_revise_prompt_has_the_same_system_as_the_answer_prompt():
    assert load_prompt("agent_revise", "v4")[0] == load_prompt("agent_answer", "v4")[0]
    assert Settings(_env_file=None).tax_qa_agent_plan_seconds == 8.0


async def test_v4_searches_then_answers_with_the_cases_but_no_draft_statement():
    gateway = FakeLLMGateway({"answer": [SEARCHING, ANSWER]})
    out = await research(gateway, **V4)
    second = gateway.calls[1]["user"]
    assert "Hàng tiêu hủy" in second and '"found": ["C2"]' in second and '"statements"' not in second
    assert out["agent_turn"] == ANSWER and len(out["agent_turns"]) == 2


async def test_v4_tells_a_turn_it_cannot_search_when_the_round_after_it_would_not_fit():
    gateway = FakeLLMGateway({"answer": [ANSWER]})
    out = await research(gateway, state=agent_state(graph_started_at=time.perf_counter() - 30), **V4)  # 25 < 28.5
    assert "Số lượt tìm còn lại: 0 (không còn lượt tìm: searches phải là [])" in gateway.calls[0]["user"]
    assert out["agent_searches"] == [{"round": 1, "skipped": "time_budget", "before_turn": True}]
    gateway = FakeLLMGateway({"answer": [ANSWER]})
    await research(gateway, state=agent_state(graph_started_at=time.perf_counter() - 30))  # v2 unchanged
    assert "Số lượt tìm còn lại: 2\n" in gateway.calls[0]["user"]


@pytest.mark.parametrize("retrieval", [SearchRetrieval(fail=True), DiskFailRetrieval()])
async def test_v4_answers_once_when_the_search_fails(retrieval):
    gateway = FakeLLMGateway({"answer": [SEARCHING, ANSWER]})
    out = await research(gateway, retrieval, **V4)
    assert len(gateway.calls) == 2 and "searches phải là []" in gateway.calls[1]["user"]
    assert '"searches_done": []' in gateway.calls[1]["user"] and out["agent_turn"] == ANSWER


async def test_v4_answers_once_when_the_turn_after_a_search_fails():
    calls = iter([SEARCHING, LLMError("provider down"), ANSWER])

    def scripted(_user):
        item = next(calls)
        if isinstance(item, Exception):
            raise item
        return item

    out = await research(FakeLLMGateway({"answer": scripted}), **V4)
    assert out["agent_turn"] == ANSWER and len(out["agent_turns"]) == 2


async def test_v4_answers_once_when_the_search_round_is_skipped_for_time():
    # The first turn ends with 2.0 s left: no room for the search round (2.3 s), room for an answer turn (0.5 s).
    gateway = SlowGateway({"answer": [SEARCHING, ANSWER]})
    tight = {"chat_deadline_seconds": 3.0, "tax_qa_agent_call_seconds": 0.5, "tax_qa_agent_check_seconds": 1.8,
             "tax_qa_agent_search_seconds": 0, "tax_qa_agent_plan_seconds": 0, "tax_qa_agent_margin_seconds": 0}
    out = await research(gateway, **V4, **tight)
    assert out["agent_searches"] == [{"round": 1, "skipped": "time_budget"}]
    assert len(gateway.calls) == 2 and out["agent_turn"] == ANSWER


async def test_v4_without_time_for_an_answer_turn_finds_no_basis():
    gateway = SlowGateway({"answer": [SEARCHING, ANSWER]})
    # 2.5 s >= 2 s at the start, so the turn may search; 1.5 s < 2 s after it: no search, no answer turn.
    out = await research(gateway, **V4, **{**TIGHT, "tax_qa_agent_call_seconds": 2, "tax_qa_agent_plan_seconds": 0})
    assert out["agent_searches"] == [{"round": 1, "skipped": "time_budget"}]
    assert len(gateway.calls) == 1 and out["agent_turn"]["statements"] == []
    fields = build_response_fields(AgentTurn.model_validate(out["agent_turn"]), [], [], None, CHUNKS, [])
    assert fields["status"] == "insufficient_evidence"


async def test_v2_keeps_the_draft_answer_of_a_search_turn_that_is_cut():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH], statements=ANSWER["statements"])]})
    out = await research(gateway, SearchRetrieval(fail=True), tax_qa_agent_prompt_version="v2")
    assert len(gateway.calls) == 1 and out["agent_turn"]["statements"] == ANSWER["statements"]


# --- prompt v5 (spec 2026-11-18-agent-tools): native tool calling, the answer is an AgentAnswer
ASKED_AMOUNT = [{"kind": "monetary_amount", "evidence": "bị phạt bao nhiêu tiền"}]
AMOUNT_DROP = [{"text": "Phạt từ 1.000.000 đồng đến 2.000.000 đồng.", "reason": "amount_not_in_quotes",
                "amounts": [1_000_000]}]


def test_amount_lost_only_when_the_asked_amount_was_removed_and_none_is_left():
    side = ["Nếu người mua yêu cầu, công ty còn bị buộc lập hóa đơn."]
    assert amount_lost(ASKED_AMOUNT, AMOUNT_DROP, side)
    assert not amount_lost(ASKED_AMOUNT, AMOUNT_DROP, [*side, "Phạt từ 2.000.000 đồng đến 5.000.000 đồng."])
    assert not amount_lost([{"kind": "eligibility", "evidence": "có được"}], AMOUNT_DROP, side)
    assert not amount_lost(ASKED_AMOUNT, [{**AMOUNT_DROP[0], "reason": "citation_not_in_sources"}], side)
    assert not amount_lost(ASKED_AMOUNT, [], side)  # the law states no amount: nothing was removed


async def test_the_answer_says_the_asked_amount_is_not_concluded_when_it_was_removed():
    kept = [{"text": "Được khấu trừ khi có hóa đơn hợp pháp.", "refs": [["C1", INVOICE_Q]],
             "quotes": [quote_blocks(CONTENT)[INVOICE_Q - 1]]}]
    state = agent_state(agent_chunks=quoted_chunks([chunk()]), agent_turn=ANSWER, agent_kept=kept,
                        agent_dropped=AMOUNT_DROP, agent_review={"flagged": [], "revised": True},
                        agent_searches=[], requested_outputs=ASKED_AMOUNT)
    respond = make_nodes(agent_deps(ToolGateway([])), None)["agent_respond"]
    out = (await respond(state))["response"]
    assert out["status"] == "answered" and out["answer"].endswith(AMOUNT_LOST_NOTE)
    assert out["needs_expert"] and out["confidence"] <= 0.3
    plain = (await respond({**state, "requested_outputs": []}))["response"]
    assert AMOUNT_LOST_NOTE not in plain["answer"] and plain["confidence"] == 0.8


V5 = {"tax_qa_agent_prompt_version": "v5"}
V5_READ = {**V5, "tax_qa_agent_tools": ["search_law", "read_article"]}


def answer(**fields):
    wire = turn(**fields)
    wire.pop("searches")
    return wire


def call(name, call_id="c1", **arguments):
    return ToolCall(call_id, name, json.dumps(arguments, ensure_ascii=False))


class ToolGateway(FakeLLMGateway):
    """Scripted tool turns: each item is a list of ToolCall (the model calls tools) or an AgentAnswer dict; an
    Exception item is raised. Records every turn's messages, tools and tool_choice."""

    def __init__(self, steps, slow_from=None, **responses):
        super().__init__(responses)
        self.steps, self.turns, self.slow_from = list(steps), [], slow_from

    async def tool_completion(self, task, messages, tools, schema, tool_choice="auto", **kwargs):
        self.turns.append({"messages": [dict(m) for m in messages], "tools": [t.name for t in tools],
                           "tool_choice": tool_choice, "schema": schema.__name__})
        if self.slow_from is not None and len(self.turns) > self.slow_from:
            await asyncio.sleep(1)
        item = self.steps.pop(0)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, list):
            assert tool_choice != "none", "a turn without tools cannot call one"
            return ToolStep(calls=item, message={"role": "assistant", "content": None, "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                for c in item]})
        return ToolStep(calls=[], message=None, parsed=schema.model_validate(item))


ANSWER5 = answer(statements=ANSWER["statements"])
FOUND_ANSWER = answer(statements=[st("Hồ sơ gồm biên bản kiểm kê.", ("C2", 1))])


def tool_messages(turn_record):
    return [m for m in turn_record["messages"] if m["role"] == "tool"]


def test_v5_answer_is_an_agent_turn_without_searches():
    assert "searches" not in AgentAnswer.model_fields
    assert AgentAnswer.model_validate(ANSWER5).as_turn().model_dump() == ANSWER


def test_v5_tools_are_strict_functions_and_the_default_offers_only_the_search():
    specs = [function_tool(t) for t in TOOLS.values()]
    assert [s["function"]["name"] for s in specs] == ["search_law", "read_article", "search_web", "propose_product_tax",
                                                             "propose_tax_profile"]
    assert all(s["function"]["strict"] and s["function"]["parameters"]["additionalProperties"] is False
               for s in specs)
    assert Settings(_env_file=None).tax_qa_agent_tools == ["search_law"]


@pytest.mark.parametrize("text,number", [("Nghị định 181/2025/NĐ-CP", "181/2025/NĐ-CP"),
                                         ("114/vbhn-vpqh", "114/VBHN-VPQH"), ("5522/CT-CS", "5522/CT-CS"),
                                         ("Luật Quản lý thuế", None)])
def test_v5_reads_the_document_number_inside_what_the_model_wrote(text, number):
    assert document_number(text) == number


def test_v5_prompt_drops_the_searches_field_and_shares_its_system_with_the_revision():
    system, user = load_prompt("agent_answer", "v5")
    assert load_prompt("agent_revise", "v5")[0] == system
    assert "searches" not in system and "Số lượt tìm" not in user and "{{previous}}" not in user
    assert "CÔNG CỤ" in system and "search_law" not in system  # how to use a tool lives in its description


def test_v6_is_v5_plus_when_to_propose_and_shares_its_system_with_the_revision():
    # AGENT_ACTIONS_20261122: 0/12 product proposals; v5 named the action tools only in their descriptions.
    system, user = load_prompt("agent_answer", "v6")
    v5_system, v5_user = load_prompt("agent_answer", "v5")
    assert load_prompt("agent_revise", "v6")[0] == system and user == v5_user
    assert "propose_product_tax" in system and "propose_tax_profile" in system and "search_law" not in system
    assert all(line in system for line in v5_system.splitlines())


def test_v7_leaves_the_proposal_to_code():
    system, user = load_prompt("agent_answer", "v7")
    assert load_prompt("agent_revise", "v7")[0] == system and user == load_prompt("agent_answer", "v6")[1]
    assert "propose_product_tax" in system and "không viết về đề xuất" in system
    assert "Câu trả lời nói đã tạo đề xuất" not in system


async def test_v5_answers_from_the_context_when_it_calls_no_tool():
    gateway = ToolGateway([ANSWER5])
    out = await research(gateway, **V5)
    assert out["agent_turn"] == ANSWER and out["agent_searches"] == []
    first = gateway.turns[0]
    assert first["tools"] == ["search_law"] and first["tool_choice"] == "auto" and first["schema"] == "AgentAnswer"
    assert f"[Q{INVOICE_Q}] " in first["messages"][1]["content"]


async def test_v5_a_search_call_appends_the_passage_and_sends_it_back_as_the_tool_result():
    retrieval = SearchRetrieval()
    gateway = ToolGateway([[call("search_law", query="hồ sơ tiêu hủy", tax_type="CIT")], FOUND_ANSWER])
    out = await research(gateway, retrieval, **V5)
    assert retrieval.queries and retrieval.queries[0].startswith("hồ sơ tiêu hủy")
    assert [c["label"] for c in out["agent_chunks"]] == ["C1", "C2"]
    sent = tool_messages(gateway.turns[1])
    assert len(sent) == 1 and sent[0]["tool_call_id"] == "c1"
    assert "[C2]" in sent[0]["content"] and "biên bản kiểm kê" in sent[0]["content"]
    # the prefix stays as it was: the first two messages are the same in every turn
    assert gateway.turns[1]["messages"][:2] == gateway.turns[0]["messages"][:2]
    assert out["agent_searches"][0]["added"][0].startswith("C2 ") and out["agent_turn"]["searches"] == []


V5_DRAFT = {**V5, "tax_qa_agent_draft_first": True}


async def test_v5_draft_first_without_missing_answers_in_one_turn_without_tools():
    gateway = ToolGateway([ANSWER5])
    out = await research(gateway, **V5_DRAFT)
    assert out["agent_turn"] == ANSWER and len(gateway.turns) == 1
    assert gateway.turns[0]["tool_choice"] == "none"


async def test_v5_draft_first_with_missing_keeps_the_draft_in_the_conversation_then_calls_tools():
    retrieval = SearchRetrieval()
    gateway = ToolGateway([answer(statements=ANSWER["statements"], missing=["hồ sơ tiêu hủy"]),
                           [call("search_law", query="hồ sơ tiêu hủy", tax_type="CIT")], FOUND_ANSWER])
    out = await research(gateway, retrieval, **V5_DRAFT)
    assert [t["tool_choice"] for t in gateway.turns] == ["none", "auto", "auto"]
    second = gateway.turns[1]["messages"]
    assert second[:2] == gateway.turns[0]["messages"][:2]  # same cached prefix
    assert second[2]["role"] == "assistant" and "hồ sơ tiêu hủy" in second[2]["content"]
    assert second[3]["role"] == "user" and "bản nháp" in second[3]["content"].lower()
    assert out["agent_turn"]["statements"] == FOUND_ANSWER["statements"]


async def test_v5_draft_first_keeps_the_draft_when_the_turn_after_it_fails():
    gateway = ToolGateway([answer(statements=ANSWER["statements"], missing=["x"]), LLMError("boom")])
    out = await research(gateway, **V5_DRAFT)
    assert out["agent_turn"]["statements"] == ANSWER["statements"] and out["agent_turn"]["missing"] == ["x"]


async def test_v5_the_last_round_cannot_call_tools():
    gateway = ToolGateway([[call("search_law", query="a", tax_type=None)],
                           [call("search_law", query="b", tax_type=None)], ANSWER5])
    await research(gateway, **V5)
    assert [t["tool_choice"] for t in gateway.turns] == ["auto", "auto", "none"]


async def test_v5_two_search_calls_are_two_lanes_of_one_search_and_a_third_is_refused():
    retrieval = SearchRetrieval()
    calls = [call("search_law", "c1", query="a", tax_type=None), call("search_law", "c2", query="b", tax_type=None),
             call("search_law", "c3", query="c", tax_type=None)]
    gateway = ToolGateway([calls, ANSWER5])
    out = await research(gateway, retrieval, **V5)
    assert sorted(q.split("\n")[0] for q in retrieval.queries) == ["a", "b"]
    sent = {m["tool_call_id"]: m["content"] for m in tool_messages(gateway.turns[1])}
    assert set(sent) == {"c1", "c2", "c3"} and sent["c3"].startswith("Bỏ qua")
    assert [c["label"] for c in out["agent_chunks"]] == ["C1", "C2"]


async def test_v5_a_tool_not_offered_or_with_bad_arguments_is_told_back():
    gateway = ToolGateway([[call("read_article", document_number="1/2025/NĐ-CP", article=1, clause=None),
                            ToolCall("c2", "search_law", "{not json")], ANSWER5])
    out = await research(gateway, **V5)
    sent = {m["tool_call_id"]: m["content"] for m in tool_messages(gateway.turns[1])}
    assert sent["c1"].startswith("Lỗi") and sent["c2"].startswith("Lỗi") and out["agent_turn"] == ANSWER


ARTICLE = "Điều 7. Giá tính thuế\nGiá tính thuế là giá bán chưa có thuế giá trị gia tăng."


CLAUSE_2 = "2. Giá tính thuế đối với hàng hóa nhập khẩu là giá nhập tại cửa khẩu."


class ArticleRetrieval(SearchRetrieval):
    """The article 7 of 99/2099/TT-TEST ("Thông tư mẫu") with its clauses; the title resolves a named reference."""

    def __init__(self):
        super().__init__()
        self.paths = []

    async def article_parts(self, number, path, on_date):
        self.paths.append((number, path))
        if (number, path) != ("99/2099/TT-TEST", "Điều 7"):
            return []
        return [retrieved("k7", 1.0, path="Điều 7", content=ARTICLE),
                retrieved("k7a", 1.0, path="Điều 7 > Khoản 1", content=ARTICLE),
                retrieved("k7b", 1.0, path="Điều 7 > Khoản 2–3", content=CLAUSE_2)]

    async def documents_in_force(self, on_date):
        return DOCUMENTS


DOCUMENTS = [("99/2099/TT-TEST", "Thông tư mẫu (bản hợp nhất)", date(2026, 1, 1)),
             ("98/2098/TT-TEST", "Thông tư mẫu", date(2020, 1, 1)), ("1/2001/QH", "Luật khác", None)]


async def test_v5_read_article_appends_the_article_named_in_a_reference():
    retrieval = ArticleRetrieval()
    gateway = ToolGateway([[call("read_article", document_number="Thông tư 99/2099/TT-TEST", article=7, clause=None)],
                           answer(statements=[st("Giá tính thuế là giá bán chưa có thuế.", ("C2", 2))])])
    out = await research(gateway, retrieval, **V5_READ)
    assert retrieval.paths == [("99/2099/TT-TEST", "Điều 7")]
    assert gateway.turns[0]["tools"] == ["search_law", "read_article"]
    added = out["agent_chunks"][1]
    assert added["label"] == "C2" and added["structure_path"] == "Điều 7" and added["context_role"] == "retrieved"
    assert "Giá tính thuế là giá bán" in tool_messages(gateway.turns[1])[0]["content"]
    assert out["agent_searches"][0]["tools"][0]["added"] == ["C2"]


@pytest.mark.parametrize("arguments,note", [
    ({"document_number": "99/2099/TT-TEST", "article": 8, "clause": None}, "Kho không có Điều 8"),
    ({"document_number": "99/2099/TT-TEST", "article": 5, "clause": None}, "đã có trong NGUỒN"),
    ({"document_number": "99/2099/TT-TEST", "article": 8, "clause": 2}, "Kho không có Điều 8 khoản 2"),
    ({"document_number": "Luật thuế", "article": 7, "clause": None}, "Không xác định được văn bản")])
async def test_v5_read_article_says_why_it_added_nothing(arguments, note):
    gateway = ToolGateway([[call("read_article", **arguments)], ANSWER5])
    out = await research(gateway, ArticleRetrieval(), state=agent_state(context_chunks=[
        {**chunk(), "document_number": "99/2099/TT-TEST"}]), **V5_READ)
    assert note in tool_messages(gateway.turns[1])[0]["content"] and len(out["agent_chunks"]) == 1


@pytest.mark.parametrize("retrieval", [SearchRetrieval(fail=True), DiskFailRetrieval()])
async def test_v5_a_failed_tool_is_told_back_and_the_model_answers_once(retrieval):
    gateway = ToolGateway([[call("search_law", query="a", tax_type=None)], ANSWER5])
    out = await research(gateway, retrieval, **V5)
    assert out["agent_searches"] == [{"round": 1, "failed": "retrieval"}]
    assert tool_messages(gateway.turns[1])[0]["content"].startswith("Công cụ lỗi")
    assert gateway.turns[1]["tool_choice"] == "none" and out["agent_turn"] == ANSWER


async def test_v5_a_failed_turn_after_a_tool_call_gets_one_answer_turn():
    gateway = ToolGateway([[call("search_law", query="a", tax_type=None)], LLMError("down"), FOUND_ANSWER])
    out = await research(gateway, **V5)
    assert [t["tool_choice"] for t in gateway.turns] == ["auto", "auto", "none"]
    assert out["agent_turn"]["statements"] == FOUND_ANSWER["statements"]


async def test_v5_a_turn_without_time_for_the_round_after_it_cannot_call_tools():
    state = agent_state(graph_started_at=time.perf_counter() - 30)
    gateway = ToolGateway([ANSWER5])
    out = await research(gateway, state=state, **V5)
    assert gateway.turns[0]["tool_choice"] == "none"
    assert out["agent_searches"] == [{"round": 1, "skipped": "time_budget", "before_turn": True}]


async def test_v5_without_time_for_the_search_or_an_answer_finds_no_basis():
    # 2.5 s >= 2 s at the start, so the turn may call tools; 1.5 s < 2 s after it: no search, no answer turn
    gateway = ToolGateway([[call("search_law", query="a", tax_type=None)], ANSWER5], slow_from=0)
    out = await research(gateway, **V5, **{**TIGHT, "tax_qa_agent_call_seconds": 2, "tax_qa_agent_plan_seconds": 0})
    assert out["agent_searches"] == [{"round": 1, "skipped": "time_budget"}]
    assert len(gateway.turns) == 1 and out["agent_turn"]["statements"] == []


async def test_v5_revision_asks_for_an_agent_answer_and_keeps_an_agent_turn():
    review = {"verdicts": [], "flagged": [{"statement": 1, "text": WIDE["text"], "problem": "x"}], "revised": False}
    gateway = FakeLLMGateway({"answer": [answer(statements=[GOOD])]})
    out = await run("agent_revise", gateway, checked_state([WIDE], agent_review=review), **V5)
    assert gateway.calls[0]["schema"] == "AgentAnswer" and "Lượt này không gọi công cụ" in gateway.calls[0]["user"]
    assert out["agent_turn"]["searches"] == [] and len(out["agent_kept"]) == 1


@pytest.mark.parametrize("reference,number", [("Thông tư mẫu", "99/2099/TT-TEST"), ("thông tư  mẫu", "99/2099/TT-TEST"),
                                              ("Luật khác", "1/2001/QH"), ("Thông tư", None)])
def test_v5_a_document_named_by_title_resolves_to_the_latest_in_force(reference, number):
    assert named_document(reference, DOCUMENTS) == number


async def test_v5_read_article_follows_a_reference_by_title_and_clause():
    retrieval = ArticleRetrieval()
    gateway = ToolGateway([[call("read_article", document_number="Thông tư mẫu", article=7, clause=2)], ANSWER5])
    out = await research(gateway, retrieval, **V5_READ)
    assert retrieval.paths == [("99/2099/TT-TEST", "Điều 7")]
    assert [c["structure_path"] for c in out["agent_chunks"][1:]] == ["Điều 7 > Khoản 2–3"]
    assert "giá nhập tại cửa khẩu" in tool_messages(gateway.turns[1])[0]["content"]


@pytest.mark.parametrize("path,clause,expected", [("Điều 9 > Khoản 3–6", 4, True), ("Điều 9 > Khoản 3–6", 7, False),
                                                  ("Điều 9 > Khoản 1 > Điểm a–c", 1, True), ("Điều 9", 1, False),
                                                  ("Điều 9 > Khoản 12 (phần 2/2)", 12, True)])
def test_v5_a_clause_is_read_from_the_chunk_that_covers_it(path, clause, expected):
    assert covers(path, clause) is expected


REFERRING = ("Điều 4. Hồ sơ\nHồ sơ người phụ thuộc quy định tại khoản 6 Điều 47 của Nghị định số 253/2026/NĐ-CP gồm "
             "giấy khai sinh.")


def test_v5_points_out_the_number_bound_references_the_context_does_not_hold():
    from app.modules.tax_qa.workflows.law_tools import unread_references
    passages = quoted_chunks([chunk("C2", REFERRING, "k4", "Điều 4")])
    assert unread_references(passages, passages) == ["khoản 6 Điều 47 253/2026/NĐ-CP"]
    held = [*passages, {"document_number": "253/2026/NĐ-CP", "structure_path": "Điều 47 > Khoản 6"}]
    assert unread_references(passages, held) == []


class ReferringRetrieval(SearchRetrieval):
    async def hybrid_search(self, query, keywords, **kwargs):
        self.queries.append(query)
        return [retrieved("k4", .9, path="Điều 4", content=REFERRING)]


@pytest.mark.parametrize("settings,pointed", [(V5_READ, True), (V5, False)])
async def test_v5_a_search_result_names_the_unread_references_only_with_read_article(settings, pointed):
    gateway = ToolGateway([[call("search_law", query="hồ sơ người phụ thuộc", tax_type="PIT")], ANSWER5])
    await research(gateway, ReferringRetrieval(), **settings)
    sent = tool_messages(gateway.turns[1])[0]["content"]
    assert ("DẪN CHIẾU TRONG NGUỒN CHƯA ĐỌC" in sent and "khoản 6 Điều 47 253/2026/NĐ-CP" in sent) is pointed


async def test_v5_a_clause_without_its_own_passage_reads_the_whole_article_and_says_so():
    gateway = ToolGateway([[call("read_article", document_number="99/2099/TT-TEST", article=7, clause=5)], ANSWER5])
    out = await research(gateway, ArticleRetrieval(), **V5_READ)
    sent = tool_messages(gateway.turns[1])[0]["content"]
    assert sent.startswith("Kho không có khoản 5 riêng của Điều 7") and "Đã thêm vào NGUỒN" in sent
    assert out["agent_chunks"][1]["structure_path"] == "Điều 7"


COPIES = {"77/2077/NĐ-CP": {"title": "Nghị định mẫu", "copies": ["9/VBHN-BTC", "1/VBHN-BTC"]}}
COPY_DOCUMENTS = [("9/VBHN-BTC", "Văn bản hợp nhất Nghị định mẫu", date(2026, 1, 1)),
                  ("1/VBHN-BTC", "Nghị định khác (văn bản hợp nhất)", date(2026, 5, 1))]


@pytest.mark.parametrize("title,key", [("Văn bản hợp nhất Luật Thuế giá trị gia tăng", "luat thue gia tri gia tang"),
                                       ("Luật Thuế thu nhập doanh nghiệp (văn bản hợp nhất)",
                                        "luat thue thu nhap doanh nghiep")])
def test_v5_titles_compare_without_the_consolidated_marking(title, key):
    assert title_key(title) == key


def test_v5_an_original_kept_as_a_consolidated_copy_resolves_to_the_copy_with_its_title():
    # 1/VBHN-BTC is listed but consolidates another decree (one number, two documents): only the title decides
    assert consolidated_copy("77/2077/NĐ-CP", COPIES, COPY_DOCUMENTS) == "9/VBHN-BTC"
    assert consolidated_copy("78/2078/NĐ-CP", COPIES, COPY_DOCUMENTS) is None


class CopyRetrieval(ArticleRetrieval):
    async def article_parts(self, number, path, on_date):
        self.paths.append((number, path))
        return [retrieved("k9", 1.0, path="Điều 7", content=ARTICLE)] if (number, path) == ("9/VBHN-BTC", "Điều 7") \
            else []

    def consolidated_copies(self):
        return COPIES

    async def documents_in_force(self, on_date):
        return COPY_DOCUMENTS


async def test_v5_read_article_reads_an_original_through_its_consolidated_copy():
    retrieval = CopyRetrieval()
    gateway = ToolGateway([[call("read_article", document_number="Nghị định số 77/2077/NĐ-CP", article=7,
                                 clause=None)], ANSWER5])
    out = await research(gateway, retrieval, **V5_READ)
    assert retrieval.paths == [("77/2077/NĐ-CP", "Điều 7"), ("9/VBHN-BTC", "Điều 7")]
    sent = tool_messages(gateway.turns[1])[0]["content"]
    assert sent.startswith("Kho giữ 77/2077/NĐ-CP dưới dạng văn bản hợp nhất 9/VBHN-BTC") and "[C2]" in sent
    assert out["agent_chunks"][1]["chunk_id"] == "k9"


INVOICE_FILE = {"label": "F1", "id": "f1", "name": "hoa-don.pdf", "kind": "text",
                "content": "HÓA ĐƠN GTGT\nThuế suất GTGT: 8%\nTổng cộng thanh toán: 10.800.000"}


def test_a_statement_may_cite_a_file_line_and_keeps_its_amounts():
    sources = [*CHUNKS, *file_sources({"attached_files": [INVOICE_FILE]})]
    good = AgentTurn.model_validate(turn(statements=[st("Tổng cộng thanh toán là 10.800.000 đồng.", ("F1", 3))]))
    kept, dropped = verify_statements(good, sources, "Tổng tiền?")
    assert kept[0]["quotes"] == ["Tổng cộng thanh toán: 10.800.000"] and dropped == []
    wrong = AgentTurn.model_validate(turn(statements=[st("Tổng là 99.000.000 đồng.", ("F1", 3))]))
    assert verify_statements(wrong, sources, "Tổng tiền?")[1][0]["reason"] == "amount_not_in_quotes"


def test_file_labels_render_as_the_file_name_not_as_a_citation_marker():
    files = {"F1": "hoa-don.pdf"}
    kept = [{"text": "Tổng là 10.800.000 đồng.", "refs": [["F1", 3]], "quotes": ["q"]},
            {"text": "Thuế suất 8% áp dụng khi...", "refs": [["C1", 1], ["F1", 2]], "quotes": ["a", "b"]}]
    assert render_answer(kept, [], files) == ("Tổng là 10.800.000 đồng. (theo file hoa-don.pdf)\n\n"
                                              "Thuế suất 8% áp dụng khi... [C1] (theo file hoa-don.pdf)")
    assert render_answer([{"text": "A.", "refs": [["C1", 1]], "quotes": ["x"]}], []) == "A. [C1]"


def test_file_sources_never_become_legal_citations():
    sources = [*CHUNKS, *file_sources({"attached_files": [INVOICE_FILE]})]
    final = AgentTurn.model_validate(turn(statements=[st("Tổng 10.800.000.", ("F1", 3))]))
    kept, dropped = verify_statements(final, sources, "Tổng?")
    out = build_response_fields(final, kept, dropped, {"flagged": []}, sources, [])
    assert out["citations"] == [] and out["answer"].endswith("(theo file hoa-don.pdf)")


async def test_agent_research_lists_the_file_after_the_law_and_adds_the_file_rules():
    gateway = FakeLLMGateway({"answer": [ANSWER]})
    await research(gateway, state=agent_state(attached_files=[INVOICE_FILE]))
    call = gateway.calls[0]
    assert "[F1] TÀI LIỆU ĐÍNH KÈM — hoa-don.pdf" in call["user"]
    assert call["user"].index("[C1]") < call["user"].index("[F1]")
    assert "TÀI LIỆU ĐÍNH KÈM: nguồn nhãn F#" in call["system"]


async def test_agent_turn_without_files_keeps_its_prompts():
    gateway = FakeLLMGateway({"answer": [ANSWER]})
    await research(gateway)
    assert "[F1]" not in gateway.calls[0]["user"] and "nguồn nhãn F#" not in gateway.calls[0]["system"]


SHEET_FILE = {"label": "F2", "id": "f2", "name": "bang-ke.xlsx", "kind": "sheet",
              "content": "Ngày | Số HĐ | Doanh thu | Thuế suất | Tiền thuế\n01/11/2026 | 201 | 2000000 | 8% | 160000\n"
                         "|  | Tổng cộng | 30000000 |  | 2676000"}


def test_amounts_written_bare_in_a_file_are_accepted_as_the_users_figures():
    # live 30/11: "Tiền thuế GTGT: 800.000" and Excel's "30000000" are not money to scan_amounts (no unit, under 7
    # grouped digits), so a correct "800.000 đồng" statement was dropped as amount_not_in_quotes
    state = {"attached_files": [INVOICE_FILE | {"content": INVOICE_FILE["content"] + "\nTiền thuế GTGT: 800.000"},
                                SHEET_FILE]}
    sources = [*CHUNKS, *file_sources(state)]
    answer = AgentTurn.model_validate(turn(statements=[
        st("Tiền thuế GTGT trên hóa đơn là 800.000 đồng.", ("F1", 4)),
        st("Tổng doanh thu chưa thuế là 30.000.000 đồng, tiền thuế 2.676.000 đồng.", ("F2", 3)),
        st("Hóa đơn ngày 01/11 có doanh thu 2 triệu đồng và thuế 160.000 đồng.", ("F2", 2)),
        st("Tổng tiền thuế là 99.000.000 đồng.", ("F2", 3))]))
    kept, dropped = verify_statements(answer, sources, "Tổng?", known=file_known(state))
    assert [k["text"][:20] for k in kept] == ["Tiền thuế GTGT trên ", "Tổng doanh thu chưa ", "Hóa đơn ngày 01/11 c"]
    assert [d["reason"] for d in dropped] == ["amount_not_in_quotes"]


def test_amounts_written_with_a_unit_in_a_file_stay_accepted():
    # "12 triệu đồng/tháng" in the file: the file's own text still counts, not only its bare numbers
    state = {"attached_files": [{"label": "F1", "id": "f1", "name": "hop-dong.pdf", "kind": "text",
                                 "content": "HỢP ĐỒNG THUÊ NHÀ\nGiá thuê: 12 triệu đồng/tháng."}]}
    sources = [*CHUNKS, *file_sources(state)]
    answer = AgentTurn.model_validate(turn(statements=[
        st("Tiền thuê 12.000.000 đồng/tháng phải có hóa đơn hợp pháp.", ("C1", INVOICE_Q))]))
    kept, dropped = verify_statements(answer, sources, "Tiền thuê?", known=file_known(state))
    assert len(kept) == 1, dropped


LABEL_NAMES = {"C1": "Điều 13, 125/2020/NĐ-CP", "C11": "Điều 11, 126/2020/NĐ-CP", "F1": "file hoa-don.pdf"}


@pytest.mark.parametrize("raw, shown", [
    # CHAT_FILES_20261130 cases 12, 7, 10 and 9: 4 of 43 answers with a file printed their labels
    ("khung phạt từ 5.000.000 đồng đến 8.000.000 đồng [C1][Q4].",
     "khung phạt từ 5.000.000 đồng đến 8.000.000 đồng."),
    ("quyết toán thuế TNDN năm [F1][Q5][Q6]. Với phương pháp khấu trừ",
     "quyết toán thuế TNDN năm. Với phương pháp khấu trừ"),
    ("chậm nhất là ngày 20/12/2026. [F1][Q9] Với khoản này", "chậm nhất là ngày 20/12/2026. Với khoản này"),
    ("theo hợp đồng hiện tại. [C7][Q9] [F1][Q10]", "theo hợp đồng hiện tại."),
    # saved answers 31/10-27/11: the label stands for the passage, so its name takes its place
    ("trường hợp khai riêng được nêu tại C11[Q4].", "trường hợp khai riêng được nêu tại Điều 11, 126/2020/NĐ-CP."),
    ("được nêu tại C11[Q2–Q5].", "được nêu tại Điều 11, 126/2020/NĐ-CP."),
    ("Theo [F1][Q3], tổng là 5 triệu đồng", "Theo file hoa-don.pdf, tổng là 5 triệu đồng"),
    ("được nêu tại [C99][Q4].", "được nêu."),
    ("số ghi trên hóa đơn [F1]", "số ghi trên hóa đơn"),
    # a plain marker is what the client draws as a link, and ordinary text is left alone
    ("Thuế suất 8% [C1][C11] áp dụng", "Thuế suất 8% [C1][C11] áp dụng"),
    ("Kỳ Q1 và Q2/2026 [không rõ]", "Kỳ Q1 và Q2/2026 [không rõ]"),
])
def test_context_labels_written_into_a_sentence_are_not_shown(raw, shown):
    assert readable(raw, LABEL_NAMES) == shown


def test_no_part_of_the_answer_shows_a_sentence_label():
    sources = [*CHUNKS, *file_sources({"attached_files": [INVOICE_FILE]})]
    final = AgentTurn.model_validate(turn(
        statements=[st("Tổng là 10.800.000 đồng [F1][Q3].", ("F1", 3))],
        missing=["Trường hợp nêu tại C1[Q2]"], clarification="Anh/chị hỏi dòng nào [F1][Q2]?",
        clarification_field="details"))
    kept, dropped = verify_statements(final, sources, "Tổng?")
    out = build_response_fields(final, kept, dropped, {"flagged": []}, sources, [])
    assert "Tổng là 10.800.000 đồng. (theo file hoa-don.pdf)" in out["answer"]
    assert out["clarification"] == "Anh/chị hỏi dòng nào?"
    none = build_response_fields(final.model_copy(update={"clarification": None}), [], [], None, sources, [])
    for text in (out["answer"], none["answer"]):
        assert "[Q" not in text and "Trường hợp nêu tại " + CHUNKS[0]["structure_path"] in text


V9_READ = {**V5_READ, "tax_qa_agent_prompt_version": "v9", "max_context_tokens": 0,
           "tax_qa_agent_extra_context_tokens": 0}


async def test_v9_an_article_the_agent_names_is_read_when_the_searches_left_no_room():
    read = [call("read_article", document_number="99/2099/TT-TEST", article=7, clause=None)]
    gateway = ToolGateway([read, ANSWER5])
    out = await research(gateway, ArticleRetrieval(), **V9_READ)
    assert [c["structure_path"] for c in out["agent_chunks"]][1:] == ["Điều 7"]
    gateway = ToolGateway([read, ANSWER5])
    out = await research(gateway, ArticleRetrieval(), **{**V9_READ, "tax_qa_agent_prompt_version": "v8"})
    assert len(out["agent_chunks"]) == 1 and "dài hơn chỗ còn lại" in tool_messages(gateway.turns[1])[0]["content"]


async def test_v9_the_reserve_is_spent_once():
    read = [call("read_article", document_number="99/2099/TT-TEST", article=7, clause=c) for c in (1, 2)]
    size = retrieved("k7a", 1.0, path="Điều 7 > Khoản 1", content=ARTICLE).token_count
    gateway = ToolGateway([read, ANSWER5])
    out = await research(gateway, ArticleRetrieval(), **V9_READ, tax_qa_agent_read_reserve_tokens=size)
    assert len(out["agent_chunks"]) == 2


async def test_v9_a_passage_left_out_for_lack_of_room_is_named_to_the_agent():
    gateway = ToolGateway([[call("search_law", **SEARCH)], ANSWER5])
    await research(gateway, ArticleRetrieval(), **V9_READ)
    note = tool_messages(gateway.turns[1])[0]["content"]
    assert "không còn chỗ" in note and "Điều 9 " in note


class CrowdedRetrieval(SearchRetrieval):
    """The search finds one passage; it fits the tokens kept aside for named articles, not the searches' own room."""

    async def passages_by_id(self, ids, on_date):
        return [retrieved(i, .9, path="Điều 9", content=FOUND) for i in ids if i == "k9"]


async def test_v9_a_search_left_out_for_lack_of_room_still_brings_its_best_passage():
    gateway = ToolGateway([[call("search_law", **SEARCH)], ANSWER5])
    out = await research(gateway, CrowdedRetrieval(), **V9_READ)
    assert [c["structure_path"] for c in out["agent_chunks"]][1:] == ["Điều 9"]
    assert "Đã thêm vào NGUỒN" in tool_messages(gateway.turns[1])[0]["content"]
    gateway = ToolGateway([[call("search_law", **SEARCH)], ANSWER5])
    out = await research(gateway, CrowdedRetrieval(), **{**V9_READ, "tax_qa_agent_prompt_version": "v8"})
    assert len(out["agent_chunks"]) == 1


def related_fields(statements=(), review=None, **wire):
    from app.modules.tax_qa.workflows.agent_answer import AgentTurnV10

    current = AgentTurnV10.model_validate(turn(statements=list(statements), **wire))
    kept, dropped = verify_statements(current, CHUNKS, "Q?")
    return build_response_fields(current, kept, dropped, review, CHUNKS, [])


def test_v10_a_gap_beside_the_question_keeps_the_answer_off_the_expert_list():
    from app.modules.tax_qa.workflows.agent_answer import RELATED_MISSING_HEADING
    from app.modules.tax_qa.workflows.nodes.agent import RELATED_GAP_CONFIDENCE

    out = related_fields([GOOD], {"verdicts": [], "flagged": [], "revised": False}, missing_related=["kê khai"])
    assert out["status"] == "answered" and out["needs_expert"] is False
    assert out["confidence"] == RELATED_GAP_CONFIDENCE
    assert out["answer"] == f"{GOOD['text']} [C1]\n\n{RELATED_MISSING_HEADING}kê khai"


def test_v10_a_gap_in_what_was_asked_still_goes_to_an_expert():
    out = related_fields([GOOD], {"verdicts": [], "flagged": [], "revised": False}, missing=["mức phạt"],
                         missing_related=["kê khai"])
    assert out["needs_expert"] is True and out["confidence"] == INSUFFICIENT_CONFIDENCE_CAP
    assert "Nguồn trong kho chưa có: mức phạt" in out["answer"]


def test_v10_no_gap_at_all_is_the_full_confidence():
    from app.modules.tax_qa.workflows.nodes.agent import ANSWERED_CONFIDENCE

    out = related_fields([GOOD], {"verdicts": [], "flagged": [], "revised": False}, missing_related=[])
    assert out["needs_expert"] is False and out["confidence"] == ANSWERED_CONFIDENCE


def test_v10_schema_requires_the_related_field_and_v9_rejects_it():
    from app.modules.tax_qa.workflows.agent_answer import AgentAnswerV10, AgentTurnV10

    with pytest.raises(ValidationError):
        AgentTurnV10.model_validate(turn())
    with pytest.raises(ValidationError):
        AgentTurn.model_validate(turn(missing_related=[]))
    final = {k: v for k, v in turn(missing_related=["x"]).items() if k != "searches"}
    assert AgentAnswerV10.model_validate(final).as_turn().missing_related == ["x"]


def test_v10_prompts_tell_asked_gaps_from_related_ones():
    from pathlib import Path

    for name in ("agent_answer", "agent_revise"):
        text = (Path(__file__).parents[2] / "app/prompts" / f"{name}.v10.md").read_text(encoding="utf-8")
        assert "missing_related" in text and "CHỈ phần người dùng hỏi" in text and "Câu hỏi có/không" in text
