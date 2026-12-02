---
title: Hashed Dense Retrieval
tags: retrieval, dense, embeddings
date: 2026-11-23
---

# Hashed Dense Retrieval

The dense retriever is a deterministic feature-hashing projection, not a neural
network. The dense retriever uses signed hashing into 2048 dimensions by
default. Each feature is hashed with BLAKE2b; the low bits choose a bucket and
the high bit chooses the sign.

Three feature families are mixed. Word unigrams receive weight 1.0, adjacent
word bigrams receive weight 0.5, and character 3-grams, 4-grams, and 5-grams of
each token receive weight 0.35. After accumulation, every vector is L2
normalized so the dot product equals cosine similarity.

The dense index stores an inverted map from bucket to chunk weight. A query is
embedded the same way and scored by summing the products of matching buckets.
Because hashing collapses different features into the same bucket, collisions
add noise.

The dense retriever captures subword overlap and near-duplicate phrasing, but it
does not understand synonyms or entailment. No pretrained weights, API keys, or
network access are required.
