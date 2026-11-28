"""Command-line interface for indexing, search, answers, evaluation, and MCP."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .answer import DEFAULT_SUPPORT_THRESHOLD, answer_question
from .corpus import load_corpus
from .eval import evaluate, write_results
from .mcp import serve_stdio
from .store import MODES, AkashaIndex
from .types import ChunkConfig, Filters

DEFAULT_INDEX = Path(".akasha/index.json")
DEFAULT_CORPUS = Path("corpus")
DEFAULT_GOLDEN = Path("eval/golden.jsonl")
DEFAULT_RESULTS = Path("eval/results.json")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="akasha",
        description="Deterministic, citation-grounded retrieval and MCP knowledge server.",
    )
    parser.add_argument("--version", action="version", version="akasha 0.1.0")
    subparsers = parser.add_subparsers(dest="command", required=True)

    index_parser = subparsers.add_parser("index", help="Build the index artifact")
    index_parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    index_parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    index_parser.add_argument("--window", type=int, default=640)
    index_parser.add_argument("--overlap", type=int, default=120)
    index_parser.add_argument("--dimensions", type=int, default=2048)
    index_parser.add_argument("--json", action="store_true")

    for name, help_text in (
        ("search", "Rank chunks for a query"),
        ("ask", "Assemble a cited answer or refuse"),
    ):
        command = subparsers.add_parser(name, help=help_text)
        command.add_argument("query")
        command.add_argument("--index", type=Path, default=DEFAULT_INDEX)
        command.add_argument("--mode", choices=list(MODES), default="hybrid")
        command.add_argument("-k", "--top-k", type=int, default=5)
        command.add_argument("--source", help="Exact path or shell glob")
        command.add_argument("--tag", action="append", default=[], dest="tags")
        command.add_argument("--date-from")
        command.add_argument("--date-to")
        command.add_argument("--json", action="store_true")
        if name == "ask":
            command.add_argument("--threshold", type=float, default=DEFAULT_SUPPORT_THRESHOLD)
            command.add_argument("--fail-on-refusal", action="store_true")

    eval_parser = subparsers.add_parser("eval", help="Run the golden evaluation suite")
    eval_parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    eval_parser.add_argument("--golden", type=Path, default=DEFAULT_GOLDEN)
    eval_parser.add_argument("--out", type=Path, default=DEFAULT_RESULTS)
    eval_parser.add_argument("--threshold", type=float, default=DEFAULT_SUPPORT_THRESHOLD)
    eval_parser.add_argument("-k", "--top-k", type=int, default=5)
    eval_parser.add_argument("--json", action="store_true")

    mcp_parser = subparsers.add_parser("mcp", help="Serve MCP over stdio")
    mcp_parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    return parser


def _load(path: Path) -> AkashaIndex:
    try:
        return AkashaIndex.load(path)
    except (FileNotFoundError, ValueError) as exc:
        print(f"akasha: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


def _filters(args: argparse.Namespace) -> Filters:
    return Filters(
        source=args.source,
        tags=tuple(args.tags),
        date_from=args.date_from,
        date_to=args.date_to,
    )


def _print_search(payload: dict[str, Any]) -> None:
    print(f"query: {payload['query']}  mode: {payload['mode']}  hits: {payload['count']}")
    for hit in payload["results"]:
        print(
            f"\n{hit['rank']}. score={hit['score']:.6f}  {hit['source']}  "
            f"[{hit['start']}:{hit['end']}]"
        )
        print(f"   {hit['title']}  ·  {hit['chunk_id']}")
        print(f"   {hit['text']}")


def _print_answer(payload: dict[str, Any]) -> None:
    if payload["status"] == "answered":
        print(f"ANSWER (support {payload['support']:.3f} ≥ {payload['threshold']:.3f})")
        print(payload["answer"])
        for citation in payload["citations"]:
            print(
                f"\nCITATION {citation['source']} [{citation['char_start']}:"
                f"{citation['char_end']}]  doc={citation['doc_id']} "
                f"chunk={citation['chunk_id']}"
            )
    else:
        print(f"REFUSED ({payload['reason']}) support={payload['support']:.3f}")
        if payload.get("detail"):
            print(payload["detail"])


def _eval_table(results: dict[str, Any]) -> str:
    lines = [
        "variant   R@1     R@3     R@5     R@10    MRR     cit-P   cit-R   refusal  p50ms   p95ms",
        "--------  ------  ------  ------  ------  ------  ------  ------  -------  ------  ------",
    ]
    for variant, payload in results["variants"].items():
        retrieval = payload["retrieval"]
        citations = payload["citations"]
        refusal = payload["refusal"]
        latency = payload["latency"]
        lines.append(
            f"{variant:<8}  "
            f"{retrieval['recall@1']:.3f}   {retrieval['recall@3']:.3f}   "
            f"{retrieval['recall@5']:.3f}   {retrieval['recall@10']:.3f}   "
            f"{retrieval['mrr']:.3f}   {citations['precision']:.3f}   "
            f"{citations['recall']:.3f}   {refusal['accuracy']:.3f}    "
            f"{latency['p50_ms']:6.2f}  {latency['p95_ms']:6.2f}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    if args.command == "index":
        try:
            config = ChunkConfig(window=args.window, overlap=args.overlap)
        except ValueError as exc:
            print(f"akasha: {exc}", file=sys.stderr)
            return 2
        try:
            documents = load_corpus(args.corpus)
            index = AkashaIndex.build(documents, config, dimensions=args.dimensions)
        except (FileNotFoundError, ValueError) as exc:
            print(f"akasha: {exc}", file=sys.stderr)
            return 2
        index.save(args.index)
        stats = index.stats() | {"index": str(args.index)}
        if args.json:
            print(json.dumps(stats, indent=2, sort_keys=True))
        else:
            print(
                f"indexed {stats['documents']} documents / {stats['chunks']} chunks "
                f"/ {stats['characters']} chars -> {args.index}"
            )
        return 0

    if args.command == "search":
        index = _load(args.index)
        hits = index.search(
            args.query,
            mode=args.mode,  # type: ignore[arg-type]
            top_k=args.top_k,
            filters=_filters(args),
        )
        payload = {
            "query": args.query,
            "mode": args.mode,
            "count": len(hits),
            "results": [hit.to_dict() for hit in hits],
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
        else:
            _print_search(payload)
        return 0

    if args.command == "ask":
        index = _load(args.index)
        result = answer_question(
            index,
            args.query,
            mode=args.mode,  # type: ignore[arg-type]
            top_k=args.top_k,
            threshold=args.threshold,
            filters=_filters(args),
        )
        payload = result.to_dict()
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
        else:
            _print_answer(payload)
        if args.fail_on_refusal and result.status == "refused":
            return 3
        return 0

    if args.command == "eval":
        index = _load(args.index)
        try:
            results = evaluate(index, args.golden, threshold=args.threshold, top_k=args.top_k)
        except ValueError as exc:
            print(f"akasha: {exc}", file=sys.stderr)
            return 2
        write_results(results, args.out)
        if args.json:
            print(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True))
        else:
            print(_eval_table(results))
            print(
                f"\ngolden: {results['golden']['questions']} questions "
                f"({results['golden']['answerable']} answerable, "
                f"{results['golden']['unanswerable']} unanswerable); "
                f"results -> {args.out}"
            )
        hybrid = results["variants"]["hybrid"]["determinism"]
        if hybrid["identical"] != hybrid["questions"]:
            print(
                "akasha: determinism check failed for repeated hybrid runs",
                file=sys.stderr,
            )
            return 1
        return 0

    if args.command == "mcp":
        index = _load(args.index)
        serve_stdio(index)
        return 0

    print(f"akasha: unknown command {args.command}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
