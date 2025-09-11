---
title: Akasha Overview
tags: overview, architecture, determinism
date: 2025-01-06
---

# Akasha Overview

Akasha is a local retrieval and knowledge server for question answering over a
small, trusted corpus of Markdown and plain-text files. It runs on Python 3.12
or newer and has no runtime dependencies outside the standard library.

The request path has five stages: load the corpus, split documents into
offset-exact chunks, build a BM25 index and a hashed dense index, fuse both
rankings with reciprocal rank fusion, then assemble an extractive answer from
the highest-scoring sentence spans. The MCP server exposes the same operations
as the CLI: search, read, and answer.

Every stage is deterministic. Rankings, chunk ids, citation offsets, and
refusal decisions depend only on the corpus bytes and the query string. Akasha
makes no model calls and no network requests at query time, so the same index
and query always produce byte-identical JSON.

The project is deliberately narrow. It is not a general chat system, an agent
framework, or a vector database. It is a reproducible retrieval kernel with a
small protocol surface that another program can call.
