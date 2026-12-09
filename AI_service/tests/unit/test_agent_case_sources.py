"""An expert case carries its legal basis (CASE_STORE_20261127). A case is guidance, not a source: the answer may
conclude only what NGUỒN holds, so whenever the passages the expert cited were not retrieved, the corrected point fell
to "Nguồn trong kho chưa có" (7 of the 7 turns that read a case and still failed). Before the first turn, the passages
the case cited join the context, in force on the turn's date and expanded like a search seed, and the case names their
labels."""

from dataclasses import replace

from app.modules.tax_qa.workflows.nodes import make_nodes
from app.shared.errors import IncompleteLegalContext
from tests.conftest import FakeLLMGateway
from tests.unit.test_agent_answer import ANSWER, ANSWER5, V5, SearchRetrieval, ToolGateway, agent_deps, agent_state
from tests.unit.test_tax_qa_graph import retrieved

CITED = "Tổn thất được trừ là phần giá trị còn lại sau khi trừ phần được bồi thường."
CASE = {"id": "case-1", "question": "Hàng hủy hết hạn có được trừ chi phí?",
        "corrected_answer": "Được trừ phần tổn thất không được bồi thường.", "reason": "Thiếu phần bồi thường",
        "chunk_ids": ["kc1", "k1", "kgone"]}


class CaseRetrieval(SearchRetrieval):
    """Holds the passage kc1 in force; kgone is no longer in force on the date."""

    def __init__(self, expand=None):
        super().__init__()
        self.asked, self.expand = [], expand

    async def passages_by_id(self, chunk_ids, on_date):
        self.asked.append((list(chunk_ids), on_date))
        return [retrieved(i, 1.0, path="Điều 4 > Khoản 4", content=CITED) for i in chunk_ids if i == "kc1"]

    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        if self.expand is not None:
            return self.expand(chunks)
        return chunks


def memory(*cases):
    return {"address": {"user": "anh", "self": "em"}, "cases": list(cases)}


async def research(gateway, retrieval, state, **settings):
    return await make_nodes(agent_deps(gateway, retrieval, **{**V5, **settings}), None)["agent_research"](state)


async def test_the_passages_a_case_cited_join_the_context_before_the_first_turn():
    retrieval = CaseRetrieval()
    gateway = ToolGateway([ANSWER5])
    state = agent_state(user_memory=memory(CASE))
    out = await research(gateway, retrieval, state)
    assert retrieval.asked == [(["kc1", "kgone"], state["on_date"])]  # k1 is already in the context
    assert [(c["label"], c["chunk_id"]) for c in out["agent_chunks"]] == [("C1", "k1"), ("C2", "kc1")]
    first = "\n".join(m["content"] for m in gateway.turns[0]["messages"])
    assert CITED in first
    assert "Căn cứ chuyên gia đã dẫn, đã có trong NGUỒN: [C1], [C2]" in first
    assert out["agent_searches"][0] == {"round": 0, "auto": "case_sources", "cases": ["case-1"], "sources": ["C2"]}
    # the labels stay with the case for the check and the revision of this turn
    assert out["user_memory"]["cases"][0]["labels"] == ["C1", "C2"]
    assert out["user_memory"]["address"] == {"user": "anh", "self": "em"}


async def test_switched_off_a_case_is_guidance_only_as_before():
    retrieval = CaseRetrieval()
    gateway = ToolGateway([ANSWER5])
    out = await research(gateway, retrieval, agent_state(user_memory=memory(CASE)), tax_qa_agent_case_sources=False)
    assert retrieval.asked == [] and [c["chunk_id"] for c in out["agent_chunks"]] == ["k1"]
    assert "Căn cứ chuyên gia đã dẫn" not in "\n".join(m["content"] for m in gateway.turns[0]["messages"])
    assert not any(e.get("auto") == "case_sources" for e in out["agent_searches"]) and "user_memory" not in out


