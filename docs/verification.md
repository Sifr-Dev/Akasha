---
title: Verification
tags: verification, tests, refusal
date: 2025-07-27
---

# Verification

Akasha is built so that a wrong answer is a test failure, not a plausible
paragraph. Verification has three layers: exact chunk offsets, a citation check
against the stored document, and a refusal path that is exercised as a normal
outcome.

## Citation verification

An answer is assembled from a retrieved chunk. Before the answer is returned,
the assembler checks four properties:

1. the quote is the exact substring of the stored document body between
   `char_start` and `char_end`;
2. the same substring exists at the same relative offsets inside the stored
   chunk;
3. the citation range lies inside the cited chunk;
4. the quote is non-empty after trimming.

If any check fails, the answer is discarded and replaced with a refusal whose
reason is `citation_verification_failed`. The refusal carries the same query,
the threshold, the support score, and diagnostics. It never carries the
unverified quote.

The test suite mutates a document in memory after the index is built and asserts
that the answer becomes a refusal. This exercises the failure path rather than
trusting that it exists.

## Refusal path

Refusal is a result, not an exception. An answer object has `status` equal to
`answered` or `refused`, an empty `answer` when refused, and a machine-readable
`reason`. The four reasons are:

| Reason | When it is produced |
| --- | --- |
| `no_results` | The query has no content terms after stopword removal, retrieval returns nothing, or a filter excludes every chunk. |
| `below_support_threshold` | The best candidate covers too little IDF-weighted query vocabulary for the configured threshold. |
| `insufficient_citations` | Retrieval produced no usable sentence spans, or the selected span was empty after trimming. |
| `citation_verification_failed` | The stored document or chunk does not match the quote at the cited offsets, or the range falls outside the chunk. |

The CLI prints `REFUSED (reason) support=...` and exits zero by default. With
`--fail-on-refusal` it exits three, so a shell caller can branch on refusal
without parsing text. A missing or invalid index exits two. A successful command
exits zero.

The MCP server returns a refusal as a normal tool result with `isError` set to
false. The structured content contains the status, reason, support, threshold,
and diagnostics. Protocol errors such as an unknown method or an unknown tool are
JSON-RPC errors with standard codes.

## Test suite

The tests run without mocks around retrieval or protocol framing:

- chunking tests assert that every chunk is an exact substring at its recorded
  offsets, including front matter removal and overlap;
- BM25 and dense tests cover scoring, tie-breaking, serialization, and
  determinism;
- fusion tests cover duplicate ids, weights, labels, and tie-breaking;
- answer tests cover verbatim answers, support, filters, mode selection, and
  every refusal reason;
- store tests cover build, save, load, filters, read operations, and schema
  rejection;
- CLI tests cover index, search, ask, eval, exit codes, and JSON output;
- MCP tests cover initialize, tools/list, tool calls, parse errors, unknown
  methods, and a real subprocess stdio round trip;
- evaluation tests cover golden validation, ambiguous quotes, metrics,
  percentiles, and the determinism check;
- bilingual docs tests keep the English pages and the Arabic mirror in step.

The repository uses Python 3.12 and 3.13 in CI. The local commands are:

```console
$ uv sync --frozen
$ uv run ruff check src tests
$ uv run ruff format --check src tests
$ uv run mypy
$ uv run pytest -q
$ uv run akasha index --corpus corpus
$ uv run akasha eval --out eval/results.json
```

## What verification does not cover

The citation check proves that the quoted bytes exist. It does not prove that
the quote answers the question; that is the support score's job, and support is
a heuristic. The evaluation is small and self-authored, so it is a regression
baseline rather than an independent benchmark. The MCP tests cover the local
stdio transport only; there is no HTTP transport to test.

