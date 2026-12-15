"""Time hybrid retrieval over the bundled demo corpus.

Loads the committed corpus in ``corpus/`` (``corpus/handbook``), builds the
index once, then times ``N`` retrieval queries with ``time.perf_counter``.
Queries are the questions from ``eval/golden.jsonl``, cycled in order until
``N`` timed queries have run. One untimed warm-up pass runs first.

Usage (from the repository root):

    uv run python scripts/bench.py
"""

from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

from akasha import AkashaIndex, load_corpus

REPO_ROOT = Path(__file__).resolve().parents[1]
CORPUS = REPO_ROOT / "corpus"
GOLDEN = REPO_ROOT / "eval" / "golden.jsonl"
N_QUERIES = 50
TOP_K = 5


def load_queries(path: Path) -> list[str]:
    """Return the golden-set questions in file order."""
    questions: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            questions.append(json.loads(line)["question"])
    if not questions:
        raise ValueError(f"no questions found in {path}")
    return questions


def main() -> int:
    documents = load_corpus(CORPUS)
    index = AkashaIndex.build(documents)
    stats = index.stats()
    questions = load_queries(GOLDEN)
    queries = [questions[i % len(questions)] for i in range(N_QUERIES)]

    # One untimed warm-up pass, mirroring the eval harness.
    for query in questions:
        index.search(query, mode="hybrid", top_k=TOP_K)

    timings_ms: list[float] = []
    for query in queries:
        start = time.perf_counter()
        index.search(query, mode="hybrid", top_k=TOP_K)
        timings_ms.append((time.perf_counter() - start) * 1000.0)

    print(f"corpus: {CORPUS.relative_to(REPO_ROOT)}")
    print(
        f"documents: {stats['documents']}  chunks: {stats['chunks']}  "
        f"characters: {stats['characters']}"
    )
    print(f"queries: {len(timings_ms)} hybrid searches (top_k={TOP_K})")
    print(f"mean: {statistics.mean(timings_ms):.2f} ms")
    print(f"median: {statistics.median(timings_ms):.2f} ms")
    print(f"min: {min(timings_ms):.2f} ms  max: {max(timings_ms):.2f} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
