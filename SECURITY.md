# Security Policy

## Reporting a vulnerability

Please report suspected vulnerabilities privately by email to
**Mohamedabdullahsalahi@gmail.com**. Do not open a public GitHub issue for a
suspected vulnerability, and do not attach corpus documents or index files
that contain sensitive text.

Include, where possible: the Akasha version or commit, the exact command or
MCP request, and the smallest corpus that reproduces the problem.

## Scope notes

Akasha is a local, stdio-only retrieval tool. It makes no model calls and no
network requests at query time, and there is no authentication layer. The MCP
server is intended for a local client that already has access to the same
files; it must not be exposed on a network socket without an authentication
and authorization design.

Treat the index artifact (`.akasha/index.json`) as sensitive as the corpus
itself: it contains full document text. Only load index files produced by a
trusted local build — loading an untrusted index is not sandboxed.

See [docs/security.md](docs/security.md) for the full trust and security
boundary.
