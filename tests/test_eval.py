from __future__ import annotations

import json
from pathlib import Path

import pytest

from akasha.answer import answer_question
from akasha.eval import (
    GoldenError,
    citation_scores,
    evaluate,
    load_golden,
    percentile,
    recall_at_k,
    reciprocal_rank,
    resolve_evidence,
    spans_overlap,
    write_results,
)
from akasha.store import AkashaIndex


def test_recall_at_k() -> None:
    ranked = ["a", "b", "c", "d"]
    assert recall_at_k(ranked, {"a"}, 1) == 1.0
    assert recall_at_k(ranked, {"b"}, 1) == 0.0
    assert recall_at_k(ranked, {"b"}, 2) == 1.0
    assert recall_at_k(ranked, {"a", "c"}, 2) == 0.5
    assert recall_at_k(ranked, {"a", "c"}, 10) == 1.0
    assert recall_at_k(ranked, set(), 10) == 0.0


def test_recall_deduplicates_retrieved_documents() -> None:
    assert recall_at_k(["a", "a", "a", "b"], {"b"}, 2) == 0.0
    assert recall_at_k(["a", "a", "a", "b"], {"b"}, 3) == 0.0
    assert recall_at_k(["a", "a", "a", "b"], {"b"}, 4) == 1.0


def test_reciprocal_rank() -> None:
    assert reciprocal_rank(["x", "a", "b"], {"a"}) == 0.5
    assert reciprocal_rank(["a"], {"a"}) == 1.0
    assert reciprocal_rank(["x"], {"a"}) == 0.0
    assert reciprocal_rank([], {"a"}) == 0.0


def test_nearest_rank_percentile() -> None:
    values = list(range(1, 11))
    assert percentile(values, 50) == 5
    assert percentile(values, 95) == 10
    assert percentile(values, 100) == 10
    assert percentile(values, 1) == 1
    assert percentile([], 95) == 0.0
    with pytest.raises(ValueError):
        percentile(values, 0)


def test_half_open_span_overlap() -> None:
    assert spans_overlap(0, 5, 4, 10)
    assert not spans_overlap(0, 5, 5, 10)
    assert not spans_overlap(5, 10, 0, 5)
    assert spans_overlap(2, 8, 0, 10)


def test_citation_precision_and_recall_math() -> None:
    gold = [
        {"doc_id": "d", "char_start": 10, "char_end": 20},
        {"doc_id": "d", "char_start": 30, "char_end": 40},
    ]
    citations = [
        {"doc_id": "d", "char_start": 12, "char_end": 18},
        {"doc_id": "d", "char_start": 100, "char_end": 110},
        {"doc_id": "other", "char_start": 30, "char_end": 40},
    ]
    correct, total, covered, gold_total = citation_scores(citations, gold)
    assert (correct, total, covered, gold_total) == (1, 3, 1, 2)


def test_citation_scores_with_no_citations() -> None:
    assert citation_scores([], [{"doc_id": "d", "char_start": 0, "char_end": 1}]) == (
        0,
        0,
        0,
        1,
    )


def write_golden(path: Path, records: list[dict]) -> Path:
    path.write_text("\n".join(json.dumps(record) for record in records) + "\n", encoding="utf-8")
    return path


def test_load_golden_validates_and_requires_evidence(tmp_path: Path) -> None:
    path = write_golden(
        tmp_path / "golden.jsonl",
        [
            {
                "id": "a",
                "question": "Q?",
                "answerable": True,
                "relevant_doc_ids": ["d"],
                "evidence": [{"doc_id": "d", "quote": "q"}],
            },
            {
                "id": "b",
                "question": "U?",
                "answerable": False,
                "relevant_doc_ids": [],
                "evidence": [],
            },
        ],
    )
    records = load_golden(path)
    assert [record["id"] for record in records] == ["a", "b"]


def test_load_golden_rejects_missing_evidence(tmp_path: Path) -> None:
    path = write_golden(
        tmp_path / "golden.jsonl",
        [{"id": "a", "question": "Q?", "answerable": True}],
    )
    with pytest.raises(GoldenError, match="relevant_doc_ids"):
        load_golden(path)


def test_load_golden_rejects_duplicate_ids(tmp_path: Path) -> None:
    record = {
        "id": "a",
        "question": "Q?",
        "answerable": False,
        "relevant_doc_ids": [],
        "evidence": [],
    }
    path = write_golden(tmp_path / "golden.jsonl", [record, record])
    with pytest.raises(GoldenError, match="duplicate id"):
        load_golden(path)


