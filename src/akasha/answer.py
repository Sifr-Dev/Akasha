"""Extractive, citation-grounded answer assembly with fail-closed refusal.

The answer is never generated text. It is a verbatim span of a source
document, selected by query-term coverage and retrieval rank, then verified
character for character against the stored document body.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

from .store import AkashaIndex, SearchMode
from .text import content_terms, stems_match, tokenize
from .types import AnswerResult, Citation, Filters

DEFAULT_SUPPORT_THRESHOLD = 0.5
_MAX_ANSWER_CHARS = 420


@dataclass(frozen=True)
class Candidate:
    chunk_id: str
    doc_id: str
    start: int
    end: int
    text: str
    rank: int
    heading: bool


_MARKDOWN_LINE_RE = re.compile(r"^\s{0,3}(?:#{1,6}\s|[-*+]\s+|\d+[.)]\s+|>\s*)")


def _is_markdown_line(text: str, start: int, end: int) -> bool:
    return bool(_MARKDOWN_LINE_RE.match(text[start:end]))


def split_sentences(text: str, base_offset: int = 0) -> list[tuple[int, int, str]]:
    """Split text into trimmed sentence/list-item spans with exact offsets.

    A boundary is terminal punctuation followed by whitespace, a blank line, or
    a Markdown heading/list line. A single newline inside a hard-wrapped
    paragraph is treated as a space so a sentence is not cut in half at the
    80th column. Abbreviations such as ``e.g.`` still split into fragments; the
    fragments remain valid verbatim spans.
    """
    spans: list[tuple[int, int, str]] = []
    start = 0
    for index, character in enumerate(text):
        boundary = False
        if character == "\n":
            line_start = text.rfind("\n", 0, index) + 1
            rest = text[index + 1 :].lstrip(" \t")
            boundary = (
                index + 1 >= len(text)
                or not rest
                or rest.startswith("\n")
                or _is_markdown_line(text, line_start, index)
                or _MARKDOWN_LINE_RE.match(rest) is not None
            )
        elif character in ".!?" and (index + 1 == len(text) or text[index + 1].isspace()):
            boundary = True
        if not boundary:
            continue
        left, right = _trim(text, start, index + 1)
        if right > left:
            spans.append((base_offset + left, base_offset + right, text[left:right]))
        start = index + 1
    left, right = _trim(text, start, len(text))
    if right > left:
        spans.append((base_offset + left, base_offset + right, text[left:right]))
    return spans


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _scoring_text(text: str) -> str:
    return _MARKDOWN_PREFIX_RE.sub("", text).strip()


def _matched_terms(query_terms: list[str], tokens: set[str]) -> list[str]:
    return [term for term in query_terms if any(stems_match(term, token) for token in tokens)]


_MARKDOWN_PREFIX_RE = re.compile(r"^(?:#{1,6}\s*|[-*+]\s+|\d+[.)]\s+|>\s*)")


def answer_question(
    index: AkashaIndex,
    query: str,
    *,
    mode: SearchMode = "hybrid",
    top_k: int = 5,
    threshold: float = DEFAULT_SUPPORT_THRESHOLD,
    filters: Filters | None = None,
) -> AnswerResult:
    query_terms = content_terms(query)
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be in [0, 1]")
    if top_k < 1:
        raise ValueError("top_k must be >= 1")
    if not query_terms:
        return AnswerResult(
            status="refused",
            query=query,
            answer="",
            threshold=threshold,
            reason="no_results",
            detail="query has no content terms after stopword removal",
        )
    hits = index.search(query, mode=mode, top_k=max(1, top_k), filters=filters)
    if not hits:
        return AnswerResult(
            status="refused",
            query=query,
            answer="",
            threshold=threshold,
            reason="no_results",
            detail="retrieval returned no chunks",
            diagnostics={"query_terms": query_terms},
        )

    chunk_count = max(1, len(index.chunks))
    unseen_idf = math.log(1.0 + (chunk_count + 0.5) / 0.5)
    weights = {term: index.bm25.idf.get(term, unseen_idf) for term in query_terms}
    total_weight = sum(weights.values())

    candidates: list[Candidate] = []
    for rank, hit in enumerate(hits, start=1):
        for start, end, text in split_sentences(hit.text, hit.start):
            tokens = tokenize(_scoring_text(text))
            if len(tokens) < 2:
                continue
            candidates.append(
                Candidate(
                    chunk_id=hit.chunk_id,
                    doc_id=hit.doc_id,
                    start=start,
                    end=end,
                    text=text,
                    rank=rank,
                    heading=text.lstrip().startswith("#"),
                )
            )
    if not candidates:
        return AnswerResult(
            status="refused",
            query=query,
            answer="",
            threshold=threshold,
            reason="insufficient_citations",
            detail="retrieval produced no usable sentence spans",
            diagnostics={"query_terms": query_terms},
        )

    best: Candidate | None = None
    best_score = -1.0
    best_coverage = 0.0
    best_matched: list[str] = []
    scored: list[tuple[float, Candidate, float, list[str]]] = []
    for candidate in candidates:
        candidate_tokens = tokenize(_scoring_text(candidate.text))
        token_set = set(candidate_tokens)
        matched = _matched_terms(query_terms, token_set)
        coverage = sum(weights[term] for term in matched) / total_weight if total_weight else 0.0
        prior = 1.0 - (candidate.rank - 1) / max(1, len(hits))
        lead = (
            1.0
            if any(
                stems_match(term, token) for term in query_terms for token in candidate_tokens[:3]
            )
            else 0.0
        )
        score = 0.70 * coverage + 0.15 * min(1.0, len(matched) / 5.0) + 0.10 * prior + 0.05 * lead
        if candidate.heading:
            score -= 0.25
        scored.append((score, candidate, coverage, matched))
    for score, candidate, coverage, matched in scored:
        if score > best_score:
            best = candidate
            best_score = score
            best_coverage = coverage
            best_matched = matched

    assert best is not None
    answer_start, answer_end = best.start, best.end
    # Extend to the immediately following sentence of the same chunk when it
    # adds new query terms. This keeps the citation contiguous and verbatim.
    by_chunk: dict[str, list[Candidate]] = {}
    for candidate in candidates:
        by_chunk.setdefault(candidate.chunk_id, []).append(candidate)
    siblings = by_chunk[best.chunk_id]
    position = siblings.index(best)
    if position + 1 < len(siblings):
        neighbour = siblings[position + 1]
        neighbour_tokens = set(tokenize(_scoring_text(neighbour.text)))
        neighbour_matched = _matched_terms(query_terms, neighbour_tokens)
        gain = len(set(neighbour_matched) - set(best_matched))
        combined_length = neighbour.end - answer_start
        if gain >= 1 and combined_length <= _MAX_ANSWER_CHARS:
            answer_end = neighbour.end

    document = index.documents[best.doc_id]
    chunk = index.chunks[best.chunk_id]
    relative_start, relative_end = _trim(
        chunk.text, answer_start - chunk.start, answer_end - chunk.start
    )
    trimmed_start = chunk.start + relative_start
    trimmed_end = chunk.start + relative_end
    quote = chunk.text[relative_start:relative_end]
    answer_tokens = set(tokenize(quote))
    matched_final = _matched_terms(query_terms, answer_tokens)
    support = sum(weights[term] for term in matched_final) / total_weight if total_weight else 0.0
    diagnostics: dict[str, Any] = {
        "query_terms": query_terms,
        "matched_terms": matched_final,
        "retrieval_hits": len(hits),
        "selected_chunk_id": best.chunk_id,
        "selected_rank": best.rank,
        "candidate_spans": len(candidates),
        "initial_coverage": round(best_coverage, 6),
    }

    if support < threshold:
        return AnswerResult(
            status="refused",
            query=query,
            answer="",
            threshold=threshold,
            support=support,
            reason="below_support_threshold",
            detail=(
                f"best candidate covers {len(matched_final)}/{len(query_terms)} "
                f"query terms with support {support:.3f} < {threshold:.3f}"
            ),
            diagnostics=diagnostics,
        )

    citation = Citation(
        doc_id=best.doc_id,
        chunk_id=best.chunk_id,
        source=document.source,
        title=document.title,
        char_start=trimmed_start,
        char_end=trimmed_end,
        quote=quote,
    )
    if not quote:
        return AnswerResult(
            status="refused",
            query=query,
            answer="",
            threshold=threshold,
            reason="insufficient_citations",
            detail="selected span was empty after trimming",
            diagnostics=diagnostics,
        )
    if document.text[citation.char_start : citation.char_end] != citation.quote:
        return AnswerResult(
            status="refused",
            query=query,
            answer="",
            threshold=threshold,
            reason="citation_verification_failed",
            detail="source text at the cited offsets does not match the quote",
            diagnostics=diagnostics,
        )
    if chunk.text[relative_start:relative_end] != citation.quote:
        return AnswerResult(
            status="refused",
            query=query,
            answer="",
            threshold=threshold,
            reason="citation_verification_failed",
            detail="chunk text at the cited offsets does not match the quote",
            diagnostics=diagnostics,
        )
    if not (chunk.start <= citation.char_start and citation.char_end <= chunk.end):
        return AnswerResult(
            status="refused",
            query=query,
            answer="",
            threshold=threshold,
            reason="citation_verification_failed",
            detail="citation offsets fall outside the cited chunk",
            diagnostics=diagnostics,
        )

    diagnostics["citation_count"] = 1
    return AnswerResult(
        status="answered",
        query=query,
        answer=quote,
        citations=(citation,),
        support=support,
        threshold=threshold,
        diagnostics=diagnostics,
    )
