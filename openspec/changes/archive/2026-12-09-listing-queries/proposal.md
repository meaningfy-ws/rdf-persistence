# EPIC: listing-queries

Need served (D-12): the first consumer's paged views. #771 (MWB2 `v2-03-resources-one-view`, task
3.1: the "Not in <collection>" filter, and task 3.5: search and sort inside a collection), #879
(MWB2 `v2-06-cm-review-states`: list tabs and a Status filter over several states), #881 (a
"created at" column and order, without a second clock in the consumer). Golden-thread parent:
`rp-service-api` "Listings are filtered and paged" (PD-15 of the listing).

## Appetite

MEDIUM, two stages, one PR each: (1) #879 and #881, the listing's conditions and its sort;
(2) #771, the membership filters. One new listing capability per concern, inside the existing
listing (request, plan, one query, one cursor); no new route.

## Why

A consumer that pages a listing cannot ask for "any of these states", "not in this collection" or
"newest first" as one paged, counted listing. It reads everything and cuts the page itself, or
drops the feature (MWB2 ships without "Not in <collection>" and shows one state per tab). Each gap
is generic: any model-driven application with workflows, collections and a list view meets it.

## Solution outline

- **Any of several values (#879).** On an HTTP listing, an equality parameter sent several times
  matches an aggregate holding any of the values, as `id` does, counted and paged as one listing.
- **Creation and modification times (#881).** Every listing sorts by `created`, `-created`,
  `modified` and `-modified`; a summary listing shows them when `fields` names them. The stamps
  the session already writes are read where they are, on the aggregate's graph.
- **Held by a collection (#771).** A listing takes `held_by=<collection>` and
  `not_held_by=<collection>`, with `deep=true` to count sub-collections. The service resolves the
  collection's members with the walk the members route uses (named, by rule, deep, access) and
  restricts the listing to them, or excludes them. Filters, sort, paging, `total`, summaries, the
  stream and the cursor work as on any listing; this also gives a collection's members a sort and
  filters.

## Key decisions

- **DEC-1** A repeated equality parameter ORs its values on HTTP listings, at most 50 distinct
  values per parameter, else `400 bad-query` — the owner's choice (Q&A round 1), consistent with
  `id`; rejected: keep AND and add a new syntax. **BREAKING**: `authors=Herbert&authors=Joyce`
  lists the books with either author, no longer only those with both.
- **DEC-2** `Session.find(cls, slot=[a, b])`, a rule's reader and stored collection rules keep AND
  — a stored rule must keep its meaning; the OR is built only from an HTTP query string. Contains
  (`~=`) and `absent` filters keep their meaning when repeated.
- **DEC-3** `created` and `modified` are sort keys of every listing and may be named in `fields`;
  they are the commit's stamps, read on the aggregate's graph, and are never filter keys —
  owner, round 1; rejected: adding them to every full-body item (it changes every document and
  the write-back path).
- **DEC-4** Full documents are unchanged: no stamp is added to a document read, a full-body item
  or a JSON-LD answer.
- **DEC-5** `held_by`, `not_held_by` and `deep` are reserved names of HTTP listings, like `id`,
  `fields` and `cursor`: `Session.find` still filters on a slot of that name. Each is given at
  most once; `deep` takes `true` or `false` and needs `held_by` or `not_held_by`. Both filters may
  be given together; `deep` then applies to both.
- **DEC-6** The membership is resolved by `Collaboration.members` (the members route's walk) and
  handed to the query as IRIs; no cap — owner, round 1 (accept and measure); rejected: a fixed
  cap, and compiling rules and the deep walk into SPARQL (LARGE).
- **DEC-7** A cursor of a listing with `held_by` or `not_held_by` is bound to the collection and
  `deep` as sent, not to the resolved members: a member added between two pages does not void
  the cursor.
- **DEC-8** Delivered after B7 (`typed-ts-client`) stage 2b has merged — owner, round 1; its task
  2.6 gives full listings a cursor, which this EPIC's filters then also carry.
- **DEC-9** #880, #489 and #497 stay out (reasons in `inputs/qa.md`).
- **DEC-10** A collection named by `held_by` or `not_held_by` that the caller can see nothing of,
  or that does not exist, answers 404, and one it may see but not read answers 403, as the members
  route — owner, round 2; rejected: 404 in both cases, as #771 asked (one more mapping, and a
  caller given 403 already knows the collection exists).

## Rabbit-holes

- Compiling a membership rule and the deep walk into the listing query: tempting, but rules live
  in `collaboration`, which the persistence listing may not import, and a deep walk crosses
  graphs. The IRI hand-over (DEC-6) is the bet; RISK-1 measures it.
- Generalising DEC-1 into a filter language (OR across slots, NOT, ranges): out; one slot, its
  values ORed.
- `created` as a range filter (`created>=…`): out; asked by nobody.
- Reading the stamps on the root: they are stamped on the graph IRI (`Tracked`), and must stay
  there (closed shapes ignore them, PD-7).

## No-gos

- No change to `Session.find`, the rule reader or collection rules (DEC-2).
- No stamp in full documents (DEC-4); no `creator` or `contributor` in listings.
- No new route, and no change to the members route, `collections_of` or the referrers route.
- No search across slots (#880), no rule operators (#489), no typed member items (#497).
- No cap on a collection's size (DEC-6), unless RISK-1's measure fails and the owner asks.

---

## What Changes

- **BREAKING** HTTP listings: a repeated equality parameter ORs its values (DEC-1), bounded at 50
  distinct values.
- Every listing: sort keys `created`, `-created`, `modified`, `-modified`; summary listings:
  `fields` accepts `created` and `modified`.
- Every listing: `held_by`, `not_held_by`, `deep` (reserved names), resolved through
  `Collaboration.members`.
- The OpenAPI document: equality parameters as repeatable, the stamp sort keys and summary
  fields, the three membership parameters on every listing of a schema with collections.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: three ADDED requirements (any of several values, the stamps, held by a
  collection); MODIFIED "A listing answers summaries on request" and "Reserved listing parameters
  bind HTTP listings only".

## Impact

- `persistence/services`: `list_request.py`, `listing.py`, `listing_query.py`,
  `sparql_catalogue.py`, `cursor.py`, `list_parameters.py`; the technical schema
  `rp_persistence_services.yaml` (`make generate`).
- `api`: `document_api.py` (`listing`), `summaries.py`, `documents.py` / `document_render.py`
  (summary predicates), the listing OpenAPI parts.
- The generated TypeScript and the OpenAPI goldens change (new parameters, repeatable equality).
- The first consumer: drops its AND-of-repeats if any (DEC-1 migration note), and gains the three
  filters on the release after stage 2.

As delivered: stage 1 in #962 (#879, #881), stage 2 in the stage 2 PR (#771). Stage 2 also added
`api/entrypoints/listing_membership.py` (`held_plan`, D-3; `document_api.py` was at its size
bound) and moved the hop loop to `persistence/services/any_of_patterns.py` (`nested_hops`, D-8).
Not delivered, by the owner's choice (2026-12-07): a cap on a listing's resolved members, follow-up
#963.
