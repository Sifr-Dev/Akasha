"""Shared data structures. All public payloads serialize deterministically."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class ChunkConfig:
    """Chunking parameters, in characters of the document body.

    ``window`` is the maximum chunk width; ``overlap`` is the number of
    trailing characters repeated at the start of the next chunk.
    """

    window: int = 640
    overlap: int = 120

    def __post_init__(self) -> None:
        if self.window < 80:
            raise ValueError("window must be >= 80 characters")
        if self.overlap < 0:
            raise ValueError("overlap must be >= 0")
        if self.overlap >= self.window:
            raise ValueError("overlap must be smaller than window")

    def to_dict(self) -> dict[str, int]:
        return {"window": self.window, "overlap": self.overlap}

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> ChunkConfig:
        return cls(window=int(value["window"]), overlap=int(value["overlap"]))


@dataclass(frozen=True)
class Document:
    doc_id: str
    source: str
    title: str
    text: str
    tags: tuple[str, ...] = ()
    date: str | None = None
    content_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "source": self.source,
            "title": self.title,
            "text": self.text,
            "tags": list(self.tags),
            "date": self.date,
            "content_sha256": self.content_sha256,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Document:
        return cls(
            doc_id=value["doc_id"],
            source=value["source"],
            title=value["title"],
            text=value["text"],
            tags=tuple(value.get("tags", ())),
            date=value.get("date"),
            content_sha256=value.get("content_sha256", ""),
        )


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    doc_id: str
    ordinal: int
    start: int
    end: int
    text: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "doc_id": self.doc_id,
            "ordinal": self.ordinal,
            "start": self.start,
            "end": self.end,
            "text": self.text,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Chunk:
        return cls(
            chunk_id=value["chunk_id"],
            doc_id=value["doc_id"],
            ordinal=int(value["ordinal"]),
            start=int(value["start"]),
            end=int(value["end"]),
            text=value["text"],
        )


@dataclass(frozen=True)
class Filters:
    """Metadata filter. Source supports shell globs, tags require all matches."""

    source: str | None = None
    tags: tuple[str, ...] = ()
    date_from: str | None = None
    date_to: str | None = None

    def is_empty(self) -> bool:
        return not (self.source or self.tags or self.date_from or self.date_to)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "tags": list(self.tags),
            "date_from": self.date_from,
            "date_to": self.date_to,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any] | None) -> Filters:
        if not value:
            return cls()
        return cls(
            source=value.get("source"),
            tags=tuple(value.get("tags") or ()),
            date_from=value.get("date_from"),
            date_to=value.get("date_to"),
        )


@dataclass(frozen=True)
class SearchHit:
    chunk_id: str
    doc_id: str
    source: str
    title: str
    text: str
    start: int
    end: int
    score: float
    rank: int
    tags: tuple[str, ...] = ()
    date: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "doc_id": self.doc_id,
            "source": self.source,
            "title": self.title,
            "text": self.text,
            "start": self.start,
            "end": self.end,
            "score": round(self.score, 6),
            "rank": self.rank,
            "tags": list(self.tags),
            "date": self.date,
        }


@dataclass(frozen=True)
class Citation:
    doc_id: str
    chunk_id: str
    source: str
    title: str
    char_start: int
    char_end: int
    quote: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "chunk_id": self.chunk_id,
            "source": self.source,
            "title": self.title,
            "char_start": self.char_start,
            "char_end": self.char_end,
            "quote": self.quote,
        }


RefusalReason = Literal[
    "no_results",
    "below_support_threshold",
    "insufficient_citations",
    "citation_verification_failed",
]


@dataclass(frozen=True)
class AnswerResult:
    status: Literal["answered", "refused"]
    query: str
    answer: str
    citations: tuple[Citation, ...] = ()
    support: float = 0.0
    threshold: float = 0.0
    reason: RefusalReason | None = None
    detail: str = ""
    diagnostics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "status": self.status,
            "query": self.query,
            "answer": self.answer,
            "citations": [citation.to_dict() for citation in self.citations],
            "support": round(self.support, 6),
            "threshold": self.threshold,
            "reason": self.reason,
        }
        if self.detail:
            payload["detail"] = self.detail
        if self.diagnostics:
            payload["diagnostics"] = self.diagnostics
        return payload
