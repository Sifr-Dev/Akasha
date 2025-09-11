from __future__ import annotations

import math

import pytest

from akasha.bm25 import BM25Index


@pytest.fixture
def corpus() -> dict[str, str]:
    return {
        "a": "alpha beta gamma delta epsilon",
        "b": "alpha alpha beta zeta",
        "c": "theta iota kappa lambda mu",
        "d": "alpha beta gamma",
    }


def test_idf_is_always_positive(corpus: dict[str, str]) -> None:
    index = BM25Index.build(corpus)
    assert all(value > 0 for value in index.idf.values())
    # A term in every chunk still gets a small positive weight.
    index2 = BM25Index.build({"a": "same", "b": "same", "c": "same"})
    assert index2.idf["same"] == pytest.approx(math.log(1.0 + 0.5 / 3.5))


def test_repeated_term_document_scores_higher(corpus: dict[str, str]) -> None:
    index = BM25Index.build(corpus)
    results = index.search("alpha", top_k=10)
    scores = {result.chunk_id: result.score for result in results}
    assert scores["b"] > scores["a"]


def test_query_terms_are_deduplicated(corpus: dict[str, str]) -> None:
    index = BM25Index.build(corpus)
    once = index.search("alpha beta", top_k=10)
    twice = index.search("alpha alpha beta", top_k=10)
    assert [(r.chunk_id, r.score) for r in once] == [(r.chunk_id, r.score) for r in twice]


def test_stopword_only_query_returns_nothing(corpus: dict[str, str]) -> None:
    index = BM25Index.build(corpus)
    assert index.search("what is the", top_k=10) == []


def test_unknown_term_returns_nothing(corpus: dict[str, str]) -> None:
    index = BM25Index.build(corpus)
    assert index.search("unfindableterm", top_k=10) == []


def test_ties_break_on_chunk_id() -> None:
    index = BM25Index.build({"z": "alpha", "a": "alpha", "m": "alpha"})
    assert [result.chunk_id for result in index.search("alpha", top_k=10)] == [
        "a",
        "m",
        "z",
    ]


def test_search_is_deterministic(corpus: dict[str, str]) -> None:
    index = BM25Index.build(corpus)
    first = index.search("alpha beta gamma", top_k=10)
    for _ in range(5):
        assert index.search("alpha beta gamma", top_k=10) == first


def test_top_k_limits_results(corpus: dict[str, str]) -> None:
    index = BM25Index.build(corpus)
    assert len(index.search("alpha", top_k=1)) == 1
    assert index.search("alpha", top_k=0) == []


def test_allowed_filter_restricts_results(corpus: dict[str, str]) -> None:
    index = BM25Index.build(corpus)
    results = index.search("alpha", top_k=10, allowed={"a", "z"})
    assert [result.chunk_id for result in results] == ["a"]


def test_b_zero_disables_length_normalization() -> None:
    texts = {"short": "alpha", "long": "alpha " + "filler " * 100}
    normalized = BM25Index.build(texts, b=0.0).search("alpha", top_k=10)
    unnormalized = BM25Index.build(texts, b=0.0).search("alpha", top_k=10)
    assert [r.score for r in normalized] == [r.score for r in unnormalized]
    with_b = BM25Index.build(texts, b=0.75).search("alpha", top_k=10)
    scores = {result.chunk_id: result.score for result in with_b}
    assert scores["short"] > scores["long"]


def test_serialization_roundtrip(corpus: dict[str, str]) -> None:
    index = BM25Index.build(corpus, k1=1.4, b=0.6)
    restored = BM25Index.from_dict(index.to_dict())
    assert restored.stats() == index.stats()
    assert restored.search("alpha beta", top_k=10) == index.search("alpha beta", top_k=10)


def test_invalid_parameters_are_rejected() -> None:
    with pytest.raises(ValueError):
        BM25Index(k1=-1)
    with pytest.raises(ValueError):
        BM25Index(b=1.5)


def test_empty_index_returns_nothing() -> None:
    index = BM25Index.build({})
    assert index.search("alpha", top_k=5) == []
    assert index.avg_length == 0.0
