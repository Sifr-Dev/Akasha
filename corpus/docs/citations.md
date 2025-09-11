---
title: Citation Integrity
tags: citations, verification, provenance
date: 2025-01-06
---

# Citation Integrity

Every answer carries one or more citations. A citation contains the document id,
the chunk id, the source path, the title, the character start, the character
end, and the exact quote. Offsets are half-open: the quote is the substring from
start up to but not including end.

Before returning an answer, Akasha re-reads the cited range from the stored
document body and compares it with the quote. If the bytes differ, the answer is
replaced with a refusal whose reason is `citation_verification_failed`.

The cited range must also lie inside the cited chunk. A citation that points
outside its chunk is treated as a verification failure. Tests assert both
properties directly against the index rather than trusting the assembler.

Because quotes are exact and offsets are stable, a caller can highlight the
source text or hash the quote to build an audit trail. Citation ids are derived
from content, not from a database sequence.

A citation is not a confidence signal. It proves that the quoted text exists at
the stated location, not that the text answers the question. The support score
is the separate signal for answer adequacy, and it can fail while the citation
still verifies.
