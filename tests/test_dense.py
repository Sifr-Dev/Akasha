from __future__ import annotations

import math

import pytest

from akasha.dense import DEFAULT_DIMENSIONS, DenseIndex, HashedEmbedder


def test_embedding_is_l2_normalized() -> None:
    vector = HashedEmbedder(256).embed("alpha beta gamma delta")
    norm = math.sqrt(sum(value * value for value in vector.values()))
    assert norm == pytest.approx(1.0)
    assert vector


def test_embedding_is_deterministic() -> None:
    embedder = HashedEmbedder(512)
    assert embedder.embed("chunk overlap window") == embedder.embed("chunk overlap window")


def test_identical_text_has_similarity_one() -> None:
    embedder = HashedEmbedder(512)
    assert embedder.similarity("reciprocal rank fusion", "reciprocal rank fusion") == pytest.approx(
        1.0
    )


def test_related_text_scores_above_unrelated() -> None:
    embedder = HashedEmbedder(1024)
    related = embedder.similarity("hybrid retrieval ranking", "hybrid retrieval ranks")
    unrelated = embedder.similarity("hybrid retrieval ranking", "banana bread recipe")
    assert related > unrelated


def test_empty_text_has_empty_vector() -> None:
    assert HashedEmbedder(256).embed("the and of") == {}


def test_dense_search_orders_by_cosine() -> None:
    index = DenseIndex.build(
        {
            "alpha": "blue key rotation policy",
            "beta": "red key rotation schedule",
            "gamma": "banana bread recipe",
        }
    )
    results = index.search("blue key rotation", top_k=10)
    assert results[0].chunk_id == "alpha"
    assert {result.chunk_id for result in results} == {"alpha", "beta", "gamma"}


def test_dense_ties_break_on_chunk_id() -> None:
    index = DenseIndex.build({"z": "same text", "a": "same text", "m": "same text"})
    results = index.search("same text", top_k=10)
    assert [result.chunk_id for result in results] == ["a", "m", "z"]


def test_dense_top_k_and_allowed_filter() -> None:
    index = DenseIndex.build({"a": "alpha beta", "b": "alpha gamma", "c": "delta"})
    assert len(index.search("alpha", top_k=1)) == 1
    assert [result.chunk_id for result in index.search("alpha", top_k=5, allowed={"b"})] == ["b"]


def test_dense_serialization_roundtrip() -> None:
    index = DenseIndex.build({"a": "alpha beta", "b": "gamma delta"}, dimensions=256)
    restored = DenseIndex.from_dict(index.to_dict())
    assert restored.stats() == index.stats()
    assert restored.search("alpha", top_k=5) == index.search("alpha", top_k=5)


def test_invalid_dimensions_are_rejected() -> None:
    with pytest.raises(ValueError):
        HashedEmbedder(32)
    assert DEFAULT_DIMENSIONS == 2048
