---
title: Index Format and Reproducibility
tags: indexing, determinism, schema
date: 2025-01-06
---

# Index Format and Reproducibility

The index artifact is a JSON object with a schema field, the chunk configuration,
the document list, the chunk list, the BM25 statistics, and the dense vectors.
Documents are sorted by document id and chunks are sorted by chunk id, so the
serialized artifact has a stable key order.

Document bodies are stored verbatim after front matter is removed. The artifact
therefore supports reading and citation verification without touching the
original corpus directory. A content SHA-256 field records the body hash for
change detection.

The index does not store random seeds because no stage uses randomness. Signed
feature hashing uses BLAKE2b, whose output is fixed. BM25 accumulation iterates
sorted terms. Fusion iterates deterministic rank lists.

Reproducibility has a boundary: Python's JSON encoder and floating point
rounding are stable for the supported versions, but an artifact written by a
different implementation is not covered by the schema guarantee. Rebuild rather
than transplant an index between major versions.
