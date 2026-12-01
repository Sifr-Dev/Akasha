---
title: Architecture
tags: architecture, determinism, modules
date: 2025-01-06
---

# Architecture

Akasha is a local retrieval kernel. It loads a directory of Markdown and text
files, splits the documents into offset-exact chunks, ranks chunks with two
independent retrievers, fuses the rankings, and returns either a verified source
span or a refusal. It has no runtime dependency outside the Python standard
library and makes no network request at query time.

## Request path

The path has five stages:

1. `load_corpus` reads every supported file under the corpus root in sorted path
   order, strips optional front matter, and derives a stable document id from
   the corpus-relative path.
2. `chunk_document` cuts the body into overlapping character windows that prefer
   paragraph, line, and word boundaries. Every chunk records its absolute start
   and end in the body.
3. `BM25Index` and `DenseIndex` are built over the chunk texts. BM25 stores term
   frequencies, chunk lengths, and IDF. The dense index stores signed hashed
   vectors.
4. `reciprocal_rank_fusion` merges the BM25 and dense rankings by rank, not by
   raw score.
5. `answer_question` splits the retrieved chunks into sentences, scores each
   sentence by query-term coverage and retrieval rank, extends the winner by one
   adjacent sentence when that adds a query term, and verifies the quote against
   the stored document before returning it.

The MCP server exposes the same operations as the command line: search, read,
and answer. The CLI adds indexing, evaluation, and human-readable output.

## Modules

```
src/akasha/
  corpus.py   front matter, document ids, chunker, corpus loading
  text.py     ASCII tokenizer, stopwords, Porter stemmer, stem matching
  bm25.py     BM25 index, scoring, serialization
  dense.py    signed feature hashing, cosine index, serialization
  fusion.py   reciprocal rank fusion
  store.py    index build/load/save, filters, search, read operations
  answer.py   sentence spans, support scoring, citations, fail-closed refusal
  mcp.py      JSON-RPC 2.0 stdio server and tool schemas
  eval.py     golden loading, metrics, ablations, latency, determinism
  cli.py      argument parsing and human/JSON output
  types.py    immutable payload dataclasses
```

## Determinism

Every ranking and every answer depends only on the corpus bytes and the query
string. The rules that make that true are explicit:

- chunk ids are derived from the source path, ordinal, and character offsets;
- BM25 accumulates contributions in sorted term order and breaks score ties on
  chunk id;
- dense features are sorted before hashing, and the hash is BLAKE2b;
- fusion breaks score ties on chunk id;
- answer selection breaks ties on source position and chunk id;
- no randomness, wall-clock time, locale, hash seed, or network input enters a
  ranking or an answer.

The evaluation harness reruns the hybrid variant and compares the complete
serialized answer object byte for byte. A deterministic build also means an
index can be rebuilt from the same corpus and compared with the previous
artifact.

## Index artifact

The index is one JSON file with the schema name `akasha.index.v1`. It contains
the document bodies, chunk ranges, BM25 statistics, and dense vectors. Documents
are sorted by id and chunks by chunk id, so the serialized form has stable key
order. The file is written to a temporary file in the destination directory and
moved into place with `os.replace`, so a crashed write does not leave a partial
index.

The artifact contains full corpus text. It is as sensitive as the corpus and
should be protected the same way. The index is also the authority for citation
verification: a citation is checked against the document body stored in the
index, not against the current contents of the source file. Rebuild the index
after editing the corpus.

## Protocol surface

The MCP server implements the lifecycle methods needed by a local client
(`initialize`, `ping`, `tools/list`, `tools/call`) and the three Akasha tools. It
does not implement resources, prompts, sampling, subscriptions, or an HTTP
transport. The transport is newline-delimited JSON-RPC 2.0 on stdin and stdout,
and logs go to stderr.
