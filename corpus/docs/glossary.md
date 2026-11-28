---
title: Glossary
tags: glossary, reference
date: 2026-11-20
---

# Glossary

**Chunk**: A contiguous character range of a document body, with a stable id
and half-open offsets. Chunks overlap so a sentence near a boundary remains
retrievable.

**Support**: The IDF-weighted fraction of query content terms present in the
selected answer span. Support is a retrieval-grounded heuristic, not a
probability and not a model confidence score.

**Refusal**: A first-class outcome with an empty answer and a reason code. The
reason codes are `no_results`, `below_support_threshold`,
`insufficient_citations`, and `citation_verification_failed`.

**Fail-closed**: When evidence is insufficient or a citation does not verify,
the system returns no answer rather than a plausible guess.

**Fusion**: Combining ranked lists without comparing their raw scores. Akasha
uses reciprocal rank fusion with k equal to 60.

**Ablation**: An evaluation run with one component disabled. Akasha compares
BM25 only, dense only, and hybrid fusion on the same golden questions.
