# Seeds of generic-api-collection-routes (secondary; never deleted or groomed)

The EPIC (`proposal.md`) is the shaped truth. This file keeps what it was shaped from: the GitHub
issues of meaningfy-ws/rdf-persistence, copied verbatim (body and comments) from the export the
lead made on 2026-11-28 (`temp/issues/<n>.md` of the main checkout). In scope: #494, #486, #488,
#487. Decided here: #497 (out, DEC-10). Named by the lead as out: #493, #489 (kept for their
triggers).

Consumer need: Mapping Workbench 2, change `v2-03-collection-management` (its `design.md` P-5,
P-6, P-11, RISK-1, RISK-4, *Toolkit findings*; its `proposal.md` DEC-5, DEC-6, no-go "No delete
with members"), read on 2026-11-28.

---

# #494 Type the defaulted paging slots and AggregateHead's IRI as required
Found in the review of `collection-members-route` (PR #490, design.md D-10).

`list_request` always answers a `ListRequest` whose `limit` and `offset` hold their defaults (50 and
0), but the generated model types them `int | None`; `AggregateHead.head_iri` is likewise optional
and `head_types` is `list[str]` while `Documents.family` holds `URIRef`s. Callers work around it:

- `rdf_persistence/api/entrypoints/router.py` `member_query`: `cast(int, request.limit)`,
  `cast(int, request.offset)`;
- `TenantApi.listing`: `assert request.limit is not None` for the same reason;
- `DocumentApi.members`: `cast(str, member.head_iri)`, `member.head_types or []`, and a
  `URIRef(t)` conversion before comparing with `Documents.family`.

Proposal: in the technical schemas, make a slot that always carries a value required (or give
`list_request` a typed paging result), make `head_iri` required on `AggregateHead`, and give
`Documents` one way to ask whether stored types belong to a class (`serves(cls, types)`), so the
casts and conversions go. Also worth folding in (same review, under the floor): one paging-only
parse shared by `TenantApi.listing` and `member_query`.



---

# #486 Generic API: serve an aggregate's referrers before a delete
## What happens
`Collaboration.referrers(...)` (#78) answers, in Python, which aggregates refer to a given one and by which slot, but no generic HTTP route serves it. A client of the generic API learns the referrers only after the fact, from a delete refused with 409 `in-use` (`readable_referrers`, `router.py`).

## Reproduction
1. A schema with a `ReferenceCollection` class `C` and an aggregate class `P` with a slot referring to `C`.
2. Through the generic routes: create `c1`, then `p1` referring to `c1`.
3. Look for a route that answers `p1` (and the slot) for `c1` before any delete.

Expected: a generic read, e.g. `GET /{tenant}/{rp_path}/{id}/referrers`, answering the referrers the caller may read (class, IRI, label, slot) and a hidden count, under the aggregate's read permission.
Actual: none; the only signal is the 409 on a delete attempt.

## Why it matters
Consumer: Mapping Workbench 2, change `v2-03-collection-management` (design.md P-6, RISK-4). Before deleting a collection, the screen must warn what holds it (parent collections, mapping packages, validation runs) and refuse when a critical one does. Without this route MWB2 lists the referrer types by hand and queries each listing; a referrer type added to the model later is missed until the toolkit's 409 catches it.

## Suggested fix
Serve `referrers` on the generic routes of every aggregate class, with the same visibility rules as the 409 body and the listings' paging. A test on the reproduction above, including a referrer the caller may not read.



---

# #488 Generic API: delete a reference collection with its members (cascade)
## What happens
`Collaboration.delete_cascade(collection, if_version)` deletes a reference collection together with its members (refusing the whole cascade with `InUse` when an outside aggregate refers to a member), but only from Python. The generic `DELETE` on a collection keeps its members, and no route asks for the cascade.

## Reproduction
1. A schema with a `ReferenceCollection` class `C` (member class `R`); create `r1`, `r2` and `c1` naming both, through the generic routes.
2. Look for a route that deletes `c1` with `r1` and `r2`.

Expected: e.g. `DELETE /{tenant}/{rp_path}/{id}?cascade=members` with `If-Match`, answering 204, or 409 `in-use` naming the readable referrers as `delete_cascade` does.
Actual: none; a client would delete each member itself, without the all-or-nothing guard.

## Why it matters
Consumer: Mapping Workbench 2, change `v2-03-collection-management`; use case UC-215 extension *a ("delete the collection with its members"). Out of the EPIC's scope until this route exists; plain delete and "remove from holders" ship meanwhile.

## Suggested fix
Expose `delete_cascade` on the generic `DELETE` of every `ReferenceCollection` class behind an explicit query flag, under the collection's delete permission and each member's. Tests: cascade succeeds; a member referred to from outside refuses the whole cascade.



---

# #487 Generic API: write several aggregates in one transaction (all or nothing)
## What happens
Several aggregates of one tenant can be committed atomically in Python (#83: one unit of work, each guarded by its version token), but the generic HTTP API writes one aggregate per request. A client that must change two aggregates together has no all-or-nothing write.

## Reproduction
1. A schema with a `ReferenceCollection` class `C`; create collections `a` (naming `r1`) and `b` through the generic routes.
2. Move `r1` from `a` to `b`: a `PUT` on `b` adding `r1`, then a `PUT` on `a` removing it.
3. Make the second request fail (version conflict, network).

Expected: a generic write that applies both changes or neither, e.g. `POST /{tenant}/transactions` with a list of `PUT`/`POST`/`DELETE` operations, each with its `If-Match` version.
Actual: the first write stays; `r1` is left in both collections.

## Why it matters
Consumer: Mapping Workbench 2, change `v2-03-collection-management` (design.md RISK-1). Moving files between collections (the default drag-and-drop operation) and "remove from holders" before a delete each change several collections. MWB2 orders the writes (add before remove) so a failure leaves an item in both collections, never in neither, and tells the user; an atomic route would remove that state.

## Suggested fix
A generic batch write over the existing aggregate routes, executed in one unit of work under each operation's permission and version token, answering per-operation results or one refusal. Tests: all succeed; one version conflict rolls back all.



---

# #497 Type the items of a members page in the OpenAPI document
Follow-up named by the EPIC of `collection-members-route` (#419, PR #490): rabbit-hole "Typing the
items in the OpenAPI document", RISK-5, accepted with Q-5 on 2026-11-28.

`GET …/{rp_path}/{id}/members` declares one item schema for every collection class: an object
with `id`. A client of the generated TypeScript gets `{ id: string } & Record<…>` items and narrows
them itself.

Proposal (Q-5 option B): where the collection class fixes its member class (`equals_string`), the
page's items reference that class's schema; otherwise, or for a deep read of a collection of
collections (which mixes classes), keep the object with `id`, or a `oneOf` of the served classes
the walk can reach.

When: when a consumer needs typed members in its client.



---

# #493 Read the graphs of a members page in one query
Follow-up of `collection-members-route` (#419, PR #490), RISK-1, accepted on 2026-11-28.

`GET …/{rp_path}/{id}/members` reads each item of a page with its own `Session.get_graph`, one
after the other: a page costs 2 + `limit` store queries beyond the walk (one `heads` for the route
class, one `heads` for all members, then up to `limit` graph reads, 50 by default and 200 at most),
where a listing reads its page in one `session.page` query.

Proposal: a `Session` read of several graphs in one query (by IRI list), used by
`DocumentApi.members` for the page slice, so a page costs 3 queries plus the walk. If the walk itself
turns out slow for large trees, a cached walk or paging the walk by IRI are the next steps (design.md
of collection-members-route, RISK-1).

When: if a consumer measures members pages as slow; the consumer collections hold tens to hundreds
of members today. The how-to (`howto/reference-collections.adoc`, *The cost of a page*) states the
bound.



---

# #489 Collection membership rules: operators beyond equality (prefix, pattern, in)
## What happens
A reference collection's membership rule (#79) supports equalities only (`rule_equalities`, `reference_collections.py`): "slot equals value". A rule cannot match by prefix, pattern or set (e.g. a name that matches `can_*`).

## Reproduction
1. A `ReferenceCollection` class `C` whose members carry a `name` slot.
2. Store a rule for `c1` meaning "every member whose name starts with `can_`".

Expected: a rule operator beyond equality (at least prefix or pattern, ideally `in` a set), turned into the matching listing filter.
Actual: only equality can be stated.

## Why it matters
Consumer: Mapping Workbench 2, change `v2-03-collection-management`, stage 4 (rule-based collections, waits for #419); use case UC-215's pattern example `can_*`. The developer accepts equality-only for now and asks to extend later; this issue records the need, low priority.

## Suggested fix
Add rule operators (prefix, regex or glob, `in`) mirrored by listing filters, so a rule and a filter mean the same thing. Tests per operator on the reproduction above.


