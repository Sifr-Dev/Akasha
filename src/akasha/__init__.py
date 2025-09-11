"""Akasha: deterministic, citation-grounded retrieval."""

from .answer import DEFAULT_SUPPORT_THRESHOLD, answer_question
from .corpus import ChunkConfig, chunk_document, load_corpus
from .store import AkashaIndex

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_SUPPORT_THRESHOLD",
    "AkashaIndex",
    "ChunkConfig",
    "__version__",
    "answer_question",
    "chunk_document",
    "load_corpus",
]
