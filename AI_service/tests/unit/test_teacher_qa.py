"""The committee-style question set is complete, gradable and runnable; the held-out half stays apart from dev."""

import pytest

from tests.eval.teacher_qa import FILES, load, scenarios


def dataset(split: str) -> dict:
    if not FILES[split].exists():
        pytest.skip("the held-out half is git-ignored")
    return load(split)


@pytest.mark.parametrize("split", list(FILES))
def test_each_half_has_one_gradable_question_of_every_kind(split):
    rows = dataset(split)["questions"]
    assert len(rows) == len({q["kind"] for q in rows}) == len({q["id"] for q in rows}) == 15
    for q in rows:
        assert q["turns"] and q["check"] and q["must_not"], q["id"]
        assert all(text.strip() for text in [*q["turns"], *q["check"], *q["must_not"]]), q["id"]


def test_the_sets_cover_the_same_kinds_and_share_no_question():
    sets = [dataset(split)["questions"] for split in FILES]
    assert len({frozenset(q["kind"] for q in rows) for rows in sets}) == 1
    turns = [t for rows in sets for q in rows for t in q["turns"]]
    assert len(turns) == len(set(turns))


def test_a_scenario_carries_the_turns_and_the_date_but_never_the_grading():
    data = dataset("dev")
    for q in data["questions"]:
        scenario = scenarios(data)[q["id"]]
        assert [t["question"] for t in scenario["turns"]] == q["turns"]
        assert {t["as_of_date"] for t in scenario["turns"]} == {data["as_of_date"]}
        assert not {"check", "must_not", "sources"} & set(scenario)
