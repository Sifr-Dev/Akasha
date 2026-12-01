---
title: Extractive Answer Assembly
tags: answers, support, refusal
date: 2025-01-06
---

# Extractive Answer Assembly

An answer is a verbatim span copied from a retrieved chunk. Akasha never
rewrites, summarizes, or generates prose. Candidate spans are sentences and list
items split on newlines and terminal punctuation, with offsets preserved.

Each candidate is scored by weighted coverage of the query's content terms,
coverage breadth, the retrieval rank of its chunk, and whether a query term
appears in its opening words. Query terms are weighted by corpus IDF, so matching
a rare term counts more than matching a common one. Stopwords are removed from
both the support calculation and the retrievers' token streams.

Support matching accepts a conservative prefix equivalence: a query stem and a
token stem match when the shorter stem is at least six characters and prefixes
the other. This absorbs derivational pairs that the Porter stemmer leaves apart,
such as `dimension` and `dimens`.

The support score is the IDF-weighted fraction of distinct query terms that
appear in the selected answer span, in the range zero to one. The default
support threshold is 0.5. An answer is returned only when support is at least
the threshold and the citation verifies against the source text.

If support is too low, Akasha refuses instead of guessing. Refusals have an
empty answer and a machine-readable reason. The CLI exits with status 3 when
`--fail-on-refusal` is set, which lets callers branch on refusal without parsing
text.

Answer selection prefers a single sentence. It appends the immediately following
sentence of the same chunk only when that sentence introduces a new query term
and the combined span stays under the length cap. The result is still one
contiguous, verbatim citation.
