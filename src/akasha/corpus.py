"""Corpus loading, front-matter parsing, and deterministic chunking."""

from __future__ import annotations

import hashlib
import re
from datetime import date as date_type
from pathlib import Path

from .types import Chunk, ChunkConfig, Document

_SLUG_RE = re.compile(r"[^a-z0-9]+")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt"}


def parse_front_matter(raw: str) -> tuple[dict[str, str], str]:
    """Split a simple ``key: value`` front-matter block from the body.

    Deliberately not a YAML parser: no anchors, lists, or nested structures.
    Supported keys are ``title``, ``tags`` (comma separated), ``date``
    (ISO-8601 date), and anything else is ignored.
    """
    lines = raw.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return {}, raw
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            fields: dict[str, str] = {}
            for line in lines[1:index]:
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                key, sep, value = line.partition(":")
                if not sep:
                    continue
                fields[key.strip().lower()] = value.strip().strip("\"'")
            return fields, "".join(lines[index + 1 :])
    return {}, raw


def slugify(value: str) -> str:
    slug = _SLUG_RE.sub("-", value.lower()).strip("-")
    return slug or "document"


def document_id(source: str) -> str:
    """Stable, human-readable id derived only from the corpus-relative path."""
    stem = source.rsplit(".", 1)[0] if "." in Path(source).name else source
    return slugify(stem)


def _title_from_body(body: str, fallback: str) -> str:
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            title = stripped.lstrip("#").strip()
            if title:
                return title
        elif stripped:
            break
    return fallback


def load_document(path: Path, root: Path) -> Document:
    raw = path.read_text(encoding="utf-8")
    fields, body = parse_front_matter(raw)
    source = path.relative_to(root).as_posix()
    doc_id = document_id(source)
    title = fields.get("title") or _title_from_body(body, path.stem)
    tags = tuple(tag.strip() for tag in fields.get("tags", "").split(",") if tag.strip())
    date = fields.get("date") or None
    if date is not None:
        try:
            if not _DATE_RE.match(date):
                raise ValueError
            parsed = date_type.fromisoformat(date)
        except ValueError as exc:
            raise ValueError(f"{source}: invalid date {date!r}; expected YYYY-MM-DD") from exc
        if parsed.year < 1970:
            raise ValueError(f"{source}: invalid date {date!r}; year must be >= 1970")
    return Document(
        doc_id=doc_id,
        source=source,
        title=title,
        text=body,
        tags=tags,
        date=date,
        content_sha256=hashlib.sha256(body.encode("utf-8")).hexdigest(),
    )


def load_corpus(root: Path | str) -> list[Document]:
    """Load every supported file under ``root`` in sorted path order."""
    root_path = Path(root)
    if not root_path.is_dir():
        raise FileNotFoundError(f"corpus directory not found: {root_path}")
    paths = sorted(
        (
            path
            for path in root_path.rglob("*")
            if path.is_file()
            and path.suffix.lower() in _SUPPORTED_SUFFIXES
            and not any(part.startswith(".") for part in path.relative_to(root_path).parts)
        ),
        key=lambda path: path.relative_to(root_path).as_posix(),
    )
    documents = [load_document(path, root_path) for path in paths]
    seen: dict[str, str] = {}
    for document in documents:
        if document.doc_id in seen:
            raise ValueError(
                f"duplicate document id {document.doc_id!r}: "
                f"{seen[document.doc_id]!r} and {document.source!r}"
            )
        seen[document.doc_id] = document.source
    return documents


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _split_point(text: str, start: int, limit: int, config: ChunkConfig) -> int:
    """Prefer a paragraph break, then a word break, then a hard character cut."""
    floor = start + max(1, int(config.window * 0.6))
    if floor >= limit:
        return limit
    paragraph = text.rfind("\n\n", floor, limit)
    if paragraph != -1:
        return paragraph + 2
    newline = text.rfind("\n", floor, limit)
    if newline != -1:
        return newline + 1
    space = text.rfind(" ", floor, limit)
    if space != -1:
        return space + 1
    return limit


def chunk_document(document: Document, config: ChunkConfig | None = None) -> list[Chunk]:
    """Split a document body into offset-exact chunks with stable ids.

    Chunk ids encode ``doc_id``, ordinal, and character range, so re-running
    the chunker over the same text always yields the same ids.
    """
    config = config or ChunkConfig()
    text = document.text
    length = len(text)
    chunks: list[Chunk] = []
    raw_start = 0
    ordinal = 0
    while raw_start < length:
        raw_end = min(raw_start + config.window, length)
        if raw_end < length:
            raw_end = _split_point(text, raw_start, raw_end, config)
        if raw_end <= raw_start:
            raw_end = min(raw_start + 1, length)
        start, end = _trim(text, raw_start, raw_end)
        if end > start:
            chunk_id = f"{document.doc_id}:{ordinal:04d}:{start:06d}-{end:06d}"
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    doc_id=document.doc_id,
                    ordinal=ordinal,
                    start=start,
                    end=end,
                    text=text[start:end],
                )
            )
            ordinal += 1
        if raw_end >= length:
            break
        next_start = max(raw_end - config.overlap, raw_start + 1)
        if config.overlap and next_start < length and not text[next_start - 1].isspace():
            whitespace = text.find(" ", next_start, raw_end)
            if whitespace != -1:
                next_start = whitespace + 1
        raw_start = next_start
    for chunk in chunks:
        assert text[chunk.start : chunk.end] == chunk.text, "chunk offsets are not exact"
    return chunks


def chunk_corpus(documents: list[Document], config: ChunkConfig | None = None) -> list[Chunk]:
    chunks: list[Chunk] = []
    for document in documents:
        chunks.extend(chunk_document(document, config))
    return chunks
