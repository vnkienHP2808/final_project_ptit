import pytest

from tests.eval.retrieval_metrics import (
    bootstrap_ci,
    choose_threshold,
    coverage_at_k,
    hit_at_k,
    reciprocal_rank,
    sweep_thresholds,
)


def test_coverage_hit_and_reciprocal_rank_follow_the_standard_definitions() -> None:
    retrieved = ["a", "b", "c", "d", "e", "f"]
    assert coverage_at_k(retrieved, ["c", "z"], 5) == 0.5
    assert coverage_at_k(retrieved, ["f"], 5) == 0.0  # rank 6 is outside the cut-off
    assert coverage_at_k(retrieved, [], 5) == 0.0
    assert hit_at_k(retrieved, ["z", "b"], 3) == 1.0
    assert reciprocal_rank(retrieved, ["c"], 5) == pytest.approx(1 / 3)
    assert reciprocal_rank(retrieved, ["c", "a"], 5) == 1.0
    assert reciprocal_rank(retrieved, ["f"], 5) == 0.0


def test_bootstrap_interval_contains_the_mean_and_is_reproducible() -> None:
    values = [1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0, 1.0]
    mean, low, high = bootstrap_ci(values)
    assert mean == pytest.approx(0.75)
    assert low <= mean <= high
    assert bootstrap_ci(values) == (mean, low, high)
    assert bootstrap_ci([0.5]) == (0.5, 0.5, 0.5)
    assert bootstrap_ci([]) == (0.0, 0.0, 0.0)


def test_threshold_sweep_and_choice() -> None:
    answerable = [0.80, 0.70, 0.65, 0.55]
    unanswerable = [0.50, 0.45, 0.60]
    points = sweep_thresholds(answerable, unanswerable, [0.4, 0.5, 0.6, 0.7, 0.9])
    by_t = {p.threshold: p for p in points}
    assert by_t[0.4].accept_rate == 1.0 and by_t[0.4].reject_rate == 0.0
    assert by_t[0.9].accept_rate == 0.0 and by_t[0.9].reject_rate == 1.0
    best = choose_threshold(points)
    assert best.threshold == 0.7  # accepts 2/4 answerable, rejects 3/3 -> youden 0.5; 0.6 gives 3/4 + 2/3 -> 0.42
    guarded = choose_threshold(points, min_accept=0.75)
    assert guarded.accept_rate >= 0.75 and guarded.threshold == 0.6
