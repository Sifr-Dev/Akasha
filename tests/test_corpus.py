from __future__ import annotations

import hashlib
import itertools
from pathlib import Path

import pytest

from akasha.corpus import (
    chunk_corpus,
    chunk_document,
    document_id,
    load_corpus,
    load_document,
    parse_front_matter,
)
from akasha.types import ChunkConfig, Document


def make_document(text: str, doc_id: str = "doc") -> Document:
    return Document(
        doc_id=doc_id,
        source=f"{doc_id}.md",
        title=doc_id,
        text=text,
        content_sha256=hashlib.sha256(text.encode()).hexdigest(),
    )


def test_parse_front_matter_extracts_fields_and_body() -> None:
    fields, body = parse_front_matter(
        "---\ntitle: Example\ntags: a, b\ndate: 2025-01-06\n---\n\nBody text.\n"
    )
    assert fields == {"title": "Example", "tags": "a, b", "date": "2025-01-06"}
    assert body == "\nBody text.\n"


def test_parse_front_matter_absent_returns_raw() -> None:
    raw = "# Title\n\nNo front matter."
    fields, body = parse_front_matter(raw)
    assert fields == {}
    assert body == raw


def test_load_document_uses_path_for_id_and_heading_for_title(tmp_path: Path) -> None:
    path = tmp_path / "guide" / "Alpha Guide.md"
    path.parent.mkdir()
    path.write_text("# Alpha Guide\n\nText.\n", encoding="utf-8")
    document = load_document(path, tmp_path)
    assert document.doc_id == "guide-alpha-guide"
    assert document.title == "Alpha Guide"
    assert document.source == "guide/Alpha Guide.md"
    assert document.date is None


def test_load_document_rejects_invalid_date(tmp_path: Path) -> None:
    path = tmp_path / "bad.md"
    path.write_text("---\ndate: 2026-13-40\n---\nBody\n", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid date"):
        load_document(path, tmp_path)


def test_load_document_rejects_impossible_calendar_date(tmp_path: Path) -> None:
    path = tmp_path / "bad.md"
    path.write_text("---\ndate: 2026-02-30\n---\nBody\n", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid date"):
        load_document(path, tmp_path)


def test_load_document_rejects_non_iso_date(tmp_path: Path) -> None:
    path = tmp_path / "bad.md"
    path.write_text("---\ndate: 02/20/2026\n---\nBody\n", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid date"):
        load_document(path, tmp_path)


def test_load_corpus_is_sorted_and_skips_unsupported(tmp_path: Path) -> None:
    (tmp_path / "b.md").write_text("# B\n", encoding="utf-8")
    (tmp_path / "a.txt").write_text("A\n", encoding="utf-8")
    (tmp_path / "c.json").write_text("{}\n", encoding="utf-8")
    documents = load_corpus(tmp_path)
    assert [document.source for document in documents] == ["a.txt", "b.md"]


def test_document_ids_are_stable_and_readable() -> None:
    assert document_id("docs/bm25.md") == "docs-bm25"
    assert document_id("notes/Alpha Guide.md") == "notes-alpha-guide"
    assert document_id("---") == "document"


def test_chunk_offsets_are_exact_and_ids_are_stable() -> None:
    text = "Alpha beta gamma. " * 80
    document = make_document(text)
    config = ChunkConfig(window=300, overlap=60)
    first = chunk_document(document, config)
    second = chunk_document(document, config)
    assert len(first) >= 3
    assert [chunk.chunk_id for chunk in first] == [chunk.chunk_id for chunk in second]
    for chunk in first:
        assert text[chunk.start : chunk.end] == chunk.text
        assert chunk.text.strip() == chunk.text
        assert chunk.chunk_id.startswith(f"{document.doc_id}:{chunk.ordinal:04d}:")


def test_chunk_ids_encode_offsets() -> None:
    document = make_document("one two three four five six seven eight nine ten")
    chunk = chunk_document(document, ChunkConfig(window=80, overlap=10))[0]
    assert chunk.chunk_id.endswith(f"{chunk.start:06d}-{chunk.end:06d}")
    assert chunk.chunk_id.split(":")[1] == "0000"


def test_chunks_respect_window_and_cover_text() -> None:
    text = "word " * 400
    document = make_document(text)
    config = ChunkConfig(window=240, overlap=40)
    chunks = chunk_document(document, config)
    assert chunks[0].start == 0
    assert chunks[-1].end == len(text.rstrip())
    for chunk in chunks:
        assert chunk.end - chunk.start <= config.window
    for left, right in itertools.pairwise(chunks):
        assert right.start < left.end
        assert right.start > left.start


def test_chunker_prefers_word_boundaries() -> None:
    text = ("alpha " * 50) + "boundaryword " + ("omega " * 50)
    document = make_document(text)
    chunks = chunk_document(document, ChunkConfig(window=120, overlap=20))
    for chunk in chunks[:-1]:
        assert not chunk.text.endswith("bound")


def test_empty_document_produces_no_chunks() -> None:
    assert chunk_document(make_document("")) == []


def test_whitespace_only_document_produces_no_chunks() -> None:
    assert chunk_document(make_document("   \n\n\t  ")) == []


def test_short_document_produces_one_chunk() -> None:
    document = make_document("A short note.")
    chunks = chunk_document(document, ChunkConfig(window=640, overlap=120))
    assert len(chunks) == 1
    assert chunks[0].text == "A short note."


def test_chunk_corpus_preserves_document_order(documents: list[Document]) -> None:
    chunks = chunk_corpus(documents, ChunkConfig(window=100, overlap=20))
    order = [chunk.doc_id for chunk in chunks]
    assert order == sorted(order, key=["alpha", "beta", "gamma"].index)


def test_invalid_chunk_config_is_rejected() -> None:
    with pytest.raises(ValueError):
        ChunkConfig(window=100, overlap=100)
    with pytest.raises(ValueError):
        ChunkConfig(window=50, overlap=10)
    with pytest.raises(ValueError):
        ChunkConfig(window=200, overlap=-1)
