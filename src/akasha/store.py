"""Index construction, metadata filters, hybrid search, and persistence."""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import date as date_type
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, Literal

from .bm25 import BM25Index
from .corpus import chunk_corpus
from .dense import DEFAULT_DIMENSIONS, DenseIndex
from .fusion import DEFAULT_RRF_K, reciprocal_rank_fusion
from .types import (
    Chunk,
    ChunkConfig,
    Document,
    Filters,
    SearchHit,
)

SCHEMA = "akasha.index.v1"
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SearchMode = Literal["bm25", "dense", "hybrid"]
MODES: tuple[SearchMode, ...] = ("bm25", "dense", "hybrid")


class AkashaIndex:
    def __init__(
        self,
        documents: dict[str, Document],
        chunks: dict[str, Chunk],
        chunk_config: ChunkConfig,
        bm25: BM25Index,
        dense: DenseIndex,
    ) -> None:
        self.documents = documents
        self.chunks = chunks
        self.chunk_config = chunk_config
        self.bm25 = bm25
        self.dense = dense
        self.chunks_by_doc: dict[str, list[str]] = {}
        for chunk_id in sorted(self.chunks, key=lambda cid: (self.chunks[cid].start, cid)):
            chunk = self.chunks[chunk_id]
            self.chunks_by_doc.setdefault(chunk.doc_id, []).append(chunk_id)

    @classmethod
    def build(
        cls,
        documents: list[Document],
        chunk_config: ChunkConfig | None = None,
        dimensions: int = DEFAULT_DIMENSIONS,
    ) -> AkashaIndex:
        config = chunk_config or ChunkConfig()
        chunks = chunk_corpus(documents, config)
        if not chunks:
            raise ValueError("corpus produced no chunks")
        chunk_map = {chunk.chunk_id: chunk for chunk in chunks}
        if len(chunk_map) != len(chunks):
            raise ValueError("chunk id collision; document ids or offsets are not unique")
        texts = {chunk.chunk_id: chunk.text for chunk in chunks}
        return cls(
            documents={document.doc_id: document for document in documents},
            chunks=chunk_map,
            chunk_config=config,
            bm25=BM25Index.build(texts),
            dense=DenseIndex.build(texts, dimensions=dimensions),
        )

    def stats(self) -> dict[str, Any]:
        return {
            "documents": len(self.documents),
            "chunks": len(self.chunks),
            "characters": sum(len(document.text) for document in self.documents.values()),
            "chunk_config": self.chunk_config.to_dict(),
            "bm25": self.bm25.stats(),
            "dense": self.dense.stats(),
        }

    def allowed_chunks(self, filters: Filters | None) -> set[str] | None:
        if filters is None or filters.is_empty():
            return None
        if filters.date_from:
            _check_date(filters.date_from, "date_from")
        if filters.date_to:
            _check_date(filters.date_to, "date_to")
        if filters.date_from and filters.date_to and filters.date_from > filters.date_to:
            raise ValueError("date_from must not be after date_to")
        wanted_tags = {tag.lower() for tag in filters.tags}
        allowed: set[str] = set()
        for doc_id, document in self.documents.items():
            if filters.source:
                pattern = filters.source
                name = Path(document.source).name
                if not (
                    fnmatchcase(document.source, pattern)
                    or ("/" not in pattern and fnmatchcase(name, pattern))
                ):
                    continue
            if wanted_tags and not wanted_tags.issubset({tag.lower() for tag in document.tags}):
                continue
            if filters.date_from or filters.date_to:
                if document.date is None:
                    continue
                if filters.date_from and document.date < filters.date_from:
                    continue
                if filters.date_to and document.date > filters.date_to:
                    continue
            allowed.update(self.chunks_by_doc.get(doc_id, ()))
        return allowed

    def search(
        self,
        query: str,
        mode: SearchMode = "hybrid",
        top_k: int = 10,
        filters: Filters | None = None,
        rrf_k: int = DEFAULT_RRF_K,
    ) -> list[SearchHit]:
        if mode not in MODES:
            raise ValueError(f"unknown search mode: {mode}")
        if top_k < 0:
            raise ValueError("top_k must be >= 0")
        if top_k == 0:
            return []
        allowed = self.allowed_chunks(filters)
        if allowed is not None and not allowed:
            return []
        ranking: list[tuple[str, float]]
        if mode == "bm25":
            ranking = [
                (result.chunk_id, result.score)
                for result in self.bm25.search(query, top_k=top_k, allowed=allowed)
            ]
        elif mode == "dense":
            ranking = [
                (result.chunk_id, result.score)
                for result in self.dense.search(query, top_k=top_k, allowed=allowed)
            ]
        else:
            pool = max(top_k * 4, 30)
            sparse = self.bm25.search(query, top_k=pool, allowed=allowed)
            dense = self.dense.search(query, top_k=pool, allowed=allowed)
            fused = reciprocal_rank_fusion(
                [[result.chunk_id for result in sparse], [result.chunk_id for result in dense]],
                k=rrf_k,
                labels=("bm25", "dense"),
            )
            ranking = [(result.chunk_id, result.score) for result in fused[:top_k]]
        hits: list[SearchHit] = []
        for rank, (chunk_id, score) in enumerate(ranking, start=1):
            chunk = self.chunks[chunk_id]
            document = self.documents[chunk.doc_id]
            hits.append(
                SearchHit(
                    chunk_id=chunk_id,
                    doc_id=chunk.doc_id,
                    source=document.source,
                    title=document.title,
                    text=chunk.text,
                    start=chunk.start,
                    end=chunk.end,
                    score=score,
                    rank=rank,
                    tags=document.tags,
                    date=document.date,
                )
            )
        return hits

    def read_document(
        self,
        doc_id: str,
        start: int = 0,
        end: int | None = None,
        max_chars: int = 8000,
    ) -> dict[str, Any]:
        document = self.documents.get(doc_id)
        if document is None:
            raise KeyError(f"unknown doc_id: {doc_id}")
        length = len(document.text)
        if not 0 <= start <= length:
            raise ValueError(f"start must be in [0, {length}]")
        if end is None:
            end = length
        if not start <= end <= length:
            raise ValueError(f"end must be in [{start}, {length}]")
        if max_chars <= 0:
            raise ValueError("max_chars must be positive")
        truncated = end - start > max_chars
        if truncated:
            end = start + max_chars
        return {
            "doc_id": doc_id,
            "source": document.source,
            "title": document.title,
            "tags": list(document.tags),
            "date": document.date,
            "char_start": start,
            "char_end": end,
            "text": document.text[start:end],
            "truncated": truncated,
            "document_length": length,
        }

    def read_chunk(self, chunk_id: str) -> dict[str, Any]:
        chunk = self.chunks.get(chunk_id)
        if chunk is None:
            raise KeyError(f"unknown chunk_id: {chunk_id}")
        document = self.documents[chunk.doc_id]
        return {
            "chunk_id": chunk_id,
            "doc_id": chunk.doc_id,
            "source": document.source,
            "title": document.title,
            "tags": list(document.tags),
            "date": document.date,
            "ordinal": chunk.ordinal,
            "char_start": chunk.start,
            "char_end": chunk.end,
            "text": chunk.text,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "chunk_config": self.chunk_config.to_dict(),
            "documents": [
                document.to_dict()
                for document in sorted(self.documents.values(), key=lambda doc: doc.doc_id)
            ],
            "chunks": [self.chunks[chunk_id].to_dict() for chunk_id in sorted(self.chunks)],
            "bm25": self.bm25.to_dict(),
            "dense": self.dense.to_dict(),
        }

    def save(self, path: Path | str) -> None:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, indent=1)
        handle, temporary = tempfile.mkstemp(
            dir=destination.parent, prefix=".akasha-index-", suffix=".tmp"
        )
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.write("\n")
            os.replace(temporary, destination)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise

    @classmethod
    def load(cls, path: Path | str) -> AkashaIndex:
        source = Path(path)
        if not source.is_file():
            raise FileNotFoundError(
                f"index not found: {source}; run `akasha index --corpus corpus` first"
            )
        value = json.loads(source.read_text(encoding="utf-8"))
        if value.get("schema") != SCHEMA:
            raise ValueError(f"unsupported index schema: {value.get('schema')!r}")
        documents = {
            document.doc_id: document
            for document in (Document.from_dict(item) for item in value["documents"])
        }
        chunks = {
            chunk.chunk_id: chunk for chunk in (Chunk.from_dict(item) for item in value["chunks"])
        }
        return cls(
            documents=documents,
            chunks=chunks,
            chunk_config=ChunkConfig.from_dict(value["chunk_config"]),
            bm25=BM25Index.from_dict(value["bm25"]),
            dense=DenseIndex.from_dict(value["dense"]),
        )


def _check_date(value: str, field: str) -> None:
    try:
        if not _ISO_DATE_RE.match(value):
            raise ValueError
        parsed = date_type.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field} must be YYYY-MM-DD, got {value!r}") from exc
    if parsed.year < 1970:
        raise ValueError(f"{field} must be on or after 1970-01-01, got {value!r}")
