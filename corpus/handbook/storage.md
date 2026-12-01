---
title: Segment Storage and Retention
tags: storage, segments, retention
date: 2025-01-06
---

# Segment Storage and Retention

A segment is an immutable file that holds samples for one shard and one time
range. Once a segment is sealed it is never modified. New samples go to the
active segment, and queries read sealed segments while the active segment is
still open.

The segment writer seals the active segment when it reaches a target size of 128
MiB or when it has been open for one hour, whichever comes first. Samples inside
a segment are compressed with zstd at level 3. The writer stores a time index and
a label index next to the sample blocks so that the planner can skip segments
without decompressing them.

Compaction merges segments smaller than 32 MiB within the same shard and adjacent
time ranges. It runs in the background and writes a replacement segment before
it deletes the inputs, so a crash during compaction leaves the original data
readable. Compaction never rewrites a segment that a query has pinned.

Retention has two tiers. Hot segments are retained for 30 days and remain on
local SSD. Cold segments are retained for 180 days and are copied to object
storage. A background job moves a sealed segment to the cold tier after the hot
window ends, and the local copy is removed only after the object store confirms
the upload.

Deleting a tenant removes the tenant's segment metadata first, which makes the
series invisible to queries immediately. The segment files themselves are
removed by the next compaction cycle, so physical deletion can lag the logical
deletion by up to one day.
