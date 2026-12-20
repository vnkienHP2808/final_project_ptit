import asyncio
import json
from datetime import date
from types import SimpleNamespace

import pytest

from app.services.llm_gateway import LLMError
from tests.eval import generate_golden_v2 as golden
from tests.eval.generate_golden_candidates import Chunk, Row, Single, Temporal

CHUNK = Chunk("c1", "d1", "01/2026/TT-BTC", "thong_tu", "Thông tư mẫu", "Điều 9 > Khoản 1",
              "Mức phí là 1.500.000 đồng.", ["VAT"], None, None)


def case(query: str = "Phí bao nhiêu?") -> golden.Case:
    return golden.single_case(Chunk(**{**CHUNK.__dict__, "content": f"{query} Mức phí là 1.500.000 đồng."}), "VAT", [])


class Gateway:
    """Answers every prompt; `refuse` marks the passage as unusable, `fail` raises."""

    def __init__(self, cost=0.01, refuse=(), fail=()):
        self.cost, self.refuse, self.fail, self.asked = cost, refuse, fail, []

    async def structured_completion(self, task, system, user, schema, trace=None, temperature=0.0):
        self.asked.append(user)
        trace.events.append(SimpleNamespace(estimated_cost=self.cost))
        if any(word in user for word in self.fail):
            raise LLMError("hỏng")
        return schema(feasible=not any(word in user for word in self.refuse), query="Phí là bao nhiêu?",
                      reference_answer="1,5 triệu đồng")


def drafter(tmp_path, gateway, budget=1.0):
    return golden.Drafter(gateway, "model", tmp_path / "drafts.jsonl", budget, concurrency=1)


def test_article_is_the_part_before_the_clause():
    assert golden.article("Điều 9 > Khoản 1–3") == "Điều 9"
    assert golden.article("Phụ lục I (phần 66/71)") == "Phụ lục I"
    assert golden.article("Điều 12a") == "Điều 12a"


def write_sets(folder, skip=""):
    (folder / "frozen/teacher_qa").mkdir(parents=True)
    for name in golden.OLD_SETS:
        row = {"id": name, "query": f"câu {name}", "source_chunk_ids": [f"chunk {name}"]}
        (folder / name).write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    for name in golden.TEACHER_SETS:
        question = {"id": name, "turns": ["một", "hai"], "sources": [{"doc": name, "path": "Điều 4 > Khoản 1"}]}
        (folder / name).write_text(json.dumps({"questions": [question]}, ensure_ascii=False), encoding="utf-8")
    (folder / "supermarket_qa.v1.json").write_text(json.dumps({"questions": [{"id": "retail", "query": "ba"}]}))
    if skip:
        (folder / skip).unlink()


def test_every_earlier_set_counts_as_used(tmp_path, monkeypatch):
    write_sets(tmp_path)
    monkeypatch.setattr(golden, "HERE", tmp_path)
    ids, articles, asked = golden.used_sources()
    assert ids == {f"chunk {name}" for name in golden.OLD_SETS}
    assert articles == {(name, "Điều 4") for name in golden.TEACHER_SETS}
    assert len(asked) == len(golden.OLD_SETS) + 2 * len(golden.TEACHER_SETS) + 1


def test_a_missing_earlier_set_stops_the_run(tmp_path, monkeypatch):
    write_sets(tmp_path, skip=golden.OLD_SETS[-1])
    monkeypatch.setattr(golden, "HERE", tmp_path)
    with pytest.raises(FileNotFoundError):
        golden.used_sources()


def test_fill_replaces_refused_passages_and_stops_at_the_quota(tmp_path):
    gateway = Gateway(refuse=["A?"])
    group = golden.Group(2, [case("A?"), case("B?"), case("C?"), case("D?")])
    rows = asyncio.run(golden.fill(group, drafter(tmp_path, gateway).ask))
    assert len(rows) == 2
    assert len(gateway.asked) == 3  # the refused one, then one replacement; D was never paid for


def test_a_stored_draft_is_not_paid_for_again(tmp_path):
    asyncio.run(drafter(tmp_path, Gateway()).ask(case()))
    again = Gateway()
    draft = asyncio.run(drafter(tmp_path, again).ask(case()))
    assert isinstance(draft, Single) and draft.query == "Phí là bao nhiêu?"
    assert again.asked == []


def test_no_call_starts_once_the_budget_is_spent(tmp_path):
    gateway = Gateway(cost=0.6)
    asker = drafter(tmp_path, gateway, budget=1.0)
    asyncio.run(golden.fill(golden.Group(5, [case(f"{n}?") for n in range(5)]), asker.ask))
    assert len(gateway.asked) == 2


