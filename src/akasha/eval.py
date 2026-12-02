"""Offline evaluation: golden set loading, metrics, ablations, and latency."""

from __future__ import annotations

import json
import math
import os
import platform
import statistics
import sys
import time
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .answer import DEFAULT_SUPPORT_THRESHOLD, answer_question
from .store import AkashaIndex, SearchMode
from .types import AnswerResult

VARIANTS: tuple[SearchMode, ...] = ("bm25", "dense", "hybrid")
RECALL_CUTOFFS = (1, 3, 5, 10)


class GoldenError(ValueError):
    """The golden set is malformed or its evidence does not resolve."""


def load_golden(path: Path | str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    with Path(path).open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise GoldenError(f"{path}:{number}: invalid JSON: {exc}") from exc
            missing = {"id", "question", "answerable"} - set(record)
            if missing:
                raise GoldenError(f"{path}:{number}: missing keys {sorted(missing)}")
            if record["id"] in seen:
                raise GoldenError(f"{path}:{number}: duplicate id {record['id']!r}")
            seen.add(record["id"])
            if not isinstance(record["question"], str) or not record["question"].strip():
                raise GoldenError(f"{path}:{number}: empty question")
            if not isinstance(record["answerable"], bool):
                raise GoldenError(f"{path}:{number}: answerable must be a boolean")
            record.setdefault("relevant_doc_ids", [])
            record.setdefault("evidence", [])
            if record["answerable"]:
                if not record["relevant_doc_ids"]:
                    raise GoldenError(
                        f"{path}:{number}: answerable question needs relevant_doc_ids"
                    )
                if not record["evidence"]:
                    raise GoldenError(f"{path}:{number}: answerable question needs evidence quotes")
            elif record["relevant_doc_ids"] or record["evidence"]:
                raise GoldenError(
                    f"{path}:{number}: unanswerable question must not have gold evidence"
                )
            records.append(record)
    if not records:
        raise GoldenError(f"{path}: golden set is empty")
    return records


def resolve_evidence(
    index: AkashaIndex, records: Sequence[dict[str, Any]]
) -> dict[str, list[dict[str, Any]]]:
    """Resolve every gold quote to an exact, unique character range."""
    resolved: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        spans: list[dict[str, Any]] = []
        for item in record["evidence"]:
            doc_id = item.get("doc_id")
            quote = item.get("quote")
            if doc_id not in index.documents:
                raise GoldenError(f"{record['id']}: unknown doc_id {doc_id!r}")
            if not isinstance(quote, str) or not quote:
                raise GoldenError(f"{record['id']}: evidence quote must be non-empty")
            if doc_id not in record["relevant_doc_ids"]:
                raise GoldenError(
                    f"{record['id']}: evidence doc {doc_id!r} is not in relevant_doc_ids"
                )
            text = index.documents[doc_id].text
            first = text.find(quote)
            if first == -1:
                raise GoldenError(f"{record['id']}: quote not found in {doc_id}: {quote[:70]!r}")
            if text.find(quote, first + 1) != -1:
                raise GoldenError(f"{record['id']}: quote is ambiguous in {doc_id}: {quote[:70]!r}")
            spans.append(
                {
                    "doc_id": doc_id,
                    "char_start": first,
                    "char_end": first + len(quote),
                    "quote": quote,
                }
            )
        resolved[record["id"]] = spans
    return resolved


def recall_at_k(ranked_doc_ids: Sequence[str], relevant: Iterable[str], k: int) -> float:
    relevant_set = set(relevant)
    if not relevant_set:
        return 0.0
    retrieved = list(dict.fromkeys(ranked_doc_ids[:k]))
    return len(set(retrieved) & relevant_set) / len(relevant_set)


def reciprocal_rank(ranked_doc_ids: Sequence[str], relevant: Iterable[str]) -> float:
    relevant_set = set(relevant)
    for rank, doc_id in enumerate(ranked_doc_ids, start=1):
        if doc_id in relevant_set:
            return 1.0 / rank
    return 0.0


def percentile(values: Sequence[float], p: float) -> float:
    """Nearest-rank percentile; p in (0, 100]."""
    if not values:
        return 0.0
    if not 0 < p <= 100:
        raise ValueError("p must be in (0, 100]")
    ordered = sorted(values)
    index = max(0, math.ceil(p / 100 * len(ordered)) - 1)
    return ordered[index]


def spans_overlap(left_start: int, left_end: int, right_start: int, right_end: int) -> bool:
    return left_start < right_end and right_start < left_end


def citation_scores(
    citations: Sequence[dict[str, Any]],
    gold_spans: Sequence[dict[str, Any]],
) -> tuple[int, int, int, int]:
    """Return (correct_citations, total_citations, covered_gold, total_gold).

    A citation is correct when it overlaps any gold evidence span in the same
    document. A gold span is covered when at least one citation overlaps it.
    """
    correct = 0
    covered: set[int] = set()
    for citation in citations:
        hit = False
        for index, span in enumerate(gold_spans):
            if citation["doc_id"] != span["doc_id"]:
                continue
            if spans_overlap(
                citation["char_start"],
                citation["char_end"],
                span["char_start"],
                span["char_end"],
            ):
                hit = True
                covered.add(index)
        if hit:
            correct += 1
    return correct, len(citations), len(covered), len(gold_spans)


def _retrieved_doc_ids(hits: Sequence[Any]) -> list[str]:
    return list(dict.fromkeys(hit.doc_id for hit in hits))


def _run_variant(
    index: AkashaIndex,
    records: Sequence[dict[str, Any]],
    resolved: dict[str, list[dict[str, Any]]],
    variant: SearchMode,
    threshold: float,
    top_k: int,
) -> dict[str, Any]:
    # Warm-up pass: evaluates caches and first-call costs before timing.
    for record in records:
        answer_question(index, record["question"], mode=variant, top_k=top_k, threshold=threshold)

    per_question: list[dict[str, Any]] = []
    latencies: list[float] = []
    recalls: dict[int, list[float]] = {cutoff: [] for cutoff in RECALL_CUTOFFS}
    reciprocal_ranks: list[float] = []
    correct_citations = total_citations = covered_gold = total_gold = 0
    refusal_correct = 0
    answered_results: dict[str, AnswerResult] = {}

    for record in records:
        hits = index.search(record["question"], mode=variant, top_k=max(top_k, max(RECALL_CUTOFFS)))
        started = time.perf_counter_ns()
        result = answer_question(
            index, record["question"], mode=variant, top_k=top_k, threshold=threshold
        )
        latencies.append((time.perf_counter_ns() - started) / 1_000_000)
        answered_results[record["id"]] = result
        gold_spans = resolved[record["id"]]

        predicted_refusal = result.status == "refused"
        gold_refusal = not record["answerable"]
        if predicted_refusal == gold_refusal:
            refusal_correct += 1

        if record["answerable"]:
            ranked_docs = _retrieved_doc_ids(hits)
            for cutoff in RECALL_CUTOFFS:
                recalls[cutoff].append(recall_at_k(ranked_docs, record["relevant_doc_ids"], cutoff))
            reciprocal_ranks.append(reciprocal_rank(ranked_docs, record["relevant_doc_ids"]))
            citations = [citation.to_dict() for citation in result.citations]
            correct, total, covered, gold_total = citation_scores(citations, gold_spans)
            correct_citations += correct
            total_citations += total
            covered_gold += covered
            total_gold += gold_total

        per_question.append(
            {
                "id": record["id"],
                "answerable": record["answerable"],
                "status": result.status,
                "support": round(result.support, 6),
                "reason": result.reason,
                "citations": len(result.citations),
            }
        )

    answerable_count = sum(1 for record in records if record["answerable"])
    retrieval = {
        "questions": answerable_count,
        **{
            f"recall@{cutoff}": round(statistics.fmean(recalls[cutoff]), 6)
            if recalls[cutoff]
            else 0.0
            for cutoff in RECALL_CUTOFFS
        },
        "mrr": round(statistics.fmean(reciprocal_ranks), 6) if reciprocal_ranks else 0.0,
    }
    citations_metrics = {
        "precision": round(correct_citations / total_citations, 6) if total_citations else 0.0,
        "recall": round(covered_gold / total_gold, 6) if total_gold else 0.0,
        "correct_citations": correct_citations,
        "total_citations": total_citations,
        "covered_gold_spans": covered_gold,
        "total_gold_spans": total_gold,
    }
    refusal = {
        "accuracy": round(refusal_correct / len(records), 6),
        "correct": refusal_correct,
        "total": len(records),
        "gold_refusals": sum(1 for record in records if not record["answerable"]),
        "predicted_refusals": sum(
            1 for result in answered_results.values() if result.status == "refused"
        ),
    }
    latency = {
        "samples": len(latencies),
        "p50_ms": round(percentile(latencies, 50), 4),
        "p95_ms": round(percentile(latencies, 95), 4),
        "mean_ms": round(statistics.fmean(latencies), 4) if latencies else 0.0,
    }
    return {
        "retrieval": retrieval,
        "citations": citations_metrics,
        "refusal": refusal,
        "latency": latency,
        "per_question": per_question,
        "_results": answered_results,
    }


def _determinism_check(
    index: AkashaIndex,
    records: Sequence[dict[str, Any]],
    variant: SearchMode,
    threshold: float,
    top_k: int,
    first_pass: dict[str, AnswerResult],
) -> dict[str, Any]:
    identical = 0
    for record in records:
        repeated = answer_question(
            index, record["question"], mode=variant, top_k=top_k, threshold=threshold
        )
        first = first_pass[record["id"]]
        if repeated.to_dict() == first.to_dict():
            identical += 1
    return {"variant": variant, "questions": len(records), "identical": identical}


def _hardware() -> dict[str, Any]:
    cpu_model = ""
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "cpu_count": os.cpu_count(),
        "cpu_model": cpu_model,
    }


