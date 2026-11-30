# Seeds of toy-service-without-workarounds (secondary; never deleted or groomed)

Captured 2026-11-30 by the planner (a subagent; the owner was not reachable).

## The owner's brief

Change id `toy-service-without-workarounds`. Appetite SMALL to MEDIUM.

- #552: a generic HTTP route for a workflow transition (for example
  `POST .../{id}/transitions/{name}`) with the same access check, `If-Match` and problem types as
  the other generic writes.
- #553: `TokenSigner` (testkit) loads, and writes once, its signing key from a file, so a toy
  server and a client in another process share one key and the JWKS stays stable. Testkit only,
  never a production path.
- Then the toy-service tutorial (`docs/modules/ROOT/pages/tutorials/toy-service.adoc`) drops its two
  workarounds: its own transition route, and printing tokens from the server.
- Constraint: `generic-write-contract` stage 2 (branch `feat/generic-write-contract-stage-2`, not
  merged) edits the generic routes and adds per-class write transformers. Build this epic after it
  merges; decide whether a transition goes through the write transformers.

## Issue #552, as filed

> The generic router serves create, read, replace and delete, but no route moves an aggregate
> through its drawn workflow, so a service built from the toolkit writes its own transition route.
> The toy-service tutorial (#344) has to do exactly that. Expected: a generic route (for example
> `POST .../{id}/transitions/{name}`) that applies a workflow transition with the same access check,
> `If-Match` and problem types as the other writes, so a toy or a consumer needs no route of its
> own. Why the toolkit: workflows are drawn in the model (the `workflow` tag) and enforced by the
> toolkit; every service with a workflow would otherwise write the same route.

## Issue #553, as filed

> `TokenSigner` keeps its key in one process, so a live toy server must print tokens itself: a
> client in another process cannot sign one. The toy-service tutorial (#344) works around it that
> way. Expected: `TokenSigner` can load (and write once) its key from a file, so a toy server and a
> client script share one key and the JWKS the verifier reads stays stable across restarts. Testkit
> only; never a production path.

## Read for the shaping

`develop` at `6d5187e5` (v0.20.0): `AGENTS.md`, `openspec/config.yaml`, the archived
`member-reads-for-jobs` (format), `openspec/changes/generic-write-contract/{proposal,design}.md`,
`git diff origin/develop...feat/generic-write-contract-stage-2 --stat` (12 commits, 54 files:
`router.py` +9, `aggregates.py`, `documents.py`, `rp_api_entrypoints.yaml` +19, the OpenAPI and
served-TypeScript goldens), `openspec/specs/rp-workflow`, `rp-service-api`, `rp-testkit`,
`rdf_persistence/collaboration/services/{transitions,workflows}.py`,
`rdf_persistence/api/entrypoints/{router,auth,negotiation,problems}.py`,
`rdf_persistence/testkit/tokens.py`, `tests/toy_service.py`, the tutorial, `howto/workflow.adoc`,
`user-manual/test.adoc`, `reference/http-api.adoc`.
