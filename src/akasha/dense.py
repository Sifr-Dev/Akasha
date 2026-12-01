"""Deterministic dense retrieval using signed feature hashing.

There is no neural model and no network call. Text is projected into a fixed
dimensional space with the hashing trick; cosine similarity over L2-normalized
sparse vectors provides the dense ranking. It captures vocabulary overlap that
BM25 mostly already sees, but with different weighting (subword and bigram
features), which is what makes fusion meaningful.
"""

from __future__ import annotations

import hashlib
import itertools
import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .text import index_tokens, raw_index_tokens

DEFAULT_DIMENSIONS = 2048


def _hash(feature: str) -> int:
    return int.from_bytes(hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest(), "big")


@dataclass(frozen=True)
class DenseResult:
    chunk_id: str
    score: float


class HashedEmbedder:
    """Signed hashing embedding with word, bigram, and character features."""

    def __init__(self, dimensions: int = DEFAULT_DIMENSIONS) -> None:
        if dimensions < 64:
            raise ValueError("dimensions must be >= 64")
        self.dimensions = dimensions

    def features(self, text: str) -> dict[str, float]:
        words = index_tokens(text)
        features: defaultdict[str, float] = defaultdict(float)
        for word in words:
            features[f"w:{word}"] += 1.0
        for left, right in itertools.pairwise(words):
            features[f"b:{left}_{right}"] += 0.5
        for token in raw_index_tokens(text):
            if len(token) < 4:
                continue
            padded = f"<{token}>"
            for width in (3, 4, 5):
                for index in range(len(padded) - width + 1):
                    features[f"c:{padded[index : index + width]}"] += 0.35
        return dict(features)

    def embed(self, text: str) -> dict[int, float]:
        vector: dict[int, float] = {}
        for feature, weight in sorted(self.features(text).items()):
            hashed = _hash(feature)
            bucket = hashed % self.dimensions
            sign = 1.0 if (hashed >> 63) & 1 else -1.0
            vector[bucket] = vector.get(bucket, 0.0) + sign * weight
        norm = math.sqrt(sum(value * value for value in vector.values()))
        if norm == 0.0:
            return {}
        return {bucket: value / norm for bucket, value in sorted(vector.items())}

    def similarity(self, left: str, right: str) -> float:
        a = self.embed(left)
        b = self.embed(right)
        return sum(weight * b.get(bucket, 0.0) for bucket, weight in a.items())


class DenseIndex:
    def __init__(self, dimensions: int = DEFAULT_DIMENSIONS) -> None:
        self.dimensions = dimensions
        self.embedder = HashedEmbedder(dimensions)
        self.vectors: dict[str, dict[int, float]] = {}
        self.postings: dict[int, list[tuple[str, float]]] = {}

    @classmethod
    def build(cls, texts: Mapping[str, str], dimensions: int = DEFAULT_DIMENSIONS) -> DenseIndex:
        index = cls(dimensions=dimensions)
        for chunk_id in sorted(texts):
            vector = index.embedder.embed(texts[chunk_id])
            if vector:
                index.vectors[chunk_id] = vector
        index._finalize()
        return index

    def _finalize(self) -> None:
        self.postings = {}
        for chunk_id in sorted(self.vectors):
            for bucket, weight in self.vectors[chunk_id].items():
                self.postings.setdefault(bucket, []).append((chunk_id, weight))
        for bucket in self.postings:
            self.postings[bucket].sort()

    def search(
        self,
        query: str,
        top_k: int = 10,
        allowed: set[str] | None = None,
    ) -> list[DenseResult]:
        if top_k <= 0:
            return []
        query_vector = self.embedder.embed(query)
        if not query_vector:
            return []
        scores: dict[str, float] = {}
        for bucket in sorted(query_vector):
            query_weight = query_vector[bucket]
            for chunk_id, chunk_weight in self.postings.get(bucket, ()):
                if allowed is not None and chunk_id not in allowed:
                    continue
                scores[chunk_id] = scores.get(chunk_id, 0.0) + query_weight * chunk_weight
        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        return [DenseResult(chunk_id=chunk_id, score=score) for chunk_id, score in ranked[:top_k]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "dimensions": self.dimensions,
            "vectors": {
                chunk_id: {str(bucket): weight for bucket, weight in sorted(vector.items())}
                for chunk_id, vector in sorted(self.vectors.items())
            },
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> DenseIndex:
        index = cls(dimensions=int(value["dimensions"]))
        index.vectors = {
            chunk_id: {int(bucket): float(weight) for bucket, weight in vector.items()}
            for chunk_id, vector in value["vectors"].items()
        }
        index._finalize()
        return index

    def stats(self) -> dict[str, Any]:
        return {
            "chunks": len(self.vectors),
            "dimensions": self.dimensions,
            "nonzero_buckets": len(self.postings),
        }


def dense_rank(
    index: DenseIndex,
    query: str,
    top_k: int,
    allowed: Iterable[str] | None = None,
) -> list[DenseResult]:
    return index.search(query, top_k=top_k, allowed=None if allowed is None else set(allowed))
