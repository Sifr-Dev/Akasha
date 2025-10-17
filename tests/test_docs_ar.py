"""Parity between the English reference docs and their Arabic mirror.

The English pages live in ``corpus/docs`` because they double as the demo
corpus. The Arabic translations live in ``docs/ar`` so that translating them
cannot change chunk ids, offsets, or the evaluation baseline. These tests keep
the two trees in step: one Arabic page per English page, matching front matter,
identical fenced code blocks, and every English inline code span carried over
verbatim.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from akasha.corpus import parse_front_matter

ROOT = Path(__file__).resolve().parents[1]
ENGLISH_DIR = ROOT / "corpus" / "docs"
ARABIC_DIR = ROOT / "docs" / "ar"

INLINE_CODE = re.compile(r"`([^`\n]+)`")
ARABIC_CHAR = re.compile(r"[\u0600-\u06FF]")


def english_pages() -> list[Path]:
    return sorted(ENGLISH_DIR.glob("*.md"))


def arabic_pages() -> list[Path]:
    return sorted(ARABIC_DIR.glob("*.md"))


def code_fences(text: str) -> list[str]:
    blocks: list[str] = []
    current: list[str] | None = None
    for line in text.splitlines():
        if line.startswith("```"):
            if current is None:
                current = [line]
            else:
                current.append(line)
                blocks.append("\n".join(current))
                current = None
            continue
        if current is not None:
            current.append(line)
    assert current is None, "unbalanced code fence"
    return blocks


def test_arabic_mirror_has_one_page_per_english_page() -> None:
    english = {path.name for path in english_pages()}
    arabic = {path.name for path in arabic_pages()}
    assert english, "the English documentation set is missing"
    assert arabic == english, (
        f"missing: {sorted(english - arabic)}; extra: {sorted(arabic - english)}"
    )


def test_arabic_pages_are_outside_the_indexed_corpus() -> None:
    corpus_files = {path.name for path in (ROOT / "corpus").rglob("*.md")}
    assert corpus_files == {path.name for path in english_pages()}
    assert not any("docs/ar" in path.as_posix() for path in (ROOT / "corpus").rglob("*.md"))


@pytest.mark.parametrize("page", english_pages(), ids=lambda path: path.name)
def test_arabic_page_mirrors_english_front_matter(page: Path) -> None:
    english_fields, _ = parse_front_matter(page.read_text(encoding="utf-8"))
    mirror = ARABIC_DIR / page.name
    arabic_fields, arabic_body = parse_front_matter(mirror.read_text(encoding="utf-8"))

    assert arabic_fields["lang"] == "ar"
    assert arabic_fields["translation_of"] == f"corpus/docs/{page.name}"
    assert arabic_fields["date"] == english_fields["date"]
    assert arabic_fields["title"] != english_fields["title"]
    assert ARABIC_CHAR.search(arabic_fields["title"]), "the title should be in Arabic"

    english_tags = [tag.strip() for tag in english_fields["tags"].split(",")]
    arabic_tags = [tag.strip() for tag in arabic_fields["tags"].split(",")]
    assert arabic_tags == [*english_tags, "arabic"]
    assert arabic_body.startswith("\n# "), "the body should open with an H1 heading"


@pytest.mark.parametrize("page", english_pages(), ids=lambda path: path.name)
def test_arabic_page_preserves_code_and_links_english_source(page: Path) -> None:
    english_text = page.read_text(encoding="utf-8")
    arabic_text = (ARABIC_DIR / page.name).read_text(encoding="utf-8")

    assert code_fences(arabic_text) == code_fences(english_text)
    missing = sorted(set(INLINE_CODE.findall(english_text)) - set(INLINE_CODE.findall(arabic_text)))
    assert missing == [], f"inline code spans dropped in translation: {missing}"

    assert f"[English](../../corpus/docs/{page.name})" in arabic_text
    assert "**العربية**" in arabic_text


@pytest.mark.parametrize("page", arabic_pages(), ids=lambda path: path.name)
def test_arabic_page_body_is_predominantly_arabic(page: Path) -> None:
    _, body = parse_front_matter(page.read_text(encoding="utf-8"))
    arabic = len(ARABIC_CHAR.findall(body))
    latin = len(re.findall(r"[A-Za-z]", body))
    assert arabic > 300, f"{page.name} has too little Arabic prose"
    assert arabic > latin, f"{page.name} is not predominantly Arabic"
