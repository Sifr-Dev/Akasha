---
title: Operations and CLI
tags: cli, operations, indexing
date: 2025-01-06
---

# Operations and CLI

The index is a single JSON artifact written atomically to `.akasha/index.json`
by default. It stores document bodies, chunk offsets, BM25 statistics, and dense
vectors. The index file is versioned with the schema name `akasha.index.v1`; an
unknown schema is rejected instead of being silently misinterpreted.

The five commands are `akasha index`, `akasha search`, `akasha ask`,
`akasha eval`, and `akasha mcp`. Every command accepts `--index` to select an
artifact. `search` and `ask` also accept `--mode`, `--source`, `--tag`, and date
filters. JSON output is available with `--json` for scripting.

Exit status is zero for success. A missing or invalid index exits with status
two. `akasha ask --fail-on-refusal` exits with status three when the answer is
refused, which makes refusal a first-class shell outcome.

Indexing is full rebuild, not incremental. Re-run `akasha index` after changing
the corpus. The artifact is reproducible: the same corpus and chunk settings
produce the same ids and vectors.

Filters compose with logical AND. The source filter accepts an exact relative
path or a shell glob. A tag filter requires every requested tag to be present.
Date filters are inclusive and exclude documents that have no date.
