"""Okapi BM25 with deterministic scoring and tie-breaking."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .text import index_tokens


@dataclass(frozen=True)
class BM25Result:
    chunk_id: str
    score: float


class BM25Index:
    """In-memory BM25 index over chunk texts.

    IDF uses the always-positive Lucene form:
    ``log(1 + (N - df + 0.5) / (df + 0.5))``.
    """

    def __init__(self, k1: float = 1.2, b: float = 0.75) -> None:
        if k1 < 0:
            raise ValueError("k1 must be non-negative")
        if not 0 <= b <= 1:
            raise ValueError("b must be in [0, 1]")
        self.k1 = k1
        self.b = b
        self.term_frequencies: dict[str, dict[str, int]] = {}
        self.lengths: dict[str, int] = {}
        self.postings: dict[str, list[str]] = {}
        self.idf: dict[str, float] = {}
        self.avg_length = 0.0

    @classmethod
    def build(cls, texts: Mapping[str, str], k1: float = 1.2, b: float = 0.75) -> BM25Index:
        index = cls(k1=k1, b=b)
        for chunk_id in sorted(texts):
            tokens = index_tokens(texts[chunk_id])
            counts = Counter(tokens)
            index.term_frequencies[chunk_id] = dict(sorted(counts.items()))
            index.lengths[chunk_id] = len(tokens)
        index._finalize()
        return index

    def _finalize(self) -> None:
        count = len(self.term_frequencies)
        self.avg_length = sum(self.lengths.values()) / count if count else 0.0
        self.idf = {}
        self.postings = {}
        for chunk_id, counts in self.term_frequencies.items():
            for term in sorted(counts):
                self.postings.setdefault(term, []).append(chunk_id)
        for term, chunks in self.postings.items():
            df = len(chunks)
            self.idf[term] = math.log(1.0 + (count - df + 0.5) / (df + 0.5))
            chunks.sort()

    def search(
        self,
        query: str,
        top_k: int = 10,
        allowed: set[str] | None = None,
    ) -> list[BM25Result]:
        """Rank chunks for ``query``.

        Query terms are deduplicated and iterated in sorted order so floating
        point accumulation is reproducible. Ties break by chunk id, never by
        insertion order.
        """
        if top_k <= 0:
            return []
        terms = sorted(set(index_tokens(query)))
        if not terms or not self.term_frequencies or self.avg_length == 0:
            return []
        scores: dict[str, float] = {}
        for term in terms:
            idf = self.idf.get(term)
            if idf is None:
                continue
            for chunk_id in self.postings[term]:
                if allowed is not None and chunk_id not in allowed:
                    continue
                frequency = self.term_frequencies[chunk_id].get(term, 0)
                if frequency == 0:
                    continue
                length_norm = 1.0 - self.b + self.b * (self.lengths[chunk_id] / self.avg_length)
                contribution = idf * frequency * (self.k1 + 1.0)
                contribution /= frequency + self.k1 * length_norm
                scores[chunk_id] = scores.get(chunk_id, 0.0) + contribution
        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        return [BM25Result(chunk_id=chunk_id, score=score) for chunk_id, score in ranked[:top_k]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "k1": self.k1,
            "b": self.b,
            "term_frequencies": self.term_frequencies,
            "lengths": self.lengths,
            "idf": self.idf,
            "avg_length": self.avg_length,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> BM25Index:
        index = cls(k1=float(value["k1"]), b=float(value["b"]))
        index.term_frequencies = {
            chunk_id: {term: int(freq) for term, freq in counts.items()}
            for chunk_id, counts in value["term_frequencies"].items()
        }
        index.lengths = {chunk_id: int(length) for chunk_id, length in value["lengths"].items()}
        index.idf = {term: float(weight) for term, weight in value["idf"].items()}
        index.avg_length = float(value["avg_length"])
        index.postings = {}
        for chunk_id, counts in index.term_frequencies.items():
            for term in sorted(counts):
                index.postings.setdefault(term, []).append(chunk_id)
        for chunks in index.postings.values():
            chunks.sort()
        return index

    def stats(self) -> dict[str, Any]:
        return {
            "chunks": len(self.term_frequencies),
            "terms": len(self.postings),
            "avg_chunk_terms": round(self.avg_length, 3),
            "k1": self.k1,
            "b": self.b,
        }


def bm25_rank(
    index: BM25Index,
    query: str,
    top_k: int,
    allowed: Iterable[str] | None = None,
) -> list[BM25Result]:
    return index.search(query, top_k=top_k, allowed=None if allowed is None else set(allowed))
