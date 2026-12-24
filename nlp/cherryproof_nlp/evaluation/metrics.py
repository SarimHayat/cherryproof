"""Standard measures for rankings and for agreement, written out so they can be checked by hand."""

from collections.abc import Callable, Sequence

import numpy as np

RELEVANT = 2  # labels of 2 (good) and 3 (strong) count as relevant
TIE_ORDERS = 500
RESAMPLES = 2000
SEED = 20261223

Measure = Callable[[Sequence[int]], float | None]


# Each of these takes the labels in ranked order: best score first.


def precision_at(labels: Sequence[int], k: int) -> float:
    return sum(label >= RELEVANT for label in labels[:k]) / k


def recall_at(labels: Sequence[int], k: int) -> float | None:
    """None when nothing is relevant: there was nothing to find."""
    relevant = sum(label >= RELEVANT for label in labels)
    return sum(label >= RELEVANT for label in labels[:k]) / relevant if relevant else None


def reciprocal_rank(labels: Sequence[int]) -> float | None:
    return next((1 / n for n, label in enumerate(labels, 1) if label >= RELEVANT), None)


def ndcg_at(labels: Sequence[int], k: int) -> float | None:
    """How close the order is to the best possible one. None when every label is 0."""

    def gain(order: Sequence[int]) -> float:
        return sum((2**label - 1) / np.log2(n + 1) for n, label in enumerate(order[:k], 1))

    best = gain(sorted(labels, reverse=True))
    return float(gain(labels) / best) if best else None


MEASURES: dict[str, Measure] = {
    "NDCG@5": lambda labels: ndcg_at(labels, 5),
    "NDCG@3": lambda labels: ndcg_at(labels, 3),
    "Precision@3": lambda labels: precision_at(labels, 3),
    "Precision@5": lambda labels: precision_at(labels, 5),
    "Recall@3": lambda labels: recall_at(labels, 3),
    "Recall@5": lambda labels: recall_at(labels, 5),
    "MRR": reciprocal_rank,
}


def rank_quality(scores: Sequence[float], labels: Sequence[int]) -> dict[str, float | None]:
    """Every measure for one job. Equal scores are averaged over random orders."""
    if len(scores) != len(labels):
        raise ValueError("Every score needs a label")
    values, judged = np.asarray(scores, dtype=float).round(9), np.asarray(labels)
    orders = TIE_ORDERS if len(set(values.tolist())) < len(values) else 1
    random = np.random.default_rng(SEED)
    ranked = [
        judged[np.lexsort((random.random(len(values)), -values))].tolist() for _ in range(orders)
    ]
    return {name: _mean([measure(order) for order in ranked]) for name, measure in MEASURES.items()}


def _mean(values: Sequence[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return float(np.mean(known)) if known else None


def mean_with_interval(values: Sequence[float | None]) -> tuple[float, float, float] | None:
    """The mean over jobs, and where it would mostly be with other jobs like these (95%)."""
    known = np.array([value for value in values if value is not None])
    if not len(known):
        return None
    random = np.random.default_rng(SEED)
    means = random.choice(known, size=(RESAMPLES, len(known))).mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return float(known.mean()), float(low), float(high)


def weighted_kappa(first: Sequence[int], second: Sequence[int], levels: int = 4) -> float | None:
    """Agreement beyond chance, where being two levels apart counts four times as much as one.

    1 is perfect, 0 is what chance would give. None when it is not defined: too few labels, or
    all of them the same.
    """
    if len(first) != len(second) or not first:
        return None
    seen = np.zeros((levels, levels))
    for a, b in zip(first, second, strict=True):
        seen[a, b] += 1
    expected = np.outer(seen.sum(axis=1), seen.sum(axis=0)) / len(first)
    distance = np.subtract.outer(np.arange(levels), np.arange(levels)) ** 2
    by_chance = (distance * expected).sum()
    return float(1 - (distance * seen).sum() / by_chance) if by_chance else None
