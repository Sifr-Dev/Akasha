---
title: Query Planning and Limits
tags: query, planner, limits
date: 2025-01-06
---

# Query Planning and Limits

The query planner receives a metric selector, a label matcher set, and a time
range. It uses the time index to discard segments outside the range, then the
label index to discard segments whose series cannot match the selector. Only the
remaining segments are opened.

The default maximum query range is seven days. A request that asks for a wider
range is rejected with a 400 response unless the caller sets the explicit
long-range flag. The flag exists for exports, and the planner schedules those
queries at a lower priority so that they do not delay interactive traffic.

A single query may return at most 200 series. When the selector matches more
series, the planner returns the first 200 in deterministic order and sets a
truncated flag in the response. The order is by series fingerprint, not by
arrival time, so a repeated query returns the same subset.

The query timeout is 30 seconds of wall-clock time. The timeout covers planning,
segment reads, and aggregation. A query that times out returns a 504 response
with the number of segments already scanned, which helps an operator decide
whether to narrow the selector or raise the timeout for a specific caller.

Aggregation happens after the planner has read the selected samples. The planner
does not push a rate or an average into the segment reader, because a rate needs
neighbouring samples and the segment boundary is not a meaningful window edge.
Counters are converted to rates only at the final step.
