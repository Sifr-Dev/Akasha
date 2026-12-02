---
title: Limits
tags: limitations, scope, corpus
date: 2026-11-28
---

# Limits

Akasha is deliberately small. The limits below are properties of the design,
not a backlog. They are the reason the project claims a reproducible retrieval
kernel and not a general question answering system.

## Corpus size

The whole index lives in memory and in a single JSON file. A query loads a
Python object graph, not a memory-mapped store. There is no sharding, no
incremental update, and no document deletion; changing one file means rebuilding
the entire index. The practical ceiling is available RAM and the cost of parsing
one JSON document.

The project measures an eight-document demo corpus with thirty-one chunks. It
does not claim a production scale. A corpus of hundreds of thousands of chunks
would need a different index layout, a persistent term dictionary, and a
streaming build. None of those exist here.

The index also stores every document body. Building it duplicates the corpus on
disk, and the artifact is as sensitive as the corpus.

## Language coverage

Tokenization uses the fixed ASCII pattern `[a-z0-9]+`. The Porter stemmer is the
1980 English algorithm, vendored so that tokenization cannot change with a
library upgrade. Stopwords and the support calculation are English.

Non-Latin scripts are not tokenized. Arabic, Chinese, Japanese, Cyrillic, and
Devanagari text is loaded as UTF-8 and can be quoted, but the words themselves do
not become search terms, so retrieval over such a corpus is effectively random.
Accented Latin letters are split at the accent. The loader accepts UTF-8; the
retriever is English-only.

There is no multilingual tokenizer, no language detection, and no per-language
stemmer. A caller with an Arabic corpus should not expect useful ranking from
this version.

## What a hashed-vector ranker cannot do

The dense retriever is signed feature hashing, not a semantic embedding model.
It projects word unigrams, word bigrams, and character 3-grams, 4-grams, and
5-grams into 2048 dimensions. That captures vocabulary overlap, subword overlap,
and some phrase adjacency. It cannot:

- equate synonyms such as "car" and "automobile" when only one appears;
- recognise paraphrase, entailment, or a definition expressed in different
  words;
- understand negation, scope, or a question that needs world knowledge;
- resolve an entity across documents.

Hash collisions add noise, and the fixed 2048 dimensions saturate as the corpus
grows. A neural encoder or a learned sparse model would behave differently; this
project does not ship one and does not download weights.

## Extractive answers

An answer is one contiguous span copied from one chunk. It is at most two
adjacent sentences, and the second is included only when it adds a new query
term. Akasha cannot synthesise across documents, perform arithmetic, resolve a
pronoun, or chain two facts. A multi-hop question is refused, not answered
badly.

Selection is a coverage heuristic. It can choose a sentence that mentions the
query terms without defining them, such as a lead-in sentence that introduces a
list rather than the list itself. A definitional question often needs the reader
to look at the next sentence or the next chunk.

## Support threshold

Support is the IDF-weighted fraction of distinct query terms present in the
selected span. It is not a probability and not a calibrated confidence. The
threshold is a fixed global 0.5 and is not tuned per corpus. A question can share
common vocabulary with a document, pass the threshold, and still be answered
with a span that does not settle the question.

The citation check is separate and stronger: it proves that the quoted bytes
exist at the stated offsets. It does not prove that the quote answers the
question. A verified citation with low relevance is possible.

## Evaluation

The golden set has 26 questions written for the committed demo corpus. The
questions use vocabulary that appears in the evidence sentence, and the corpus is
small enough that both retrievers find the correct document in the top three.
The reported scores are a regression baseline. They are not a claim about
open-domain question answering, and they were not produced on an independently
authored benchmark.

## Chunking and protocol

Chunking is character-based. A window can split a code block, a table, or a long
sentence even though it prefers paragraph and word boundaries. Very short
documents produce a single chunk, so chunk-level recall is not meaningful for
them.

The MCP surface implements the three tools and the lifecycle methods needed by a
local client. It has no HTTP transport, no authentication, no authorization
model, and no multi-tenant isolation. It is for a local process that already has
file access.
