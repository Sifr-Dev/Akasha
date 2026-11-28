from __future__ import annotations

import pytest

from akasha.text import (
    PorterStemmer,
    content_terms,
    index_tokens,
    raw_tokens,
    stem,
    stems_match,
    tokenize,
)


def test_tokenization_lowercases_and_splits() -> None:
    assert raw_tokens("BM25 ranks CHUNKS, not sentences.") == [
        "bm25",
        "ranks",
        "chunks",
        "not",
        "sentences",
    ]


def test_tokenization_keeps_order_and_duplicates() -> None:
    assert tokenize("chunk chunk window") == ["chunk", "chunk", "window"]


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("caresses", "caress"),
        ("ponies", "poni"),
        ("cats", "cat"),
        ("feed", "feed"),
        ("agreed", "agre"),
        ("plastered", "plaster"),
        ("motoring", "motor"),
        ("sing", "sing"),
        ("hopping", "hop"),
        ("falling", "fall"),
        ("hissing", "hiss"),
        ("filing", "file"),
        ("happy", "happi"),
        ("relational", "relat"),
        ("conditional", "condit"),
        ("vietnamization", "vietnam"),
        ("predication", "predic"),
        ("operator", "oper"),
        ("decisiveness", "decis"),
        ("formaliti", "formal"),
        ("triplicate", "triplic"),
        ("formative", "form"),
        ("formalize", "formal"),
        ("electrical", "electr"),
        ("goodness", "good"),
        ("revival", "reviv"),
        ("allowance", "allow"),
        ("inference", "infer"),
        ("adjustable", "adjust"),
        ("defensible", "defens"),
        ("replacement", "replac"),
        ("adjustment", "adjust"),
        ("dependent", "depend"),
        ("adoption", "adopt"),
        ("communism", "commun"),
        ("activate", "activ"),
        ("effective", "effect"),
        ("bowdlerize", "bowdler"),
    ],
)
def test_porter_canonical_examples(word: str, expected: str) -> None:
    assert stem(word) == expected


def test_porter_handles_short_and_alphanumeric_tokens() -> None:
    assert stem("is") == "is"
    assert stem("k1") == "k1"
    assert PorterStemmer().stem("use") == "us"


def test_content_terms_remove_stopwords_and_duplicates() -> None:
    terms = content_terms("What does the chunk chunk window do?")
    assert terms == ["chunk", "window"]


def test_index_tokens_remove_stopwords() -> None:
    assert index_tokens("the default chunk window is 640 characters") == [
        "default",
        "chunk",
        "window",
        "640",
        "charact",
    ]


def test_stems_match_exact() -> None:
    assert stems_match("retriev", "retriev")
    assert not stems_match("retriev", "rank")


def test_stems_match_accepts_long_prefix_pairs() -> None:
    assert stems_match("dimension", "dimens")
    assert stems_match("determin", "determinist")


def test_stems_match_rejects_short_prefixes() -> None:
    assert not stems_match("form", "formal")
    assert not stems_match("const", "constant")
