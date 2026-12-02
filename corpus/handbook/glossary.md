---
title: Meridian Glossary
tags: glossary, reference
date: 2026-09-01
---

# Meridian Glossary

**Segment**: An immutable file that holds samples for one shard and one time
range. A segment carries a time index and a label index, and it is never
modified after it is sealed.

**Shard**: A logical partition of series owned by one storage node at a time.
The series-to-shard mapping is deterministic and is reassigned when a node is
replaced.

**Collector**: A process that buffers samples locally and uploads them in
batches. A collector owns the retry and spill behaviour, not the gateway.

**Sealed segment**: A segment that no longer accepts writes. Queries read sealed
segments; the active segment is the only segment that can receive new samples.

**Cold tier**: The object storage tier for sealed segments older than the hot
retention window. A segment in the cold tier is still queryable but is not kept
on local SSD.

**Silence**: A temporary suppression of notifications that matches labels and
carries an expiry time. A silence does not change rule evaluation or the stored
query history.

**Canary**: The first stage of a release, where a small share of gateways runs
the new version while the rest of the fleet stays on the previous version.
