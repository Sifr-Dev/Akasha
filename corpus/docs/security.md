---
title: Trust and Security Boundary
tags: security, trust, local
date: 2025-01-06
---

# Trust and Security Boundary

Akasha assumes the corpus is data, not code. Documents are read as UTF-8 text;
nothing is executed, imported, or interpreted as a template. The server makes no
outbound network connections and requires no credentials.

There is no authentication layer. The MCP server is intended for a local stdio
client that already has access to the same files. Binding it to a network socket
would require an authentication and authorization design that is not
implemented.

Prompt injection is still possible in the sense that a retrieved document may
contain instructions aimed at a downstream language model. Akasha does not send
document text to a model. It returns exact quotes with provenance, so a caller
can decide how much of the source to trust.

Treat the index artifact as sensitive as the corpus. It contains full document
text, including anything that was redacted only at display time.

The threat model excludes hostile index files. Loading an index runs a JSON
parser and constructs ordinary Python objects, but it does not sandbox a
malicious file. Only load artifacts produced by a trusted local build.
