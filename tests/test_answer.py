from __future__ import annotations

from dataclasses import replace

import pytest

from akasha.answer import answer_question, split_sentences
from akasha.store import AkashaIndex
from akasha.types import Filters

POSITIVE = "What key does the alpha protocol use?"


def test_answer_is_verbatim_and_cited(mini_index: AkashaIndex) -> None:
    result = answer_question(mini_index, POSITIVE)
    assert result.status == "answered"
    assert result.reason is None
    assert 0.0 <= result.support <= 1.0
    assert result.support >= result.threshold
    assert len(result.citations) == 1
    citation = result.citations[0]
    document = mini_index.documents[citation.doc_id]
    assert document.text[citation.char_start : citation.char_end] == citation.quote
    assert result.answer == citation.quote
    chunk = mini_index.chunks[citation.chunk_id]
    assert chunk.start <= citation.char_start
    assert citation.char_end <= chunk.end


def test_answer_metadata_is_populated(mini_index: AkashaIndex) -> None:
    result = answer_question(mini_index, POSITIVE)
    citation = result.citations[0]
    assert citation.source == "handbook/alpha.md"
    assert citation.title == "Alpha Protocol"
    assert citation.doc_id == "alpha"
    assert citation.chunk_id in mini_index.chunks
    assert result.diagnostics["matched_terms"]
    assert result.diagnostics["citation_count"] == 1


def test_refusal_when_support_is_below_threshold(mini_index: AkashaIndex) -> None:
    result = answer_question(mini_index, "What color is the alpha key?", threshold=0.99)
    assert result.status == "refused"
    assert result.answer == ""
    assert result.citations == ()
    assert result.reason == "below_support_threshold"
    assert result.support < 0.99


def test_refusal_for_unanswerable_query(mini_index: AkashaIndex) -> None:
    result = answer_question(mini_index, "quantum flux capacitor")
    assert result.status == "refused"
    assert result.answer == ""
    assert result.citations == ()
    assert result.reason in {
        "no_results",
        "below_support_threshold",
        "insufficient_citations",
    }


def test_no_results_when_filter_excludes_everything(mini_index: AkashaIndex) -> None:
    result = answer_question(mini_index, POSITIVE, filters=Filters(tags=("does-not-exist",)))
    assert result.status == "refused"
    assert result.reason == "no_results"


def test_filters_scope_the_answer(mini_index: AkashaIndex) -> None:
    result = answer_question(
        mini_index, "red key protocol", filters=Filters(source="handbook/beta.md")
    )
    assert result.status == "answered"
    assert result.citations[0].doc_id == "beta"


def test_citation_verification_failure_fails_closed(mini_index: AkashaIndex) -> None:
    original = mini_index.documents["alpha"]
    mini_index.documents["alpha"] = replace(original, text=original.text.replace("blue", "GREEN"))
    result = answer_question(mini_index, POSITIVE)
    assert result.status == "refused"
    assert result.reason == "citation_verification_failed"
    assert result.citations == ()


def test_insufficient_citations_for_one_token_document(document_factory) -> None:
    index = AkashaIndex.build([document_factory("tiny", "alpha")])
    result = answer_question(index, "alpha")
    assert result.status == "refused"
    assert result.reason == "insufficient_citations"


def test_stopword_only_query_is_refused(mini_index: AkashaIndex) -> None:
    result = answer_question(mini_index, "what is the")
    assert result.status == "refused"
    assert result.reason == "no_results"
    assert "no content terms" in result.detail


def test_answer_is_deterministic(mini_index: AkashaIndex) -> None:
    first = answer_question(mini_index, POSITIVE).to_dict()
    for _ in range(5):
        assert answer_question(mini_index, POSITIVE).to_dict() == first


def test_split_sentences_does_not_split_hard_wrapped_lines() -> None:
    text = "This sentence\nwraps across a line. Next one."
    spans = split_sentences(text)
    assert len(spans) == 2
    assert "\n" in spans[0][2]
    assert spans[0][2] == "This sentence\nwraps across a line."
    assert spans[1][2] == "Next one."


def test_split_sentences_handles_list_items() -> None:
    text = "- first item\n- second item\n- third item"
    spans = split_sentences(text)
    assert [span[2] for span in spans] == ["- first item", "- second item", "- third item"]


def test_split_sentences_handles_headings() -> None:
    text = "## Heading\nProse follows here."
    spans = split_sentences(text)
    assert spans[0][2] == "## Heading"
    assert spans[1][2] == "Prose follows here."


def test_split_sentence_offsets_are_exact() -> None:
    text = "One. Two. Three."
    for start, end, quote in split_sentences(text, base_offset=100):
        assert quote == text[start - 100 : end - 100]


def test_answer_prefers_a_candidate_with_a_query_term_in_its_opening_words(
    document_factory,
) -> None:
    index = AkashaIndex.build(
        [
            document_factory(
                "tiers",
                "# Tiers\n\nA cold tier lives in object storage. "
                "The object storage holds the cold tier.\n",
            )
        ]
    )
    result = answer_question(index, "cold tier object storage")
    assert result.status == "answered"
    assert result.answer == "A cold tier lives in object storage."


def test_answer_respects_mode(mini_index: AkashaIndex) -> None:
    for mode in ("bm25", "dense", "hybrid"):
        result = answer_question(mini_index, POSITIVE, mode=mode)
        assert result.status == "answered"
        assert result.citations[0].doc_id == "alpha"


def test_answer_validates_threshold_and_top_k(mini_index: AkashaIndex) -> None:
    with pytest.raises(ValueError, match="threshold"):
        answer_question(mini_index, POSITIVE, threshold=1.5)
    with pytest.raises(ValueError, match="top_k"):
        answer_question(mini_index, POSITIVE, top_k=0)


def test_answer_result_serializes_without_none_noise(mini_index: AkashaIndex) -> None:
    payload = answer_question(mini_index, POSITIVE).to_dict()
    assert payload["status"] == "answered"
    assert payload["reason"] is None
    assert "detail" not in payload
    assert payload["citations"][0]["quote"] == payload["answer"]
    refused = answer_question(mini_index, "quantum flux capacitor").to_dict()
    assert refused["citations"] == []
    assert "detail" in refused
