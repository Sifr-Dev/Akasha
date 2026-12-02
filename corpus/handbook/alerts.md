---
title: Alert Rules and Notifications
tags: alerts, rules, notifications
date: 2026-09-10
---

# Alert Rules and Notifications

An alert rule binds a query, a comparison, and a duration. The evaluator runs
every rule on a 60 second interval. A rule enters the pending state when its
query first satisfies the comparison, and it enters the firing state after the
condition has held for the configured duration.

Rules use three states: pending, firing, and resolved. A transition to resolved
requires the comparison to be false for one full evaluation interval. This
prevents a single missing sample from closing an incident while the underlying
condition is still present.

Notifications are deduplicated over a 15 minute window. If two evaluations of
the same rule produce the same label set, only the first notification is sent.
A second notification is sent when the label set changes, when the rule leaves
the firing state, or when the window expires with the rule still firing.

An operator can silence a rule by matching labels rather than by naming the
rule. The silence is stored with an expiry time and is checked at notification
time, not at evaluation time, so a silence applied during an incident takes
effect on the next evaluation without changing the query result history.

Notification channels are webhook, email, and pager. Each channel has its own
retry policy. A webhook that fails every retry is marked degraded and does not
block the evaluator, because one broken integration must not stop alerts for
every other team.
