from copy import deepcopy

import pytest

from tests.eval.holdout_gate import validate_rows


def row(**updates):
    return {
        "id": "hqa_001",
        "query": "A new independently reviewed question?",
        "category": "single_clause",
        "family_id": "new_family",
        "as_of_date": "2031-07-01",
        "reviewed_at": "2031-06-01",
        "reviewer": "Independent reviewer fixture",
        "review_status": "approved",
        "independence_reviewed": True,
        "evidence_reviewed": True,
        "expected_doc": "SYNTHETIC",
        "expected_path": "Article 8",
        "source_excerpt": "Verified source",
        "source_chunk_ids": ["synthetic"],
        "secondary_docs": [],
        "must_refuse": False,
        "needs_clarification": False,
        "reference_answer": "Expected supported answer",
        **updates,
    }


def test_old_question_cannot_be_reused_by_renaming_id_or_changing_punctuation():
    with pytest.raises(ValueError, match="Duplicate"):
        validate_rows([row(query="OLD question!!!")], [{"id": "old", "query": "Old question?"}], minimum=1)
    with pytest.raises(ValueError, match="Duplicate"):
        validate_rows([row(id="old")], [{"id": "old", "query": "Different query"}], minimum=1)


@pytest.mark.parametrize(
    "updates",
    [
        {"review_status": "draft"},
        {"independence_reviewed": False},
        {"evidence_reviewed": False},
        {"source_chunk_ids": []},
        {"needs_clarification": True},
    ],
)
def test_unreviewed_or_incomplete_holdout_cannot_be_locked(updates):
    with pytest.raises(ValueError):
        validate_rows([row(**updates)], [], minimum=1)


def test_requires_minimum_size_and_no_duplicate_new_rows():
    with pytest.raises(ValueError, match="32"):
        validate_rows([row()], [])
    first = row()
    with pytest.raises(ValueError, match="Duplicate"):
        validate_rows([first, deepcopy(first)], [], minimum=2)
    validate_rows([first], [], minimum=1)
