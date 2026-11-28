# Seeds of collection-members-route (secondary; never deleted or groomed)

The EPIC (`proposal.md`) is the shaped truth. This file keeps what it was shaped from.

## Issue rdf-persistence#419 (open, filed 2026-11-26)

**Title:** Generic API: serve a reference collection's members, deep for a nesting one

> **What happens.** A nesting reference collection (`nests: true`, #198) can be read deeply in
> Python, `Collaboration.members(collection, deep=True)`, but no generic HTTP route serves its
> members, shallow or deep. A client of the generic API sees only `has_part` on the collection's
> `GET`: to list the resources of a collection and its sub-collections it must walk the
> sub-collections itself, repeating the toolkit's walk (cycle stop, PD-2 visibility,
> `hidden_count`).
>
> **Reproduction.** 1. A schema with a collection class `C` (`ReferenceCollection`, member class
> `R`). 2. Through the generic routes: create `c2` naming `r2`, then `c1` with `nests: true` naming
> `r1` and `c2`. 3. Look for a route that answers `r1` and `r2` for `c1`.
> Expected: a generic read of a collection's members, e.g.
> `GET /{tenant}/{rp_path}/{id}/members?deep=true`, answering the `MemberList` that
> `members(deep=True)` returns (members the caller may read, sorted, and `hidden_count`).
> Actual: none; `members()` is reachable from Python only.
>
> **Why it matters.** Consumer: Mapping Workbench 2, change `v2-03-collection-nesting`. MWB2 writes
> no collection routes and serves only the toolkit's generic ones. Its requirement "reading it
> deeply lists the files of both" cannot be met without MWB2 collection code or a client-side
> walk. MWB2 keeps that scenario as a strict xfail naming this issue.
>
> **Suggested fix.** Serve `members` on the generic routes of every `ReferenceCollection` class,
> with a `deep` query flag, under the collection's read permission, with the same `MemberList`
> shape and paging as the listings. A test on the reproduction above, including a cycle-free
> three-level nesting and a hidden member.

## The lead's dispatch (2026-11-28)

Change id `collection-members-route`, appetite expected MEDIUM. Builds on the archived
`2026-11-21-nested-collections`, `2026-11-14-collaboration-and-reference-collections` and
`2026-11-20-collection-has-part`. Decide: paging against `hidden_count` and the deep walk, plain
JSON or JSON-LD, whether non-nesting collections get the route. The generated OpenAPI and
TypeScript follow; the generator is in `rdf_persistence_generation/`; never edit generated files.
Overlap: `listing-curie-filter` (another planner) touches listing filters; this change plans no
filter on this route.

## What was read

Toolkit (branch `docs/plan-mwb-upstream-gaps`, v0.18.0):

- `AGENTS.md`; `openspec/specs/rp-reference-collections/spec.md` (whole);
  `openspec/specs/rp-service-api/spec.md` (requirements 1 to 5 and the list of the rest).
- `openspec/changes/archive/2026-11-21-nested-collections/` `proposal.md`, `design.md`, `tasks.md`
  (PD-2, PD-6: the deep walk, what is structure, how `hidden_count` counts).
- `openspec/changes/archive/2026-11-22-abstract-collection-member-class/proposal.md` (a member
  class may be abstract; members are of its descendants).
- `rdf_persistence/collaboration/services/reference_collections.py`: `members`, `_gather`,
  `_descend`, `_listed` (sorted readable IRIs, `hidden_count` of named members only).
- `rdf_persistence/api/entrypoints/router.py` (`DocumentApi.listing`, `TenantApi.listing` which
  refuses filters and sort, `add_aggregate_routes`), `openapi.py` (`AggregateOpenApi`,
  `_page_of`, `_PAGING`, `component_roots`, `TOOLKIT_BODIES`), `responses.py`
  (`page_response`), `auth.py` (`Gate.aggregate`), `kit.py` (`collaboration`, `readable_by`).
- `rdf_persistence/api/services/aggregates.py` `read` (404 when not of the route's class).
- `rdf_persistence/persistence/services/listing.py` (`list_request`, `PAGE`, `MAX_OFFSET`);
  generated `Page`, `ListRequest`, `AggregateHead`, `MemberList`.
- `rdf_persistence/model/technical/collaboration/rp_collaboration_services.yaml` (no import of
  the persistence services module today).
- `tests/fixtures/library/books.yaml` (`Shelf` at `shelves`, open member class;
  `BookCollection` at `book-collections`, member class fixed to `Book`).
- `docs/modules/ROOT/pages/howto/reference-collections.adoc` (*Deep reads*, *Limits*: "No paging
  yet", "a member deleted after the collection was saved ... is still listed by `members`").
- `tests/unit/api/test_listing_routes.py`, `test_openapi_served.py` (golden OpenAPI),
  `tests/feature/dependent_aggregates.feature` (the draft-then-copy precedent for features).

Consumer (MWB2, read only):

- `openspec/changes/v2-03-collection-nesting/` `proposal.md` DEC-5, `design.md` P-6 ("When #419
  ships with another shape, the step follows the route as shipped").
- `tests/feature/test_collections.py`: the strict xfail
  `test_reading_deeply_lists_the_files_of_both`; the step `reads_deeply` calls
  `GET …/{collections rp_path}/{id}/members?deep=true`; the step `lists_files` reads
  `response.json()["items"]` and each item's `id`. So the consumer already expects a listing-like
  page of documents, not the `member_iris` of a `MemberList`.
- `tests/feature/test_members.py`: MWB2's own `…/{project}/members` routes are project people, on
  the tenant path, not under an aggregate; no path clash with `…/{rp_path}/{id}/members`.

## Open questions (sent to the developer as one round; answered provisionally in `qa.md`)

See `qa.md`.