def evaluate(
    index: AkashaIndex,
    golden_path: Path | str,
    *,
    threshold: float = DEFAULT_SUPPORT_THRESHOLD,
    top_k: int = 5,
) -> dict[str, Any]:
    records = load_golden(golden_path)
    resolved = resolve_evidence(index, records)
    variants: dict[str, Any] = {}
    for variant in VARIANTS:
        result = _run_variant(index, records, resolved, variant, threshold, top_k)
        first_pass = result.pop("_results")
        if variant == "hybrid":
            result["determinism"] = _determinism_check(
                index, records, variant, threshold, top_k, first_pass
            )
        variants[variant] = result
    return {
        "schema": "akasha.eval.v1",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "environment": _hardware(),
        "corpus": {
            "documents": len(index.documents),
            "chunks": len(index.chunks),
            "characters": sum(len(document.text) for document in index.documents.values()),
        },
        "config": {
            "threshold": threshold,
            "top_k": top_k,
            "chunk_config": index.chunk_config.to_dict(),
            "rrf_k": 60,
            "bm25": {"k1": index.bm25.k1, "b": index.bm25.b},
            "dense": {"dimensions": index.dense.dimensions},
        },
        "golden": {
            "path": str(golden_path),
            "questions": len(records),
            "answerable": sum(1 for record in records if record["answerable"]),
            "unanswerable": sum(1 for record in records if not record["answerable"]),
            "evidence_spans": sum(len(spans) for spans in resolved.values()),
        },
        "variants": variants,
    }


def write_results(results: dict[str, Any], path: Path | str) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(results, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
