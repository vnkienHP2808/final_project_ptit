from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.domain.conversation_memory import completed_memory, conversation_view, resolve_conversation
from app.modules.tax_qa.retrieval import RetrievalService
from app.modules.tax_qa.workflows.conversation_rewrite import bound_conversation_schema
from app.modules.tax_qa.workflows.nodes.understanding import make_nodes
from app.shared.tracing import TraceContext
from tests.unit.test_retrieval import chunk


def state():
    return {"current_turn_id": "u2", "question": "Nếu năm nay doanh thu lên 55 tỷ thì sao?",
            "history": [{"message_id": "u1", "role": "user",
                         "content": "Doanh thu năm trước 30 tỷ, thuế TNDN bao nhiêu?"},
                        {"message_id": "a1", "role": "assistant", "content": "Mức thuế được giải thích.",
                         "citations": [{"chunk_id": "law"}]}],
            "on_date": date(2026, 10, 27), "tax_type": "CIT", "source_type": "legal"}


def plan(**updates):
    return {"mode": "follow_up", "related_turn_ids": ["u1"], "fact_ids": [], "facts": [],
            "tax_type": "CIT", "inherit_date_from": None, **updates}


def fact(source, quote, period, **updates):
    return {"field": "revenue", "quote": quote, "source_turn_id": source, "period": period,
            "assertion": "reported", "replaces_fact_ids": [], **updates}


def test_periods_and_hypothetical_values_do_not_overwrite_each_other():
    s = state()
    resolved = resolve_conversation(s, plan(facts=[
        fact("u1", "Doanh thu năm trước 30 tỷ", "năm trước"),
        fact("u2", s["question"], "năm nay", assertion="hypothetical"),
    ]))
    assert len(resolved["active_facts"]) == 2
    assert {f["period"] for f in resolved["facts"]} == {"năm trước", "năm nay"}
    assert resolved["memory_chunk_ids"] == ["law"]
    assert resolved["facts"][1]["assertion"] == "hypothetical"


@pytest.mark.parametrize("proposal", [
    fact("a1", "Mức thuế được giải thích.", ""),
    fact("u1", "Doanh thu năm trước 99 tỷ", "năm trước"),
])
def test_a_fact_that_is_not_a_user_quote_is_never_saved(proposal):
    # an assistant turn's words, or a value the user did not say: not saved, the turn goes on (live 23/12)
    resolved = resolve_conversation(state(), plan(facts=[proposal]))
    assert resolved["facts"] == [] and resolved["ignored_facts"][0]["reason"] == "quote not in a user turn"


def test_a_fact_quoted_from_the_company_profile_is_not_saved_and_the_turn_goes_on():
    # FULL50_PROMPT_V2_FINISH_20261113 retail_040: the rewrite quoted the profile's industry as a user fact; the turn
    # then failed as context_resolution_unavailable. The profile already reaches every step, so nothing is lost.
    s = {**state(), "company_context": {"industry": "Siêu thị bán lẻ nhiều loại hàng hóa/tạp hóa"}}
    profile = fact("u2", "Siêu thị bán lẻ nhiều loại hàng hóa/tạp hóa", "", field="industry")
    resolved = resolve_conversation(s, plan(facts=[profile, fact("u1", "Doanh thu năm trước 30 tỷ", "năm trước")]))
    assert [f["quote"] for f in resolved["facts"]] == ["Doanh thu năm trước 30 tỷ"]
    assert resolved["ignored_facts"] == [{"field": "industry", "period": "",
                                          "quote": "Siêu thị bán lẻ nhiều loại hàng hóa/tạp hóa",
                                          "reason": "quote from company profile"}]


def test_a_quote_in_neither_a_user_turn_nor_the_profile_is_not_saved_and_the_turn_goes_on():
    # live 23/12: a failed quote failed the rewrite, its repair, and the turn (context_resolution_unavailable)
    s = {**state(), "company_context": {"industry": "Siêu thị"}}
    resolved = resolve_conversation(s, plan(facts=[fact("u2", "Doanh thu năm trước 99 tỷ", "")]))
    assert resolved["facts"] == [] and resolved["active_facts"] == []
    assert resolved["ignored_facts"] == [{"field": "revenue", "period": "", "quote": "Doanh thu năm trước 99 tỷ",
                                          "reason": "quote not in a user turn"}]