async def test_without_a_cited_case_nothing_is_looked_up_or_logged():
    for state in (agent_state(), agent_state(user_memory=memory()),
                  agent_state(user_memory=memory({**CASE, "chunk_ids": []}))):
        retrieval = CaseRetrieval()
        out = await research(ToolGateway([ANSWER5]), retrieval, state)
        assert retrieval.asked == [] and [c["label"] for c in out["agent_chunks"]] == ["C1"]
        assert not any(s.get("auto") == "case_sources" for s in out["agent_searches"])
        assert "user_memory" not in out


async def test_a_retrieval_without_the_lookup_still_names_what_the_context_holds():
    out = await research(ToolGateway([ANSWER5]), SearchRetrieval(), agent_state(user_memory=memory(CASE)))
    assert [c["label"] for c in out["agent_chunks"]] == ["C1"]
    assert out["user_memory"]["cases"][0]["labels"] == ["C1"]
    assert out["agent_searches"][0]["sources"] == []


async def test_a_case_too_long_for_the_room_is_skipped_and_the_turn_answers():
    def too_long(chunks):
        raise IncompleteLegalContext("Required legal context exceeds token budget")

    out = await research(ToolGateway([ANSWER5]), CaseRetrieval(too_long), agent_state(user_memory=memory(CASE)))
    assert [c["label"] for c in out["agent_chunks"]] == ["C1"]
    assert out["agent_searches"][0] == {"round": 0, "auto": "case_sources", "cases": ["case-1"], "sources": [],
                                        "skipped": {"case-1": "budget"}}
    assert out["agent_turns"]


async def test_the_parent_article_a_cited_clause_expands_to_is_named_for_the_case():
    def to_parent(chunks):
        return [replace(c, chunk_id="kp", structure_path="Điều 4") for c in chunks]

    out = await research(ToolGateway([ANSWER5]), CaseRetrieval(to_parent), agent_state(user_memory=memory(CASE)))
    assert [(c["label"], c["chunk_id"]) for c in out["agent_chunks"]] == [("C1", "k1"), ("C2", "kp")]
    assert out["user_memory"]["cases"][0]["labels"] == ["C1", "C2"]


async def test_two_cases_citing_the_same_passage_add_it_once():
    other = {**CASE, "id": "case-2", "chunk_ids": ["kc1"]}
    out = await research(ToolGateway([ANSWER5]), CaseRetrieval(), agent_state(user_memory=memory(CASE, other)))
    assert [c["chunk_id"] for c in out["agent_chunks"]] == ["k1", "kc1"]
    assert [c["labels"] for c in out["user_memory"]["cases"]] == [["C1", "C2"], ["C2"]]


async def test_the_prompt_v4_agent_reads_the_cited_passages_too():
    retrieval = CaseRetrieval()
    gateway = FakeLLMGateway({"answer": [ANSWER]})
    nodes = make_nodes(agent_deps(gateway, retrieval), None)
    out = await nodes["agent_research"](agent_state(user_memory=memory(CASE)))
    assert [c["chunk_id"] for c in out["agent_chunks"]] == ["k1", "kc1"]
    assert CITED in gateway.calls[0]["user"] and "[C1], [C2]" in gateway.calls[0]["user"]
    assert out["user_memory"]["cases"][0]["labels"] == ["C1", "C2"]


async def test_the_case_entry_is_not_counted_as_a_search_round():
    from app.modules.tax_qa.workflows.nodes.agent import AgentTurn, build_response_fields

    out = await research(ToolGateway([ANSWER5]), CaseRetrieval(), agent_state(user_memory=memory(CASE)))
    fields = build_response_fields(AgentTurn.model_validate(out["agent_turn"]), [], [], None, out["agent_chunks"],
                                   out["agent_searches"])
    assert fields["citation_check"]["agent"]["search_rounds"] == 0  # the turn searched nothing
