"""Retrieval metrics and relevance-gate calibration, implemented from the standard formulas (no framework).

All functions are pure so they can be unit-tested without a database or a model.

- `coverage_at_k`   = |gold ∩ top-k| / |gold|  (Recall@k; for a one-source question it is 0 or 1)
- `reciprocal_rank` = 1 / rank of the first gold item within top-k, else 0  (mean over questions = MRR@k)
- `bootstrap_ci`    = percentile bootstrap confidence interval of the mean
- `sweep_thresholds` / `choose_threshold`: accept/reject rates of the relevance gate as the threshold moves
"""

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from statistics import fmean


def coverage_at_k(retrieved: Sequence[str], gold: Iterable[str], k: int) -> float:
    gold_set = set(gold)
    if not gold_set:
        return 0.0
    return len(gold_set & set(retrieved[:k])) / len(gold_set)


def hit_at_k(retrieved: Sequence[str], gold: Iterable[str], k: int) -> float:
    return 1.0 if set(gold) & set(retrieved[:k]) else 0.0


def reciprocal_rank(retrieved: Sequence[str], gold: Iterable[str], k: int) -> float:
    gold_set = set(gold)
    for rank, item in enumerate(retrieved[:k], start=1):
        if item in gold_set:
            return 1.0 / rank
    return 0.0


def bootstrap_ci(
    values: Sequence[float], n_resamples: int = 2000, confidence: float = 0.95, seed: int = 7
) -> tuple[float, float, float]:
    """Return (mean, low, high); a single or empty sample has a degenerate interval."""
    if not values:
        return (0.0, 0.0, 0.0)
    mean = fmean(values)
    if len(values) == 1:
        return (mean, mean, mean)
    rng = random.Random(seed)
    means = sorted(fmean(rng.choices(values, k=len(values))) for _ in range(n_resamples))
    alpha = (1 - confidence) / 2
    return (mean, means[int(alpha * n_resamples)], means[int((1 - alpha) * n_resamples) - 1])


@dataclass(frozen=True)
class ThresholdPoint:
    threshold: float
    accept_rate: float  # answerable questions whose best score reaches the threshold (want high)
    reject_rate: float  # out-of-scope questions whose best score stays below it (want high)

    @property
    def youden(self) -> float:
        return self.accept_rate + self.reject_rate - 1.0

    @property
    def balanced_accuracy(self) -> float:
        return (self.accept_rate + self.reject_rate) / 2.0


def sweep_thresholds(
    answerable_scores: Sequence[float], unanswerable_scores: Sequence[float], thresholds: Sequence[float]
) -> list[ThresholdPoint]:
    points = []
    for t in thresholds:
        accept = fmean(s >= t for s in answerable_scores) if answerable_scores else 0.0
        reject = fmean(s < t for s in unanswerable_scores) if unanswerable_scores else 0.0
        points.append(ThresholdPoint(round(t, 4), accept, reject))
    return points


def choose_threshold(points: Sequence[ThresholdPoint], min_accept: float | None = None) -> ThresholdPoint:
    """Highest Youden index; ties go to the lower threshold (fewer false refusals).

    With `min_accept`, only thresholds that keep at least that share of answerable questions are eligible: a false
    refusal costs more than a false accept because the answer step still declines when the context is insufficient.
    """
    eligible = [p for p in points if min_accept is None or p.accept_rate >= min_accept] or list(points)
    return max(eligible, key=lambda p: (p.youden, -p.threshold))