def test_a_quote_that_differs_only_in_spacing_is_saved_as_the_user_typed_it():
    # live 23/12: "quý 4/2026:  100 triệu" (two spaces) quoted with one space
    s = {**state(), "question": "- Thuế TNDN: tổng chi phí được trừ quý 4/2026:  100 triệu"}
    resolved = resolve_conversation(s, plan(facts=[fact(s["current_turn_id"],
                                                        "tổng chi phí được trừ quý 4/2026: 100 triệu", "quý 4/2026")]))
    assert [f["quote"] for f in resolved["facts"]] == ["tổng chi phí được trừ quý 4/2026:  100 triệu"]


def test_a_new_fact_with_a_period_its_quote_does_not_show_is_never_saved():
    resolved = resolve_conversation(state(), plan(facts=[fact("u1", "Doanh thu năm trước 30 tỷ", "năm nay")]))
    assert resolved["facts"] == [] and resolved["active_facts"] == []
    assert resolved["ignored_facts"][0]["reason"] == "period not within quote"


def test_correction_preserves_audit_and_cannot_replace_another_period():
    s = state()
    initial = resolve_conversation(s, plan(facts=[fact("u1", "Doanh thu năm trước 30 tỷ", "năm trước")]))
    old_id = initial["facts"][0]["fact_id"]
    s.update(question="Tôi sửa lại, doanh thu năm trước 25 tỷ.", conversation_memory={"facts": initial["facts"]})
    corrected = fact("u2", "doanh thu năm trước 25 tỷ", "năm trước", replaces_fact_ids=[old_id])
    out = resolve_conversation(s, plan(mode="correction", facts=[corrected]))
    assert out["facts"][0]["superseded_by"] == out["facts"][1]["fact_id"]
    assert len(out["active_facts"]) == 1
    assert initial["facts"][0]["superseded_by"] is None  # no mutation of saved snapshot
    s["question"] = "doanh thu năm nay 25 tỷ"
    with pytest.raises(ValueError, match="same fact field and period"):
        resolve_conversation(s, plan(mode="correction", facts=[
            fact("u2", s["question"], "năm nay", replaces_fact_ids=[old_id])]))


def test_new_topic_does_not_inherit_citations_and_unknown_turns_are_rejected():
    assert resolve_conversation(state(), plan(mode="new_topic", related_turn_ids=[]))["memory_chunk_ids"] == []
    with pytest.raises(ValueError):
        resolve_conversation(state(), plan(related_turn_ids=["invented"]))
    with pytest.raises(ValueError):
        resolve_conversation(state(), plan(mode="new_topic"))


def test_old_quote_cannot_revive_a_corrected_fact():
    s = state()
    proposal = fact("u1", "Doanh thu năm trước 30 tỷ", "năm trước")
    initial = resolve_conversation(s, plan(facts=[proposal]))
    initial["facts"][0]["superseded_by"] = "replacement"
    s["conversation_memory"] = {"facts": initial["facts"]}
    with pytest.raises(ValueError, match="revived"):
        resolve_conversation(s, plan(facts=[proposal]))


def test_explicit_date_can_be_inherited_but_default_date_cannot():
    s = state()
    s["conversation_memory"] = {"requests": [{"turn_id": "u1", "question": "Tax?", "on_date": "2025-12-31",
                                               "date_supplied": False}]}
    # An unproven inheritance is dropped and the turn goes on with its own date (live 16/11: the rewrite named an
    # undated turn, the repair hit a provider error, and the whole answer lost its figures).
    dropped = resolve_conversation(s, plan(inherit_date_from="u1"))
    assert dropped["inherited_date"] is None
    assert dropped["ignored_date_from"] == {"turn_id": "u1", "reason": "related turn has no explicit date"}
    assert resolve_conversation(s, plan(inherit_date_from="u9"))["ignored_date_from"]["reason"] == "not a related turn"
    s["conversation_memory"]["requests"][0]["date_supplied"] = True
    assert resolve_conversation(s, plan(inherit_date_from="u1"))["inherited_date"] == "2025-12-31"


def test_rejected_history_citations_override_saved_evidence_and_failed_answer_has_no_sources():
    s = state()
    s["conversation_memory"] = {"requests": [{"turn_id": "u1", "question": "old", "citation_ids": ["law"]}]}
    s["history"][1]["citations"] = []
    assert conversation_view(s)["requests"][0]["citation_ids"] == []
    s["conversation_resolution"] = resolve_conversation(s, plan())
    m = completed_memory(s, {"status": "error", "citations": [{"chunk_id": "bad"}]})
    assert m["requests"][-1]["citation_ids"] == []


