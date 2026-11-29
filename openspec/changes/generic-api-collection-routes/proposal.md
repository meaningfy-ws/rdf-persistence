<!-- Parents: issues #494, #486, #488, #487 (inputs/seed.md); the decision on #497 (DEC-10).
     openspec/specs/rp-service-api ("One generic router serves every aggregate type", "Writes are
     versioned", "A delete refused while referenced is a problem of its own type", "A referrer says
     where to read it", "The router serves a collection's members");
     openspec/specs/rp-reverse-references; openspec/specs/rp-reference-collections (the cascade).
     Builds on: archive/2026-11-28-collection-members-route (route style, paging, D-10 which filed
     #494), the unit of work over several aggregates (#83, `Session.transaction`), `Collaboration.referrers`
     (#78) and `Collaboration.delete_cascade`.
     Serves (D-12): Mapping Workbench 2 change v2-03-collection-management — design.md P-6 and RISK-4
     (#486), RISK-1 and P-5 (#487), proposal no-go "No delete with members" and UC-215 *a (#488).
     Seeds: inputs/seed.md. Answers: inputs/qa.md (Q-1 to Q-16), decided by the lead for the
     developer on 2026-11-28 (owner away). -->

# EPIC: Referrers, cascade delete and batch writes on the generic routes

## Appetite

**MEDIUM**, two stages, one PR each. Stage 1: the typing clean-up the members route left (#494),
a read of an aggregate's referrers (#486) and a delete of a collection with its members (#488),
both over services that exist. Stage 2: one all-or-nothing write of several aggregates (#487) over
the session transaction that exists. Each stage adds one or two technical models, their OpenAPI
entries and one how-to section; no store, port or migration changes.

## Why

The toolkit answers, in Python, who refers to an aggregate (`Collaboration.referrers`), deletes a
collection with its members all or nothing (`Collaboration.delete_cascade`) and commits several
aggregates in one request (`Session.transaction`). A client of the generic HTTP API has none of
these. It learns about referrers only from a refused delete, deletes members one by one with no
guard, and moves an item between two collections with two writes that can leave it in both. The
first consumer needs all three for its collection workspace: it warns before a delete what holds a
collection, offers "delete with members", and moves items by drag and drop. Without them it lists
referrer types by hand and misses new ones, leaves the cascade out, and accepts a half-done move.
The typing clean-up comes first because the new routes reuse the head check and the paging parse
it cleans.

## Solution outline

1. **Typed paging and heads (#494).** In the technical schemas, `ListRequest.limit` and `offset`
   become required (they keep their defaults), and `AggregateHead`'s three slots become required;
   `Documents.serves(cls, types)` says whether stored types belong to a route's class; one
   paging-only parse serves the tenants listing, the members route and the referrers route. The
   casts, asserts and conversions callers wrote around the optional types go. No behaviour changes.
2. **Referrers (#486).** Every aggregate class gets `GET …/{rp_path}/{id}/referrers` under the same
   `read` permission as `GET …/{id}`. It answers a page of the referrers the caller may read (IRI,
   class, slot, and where to read each), with `total`, `limit`, `offset` and `hidden_count`, by the
   same visibility rule as the 409 `in-use` body. A client warns before a delete with one call per
   page, and a referrer type added to the model later shows up without client changes.
3. **Cascade delete (#488).** Every collection class that has the generic `DELETE` accepts
   `?cascade=members`: with `If-Match`, it deletes the collection and its direct members in one
   request (204), or nothing, refusing with 409 `in-use` naming the readable referrers, or 403 when
   the caller may not delete a member.
4. **Batch writes (#487).** `POST /{tenant_segment}/{t}/rp-transactions` takes a list of creates,
   replaces and deletes, each with its version where it needs one. It checks each operation as its
   own route would, writes them all in one transaction, and answers one result per operation, or
   one refusal (the problem the failing operation's route would answer, with the operation's index
   in a header) and nothing written.

Done means: a client can list what refers to an aggregate, delete a collection with its members,
and change several aggregates at once, all through the generic API, with the access, version and
visibility rules the toolkit already applies in Python.

## Key decisions

Every decision below was **decided by the lead for the developer on 2026-11-28 (owner away)**, with
the evidence named; each is to be revisited at sign-off.

- **DEC-1 One EPIC, two stages (Q-2).** Stage 1: #494, #486, #488; stage 2: #487. Evidence: stage 1
  reuses existing services and #494's clean-up; #487 is a new write path with its own risks
  (`inputs/qa.md` Q-2). Rejected: one stage (a large PR mixing reads with a new write path); two
  EPICs (the consumer need and the route conventions are one).
- **DEC-2 Required, not a new type (#494).** `limit` and `offset` of `ListRequest` become
  `required: true` with their `ifabsent` defaults; `head_iri`, `head_types` and `head_version` of
  `AggregateHead` become required. Head types keep `range: uri` (Python `str`): `Documents.serves`
  converts once, so no caller builds `URIRef`s. Evidence: a required slot with `ifabsent` is
  generated as `int = Field(default=…)` (as `max_roots` in `rp_persistence_settings.yaml`);
  `Session.heads` always sets all three slots (session.py `heads`). Rejected: a typed paging
  result class (a second model of the same thing); `URIRef` in generated models (needs a generator
  extension, out of the appetite).
- **DEC-3 One paging-only parse.** `page_request(params, refusal)` in `persistence/services/listing.py`
  takes `limit` and `offset` through `list_request` and refuses any filter, `absent` or `sort` with
  `BadQuery(refusal)`; the tenants listing, `member_query` and the referrers route call it, each
  with its own refusal text. Evidence: collection-members-route D-10 (L3 W2, L4+L5 W2) and #494.
- **DEC-4 The referrers route (Q-3, Q-4).** `GET …/{rp_path}/{id}/referrers` on every served
  aggregate class, service-written ones included, under `read` on the aggregate; `limit` and
  `offset` only; its items are the `Referrer` of the 409 `in-use` body (IRI, class, slot,
  `referrer_rp_path`, `referrer_id`). Evidence: #486; `referrer_naming.py`. Rejected: a label per
  referrer (the toolkit has no label slot; the item says where to read it); `class` and `slot`
  parameters (the consumer filters on the client).
- **DEC-5 Paging after visibility (Q-5).** The items are those `Collaboration.referrers` returns,
  in its order (IRI, then slot); `total` counts them over all pages; `hidden_count` is its own
  (unreadable referrer aggregates, each once); both the same on every page. A missing aggregate,
  or one not of the route's class, is 404. Evidence: collection-members-route DEC-3.
- **DEC-6 The cascade is a flag on DELETE (Q-6).** `DELETE …/{id}?cascade=members` on every class
  that mixes in `ReferenceCollection` and has the generic `DELETE`; it calls
  `Collaboration.delete_cascade` with the `If-Match` version; `cascade` with another value, given
  twice, or on another class is `400 bad-query`; a DELETE without `cascade` is unchanged. Evidence:
  #488; `collaboration.py` `delete_cascade`. Rejected: `DELETE …/{id}/members` (reads as "empty it").
- **DEC-7 A cascaded file's blob waits for the sweep.** A member of a stored-file class deleted by a
  cascade leaves its blob, which the live-tenant sweep removes (rp-tenancy, "Orphans inside a live
  tenant are removed"), as `delete_cascade` does in Python today. Evidence: `delete_cascade` uses
  `transaction.remove`, not `remove_with_files`. Rejected: deleting blobs after the commit (a new
  read of every member's file keys; a follow-up if a consumer measures the cost).
- **DEC-8 The batch route (Q-7, Q-9, Q-10, Q-11).** `POST /{tenant_segment}/{t}/rp-transactions`,
  under `read` on the tenant; JSON body `WriteBatch` (`operations`: method, `rp_path`, `id`,
  `if_match`, `body`); each operation checked as its own route checks it (permission, `If-Match`,
  body, class); one `Session.transaction`; 200 `WriteBatchResult` (per operation: status, IRI,
  `rp_path`, `id`, version); a refusal is the failing operation's own problem with an
  `Operation-Index` header, and nothing is written. Evidence: #487; session.py `transaction`.
  Rejected: `/transactions` (an `rp_path` may shadow it); an index in the problem body (a rule's
  problem is answered as built); answering documents.
- **DEC-9 Batch limits (Q-8, Q-12).** 1 to `max_roots` operations (413 above); the body within
  `max_body_bytes`; each aggregate at most once (422); only served, client-written classes (422);
  never the tenant root; plain JSON operation bodies.
- **DEC-10 #497 is out (Q-1).** Left open with its trigger. Evidence: the consumer reads only
  `items[].id` of a members page (v2-03-collection-management design.md P-11) and its stage 4 is
  conditional (its DEC-7).
- **DEC-11 #493 and #489 are out.** Left open with their triggers (a measured slow members page;
  rule operators, low priority for the consumer).
- **DEC-12 Unlink and delete stay two requests (gate run 1, gap 2).** Decided by the lead for the
  developer on 2026-11-29 (owner away); revisit at sign-off. A batch that drops a link to an
  aggregate of a refusing class and deletes that aggregate answers 409 `in-use`: the in-use guard
  reads stored data (`referrer_guards` excludes only removed graphs). "Remove from holders and
  delete" is the batch of unlinks, then the plain DELETE; if the DELETE fails, the item is held by
  no one and still exists, a safe state the client retries. Evidence: `session.py`
  `referrer_guards`; the consumer's refusing collection class. Rejected here: making the in-use
  guard see the batch's pending writes (a no-go with its trigger, for a follow-up issue).
- **DEC-13 A cascade over service-written members is refused (gate run 1, gap 5).** Decided by the
  lead for the developer on 2026-11-29 (owner away); revisit at sign-off. A `?cascade=members`
  whose members include an aggregate of a service-written class (`rp_writes: service` or a stored
  file) answers `400 bad-query` naming the class, before anything is deleted: no generic route
  deletes such a class, and the batch refuses it too (DEC-9). Rejected: accepting it as DEC-7 does
  for blobs.

## Rabbit-holes

- **Write guards across operations.** Two `PUT`s may pass a guard each that should refuse them
  together (a cycle). The guards see the transaction's collected changes (`GuardContext.collected`);
  the PLAN proves it with a test, and does not build a second guard layer.
- **Mapping a commit refusal to an operation.** A `Conflict` names IRIs, not operations; the PLAN
  maps the first operation whose IRI it names and leaves the header out when none matches.
- **Reusing the single routes' code.** The batch must check what the single routes check without
  copying their handlers: the PLAN splits the checks the batch needs out of `Aggregates`, it does
  not call the HTTP handlers.
- **Order of work.** The consumer lifts its workarounds in its own change after the release (D-12),
  not here.

## No-gos

- No label on a referrer, and no `class` or `slot` narrowing on the referrers route.
- No deep cascade (a member that is a collection is deleted, its own members stay, as
  `delete_cascade` says), no cascade on the tenant root, no cascade inside a batch.
- No batch on the tenant root, no JSON-LD operation bodies, no documents in the batch answer, no
  reads inside a batch, no batch across tenants.
- No change to `Collaboration.referrers`, `delete_cascade`, `Session.transaction` or the walk.
- No in-use guard that sees a batch's pending writes (DEC-12). Trigger: a consumer needs
  remove-and-delete atomically; then a follow-up issue.
- No operation in a batch that names the IRI another operation of the same batch creates (it is
  minted while the batch is written).
- #497 (typed member items), #493 (one query per members page), #489 (rule operators): out.
- No consumer terms in the toolkit, its tests or its docs.

---

## What Changes

- `rp_persistence_services.yaml`: `ListRequest.limit`/`offset` and `AggregateHead`'s slots required;
  a `PlannedWrite` and a `WriteMethod` enum (stage 2).
- `rp_api_entrypoints.yaml`: `ReferrerPage` (stage 1); `WriteOperation`, `WriteBatch`,
  `WriteResult`, `WriteBatchResult` (stage 2). `make generate` regenerates Python, components and
  the served TypeScript.
- `listing.py` `page_request`; `Documents.serves`; the casts, asserts and `URIRef` conversions go.
- The generic router: `GET …/{id}/referrers` on every aggregate class; `?cascade=members` on the
  DELETE of collection classes; `POST /{tenant_segment}/{t}/rp-transactions`.
- `Aggregates.write_all`: one transaction over planned writes.
- Problem handlers add `Operation-Index` when a batch operation failed.
- The OpenAPI document: the three routes, their parameters, bodies and answers.
- `rdf_persistence` exports `ReferrerPage`, `WriteBatch`, `WriteOperation`, `WriteBatchResult`,
  `WriteResult`.
- Docs: `howto/reverse-references.adoc` (referrers over HTTP), `howto/reference-collections.adoc`
  (cascade), `user-manual/serve.adoc` (routes, batch writes), `user-manual/store-and-read.adoc`
  (an xref), `reference/http-api.adoc` (routes, header, bodies).

## As delivered (P-0004)

| Part | Issue | State | PR |
|---|---|---|---|
| Typed paging and heads, `page_request`, `Documents.serves`, `_require_stored` | #494 | delivered as shaped | #513 |
| Referrers route, `ReferrerPage` | #486 | delivered as shaped | #513 |
| Cascade delete `?cascade=members` | #488 | delivered; also checks the route's class first (D-10) | #513 |
| Batch write `rp-transactions`, `Aggregates.write_all`, `Operation-Index` | #487 | delivered as shaped | #520 |

Beyond What Changes: the model-shape check (`testkit/model_shape.py`) counts a field that refuses
`None` as required and a default-factory field as not (D-5, D-11); `WriteMethod`'s values join the
`standard_naming` exclusions in `rdf_persistence_generation/lint.yaml` (D-13); `_Planned` is listed
as a hand-written record in the model guard (D-17). Two cascade scenarios
were reworded for one-class shelves and re-signed by the developer (D-8). Nothing the shape promised
was left out. The review floor of both stages (design.md, *Stage 1 challenge*, *Stage 2
challenge*) and DEC-12's trigger are in follow-up issues #516 and #515. The spec deltas are true of the code.

## Capabilities

### New Capabilities

### Modified Capabilities

- `rp-service-api`: the generic router serves an aggregate's referrers, deletes a collection with
  its members on request, and writes several aggregates in one transaction. #494 changes no
  behaviour (no requirement for it).

## Impact

Generic router, OpenAPI builder and problem handlers (`rdf_persistence/api/entrypoints/`),
`Aggregates` and `Documents` (`api/services/`), `listing.py`, two technical schemas and their
generated artefacts, the public surface, the toy service's OpenAPI and TypeScript goldens, the
how-to and reference pages. No store, port, migration or session change. Consumer:
v2-03-collection-management can drop its hand-listed referrer types (RISK-4), offer "delete with
members" and make moves atomic after the releases that carry each stage.
