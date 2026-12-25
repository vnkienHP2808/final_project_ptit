from datetime import date

import pytest

from tests.eval import build_golden_v2 as build


def drafts() -> list[dict]:
    category = {n: c for c, numbers in build.KEEP.items() for n in numbers}
    return [
        {
            "id": f"gv2_{n:03d}",
            "category": category.get(n, "single_clause"),
            "query": f"câu {n}",
            "reference_answer": "đáp án",
            "as_of_date": "2026-12-18",
            "source_chunk_ids": [f"c{n}"],
            "secondary_docs": [],
            "expected_doc": "01/2026/TT-BTC",
            "expected_path": "Điều 1",
            "source_excerpt": "nguồn",
            "warnings": ["x"],
            "must_refuse": category.get(n, "").startswith("out_of_scope"),
        }
        for n in sorted(set(category) | set(build.DROPPED))
    ]


def chunk(**changes) -> dict:
    return {"number": "01/2026/TT-BTC", "path": "Điều 1", "chunk_from": date(2026, 1, 1), "chunk_to": None,
            "document_from": date(2026, 1, 1), "document_to": None, **changes}


def chunks_of(rows: list[dict]) -> dict[str, dict]:
    return {i: chunk() for r in rows for i in r["source_chunk_ids"]}


def test_fifty_rows_with_the_planned_mix_and_no_draft_left_undecided():
    rows = build.assemble(drafts())
    assert len(rows) == 50 and build.check(rows, chunks_of(rows)) == []
    assert not {n for group in build.KEEP.values() for n in group} & set(build.DROPPED)
    with pytest.raises(SystemExit, match="999"):
        build.assemble([*drafts(), {**drafts()[0], "id": "gv2_999"}])


def test_a_pair_is_never_split_between_dev_and_test():
    pairs: dict[str, set] = {}
    for row in build.assemble(drafts()):
        if row["pair_id"]:
            pairs.setdefault(row["pair_id"], set()).add(row["split"])
    assert len(pairs) == 4 and all(len(halves) == 1 for halves in pairs.values())


def test_edits_replace_the_draft_and_are_marked():
    rows = {r["origin"]: r for r in build.assemble(drafts())}
    assert rows["gv2_017"]["query"] == build.EDITS[17][0]["query"] and rows["gv2_017"]["reviewer_edited"]
    assert rows["gv2_001"]["query"] == "câu 1" and not rows["gv2_001"]["reviewer_edited"]


@pytest.mark.parametrize("changes, expected", [
    ({"document_to": date(2026, 12, 18)}, "không có hiệu lực"),
    ({"chunk_from": date(2027, 1, 1)}, "không có hiệu lực"),
    ({"number": "92/2015/TT-BTC"}, "danh sách loại"),
])
def test_a_source_that_cannot_be_used_stops_the_build(changes, expected):
    rows = build.assemble(drafts())
    chunks = {**chunks_of(rows), "c1": chunk(**changes)}
    assert any(expected in problem for problem in build.check(rows, chunks))


def test_a_missing_source_stops_the_build():
    rows = build.assemble(drafts())
    chunks = chunks_of(rows)
    del chunks["c1"]
    assert any("không còn đoạn c1" in problem for problem in build.check(rows, chunks))