def test_schema_rejects_invalid_provenance_at_provider_boundary():
    s = state()
    payload = {"query": "Thuế TNDN?", "keywords": [], "search_queries": [], "requested_outputs": [],
               "conversation": plan(related_turn_ids=["a1"]), "request_parts": [s["question"]]}
    with pytest.raises(ValidationError):
        bound_conversation_schema(state()).model_validate(payload)


async def test_rewrite_adds_tax_subject_and_reuses_sources_in_one_existing_call():
    s = state()
    s["question"] = "Hướng dẫn công thức ước tính và những số liệu cần có?"
    payload = {"query": s["question"], "keywords": ["công thức"], "search_queries": [],
               "requested_outputs": [{"kind": "formula", "source_id": 1}], "conversation": plan(),
               "request_parts": [s["question"]]}

    async def answer(task, system, user, schema, **kwargs):
        assert "u1" in user and "u2" in user
        return schema.model_validate(payload)

    gateway = SimpleNamespace(structured_completion=AsyncMock(side_effect=answer))
    deps = TaxQADeps(gateway, None, Settings(_env_file=None), prompts=PromptVersions(rewrite="v16"))
    trace = TraceContext()
    update = await make_nodes(deps, trace)["rewrite_query"](s)
    assert update["rewritten_query"].startswith("thuế thu nhập doanh nghiệp:")
    assert update["memory_chunk_ids"] == ["law"]
    assert update["request_types"] == ["calculation"]
    assert gateway.structured_completion.await_count == 1
    assert any(e.node_name == "conversation_resolution" for e in trace.events)


def test_summary_parts_must_come_from_selected_user_turns():
    s = state()
    s["question"] = "Tóm tắt việc đã hỏi."
    payload = {"query": s["question"], "keywords": [], "search_queries": [], "requested_outputs": [],
               "conversation": plan(mode="summary"), "request_parts": ["thuế TNDN"]}
    assert bound_conversation_schema(s).model_validate(payload).request_parts == ["thuế TNDN"]
    payload["request_parts"] = [s["question"]]
    with pytest.raises(ValidationError, match="each selected user turn"):
        bound_conversation_schema(s).model_validate(payload)
    payload["request_parts"] = ["Mức thuế được giải thích."]
    with pytest.raises(ValidationError):
        bound_conversation_schema(s).model_validate(payload)
    payload["request_parts"] = ["thuế TNDN"]
    payload["conversation"] = plan(mode="new_topic", related_turn_ids=[])
    with pytest.raises(ValidationError, match="selected user turns"):
        bound_conversation_schema(s).model_validate(payload)


async def test_memory_candidates_share_embedding_and_remain_inside_rerank_budget():
    repo = SimpleNamespace(search=AsyncMock(return_value=[chunk("new"), chunk("shared")]),
                           memory_search=AsyncMock(return_value=[chunk("old"), chunk("shared")]))
    embedder = SimpleNamespace(model_name="test", embed_query=AsyncMock(return_value=[0.2, 0.4]))
    settings = Settings(_env_file=None, retrieve_top_k=3)
    service = RetrievalService(repo, embedder, settings=settings)
    out = await service.hybrid_search("q", [], on_date=date(2026, 10, 27), memory_chunk_ids=["old"])
    assert [c.chunk_id for c in out] == ["old", "shared", "new"]
    assert embedder.embed_query.await_count == 1
    assert repo.memory_search.call_args.args[1:4] == ([0.2, 0.4], date(2026, 10, 27), "test")


def test_summary_selection_is_scoped_and_can_return_to_an_older_topic():
    s = state()
    s["history"] += [{"role": "user", "message_id": "vat", "content": "Hỏi về GTGT"},
                     {"role": "assistant", "content": "VAT answer", "citations": [{"chunk_id": "vat-law"}]}]
    out = resolve_conversation(s, plan(mode="summary", related_turn_ids=["u1"]))
    assert out["memory_chunk_ids"] == ["law"]
    assert "vat-law" not in out["memory_chunk_ids"]


