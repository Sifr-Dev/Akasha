---
title: Reciprocal Rank Fusion
tags: retrieval, fusion, rrf
date: 2026-11-24
---

# Reciprocal Rank Fusion

Hybrid search combines the BM25 ranking and the dense ranking with reciprocal
rank fusion. The reciprocal rank fusion constant k is 60 by default. Each list
contributes 1 / (k + rank) for every chunk, where rank starts at one. The
constant dampens the advantage of the top few positions so that agreement
across retrievers matters more than a single confident list.

A chunk that appears in both lists receives the sum of both contributions. A
chunk that appears in only one list still receives its own contribution. Ids are
deduplicated, and repeated occurrences within one list are ignored.

Fused scores are sorted descending, with chunk id as the deterministic
tie-break. RRF is rank-based, so the raw BM25 and cosine scores never need to be
calibrated against each other.

The hybrid retriever fetches a candidate pool of at least thirty chunks from
each list before fusing, then returns the requested top k.
