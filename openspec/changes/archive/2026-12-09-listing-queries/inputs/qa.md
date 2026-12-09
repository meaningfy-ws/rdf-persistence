# Q&A record of listing-queries

Secondary, never groomed. The EPIC (`proposal.md`) is the shaped truth.

Seeds: the coordinator's proposal, approved by the owner on 2026-12-06 ("I agree with your
recommendations"): one small EPIC from #771, #879 and #881; #880, #489 and #497 to be decided in
or out. The issues are copied verbatim in [seeds.md](seeds.md).

Read before the questions (`develop` at 833c95d93): `persistence/services/listing.py`,
`listing_query.py`, `list_request.py`, `list_parameters.py`, `cursor.py`, `sparql_catalogue.py`,
`stored_triples.py`, `aggregate_reads.py` (`find`), `find_filters.py`,
`collaboration/services/reference_collections.py` (`members`, `_gather`, `_direct`),
`api/entrypoints/document_api.py` (`listing`), `reach_api.py` (`members`),
`api/services/summaries.py`, `schema/services/schema_structure.py` (`listable_slots`, `RESERVED`),
`model/rp_annotations.yaml` (`Tracked`), `rp-service-api` (listings, members, `id`, cursor,
reserved names), `rp-aggregate-store` (`find`), `typed-ts-client/tasks.md` (2b, task 2.6),
`split-the-api-kit/tasks.md` (stages 4, 5), `openspec/changes/README.md`.

## Round 1, 2026-12-06 (the owner)

## Q: A repeated equality filter: OR (as #879 asks) or keep today's AND with a new syntax?
- Asked because: today `authors=Herbert&authors=Joyce` lists the books with both authors
  (`tests/unit/api/test_listing_routes_read.py:108`); `Session.find(cls, slot=[a, b])` and stored
  collection rules rely on the same AND (`test_session_find.py` T-19).
- Answer: repeat = OR on HTTP listings, like `id` (50 distinct values); BREAKING for a client that
  relied on AND; `Session.find` lists and collection rules keep AND; contains filters unchanged.
- → DEC-1, DEC-2

## Q: How does a listing return `created` and `modified`?
- Asked because: both are stamped on the graph IRI at every commit, hidden from documents, and
  `fields` refuses a bookkeeping slot today.
- Answer: on request in summaries (`fields=created,modified`); full documents unchanged; sort by
  `created`, `-created`, `modified`, `-modified` on every listing.
- → DEC-3, DEC-4

## Q: Large collections behind `held_by` / `not_held_by`?
- Asked because: the service resolves the membership with the members route's walk and passes it
  to the query as IRIs, so the cost grows with the collection.
- Answer: accept, measure: no cap now; a RISK and an integration test that times about 1,000
  members; a cap or a pure SPARQL form is a follow-up if the measure is poor.
- → DEC-6, RISK-1

## Q: Order against B7 (`typed-ts-client`) stage 2b?
- Asked because: its task 2.6 (full listings paged by cursor) edits the same listing parameters,
  cursor fingerprint and listing route.
- Answer: after B7 2b (the planner had recommended beside it).
- → DEC-8

## Round 2, 2026-12-07 (the owner)

## Q: Q-5, the answer for a collection the caller cannot read under `held_by`?
- Asked because: #771 asked for 404 always; the members route answers 404 (unseen or missing)
  and 403 (seen, not readable).
- Answer: as the members route.
- → DEC-10

## Q: Scenario sign-off?
- Answer: signed off as written (the spec delta after gate run 2).

## In or out, decided by the planner with the coordinator's placement (owner's approval above)
- #880 (one search over several string slots): out; in `search` (B13) stage 2, now the deferred
  pool. A second text-search syntax on listings would compete with B13's.
- #489 (rule operators beyond equality): out; its trigger (the consumer asks) is not met, and no
  part of this EPIC needs it. DEC-1's any-of condition is a building block it can reuse.
- #497 (typed members-page items): out; placed in B7 stage 2b.
