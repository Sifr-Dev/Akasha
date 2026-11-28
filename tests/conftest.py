from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from akasha.corpus import load_corpus
from akasha.store import AkashaIndex
from akasha.types import Document

REPO_ROOT = Path(__file__).resolve().parents[1]


def make_document(
    doc_id: str,
    text: str,
    *,
    source: str | None = None,
    title: str | None = None,
    tags: tuple[str, ...] = (),
    date: str | None = None,
) -> Document:
    return Document(
        doc_id=doc_id,
        source=source or f"{doc_id}.md",
        title=title or doc_id.title(),
        text=text,
        tags=tags,
        date=date,
        content_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
    )


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def repo_index() -> AkashaIndex:
    return AkashaIndex.build(load_corpus(REPO_ROOT / "corpus"))


@pytest.fixture
def documents() -> list[Document]:
    return [
        make_document(
            "alpha",
            "# Alpha\n\nThe alpha protocol uses a blue key. It rotates every seven days.\n",
            source="handbook/alpha.md",
            title="Alpha Protocol",
            tags=("protocol", "key"),
            date="2026-01-10",
        ),
        make_document(
            "beta",
            "# Beta\n\nThe beta protocol uses a red key. It rotates every thirty days.\n"
            "Beta shards are stored on disk.\n",
            source="handbook/beta.md",
            title="Beta Protocol",
            tags=("protocol", "storage"),
            date="2026-02-20",
        ),
        make_document(
            "gamma",
            "# Gamma\n\nGamma has no key policy. Gamma is a reference page.\n",
            source="notes/gamma.txt",
            title="Gamma Notes",
            tags=("reference",),
            date="2026-03-05",
        ),
    ]


@pytest.fixture
def mini_index(documents: list[Document]) -> AkashaIndex:
    return AkashaIndex.build(documents)


@pytest.fixture
def document_factory():
    return make_document
