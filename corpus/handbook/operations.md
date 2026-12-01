---
title: Deployment and Operations
tags: operations, deployment, health
date: 2025-01-06
---

# Deployment and Operations

Meridian ships as a single binary with three roles selected at start time:
gateway, store, and control. A development installation can run all three roles
in one process. A production installation runs them separately and places the
gateway behind a load balancer.

Two health endpoints are exposed: `/healthz` for process liveness and `/readyz`
for traffic readiness. The `/healthz` endpoint returns 200 as soon as the HTTP
server is listening. The `/readyz` endpoint reports whether the process can
serve traffic, which for a store means that the write-ahead log has been
replayed and for a gateway means that at least one store connection is healthy.

A release rolls out in a canary stage to 10 percent of gateways for 15 minutes
before the remaining gateways are updated. The rollout pauses automatically if
the error rate of the canary exceeds the error rate of the stable fleet by more
than one percentage point. An operator can also pause or roll back manually
without rebuilding the cluster.

Configuration is loaded from a file and then from environment variables, with
the environment taking precedence. The process validates the merged
configuration before it opens a listening socket. An invalid retention tier, an
unknown role, or a missing store address stops the process with a non-zero exit
status rather than starting in a partially configured state.

Metrics about Meridian itself are written to a local endpoint on port 9090. That
endpoint is separate from the tenant query API and is never exposed through the
public load balancer. It reports queue depth, segment write latency, compaction
lag, and the number of rejected requests by status code.
