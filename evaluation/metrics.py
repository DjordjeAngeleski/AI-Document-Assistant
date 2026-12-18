"""Deterministic metrics over manually verified evidence support sets."""
from __future__ import annotations

from collections.abc import Sequence
from math import floor


def evidence_metrics(
    ranked_ids: Sequence[str],
    support_sets: Sequence[Sequence[Sequence[str]]],
    k: int,
) -> dict[str, float]:
    """Each fact has one or more alternatives; all chunks in an alternative must be present."""
    if k < 1 or not support_sets:
        raise ValueError("Positive K and at least one labeled fact required")
    if any(
        not alternatives or any(not group or len(set(group)) != len(group) for group in alternatives)
        for alternatives in support_sets
    ):
        raise ValueError("Every fact needs nonempty, deduplicated support sets")

    # A chunk can contribute to several facts but only occupies one rank.
    top = list(dict.fromkeys(ranked_ids))[:k]
    found = set(top)
    relevant = {
        chunk_id
        for alternatives in support_sets
        for group in alternatives
        for chunk_id in group
    }
    first_rank = next((rank for rank, cid in enumerate(top, 1) if cid in relevant), None)
    covered = sum(
        any(set(group) <= found for group in alternatives)
        for alternatives in support_sets
    )
    return {
        "hit": float(first_rank is not None),
        "reciprocal_rank": 1.0 / first_rank if first_rank else 0.0,
        "labeled_chunk_recall": len(found & relevant) / len(relevant),
        "evidence_coverage": covered / len(support_sets),
        "complete_evidence": float(covered == len(support_sets)),
    }


def percentile(values: Sequence[float], p: float) -> float | None:
    """Linear interpolation; None for an empty sample."""
    if not 0 <= p <= 100:
        raise ValueError("Percentile must be in [0, 100]")
    if not values:
        return None
    ordered = sorted(values)
    i = (len(ordered) - 1) * p / 100
    lower = floor(i)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (i - lower)
