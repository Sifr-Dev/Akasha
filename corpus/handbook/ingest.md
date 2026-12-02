---
title: Collector Batching and Ingest Gateway
tags: ingest, batching, retries
date: 2026-09-04
---

# Collector Batching and Ingest Gateway

A collector flushes its local buffer when either trigger fires: five seconds have
passed since the first buffered sample, or the buffer holds 512 spans. The two
triggers are independent, so a quiet service still delivers a small batch every
five seconds and a busy service is not allowed to grow a batch without bound.

Uploads are compressed with zstd. The ingest gateway accepts zstd and uncompressed
bodies, but it rejects any other content encoding with a 415 response. A request
body larger than 4 MiB is rejected with a 413 response before the gateway reads
the labels, which keeps a malformed batch from consuming parser memory.

A failed upload is retried four times. The first retry waits 250 milliseconds,
and each later retry doubles the delay up to a ceiling of eight seconds. The
collector adds random jitter to every delay so that a gateway restart does not
produce a synchronized retry storm from every collector in the fleet.

When the gateway is saturated it returns 429 with a Retry-After header. The
collector honours that header instead of its own backoff schedule. Samples that
exceed the retry budget are written to a local spill file, and the collector
replays the spill file after the next successful batch.

The gateway validates the tenant, the metric name, and the timestamp before it
acknowledges a batch. A sample with a timestamp more than one hour in the future
is rejected. A sample older than the retention window is accepted and then
discarded by the segment writer, because rejecting old data would force every
collector to know the retention policy.
