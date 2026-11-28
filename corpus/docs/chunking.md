---
title: Chunking and Stable Identifiers
tags: chunking, offsets, indexing
date: 2026-11-21
---

# Chunking and Stable Identifiers

The default chunk window is 640 characters with an overlap of 120 characters.
Both values are configurable with `--window` and `--overlap` when the index is
built. A chunk is never wider than the configured window.

Before cutting a chunk, the chunker looks backwards from the window limit for a
paragraph break, then a newline, then a space. This keeps most chunks aligned to
word boundaries. The realized overlap can be smaller than the configured value
because the next chunk is advanced to the next whitespace boundary.

Document ids are derived from the corpus-relative source path. A chunk id has
the form `<doc_id>:<ordinal>:<start>-<end>`, where start and end are character
offsets into the document body. Because the id contains the offsets, rebuilding
the index from the same bytes always produces the same ids.

Front matter is removed before chunking. Character offsets and citation ranges
therefore refer to the body text returned by `akasha_read`, not to the original
file that includes the front-matter block.

Overlapping chunks are intentional. A sentence that sits on a boundary appears
in both neighbours, so retrieval can recover it from either side. Citation
ranges are still absolute, which is why the same quote has one offset no matter
which overlapping chunk supplied it.
