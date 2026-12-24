<!-- Parents: openspec/specs/rp-service-api (listings, referrers, the delete), rp-catalogue (the
     stream), rp-reference-collections (members), rp-reverse-references (referrers).
     Seeds: inputs/seed.md. Questions and answers: inputs/qa.md. -->

# EPIC: Listing queries inside their budgets

> Shaped 2026-12-22 from the findings of the archived `performance-assessment` and issues #963,
> #971 and #252. The owner answered two question rounds (`inputs/qa.md`); A-1 to A-3 there are the
> lead's assumptions, open to overrule.

**Golden-thread parent:** `rp-service-api`, `rp-catalogue`, `rp-reference-collections` and
`rp-reverse-references`. No contract changes: the same requests give the same answers, sooner.

**Starts after:** none

**Kind:** development

## Why

The assessment measured four read paths that slow down as the data grows. Two are over an existing
budget, and one is past it since a correctness fix:

- **A listing filtered by a collection (#963).** A page of 50 with `not_held_by` takes 4,596 ms and
  with `held_by` 1,663 ms when the collection holds 10,000 members, against a page budget of
  300 ms. The server resolves every member the caller may read, in Python, and writes the whole
  list into the query on every page. The excluded listing grows faster than the collection.
- **The stream of all summaries (#971).** 1,880 ms for 1,226 items against 1,045 ms. The first bad
  commit is `25291d760`, which made a keyset page count roots and not graphs: a correct answer
  that costs more.
- **The first referrers page (#252).** 1,407 ms at 10,000 books: the route reads and judges every
  referrer on every page. It has no budget.
- **A refused cascade (#252).** 10,657 ms at 499 authors: the diagnosis reads all rows of every
  referenced root, where only the first needs rows. It has no budget.

The owner's order of 2026-12-09 puts optimisations after the assessment. The assessment is
archived, so this is the next step.

## Appetite

**LARGE** (4 stages; MEDIUM until the re-shape of 2026-12-22, when the owner asked that rules and
`deep` be joined too). One capability, the cost of the read queries behind listings, changes in
four places. The largest part moves the membership filter and its access check from Python into
the query (DEC-2), in two stages. Neighbours are touched lightly: the perf lane gains budgets, the docs name
none. No route, payload or model changes.

## Solution outline

Each stage ends with the same profile runs the assessment used, before and after, so every fix
shows its figure moved.

1. **The membership filter in the query (#963).** A listing with `held_by` or `not_held_by` joins
   the collection's members inside its SPARQL query. No member list is resolved in Python or
   written into the query text. A collection of any size keeps working, and no new refusal is
   added.
2. **Referrers and the refused cascade (#252).** The referrers route builds the items of
   the page it answers only; it still reads and judges every referrer, because the counts are
   the whole answer's (DEC-3). The diagnosis of a refused cascade reads rows for the first
   referenced root and asks one question for all the rest.
3. **The stream (#971).** The keyset page query of `25291d760` is made cheaper while it keeps
   counting roots. If the correct answer provably costs more, the budget is re-baselined on the
   record (DEC-4).
4. **Rules and `deep` in the query (#963).** After stage 1: a collection's membership rule is
   joined in the query too, and a `deep` request walks only the collections in Python, joining
   the members of each.

**Success measure.** Inputs: the profile runs `tests/perf/store/test_profile_listing.py`,
`test_profile_referrers.py` and the stream test of `test_catalogue_budgets.py`, three runs each,
on Fuseki with the fixtures of the assessment. Baseline: the figures of `inputs/seed.md`.

| Path | Size | Target |
|---|---|---|
| `held_by` and `not_held_by` page of 50 | 10,000 held | median at or under 300 ms, and not superlinear from 1,000 by the assessment's rule |
| first referrers page | 10,000 books | median at or under 300 ms |
| refused cascade | 499 authors | the after range lies wholly below the before range; the after figure with headroom becomes its budget |
| stream of all summaries | 1,226 | median at or under 1,045 ms, or a recorded re-baseline (DEC-4) |

Not allowed as a way to reach a target: a cap or a new refusal, a cache, an index or a new service
component, a smaller fixture, a raised or deleted budget (outside DEC-4), or a revert of
`25291d760`.

**Demo.** The owner reads one table in `evidence/figures.md`: before and after per path, with the
ranges, taken on a quiet machine (DEC-6), and can run any row with
`uv run pytest tests/perf/store/<file> -m perf -s -p no:randomly`.

## Key decisions

- **DEC-1** This EPIC holds the listing-query costs only: #963, #971 and the referrers page and
  refused cascade of #252. Because: the owner cut the fixes into three EPICs that do not wait on
  each other. So: the stream faults of #125 go to `event-stream-faults` and the write path of
  #1052 to `write-path-cost`, both seeds on the roadmap.
- **DEC-2** The membership filter runs inside the query. Because: the owner chose it so that large
  collections keep working. So: the builder joins the members in SPARQL and decides a member's
  readability there, from the same visible graphs the listing uses (A-1); `held_plan` no longer
  returns a member list. Not: the cap of #963 with a 400 problem, which is smaller but refuses a
  large collection. If A-1 does not hold, the PLAN stops and returns to the owner; it does not
  fall back to the cap.
- **DEC-3** Every answer stays the same. Because: these are cost fixes. So: for each changed query
  a test compares the old and the new answer on fixtures that include members and referrers the
  caller may not read: the same items, order, count and refusals, and no hidden member seen or
  counted.
- **DEC-4** The stream is fixed first and re-baselined only as a fallback. Because: `25291d760` is
  a correctness fix. So: the builder tries to bring the correct query under 1,045 ms; if it cannot,
  the new budget is the median of three quiet runs times 1.2 (the factor the budget was first set
  with), written to `evidence/decisions-log.md` with the reason. The commit is never reverted.
- **DEC-5** A path with a budget must meet it; a path without one must show a measured gain.
  Because: no figure may be invented. So: the referrers page takes the page budget of 300 ms at
  10,000; the cascade is fixed when its named cost is removed and the before and after ranges of
  three runs do not overlap, and its after figure times 1.2 becomes a budget test. Sizes of 100,000
  are tried and reported, and are not a criterion (A-3).
- **DEC-6** The figures of acceptance are taken on a quiet machine. Because: the owner asked for
  it. So: before and after are first compared in one session under whatever load there is; before
  acceptance the after runs are repeated on a machine that is idle as `performance-assessment`
  DEC-12 defines it, and those figures decide.

## Rabbit-holes

- **Readability inside the query.** Today `_members` reads a collection "as the members route
  reads it". The PLAN reads that rule in the code before it designs the join; a rule that the
  visible graphs cannot express ends the stage (DEC-2).
- **`deep` members.** A collection of collections is resolved with `deep`; the join must give the
  same members at every depth the current code does.
- **The page count.** A listing's total must count the same roots as its pages, also with the
  filter in the query.
- **RISK-1, a loaded machine.** The shared machine is loaded, so a figure can move by more than
  the fix, and a fix that does nothing could be accepted. Mitigation: three runs, ranges that do
  not overlap, and the quiet-machine runs of DEC-6.

## No-gos

- No cap, limit or new refusal on a listing; #963's `MAX_HELD` is not built.
- No change to what a caller may read, and no change to a route, a payload or the OpenAPI document.
- No cache, index or new service component.
- No change to the delete's opening of a collaboration (#252, first item): 5 to 15 ms of a delete,
  measured as not a cost (A-2).
- Nothing of #125 (the event stream) or #1052 (the write path).
- No second store product and no figures on another store.
- No budget raised or deleted, outside DEC-4.
- No consumer-specific load or term in the package, tests or docs.

---

## What Changes

- A listing filtered with `held_by` or `not_held_by` joins the members in its query, those named
  and those a rule holds, at every depth of a `deep` request.
- The referrers route builds only the items of the page it answers.
- The diagnosis of a refused cascade reads rows for the first referenced root only.
- The summaries stream was measured inside its budget: stage 3 changed no code and added tests
  (D-15).
- New budget tests in the perf lane for the held listing, the referrers page and the cascade.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: adds "A collection filter is joined inside the listing query" and "A referrers page builds only its own items".
- `rp-reverse-references`: adds "A refused removal is diagnosed in two reads".

## Impact

- `rdf_persistence/api/entrypoints/listing_membership.py`, `rdf_persistence/persistence/services/`
  (`listing_query.py`, `catalogue_queries.py`, `aggregate_reads.py`, `head_reads.py`,
  `session.py`, `referrers.py`, `commit_refusals.py`),
  `rdf_persistence/api/entrypoints/reach_api.py`, `rdf_persistence/collaboration/services/`
  (`collaboration.py`, `collection_reads.py`, `reference_collections.py`, `member_sources.py`,
  `referrer_reads.py`).
- `tests/perf/store/`: the profile runs gain budgets.
- Generated: `ListPlan` gains optional fields, which also appear in the served TypeScript types
  (accepted by the owner, `design.md` OQ-4). No dependency, route, payload or OpenAPI change.
- A collection with a plain literal in `has_part`, a data fault, keeps the member list
  (`design.md` OQ-5).

## As delivered

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 the filter in the query | #1205 | plain collections joined; the matching query rewritten (D-10) | an imported member with an unminted IRI is counted as held (D-9) |
| 2 referrers and refused cascade | #1216 | only the page's items built; the cascade diagnosed in two reads | none |
| 3 the stream | #1221 | measured inside its budget; tests | keyset page query not changed, no re-baseline (D-15) |
| 4 rules and `deep` | #1225 | ruled and `deep` collections joined | departs from `design.md` D-2 (D-19 to D-21) |

Promised and not got, accepted by the owner as recorded exceptions (`evidence/acceptance.md`,
2026-12-24):

| Exception | State | Record |
|---|---|---|
| Referring-items page over 300 ms | accepted as it is | D-14, OQ-3 |
| Nested ("deep") page over 300 ms; its speed test stays failing | accepted as it is | D-22, OQ-3 |
| Rule-based page over 300 ms in 1 of 3 runs; its speed test stays failing | accepted as it is | D-22, OQ-3 |
| "Does not hold" page: under 300 ms on the latest runs, over in 2 of 3 earlier ones | left open | D-11, OQ-3 |
| No figure from an idle machine | DEC-6 not met, accepted without it | DEC-6 |
