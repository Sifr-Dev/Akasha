---
title: Authentication and Token Rotation
tags: auth, tokens, security
date: 2025-01-06
---

# Authentication and Token Rotation

Every request carries a bearer token. A token belongs to a tenant and carries one
of three scopes: read, write, and admin. A token with the read scope can run
queries and read rule definitions, a token with the write scope can also modify
rules, and a token with the admin scope can manage tenants and tokens.

The default token lifetime is 90 days. The control plane records the issue time
and refuses a token after it expires, even if the token has not been revoked.
Revocation is immediate: the gateway checks a short-lived revocation cache whose
entries expire after five seconds.

Clients must rotate a token before it reaches 80 percent of its lifetime. The
issuer exposes the remaining lifetime in the token metadata response, and the
CLI prints a warning once the threshold is crossed. Rotation issues a replacement
token and schedules the old token for revocation after a grace period of one
hour, which gives long-running collectors time to pick up the new secret.

Tokens are stored as SHA-256 hashes. The plaintext token is returned once, at
issue time, and cannot be retrieved later. Logs redact the Authorization header
before the request is written, and the gateway refuses to start if it detects a
plaintext token in its configuration file.

Collectors that run outside the trusted network also present a client
certificate. The gateway validates the certificate chain and the token together,
so a stolen token without the matching private key cannot be replayed from an
untrusted host.
