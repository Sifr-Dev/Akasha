# Akasha

[![CI](https://github.com/Sifr-Dev/Akasha/actions/workflows/ci.yml/badge.svg)](https://github.com/Sifr-Dev/Akasha/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**English** · [العربية](README.ar.md)

<p align="center"><img src="https://raw.githubusercontent.com/Sifr-Dev/akasha/main/.github/banner.svg" alt="Akasha" width="72" height="72"></p>

Ask questions of your own Markdown and text files, and get answers that quote the
exact source span. Akasha finds passages with Okapi BM25 and a hashed-vector
ranker, fuses the two rankings, extracts answer sentences, checks every quote
against the stored document, and refuses when the evidence is too weak. It never
generates text and makes no model calls.

Requires Python 3.12 or newer.

## What it is

Akasha is a retrieval kernel for question answering over a small, trusted
corpus. It indexes documents into offset-exact chunks, ranks them with BM25 and a
deterministic hashed-dense retriever, fuses the rankings with reciprocal rank
fusion, and returns a verbatim source span with an exact citation.

It is not a chat system or an agent framework. A query either produces a quote
that exists in a stored document at a stated character range, or it produces a
refusal with a machine-readable reason. There are no model calls, API keys, or
network requests at query time, and the runtime has no dependencies outside the
Python standard library.

The structural properties are the point:

- **Reproducible.** Stable chunk ids, sorted-term scoring, content-derived
  tie-breaks, and a byte-for-byte determinism check in the evaluation.
- **Fail-closed.** Refusal is a first-class outcome with an auditable reason
  code, not an error string.
- **Auditable citations.** Every quote is re-read from the stored document and
  compared character for character before an answer is returned.
- **Tested protocol.** The MCP surface is exercised in-process and over a real
  subprocess stdio round trip, without an SDK.

## What it refuses to do, and why that is the point

Akasha does not answer when it cannot show its work.

- It does not generate prose. An answer is a copied span, at most two adjacent
  sentences from one chunk. It cannot paraphrase, summarise, or fill a gap with
  plausible words.
- It does not call a model. There is no embedding API, no inference server, no
  GPU path, and no weights to download. The dense retriever is feature hashing.
- It does not answer on weak evidence. When IDF-weighted query coverage falls
  below the threshold, the result is a refusal with a reason, an empty answer,
  and no citation. The CLI can exit three so a caller can branch on refusal.
- It does not synthesise across documents, do arithmetic, resolve a pronoun, or
  chain two facts. Those questions are refused rather than answered badly.
- It does not expose a network service. The MCP server is stdio only, for a local
  client that already has file access.

A quote you can check is worth more than fluent prose you cannot. That trade is
the product. If a corpus cannot support a verbatim answer, Akasha says so.

## Install

From source with [uv](https://docs.astral.sh/uv/):

```sh
git clone https://github.com/Sifr-Dev/Akasha.git
cd Akasha
uv sync --frozen
```

Akasha is not published as a package. The command is `akasha`, and `uv run`
exposes it inside the checkout. It also runs as a stdio MCP server with
`akasha mcp`.

## Quick start

The committed demo corpus is `corpus/handbook`, a short operations handbook for
a fictional telemetry platform. Every command below was run in this repository.

```console
$ uv sync --frozen
$ uv run akasha index --corpus corpus
indexed 8 documents / 31 chunks / 12097 chars -> .akasha/index.json

$ uv run akasha ask "What percentage of gateways is updated during the canary stage?"
ANSWER (support 0.849 ≥ 0.500)
A release rolls out in a canary stage to 10 percent of gateways for 15 minutes
before the remaining gateways are updated.

CITATION handbook/operations.md [685:806]  doc=handbook-operations chunk=handbook-operations:0001:000490-001030
```

A question outside the corpus is refused, and the refusal is a normal outcome:

```console
$ uv run akasha ask "How do I configure Meridian to use OpenAI embeddings?"
REFUSED (below_support_threshold) support=0.177
best candidate covers 1/5 query terms with support 0.177 < 0.500

$ uv run akasha ask "How do I configure Meridian to use OpenAI embeddings?" --fail-on-refusal
REFUSED (below_support_threshold) support=0.177
best candidate covers 1/5 query terms with support 0.177 < 0.500
$ echo $?
3
```

Search returns ranked chunks without answer assembly:

```console
$ uv run akasha search "retention window" -k 2
query: retention window  mode: hybrid  hits: 2
```

Rebuild the evaluation and write `eval/results.json`:

```console
$ uv run akasha eval
```

Start the MCP server on stdin and stdout:

```console
$ uv run akasha mcp --index .akasha/index.json
```

A complete initialize exchange, copied from a real run:

```console
$ printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
    | uv run akasha mcp --index .akasha/index.json
{"id": 1, "jsonrpc": "2.0", "result": {"capabilities": {"tools": {"listChanged": false}}, "protocolVersion": "2025-01-06", "serverInfo": {"name": "akasha", "version": "0.1.0"}}}
```

The three MCP tools accept JSON arguments:

| Tool | Arguments |
|---|---|
| `akasha_search` | `query`, optional `top_k`, `mode`, `filters` |
| `akasha_read` | exactly one of `chunk_id` or `doc_id`, plus optional `start`, `end`, `max_chars` |
| `akasha_answer` | `query`, optional `top_k`, `threshold`, `mode`, `filters` |

`filters` accepts `source`, `tags`, `date_from`, and `date_to`. Source supports
exact relative paths and shell globs; tags require every listed tag; dates are
inclusive `YYYY-MM-DD` and exclude undated documents.

## How retrieval works

1. **Chunk.** Each document is cut into windows of 640 characters with 120
   characters of overlap. The cutter looks back for a paragraph break, then a
   line break, then a space, so most chunks end on a word boundary. Every chunk
   records its absolute character offsets in the document body.
2. **BM25.** Okapi BM25 scores a chunk from term frequency, inverse document
   frequency, and length normalisation. Rare terms count more, repeated terms
   saturate, and long chunks are penalised. The defaults are k1 = 1.2 and
   b = 0.75. Ties break on chunk id.
3. **Hashed dense.** The second ranker projects word unigrams (weight 1.0),
   adjacent word bigrams (0.5), and character 3-grams, 4-grams, and 5-grams
   (0.35) into 2048 dimensions with signed BLAKE2b hashing. Vectors are L2
   normalised and compared by cosine. It captures vocabulary and subword overlap
   with different weighting from BM25. It is not a semantic model: it cannot
   equate "car" and "automobile".
4. **Fuse.** Reciprocal rank fusion sums 1 / (60 + rank) across the two lists.
   Only rank matters, so the raw BM25 and cosine scores never need calibration.
   Ties break on chunk id.
5. **Extract.** Retrieved chunks are split into sentence spans. Each span is
   scored by IDF-weighted query coverage, coverage breadth, retrieval rank, and
   whether a query term appears in its opening words. The winner may absorb one
   adjacent sentence when that sentence adds a new query term.
6. **Verify.** The selected span is located in the stored document body, checked
   against the stored chunk, and checked for a non-empty quote and a range inside
   the chunk. Any mismatch becomes a `citation_verification_failed` refusal.

Support is the IDF-weighted fraction of distinct query terms present in the
final quote. It is not a probability. The default threshold is 0.5.

Determinism is enforced, not assumed. Chunk ids come from path, ordinal, and
offsets. BM25 accumulates in sorted term order. Dense features are sorted before
hashing. Every tie-breaks on chunk id or source position. No randomness, clock,
locale, or network input enters a ranking or an answer.

## Measured retrieval quality

The corpus is committed at `corpus/handbook`: 8 Markdown documents, 31 chunks,
12,097 characters. The golden set at `eval/golden.jsonl` has 26 questions: 20
answerable with 20 verbatim gold spans, and 6 unanswerable near-domain
questions. `eval/results.json` records every run with its environment and
configuration.

```console
$ uv run akasha eval
variant   R@1     R@3     R@5     R@10    MRR     cit-P   cit-R   refusal  p50ms   p95ms
--------  ------  ------  ------  ------  ------  ------  ------  -------  ------
bm25      0.950   1.000   1.000   1.000   0.975   1.000   1.000   1.000      8.55   10.82
dense     0.950   1.000   1.000   1.000   0.975   1.000   1.000   1.000      9.08   11.03
hybrid    0.950   1.000   1.000   1.000   0.975   1.000   1.000   1.000      9.35   11.54

golden: 26 questions (20 answerable, 6 unanswerable); results -> eval/results.json
```

Reading the table:

- **Retrieval** is document-level recall at k and MRR over the 20 answerable
  questions, using the top 10 chunks of each variant.
- **Citation precision** is the fraction of produced citations that overlap a
  gold evidence span. **Citation recall** is the fraction of gold spans covered
  by a citation. The answer pipeline uses the top 5 chunks.
- **Refusal accuracy** is over all 26 questions. A gold refusal is an
  unanswerable question; a predicted refusal is an empty answer with a reason.
- **Latency** is wall-clock time for retrieval plus answer assembly, measured
  after one untimed warm-up pass per variant, over 26 samples per variant.
  p50 and p95 use the nearest-rank percentile.
- **Determinism** re-runs the hybrid variant for every question and compares the
  complete serialized answer object. The run reported 26 of 26 byte-identical.

The 0.950 R@1 is one question, "What is a cold tier?". The retrieval layer ranks
the storage page first because that page also uses the phrase, and the glossary
second; the answer itself comes from the glossary and its citation is correct.

All three variants produce the same document ranking on this corpus. The corpus
is small and the questions use vocabulary from the evidence sentence, so the
table is a regression baseline, not evidence that fusion beats BM25 in general.
The fused path is kept because it is the production path and its cost is small,
not because this corpus proves a gain.

Environment for the recorded run: AMD Ryzen 7 7435HS, 16 logical CPUs,
Linux 7.3.6-zen1, Python 3.12.16, single process, no GPU.

## Benchmarks (measured 2026-12-15)

Retrieval-only timing over the bundled demo corpus (`corpus/handbook`), via
`scripts/bench.py`. It builds the index once (untimed), runs one untimed
warm-up pass over the golden questions, then times 50 hybrid searches
(`top_k=5`) with `time.perf_counter`, cycling the `eval/golden.jsonl`
questions in order:

```console
$ uv run python scripts/bench.py
corpus: corpus
documents: 8  chunks: 31  characters: 12097
queries: 50 hybrid searches (top_k=5)
mean: 0.35 ms
median: 0.34 ms
min: 0.16 ms  max: 0.56 ms
```

Corpus used: 8 documents, 31 chunks, 12,097 characters. Measured mean
**0.35 ms**, median **0.34 ms** per query. Repeated runs in the same session
ranged from 0.35 ms to 0.52 ms mean — sub-millisecond timing noise on a
31-chunk corpus — so treat the figures as order-of-magnitude for this corpus
size. Hardware: AMD Ryzen 7 7435HS,
16 logical CPUs, Linux 7.3.6-zen1-1-zen (x86_64), Python 3.12.16, single
process, no GPU. This times retrieval only; answer assembly is covered by
the evaluation table above.

## Verification

```console
$ uv run ruff check src tests
All checks passed!

$ uv run ruff format --check src tests
25 files already formatted

$ uv run mypy
Success: no issues found in 13 source files

$ uv run pytest -q
220 passed in 5.58s
```

The 220 items come from 142 `test_` functions. The gap is parametrization: the
bilingual-docs checks run once per page (14 pages each), the retrieval-mode check
runs once per mode (3), and the Porter table expands to 38 stemmer cases.

The tests build the real corpus, run the real MCP subprocess, and execute the
full evaluation harness. There are no mocks around retrieval or protocol
framing. Refusal is tested as a normal result, including the
`citation_verification_failed` path where a document is mutated after indexing
and the answer must become a refusal. CI runs the suite on Python 3.12 and 3.13.

More detail is in [Verification](docs/verification.md).

## Documentation

The reference pages ship in English and Arabic. The demo corpus is separate, in
`corpus/handbook`, so editing documentation cannot move evaluation offsets or
change the golden baseline.

| Topic | English | العربية |
| --- | --- | --- |
| Architecture | [architecture.md](docs/architecture.md) | [المعمارية](docs/ar/architecture.md) |
| Verification | [verification.md](docs/verification.md) | [التحقق](docs/ar/verification.md) |
| Chunking | [chunking.md](docs/chunking.md) | [التقطيع](docs/ar/chunking.md) |
| BM25 | [bm25.md](docs/bm25.md) | [ترتيب BM25](docs/ar/bm25.md) |
| Hashed dense retrieval | [dense.md](docs/dense.md) | [الاسترجاع الكثيف](docs/ar/dense.md) |
| Fusion | [fusion.md](docs/fusion.md) | [دمج الرُّتب](docs/ar/fusion.md) |
| Answers and refusal | [answers.md](docs/answers.md) | [الإجابات والرفض](docs/ar/answers.md) |
| Citations | [citations.md](docs/citations.md) | [الاقتباسات](docs/ar/citations.md) |
| MCP server | [mcp.md](docs/mcp.md) | [خادم MCP](docs/ar/mcp.md) |
| CLI and operations | [operations.md](docs/operations.md) | [التشغيل](docs/ar/operations.md) |
| Evaluation | [evaluation.md](docs/evaluation.md) | [التقييم](docs/ar/evaluation.md) |
| Security | [security.md](docs/security.md) | [الأمان](docs/ar/security.md) |
| Index format | [index-format.md](docs/index-format.md) | [صيغة الفهرس](docs/ar/index-format.md) |
| Glossary | [glossary.md](docs/glossary.md) | [المصطلحات](docs/ar/glossary.md) |

<p align="center"><picture><source media="(prefers-color-scheme: light)" srcset="assets/brand/lockup-horizontal-light.svg"><img src="assets/brand/lockup-horizontal-dark.svg" alt="Sifr" width="240"></picture><br><sub><a href="https://sifr.is-a.dev/p/akasha/">Akasha</a> · part of <a href="https://sifr.is-a.dev">Sifr</a> · <a href="assets/brand/README.md">Brand assets</a></sub></p>

## License

MIT. Copyright (c) 2026 Mohamed Salahi. See [LICENSE](LICENSE).
