---
title: Evaluation Methodology
tags: evaluation, metrics, ablations
date: 2026-11-28
---

# Evaluation Methodology

The golden set is newline-delimited JSON. Each record has an id, a question, an
answerable flag, relevant document ids, and verbatim evidence quotes. Quotes
must occur exactly once in their document; ambiguous quotes are rejected when
the set is loaded.

Retrieval quality is measured over answerable questions with recall at 1, 3, 5,
and 10 plus mean reciprocal rank. Relevance is judged at the document level to
avoid rewarding duplicate overlapping chunks. Citation precision is the share
of produced citations that overlap a gold evidence span, and citation recall is
the share of gold evidence spans covered by a citation.

Refusal accuracy compares the predicted refusal with the answerable flag across
every question. A false answer is an unanswerable question that produced an
answer; a false refusal is an answerable question that was refused.

Three ablations run the same pipeline with BM25 only, dense only, and hybrid
fusion. Latency is measured per question in a single process, after a warm-up
pass, and reported as p50 and p95 using the nearest-rank percentile. The corpus
is small, so latency numbers describe this machine and this index, not a
production service.

The harness reruns the hybrid variant and compares the serialized answer
objects byte for byte. Determinism is reported as the number of identical
repeat runs out of the total number of questions.
