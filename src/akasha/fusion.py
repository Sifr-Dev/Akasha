"""Reciprocal Rank Fusion over independently ranked result lists."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

DEFAULT_RRF_K = 60


@dataclass(frozen=True)
class FusedResult:
    chunk_id: str
    score: float
    sources: tuple[str, ...] = ()


def reciprocal_rank_fusion(
    rankings: Sequence[Iterable[str]],
    *,
    k: int = DEFAULT_RRF_K,
    weights: Sequence[float] | None = None,
    labels: Sequence[str] | None = None,
) -> list[FusedResult]:
    """Fuse ranked id lists with ``sum(weight / (k + rank))``.

    ``rank`` is 1-based. Ids are deduplicated across lists; repeated ids inside
    one list contribute only their first occurrence. Ties break on chunk id so
    fusion is stable regardless of dictionary iteration order.
    """
    if k <= 0:
        raise ValueError("rrf k must be positive")
    if weights is not None and len(weights) != len(rankings):
        raise ValueError("weights must match the number of rankings")
    if labels is not None and len(labels) != len(rankings):
        raise ValueError("labels must match the number of rankings")
    scores: dict[str, float] = {}
    provenance: dict[str, list[str]] = {}
    for index, ranking in enumerate(rankings):
        weight = 1.0 if weights is None else weights[index]
        label = f"list{index}" if labels is None else labels[index]
        seen: set[str] = set()
        rank = 0
        for chunk_id in ranking:
            if chunk_id in seen:
                continue
            seen.add(chunk_id)
            rank += 1
            scores[chunk_id] = scores.get(chunk_id, 0.0) + weight / (k + rank)
            provenance.setdefault(chunk_id, []).append(label)
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return [
        FusedResult(
            chunk_id=chunk_id,
            score=score,
            sources=tuple(provenance.get(chunk_id, ())),
        )
        for chunk_id, score in ordered
    ]
