from collections import Counter

from tests.eval.annotate_golden import annotate, assign_split, provenance


def rows() -> list[dict]:
    out = []
    for i in range(10):
        out.append({"id": f"s{i}", "category": "single_clause", "query": f"q{i}"})
    for i in range(3):
        out.append({"id": f"a{i}", "category": "ambiguous", "query": f"a{i}"})
    for pair in ("T1", "T2", "T3"):
        for side in (0, 1):
            out.append({"id": f"{pair}{side}", "category": "temporal_validity", "query": pair, "pair_id": pair})
    return out


def test_split_is_deterministic_balanced_and_keeps_pairs_together() -> None:
    first = assign_split(rows(), seed=1)
    assert first == assign_split(rows(), seed=1)
    singles = Counter(first[f"s{i}"] for i in range(10))
    assert singles == {"dev": 5, "test": 5}
    for pair in ("T1", "T2", "T3"):
        assert first[f"{pair}0"] == first[f"{pair}1"]
    assert first != assign_split(rows(), seed=2)


def test_existing_split_is_locked_unless_forced() -> None:
    data = rows()
    data[0]["split"] = "test"
    kept = annotate(data, {}, seed=1)
    assert kept[0]["split"] == "test"
    assert annotate(data, {}, seed=1, force_split=True)[0]["split"] == assign_split(data, 1)["s0"]


def test_provenance_distinguishes_kept_rewritten_and_hand_written() -> None:
    drafts = {"gqa_001": {"query": "gốc"}}
    kept = {"origin": "golden_candidates.gqa_001", "query": "gốc"}
    rewritten = {"origin": "golden_candidates.gqa_001 (sửa)", "query": "đã viết lại"}
    hand = {"origin": "viết tay từ chunk trong kho", "query": "x"}
    assert provenance(kept, drafts) == "gemini_kept"
    assert provenance(rewritten, drafts) == "gemini_rewritten"
    assert provenance(hand, drafts) == "hand_written"
