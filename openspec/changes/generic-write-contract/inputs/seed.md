# Seeds of generic-write-contract (secondary; never deleted or groomed)

The EPIC (`proposal.md`) is the shaped truth. This file keeps what it was shaped from: the GitHub
issues of meaningfy-ws/rdf-persistence, copied verbatim (body; neither had comments) from
`gh issue view` on 2026-11-29, and the lead's brief.

Consumer need: Mapping Workbench 2, changes `v2-05-target-and-fragments` (task 4.2) and
`v2-06-conceptual-mapping` (task 2.5), read-only on 2026-11-29: `frontend/src/adapters/api/collections.ts`
lines 28-29 and `tests/feature/test_collections.py` lines 212 and 237 strip `type` before a replace
("the discriminator is not a field").

Lead's brief (2026-11-29): shape both together so the contract changes once; check how the batch
route (`rp-transactions`, `write_all`) applies the same transformer and `type` rule; appetite MEDIUM.

---

# #538 Generic routes: a GET body does not round-trip to PUT (the 'type' field is refused)

## Summary

The generic item route's GET answers the aggregate with a `type` field (the class), and the generic PUT refuses a body that carries it, so a client cannot send back what it read: it must strip `type` itself.

## Context

MWB2's Web App does this in two adapters (`frontend/src/adapters/api/collections.ts` and, from change `v2-05-target-and-fragments` task 4.2, `frontend/src/adapters/api/fragments.ts`), on rdf-persistence v0.20.0. Each consumer stripping a toolkit field by hand is a small workaround of the toolkit's own contract.

## Expected

Either the PUT accepts (and checks or ignores) `type` when it names the route's class, or the OpenAPI marks `type` read-only so generated clients drop it, or the docs say clients must drop it.

## Acceptance

GIVEN an aggregate read with GET (body B, ETag E), WHEN B is sent unchanged with PUT and If-Match E, THEN the answer is 2xx (or the OpenAPI documents `type` as read-only).

## Why the toolkit

The generic routes and their schemas are the toolkit's; every consumer with an edit form meets this.

---

# #528 Consumer-derived slots on generic create/replace (write transformer), or a public API for consumer-owned writes

## Need

A consumer must fill a slot the client does not send, derived from referenced aggregates, on create and replace of one class. MWB2's case: a conceptual mapping's `label` (required by `Described`) is derived from its element's identifier and its fragment's property path (domain-model-v2 S9-20). Aggregate validators can only refuse a write, so the generic routes cannot fill it.

## What MWB2 does today

Its own `POST`/`PUT` routes on a separate path (`/projects/{t}/cm-editor/conceptual-mappings`), beside the generic ones. They compute the label, then call `kit.aggregates.create` / `kit.aggregates.replace` with `kit.documents.aggregates["conceptual-mappings"]`, and read the references with `kit.session(...).heads` + `kit.documents.served_class`. Validators, keys and `If-Match` still come from the toolkit.

## Gaps

1. No public way to replace or hook the generic create/replace of one class (`build_router` adds them for every aggregate; a same-path consumer route is shadowed), so the generic CM writes stay open and bypass the derivation.
2. `ServiceKit.aggregates`, `ServiceKit.documents` (`aggregates`, `served_class`) are not documented as public API for consumer-owned writes.

## Suggested

A per-class write transformer (`install_service(..., write_transformers={"ConceptualMapping": fn})`, async, may read through the session, may set derived slots, runs before the aggregate validators) — MWB2 would then drop its own routes. Failing that, document `kit.aggregates` / `kit.documents` as public.

Refs: MWB2 v2-06-conceptual-mapping task 2.5.
