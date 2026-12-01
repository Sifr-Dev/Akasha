---
title: Meridian Platform Overview
tags: overview, architecture
date: 2025-01-06
---

# Meridian Platform Overview

Meridian is a telemetry platform for operational metrics and traces. It ingests
time-series samples from collectors, stores them in immutable segments, and
answers range queries through a planner that reads only the segments a time
window requires.

The data path has five stages. Collectors batch local samples before upload. The
ingest gateway validates each batch, assigns it to a shard, and appends a
write-ahead record. The segment writer turns those records into immutable
segments. The query planner selects segments by time and label indexes. The
alert evaluator runs scheduled queries and routes state changes to notification
channels.

A shard is a logical partition of series owned by one storage node at a time. The
mapping from series to shard is deterministic, so a collector does not need a
directory service to find the right gateway. When a storage node is replaced,
its shards are reassigned and the new owner replays the write-ahead log before it
accepts queries.

Meridian is designed for a single region. Replication inside the region protects
against a disk or node failure, but there is no cross-region replication and no
active-active deployment mode. Operators that need a second region run an
independent installation and forward selected alerts outward.

The platform separates ingestion from query. A slow query cannot stall the
gateway because queries read sealed segments and never wait on the writer. A
burst of writes cannot starve queries for the same reason, although both paths
share the same disks and network.