def test_load_golden_rejects_bad_json(tmp_path: Path) -> None:
    path = tmp_path / "golden.jsonl"
    path.write_text("{oops\n", encoding="utf-8")
    with pytest.raises(GoldenError, match="invalid JSON"):
        load_golden(path)


def test_resolve_evidence_maps_quote_to_offsets(mini_index: AkashaIndex) -> None:
    quote = "The alpha protocol uses a blue key."
    records = [
        {
            "id": "q",
            "question": "q",
            "answerable": True,
            "relevant_doc_ids": ["alpha"],
            "evidence": [{"doc_id": "alpha", "quote": quote}],
        }
    ]
    spans = resolve_evidence(mini_index, records)["q"]
    assert spans[0]["char_start"] == mini_index.documents["alpha"].text.find(quote)
    assert spans[0]["char_end"] - spans[0]["char_start"] == len(quote)


def test_resolve_evidence_rejects_ambiguous_quote(document_factory) -> None:
    index = AkashaIndex.build([document_factory("repeat", "Repeat me. Repeat me.")])
    records = [
        {
            "id": "q",
            "question": "q",
            "answerable": True,
            "relevant_doc_ids": ["repeat"],
            "evidence": [{"doc_id": "repeat", "quote": "Repeat me."}],
        }
    ]
    with pytest.raises(GoldenError, match="ambiguous"):
        resolve_evidence(index, records)


def test_resolve_evidence_rejects_missing_quote(mini_index: AkashaIndex) -> None:
    records = [
        {
            "id": "q",
            "question": "q",
            "answerable": True,
            "relevant_doc_ids": ["alpha"],
            "evidence": [{"doc_id": "alpha", "quote": "not present anywhere"}],
        }
    ]
    with pytest.raises(GoldenError, match="not found"):
        resolve_evidence(mini_index, records)


def test_repo_golden_set_is_answerable_end_to_end(repo_index: AkashaIndex, repo_root: Path) -> None:
    records = load_golden(repo_root / "eval" / "golden.jsonl")
    resolved = resolve_evidence(repo_index, records)
    answerable = [record for record in records if record["answerable"]]
    unanswerable = [record for record in records if not record["answerable"]]
    assert len(records) == 26
    assert len(answerable) == 20
    assert len(unanswerable) == 6
    for record in answerable:
        result = answer_question(repo_index, record["question"])
        assert result.status == "answered", (record["id"], result.reason, result.support)
        citation = result.citations[0]
        assert citation.quote == result.answer
        assert any(
            citation.doc_id == span["doc_id"]
            and spans_overlap(
                citation.char_start, citation.char_end, span["char_start"], span["char_end"]
            )
            for span in resolved[record["id"]]
        )
    for record in unanswerable:
        assert answer_question(repo_index, record["question"]).status == "refused"


def test_evaluate_produces_metrics_and_determinism(
    repo_index: AkashaIndex, repo_root: Path
) -> None:
    results = evaluate(repo_index, repo_root / "eval" / "golden.jsonl")
    assert results["schema"] == "akasha.eval.v1"
    assert results["golden"]["questions"] == 26
    assert set(results["variants"]) == {"bm25", "dense", "hybrid"}
    for payload in results["variants"].values():
        assert 0.0 <= payload["retrieval"]["recall@5"] <= 1.0
        assert 0.0 <= payload["retrieval"]["mrr"] <= 1.0
        assert 0.0 <= payload["citations"]["precision"] <= 1.0
        assert 0.0 <= payload["citations"]["recall"] <= 1.0
        assert 0.0 <= payload["refusal"]["accuracy"] <= 1.0
        assert payload["latency"]["p50_ms"] >= 0
        assert payload["latency"]["samples"] == 26
    determinism = results["variants"]["hybrid"]["determinism"]
    assert determinism["identical"] == determinism["questions"] == 26


def test_write_results_is_valid_json(
    repo_index: AkashaIndex, repo_root: Path, tmp_path: Path
) -> None:
    results = evaluate(repo_index, repo_root / "eval" / "golden.jsonl")
    path = tmp_path / "results.json"
    write_results(results, path)
    restored = json.loads(path.read_text(encoding="utf-8"))
    assert restored["golden"]["questions"] == 26
    assert path.read_text(encoding="utf-8").endswith("\n")