# ---------------------------------------------------------------- facts the related turn was answered with
def answered_turn_two():
    """u1 states the revenue; u2 (a follow-up of u1) is answered with that fact; u3 follows u2."""
    s = state()
    s["conversation_resolution"] = resolve_conversation(
        s, plan(facts=[fact("u1", "Doanh thu năm trước 30 tỷ", "năm trước")]))
    memory = completed_memory(s, {"status": "answered"})
    later = {**state(), "current_turn_id": "u3", "question": "Tôi chưa có số lợi nhuận, cần thêm số liệu nào?",
             "conversation_memory": memory,
             "history": state()["history"] + [{"message_id": "u2", "role": "user", "content": state()["question"]},
                                               {"message_id": "a2", "role": "assistant", "content": "Trả lời."}]}
    return memory, later


def test_the_answered_turn_records_the_facts_it_used():
    memory, _ = answered_turn_two()
    assert memory["requests"][-1]["fact_ids"] == [memory["facts"][0]["fact_id"]]


def test_a_follow_up_keeps_the_facts_its_related_turn_used():
    # accounting turn 09, live 12/11: the rewrite related the turn to turn 08 but listed no fact_ids, so the
    # revenue turn 08 had been answered with was lost and the CIT calculator did not run
    memory, later = answered_turn_two()
    out = resolve_conversation(later, plan(related_turn_ids=["u2"]))
    assert [f["quote"] for f in out["active_facts"]] == ["Doanh thu năm trước 30 tỷ"]


def test_a_new_topic_or_a_superseded_fact_is_not_inherited():
    memory, later = answered_turn_two()
    assert resolve_conversation(later, plan(mode="new_topic", related_turn_ids=[]))["active_facts"] == []
    old_id = memory["facts"][0]["fact_id"]
    later["question"] = "Tôi sửa lại, doanh thu năm trước 25 tỷ."
    corrected = fact("u3", "doanh thu năm trước 25 tỷ", "năm trước", replaces_fact_ids=[old_id])
    out = resolve_conversation(later, plan(mode="correction", related_turn_ids=["u2"], facts=[corrected]))
    assert [f["quote"] for f in out["active_facts"]] == ["doanh thu năm trước 25 tỷ"]


def test_an_unrelated_turns_facts_are_not_inherited():
    _, later = answered_turn_two()
    out = resolve_conversation(later, plan(related_turn_ids=["u1"]))  # u1 itself was answered with no saved fact
    assert out["active_facts"] == []


def test_a_figure_without_its_own_year_takes_the_year_said_just_before_it_in_the_sentence():
    # CIT_TWO_TURN_20261122: "DT 2026 14 tỷ, chi phí 12 tỷ, DT 2025 10 tỷ": the rewrite filed "chi phí 12 tỷ" as 2026,
    # and code dropped it because the quote does not show the year. The sentence does, right before it.
    s = {**state(), "question": "DT 2026 14 tỷ, chi phí 12 tỷ, DT 2025 10 tỷ, không liên kết"}
    resolved = resolve_conversation(s, plan(facts=[
        fact("u2", "DT 2026 14 tỷ", "2026"), fact("u2", "chi phí 12 tỷ", "2026", field="cost"),
        fact("u2", "DT 2025 10 tỷ", "2025")]))
    assert [(f["field"], f["period"]) for f in resolved["active_facts"]] == [
        ("revenue", "2026"), ("cost", "2026"), ("revenue", "2025")]
    assert resolved["ignored_facts"] == []


@pytest.mark.parametrize(("question", "period"), [
    ("chi phí 12 tỷ, DT 2026 14 tỷ", "2026"),             # the year comes after the figure
    ("DT 2025 10 tỷ, chi phí 12 tỷ", "2026"),             # the year before it is another one
    ("DT 2026 14 tỷ. chi phí 12 tỷ", "2026"),             # another sentence
])
def test_a_year_is_inherited_only_from_just_before_in_the_same_sentence(question, period):
    s = {**state(), "question": question}
    resolved = resolve_conversation(s, plan(facts=[fact("u2", "chi phí 12 tỷ", period, field="cost")]))
    assert resolved["active_facts"] == [] and resolved["ignored_facts"][0]["reason"] == "period not within quote"


