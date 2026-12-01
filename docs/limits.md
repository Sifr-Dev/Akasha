---
title: Known Limitations
tags: limitations, scope
date: 2025-01-06
---

# Known Limitations

The dense retriever is feature hashing, not a semantic embedding model. It
cannot match synonyms such as "car" and "automobile" unless both occur in the
corpus. Hash collisions add noise as the corpus grows, and the fixed 2048
dimensions eventually saturate.

Chunking is character-based. A window can split a code block, table, or long
sentence even though it prefers paragraph and word boundaries. Very short
documents produce a single chunk, so chunk-level recall is not meaningful for
them.

Answer assembly is extractive and selects at most two adjacent sentences. It
cannot combine evidence from two documents, perform arithmetic, or resolve
pronouns across sentences. Questions that need synthesis will be refused.

The support threshold is a fixed global constant, not calibrated per corpus.
The golden set is small and written by the same person who wrote the corpus, so
the measured scores should be read as a regression baseline, not as a claim
about open-domain question answering.

The Porter stemmer is English-specific. Non-English corpora will retrieve
poorly even though file loading itself accepts UTF-8 text.
