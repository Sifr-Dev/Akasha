from __future__ import annotations

import pytest

from akasha.fusion import reciprocal_rank_fusion


def test_rrf_known_scores_and_order() -> None:
    fused = reciprocal_rank_fusion([["a", "b"], ["b", "c"]], k=60)
    assert [result.chunk_id for result in fused] == ["b", "a", "c"]
    scores = {result.chunk_id: result.score for result in fused}
    assert scores["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert scores["a"] == pytest.approx(1 / 61)
    assert scores["c"] == pytest.approx(1 / 62)


def test_rrf_ties_break_on_chunk_id() -> None:
    fused = reciprocal_rank_fusion([["b", "a"], ["a", "b"]], k=60)
    assert [result.chunk_id for result in fused] == ["a", "b"]
    assert fused[0].score == pytest.approx(fused[1].score)


def test_rrf_deduplicates_within_a_ranking() -> None:
    fused = reciprocal_rank_fusion([["a", "a", "b"]], k=60)
    scores = {result.chunk_id: result.score for result in fused}
    assert scores["a"] == pytest.approx(1 / 61)
    assert scores["b"] == pytest.approx(1 / 62)


def test_rrf_weights_scale_contributions() -> None:
    fused = reciprocal_rank_fusion([["a"], ["b"]], k=60, weights=[2.0, 1.0])
    scores = {result.chunk_id: result.score for result in fused}
    assert scores["a"] == pytest.approx(2 / 61)
    assert scores["b"] == pytest.approx(1 / 61)


def test_rrf_labels_are_recorded() -> None:
    fused = reciprocal_rank_fusion([["a"], ["a"]], k=60, labels=("bm25", "dense"))
    assert fused[0].sources == ("bm25", "dense")


def test_rrf_rejects_invalid_arguments() -> None:
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"]], k=0)
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"]], weights=[1.0, 2.0])
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"]], labels=("one", "two"))


def test_rrf_empty_input_is_empty() -> None:
    assert reciprocal_rank_fusion([]) == []
    assert reciprocal_rank_fusion([[], []]) == []