def test_a_fact_quoted_from_an_attached_file_is_not_saved_and_the_turn_goes_on():
    # live 01/12 CHAT_FILES_20261130 case 12: the rewrite read the file's beginning and quoted "nộp hồ sơ khai thuế
    # GTGT quý III/2026" as a user fact; the whole turn failed as context_resolution_unavailable. The file reaches
    # the answer as an F source already, so the fact is not saved and the turn goes on.
    notice = {"label": "F1", "id": "f1", "name": "qd.docx", "kind": "text",
              "content": "Hành vi vi phạm: nộp hồ sơ khai thuế GTGT quý III/2026 quá thời hạn 45 ngày.\nPhạt [5] triệu"}
    s = {**state(), "attached_files": [notice]}
    from_file = fact("u2", "nộp hồ sơ khai thuế GTGT quý III/2026", "quý III/2026", field="other")
    cleaned = fact("u2", "Phạt (5) triệu", "", field="other")
    user = fact("u1", "Doanh thu năm trước 30 tỷ", "năm trước")
    resolved = resolve_conversation(s, plan(facts=[from_file, cleaned, user]))
    assert [f["quote"] for f in resolved["facts"]] == ["Doanh thu năm trước 30 tỷ"]
    assert [i["reason"] for i in resolved["ignored_facts"]] == ["quote from attached file"] * 2
    without_file = resolve_conversation(state(), plan(facts=[from_file]))  # not saved without the file either
    assert without_file["facts"] == [] and without_file["ignored_facts"][0]["reason"] == "quote not in a user turn"


TURN = "38a8f460-6e23-499a-8169-dcfbf969eb8c"
OTHER_TURN = "9f0d1c5e-2b7a-4c11-8e65-70b1d2a4c3f7"


@pytest.mark.parametrize("copied", [TURN[:-1], TURN[:5] + TURN[6:], TURN.replace("6e23", "6e32")])
def test_a_turn_id_copied_with_a_slip_still_names_its_turn(copied):
    # CHAT_FILES_20261130 run 2 case 2: the rewrite dropped the last character of the only turn's id, the repair call
    # copied it wrong again, and the turn ended as context_resolution_unavailable
    s = {**state(), "current_turn_id": TURN, "history": [], "question": "Nếu hàng là bia thì 8% có đúng không?"}
    out = resolve_conversation(s, plan(mode="new_topic", related_turn_ids=[], facts=[
        fact(copied, "bia", "", field="product_composition")]))
    assert [(f["source_turn_id"], f["quote"]) for f in out["active_facts"]] == [(TURN, "bia")]


@pytest.mark.parametrize("source, quote", [
    (TURN[:-1], "rượu"),       # the right turn, words it does not say
    ("turn-1", "bia"),         # an invented id, not a slip
    (OTHER_TURN, "bia"),       # another turn's id
])
def test_a_slip_in_the_turn_id_never_excuses_the_quote_or_another_turn(source, quote):
    s = {**state(), "current_turn_id": TURN, "question": "Nếu hàng là bia thì 8% có đúng không?",
         "history": [{"message_id": OTHER_TURN, "role": "user", "content": "Doanh thu năm trước 30 tỷ"}]}
    out = resolve_conversation(s, plan(mode="new_topic", related_turn_ids=[], facts=[fact(source, quote, "")]))
    assert out["facts"] == [] and out["ignored_facts"][0]["reason"] == "quote not in a user turn"


def test_a_slot_reply_in_the_current_turn_replaces_the_value_it_was_asked_for():
    # live 23/12: "chi phí được trừ quý 4/2026: như bạn tính bên trên", then the figure itself when asked for it
    s = state()
    s["history"][0]["content"] = "Chi phí được trừ năm trước: như bạn tính bên trên"
    initial = resolve_conversation(s, plan(facts=[fact("u1", "Chi phí được trừ năm trước: như bạn tính bên trên",
                                                       "năm trước", field="cost")]))
    old_id = initial["facts"][0]["fact_id"]
    s.update(question="Chi phí được trừ năm trước: 100 triệu", conversation_memory={"facts": initial["facts"]})
    reply = fact("u2", "Chi phí được trừ năm trước: 100 triệu", "năm trước", field="cost", replaces_fact_ids=[old_id])
    out = resolve_conversation(s, plan(mode="clarification", facts=[reply]))
    assert [f["quote"] for f in out["active_facts"]] == ["Chi phí được trừ năm trước: 100 triệu"]
    with pytest.raises(ValueError, match="correction or clarification"):
        resolve_conversation(s, plan(mode="follow_up", facts=[reply]))