def test_a_failed_call_is_counted_and_can_be_asked_again(tmp_path):
    asker = drafter(tmp_path, Gateway(fail=["Phí"]))
    assert asyncio.run(asker.ask(case())) is None
    assert (asker.failed, asker.calls, asker.spent) == (1, 1, 0.01)
    assert not (tmp_path / "drafts.jsonl").exists()


def row(**changes) -> Row:
    base = {"category": "single_clause", "query": "Cửa hàng em đóng phí bao nhiêu?", "tax_types": ["VAT"],
            "as_of_date": "2026-12-18", "expected_doc": "01/2026/TT-BTC", "expected_path": "Điều 9",
            "reference_answer": "Mức phí là 1.500.000 đồng.", "source_excerpt": "Mức phí là 1.500.000 đồng một năm."}
    return Row(**{**base, **changes})


def test_a_clean_draft_has_no_warning():
    assert golden.warnings_for(row(), set()) == []
    # leading zeros and thousands separators are the same figure
    same = row(reference_answer="1500000 đồng, trong 1 năm", source_excerpt="01 năm: 1.500.000")
    assert golden.warnings_for(same, set()) == []


@pytest.mark.parametrize("changes, expected", [
    ({"reference_answer": "Mức phí là 2.000.000 đồng."}, "2000000"),
    ({"query": "Theo Điều 9 thì đóng bao nhiêu?"}, "số hiệu"),
    ({"query": "Nghị định 68 quy định phí thế nào?"}, "số hiệu"),
    ({"query": "Có phải mức phí là 1.500.000 đồng một năm không?"}, "chép ít nhất 8 chữ"),
    ({"reference_answer": " "}, "thiếu đáp án"),
])
def test_warnings_point_at_drafts_to_check(changes, expected):
    assert any(expected in w for w in golden.warnings_for(row(**changes), set()))


def test_words_shared_with_a_prompt_are_marked():
    prompt = golden.runs("ví dụ: cửa hàng em đóng phí bao nhiêu", 6)
    assert any("prompt" in w for w in golden.warnings_for(row(), prompt))


def test_a_question_close_to_an_earlier_one_is_marked():
    class Embedder:
        async def embed_batch(self, texts):
            return [[1.0, 0.0] if "phí" in t else [0.0, 1.0] for t in texts]
    marks = [[], []]
    rows = [row(), row(query="Hóa đơn lập khi nào?")]
    asyncio.run(golden.mark_similar(rows, marks, [("gqa_001", "phí cũ")], Embedder()))
    assert "gqa_001" in marks[0][0] and marks[1] == []


def test_amendments_reach_the_model_and_the_reviewer_but_are_not_the_expected_passage():
    change = SimpleNamespace(document_number="02/2026/TT-BTC", structure_path="Điều 1", content="Mức phí là 2 triệu.",
                             chunk_id="c2")
    made = golden.single_case(CHUNK, "VAT", [change])
    assert "Mức phí là 2 triệu." in made.prompt
    (only,) = made.rows(Single(feasible=True, query="q", reference_answer="a"))
    assert "Mức phí là 2 triệu." in only.source_excerpt
    assert (only.source_chunk_ids, only.secondary_docs) == (["c1"], ["02/2026/TT-BTC"])


def test_review_page_shows_every_draft_with_its_source():
    record = {"id": "gv2_001", **row().__dict__, "warnings": ["xem lại số"]}
    page = golden.review_page([record], "model")
    for part in ("gv2_001", "⚠ xem lại số", "> Mức phí là 1.500.000 đồng một năm.", "có 1, cần 20"):
        assert part in page


def test_more_adds_drafts_per_group():
    assert golden.parse_more("multi_hop=4,single_clause:VAT=2") == {"multi_hop": 4, "single_clause:VAT": 2}
    assert golden.parse_more("") == {}


def test_a_joined_passage_keeps_every_chunk_id():
    joined = Chunk(**{**CHUNK.__dict__, "chunk_id": "c1,c2"})
    made = golden.temporal_case(CHUNK, joined, date(2026, 5, 2), date(2026, 8, 30), [], [], "mức phạt")
    assert "Hỏi đúng chỗ khác nhau này: mức phạt." in made.prompt
    old, new = made.rows(Temporal(feasible=True, query_old="cũ", answer_old="a", query_new="mới", answer_new="b"))
    assert (old.source_chunk_ids, new.source_chunk_ids) == (["c1"], ["c1", "c2"])
    assert (old.as_of_date, new.as_of_date) == ("2026-05-02", "2026-08-30")
