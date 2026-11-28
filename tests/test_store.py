from __future__ import annotations

import json
from pathlib import Path

import pytest

from akasha.store import SCHEMA, AkashaIndex
from akasha.types import Filters


def ids(hits) -> list[str]:
    return [hit.chunk_id for hit in hits]


def test_search_returns_expected_top_hit(mini_index: AkashaIndex) -> None:
    hits = mini_index.search("blue key", top_k=3)
    assert hits
    assert hits[0].doc_id == "alpha"
    assert hits[0].rank == 1
    document = mini_index.documents[hits[0].doc_id]
    assert document.text[hits[0].start : hits[0].end] == hits[0].text


def test_source_filter_exact(mini_index: AkashaIndex) -> None:
    hits = mini_index.search("protocol", top_k=10, filters=Filters(source="handbook/alpha.md"))
    assert hits
    assert {hit.doc_id for hit in hits} == {"alpha"}


def test_source_filter_glob_on_basename(mini_index: AkashaIndex) -> None:
    hits = mini_index.search("protocol", top_k=10, filters=Filters(source="beta.*"))
    assert hits
    assert {hit.doc_id for hit in hits} == {"beta"}


def test_tag_filter_requires_all_tags(mini_index: AkashaIndex) -> None:
    hits = mini_index.search("protocol", top_k=10, filters=Filters(tags=("protocol", "key")))
    assert hits
    assert {hit.doc_id for hit in hits} == {"alpha"}


def test_date_filters_are_inclusive(mini_index: AkashaIndex) -> None:
    hits = mini_index.search(
        "protocol",
        top_k=10,
        filters=Filters(date_from="2026-02-20", date_to="2026-02-20"),
    )
    assert hits
    assert {hit.doc_id for hit in hits} == {"beta"}


def test_date_filter_excludes_undated_documents(documents) -> None:
    documents = [
        *documents,
        type(documents[0])(
            doc_id="undated",
            source="undated.md",
            title="Undated",
            text="The protocol has no date.",
        ),
    ]
    index = AkashaIndex.build(documents)
    hits = index.search("protocol", top_k=10, filters=Filters(date_from="2026-01-01"))
    assert hits
    assert "undated" not in {hit.doc_id for hit in hits}


def test_combined_filters(mini_index: AkashaIndex) -> None:
    hits = mini_index.search(
        "protocol",
        top_k=10,
        filters=Filters(source="handbook/*", tags=("protocol",), date_to="2026-01-31"),
    )
    assert hits
    assert {hit.doc_id for hit in hits} == {"alpha"}


def test_filter_with_no_match_returns_empty(mini_index: AkashaIndex) -> None:
    assert mini_index.search("protocol", top_k=5, filters=Filters(tags=("missing",))) == []


def test_invalid_filter_dates_are_rejected(mini_index: AkashaIndex) -> None:
    with pytest.raises(ValueError):
        mini_index.search("protocol", filters=Filters(date_from="02/20/2026"))
    with pytest.raises(ValueError):
        mini_index.search("protocol", filters=Filters(date_from="2026-05-01", date_to="2026-01-01"))


@pytest.mark.parametrize("mode", ["bm25", "dense", "hybrid"])
def test_all_search_modes_return_hits(mini_index: AkashaIndex, mode: str) -> None:
    hits = mini_index.search("blue key", mode=mode, top_k=3)
    assert hits
    assert hits[0].rank == 1
    assert all(isinstance(hit.score, float) for hit in hits)
    assert ids(hits) == list(dict.fromkeys(ids(hits)))


def test_hybrid_is_deterministic(mini_index: AkashaIndex) -> None:
    first = [hit.to_dict() for hit in mini_index.search("key policy", top_k=5)]
    for _ in range(5):
        assert [hit.to_dict() for hit in mini_index.search("key policy", top_k=5)] == first


def test_unknown_mode_is_rejected(mini_index: AkashaIndex) -> None:
    with pytest.raises(ValueError):
        mini_index.search("key", mode="semantic")  # type: ignore[arg-type]


def test_save_and_load_roundtrip(mini_index: AkashaIndex, tmp_path: Path) -> None:
    path = tmp_path / "index.json"
    mini_index.save(path)
    value = json.loads(path.read_text(encoding="utf-8"))
    assert value["schema"] == SCHEMA
    restored = AkashaIndex.load(path)
    assert restored.stats() == mini_index.stats()
    assert [hit.to_dict() for hit in restored.search("blue key", top_k=5)] == [
        hit.to_dict() for hit in mini_index.search("blue key", top_k=5)
    ]


def test_load_rejects_unknown_schema(tmp_path: Path) -> None:
    path = tmp_path / "index.json"
    path.write_text('{"schema": "other"}', encoding="utf-8")
    with pytest.raises(ValueError, match="unsupported index schema"):
        AkashaIndex.load(path)


def test_load_missing_file_is_clear(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="run `akasha index"):
        AkashaIndex.load(tmp_path / "missing.json")


def test_read_document_supports_ranges_and_truncation(mini_index: AkashaIndex) -> None:
    document = mini_index.documents["alpha"]
    full = mini_index.read_document("alpha")
    assert full["text"] == document.text
    assert full["truncated"] is False
    part = mini_index.read_document("alpha", start=4, end=20)
    assert part["text"] == document.text[4:20]
    cut = mini_index.read_document("alpha", max_chars=10)
    assert cut["truncated"] is True
    assert len(cut["text"]) == 10


def test_read_document_validates_ranges(mini_index: AkashaIndex) -> None:
    with pytest.raises(KeyError):
        mini_index.read_document("missing")
    with pytest.raises(ValueError):
        mini_index.read_document("alpha", start=-1)
    with pytest.raises(ValueError):
        mini_index.read_document("alpha", start=10, end=5)
    with pytest.raises(ValueError):
        mini_index.read_document("alpha", max_chars=0)


def test_read_chunk_returns_offsets_and_metadata(mini_index: AkashaIndex) -> None:
    hit = mini_index.search("blue key", top_k=1)[0]
    payload = mini_index.read_chunk(hit.chunk_id)
    assert payload["text"] == hit.text
    assert payload["char_start"] == hit.start
    assert payload["char_end"] == hit.end
    assert payload["doc_id"] == hit.doc_id
    with pytest.raises(KeyError):
        mini_index.read_chunk("missing")


def test_repo_corpus_builds_without_collisions(repo_index: AkashaIndex) -> None:
    assert len(repo_index.documents) == 14
    assert len(repo_index.chunks) >= len(repo_index.documents)
    assert repo_index.stats()["characters"] > 10_000


def test_repo_citation_source_paths_exist(repo_index: AkashaIndex, repo_root: Path) -> None:
    for document in repo_index.documents.values():
        assert (repo_root / "corpus" / document.source).is_file()
