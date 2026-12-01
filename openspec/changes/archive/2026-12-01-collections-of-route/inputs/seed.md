# Seeds of collections-of-route (secondary; never deleted or groomed)

Captured on 2026-12-01 from the brief of the planning session and issue #567.

## Issue #567 (open, author: the owner)

*Generic API: serve the collections that hold an aggregate, by name or by rule (collections_of).*

**Need.** A consumer that shows, for one aggregate, the reference collections that hold it by name
or by rule has no route for it. `ReferenceCollections.collections_of(iri)` answers exactly this in
the services layer (v0.20.0, `collaboration/services/reference_collections.py`), but the generic
API does not serve it: `…/{id}/referrers` lists the aggregates that point at the resource (names
only, no rule members), and `…/{id}/members` answers per collection.

**How the first consumer meets it today (no workaround; a limit).**

- Its collections workspace reads `…/{collection}/members?deep=false` once per collection that has
  a membership rule and subtracts the collection's `has_part`, to mark the members it holds "by
  rule" (one read per ruled collection on each page load).
- Its resources page has a "collections" column, read with one listing per kind. It can show only
  the collections that **name** a resource; it cannot show those whose rule holds it without one
  members read per ruled collection of the kind.

**Ask.** Serve `collections_of` over HTTP, e.g. `GET …/{aggregate_id}/collections` (the IRIs of
the collections that hold the aggregate by name or by rule, readable by the caller, with
`hidden_count`, paged like `members`). A "by rule" mark (named vs ruled) per member in `members`
would also serve the workspace with the same number of reads.

Not blocking: the first consumer shipped its collection management on v0.20.0 as described above.

## The brief (the owner, through the lead)

- Plan ONE epic, change id `collections-of-route`, planning only.
- Decisions to settle, each with context, options and one recommendation, the plan defaulting to
  it: route path and which aggregates get it; response shape (typed generated page or generic);
  paging and sorting; access check and `hidden_count` semantics; whether the "by rule" mark on
  members is in scope now; cost (does `collections_of` read every ruled collection? bound it, say
  how it is measured); OpenAPI and TypeScript impact; any other decision found.
- Parallel work: `toy-service-without-workarounds` is being delivered now (adds `…/{id}/transitions`
  routes in `router.py`, `openapi.py` and the API schema, with `make generate`). Build this AFTER it
  merges; name the shared files and the rebase rule. `batch-class-reads` is planned on
  `aggregates.py` (`_plan`, `write_all`).
- Owner's rules: R-0005 (gate ≥ 8.8 accepted, no re-run to reach 9; below 8.8 fix and re-run
  once), R-0003 (say how success and failure are checked, test-first), R-0002 (risks from this
  task's own context), R-0012 (a todo per open issue in `tasks.md`), R-0014 (each decision with
  context, explicit options, one recommended with reason).
