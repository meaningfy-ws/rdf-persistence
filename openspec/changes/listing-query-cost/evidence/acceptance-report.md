# Acceptance report: listing-query-cost

Date: 2026-12-24. This report gives no verdict; the owner does.

## 1. In short

Four ways of reading lists got slower as the data grew: a list filtered by what a collection holds or
does not hold, the list of items that refer to one item, a refused delete of a collection with its
members, and the streamed list of all summaries. All four stages are merged. All four ways are now
faster and give the same answers, with the exceptions in section 4. Three rows still miss their time
target (the referring items, and the pages for nested and rule-based collections), one more missed it
on an earlier run, and no figure was taken on an idle machine.

## 2. What was done

- **Stage 1** ([pull request 1205](https://github.com/meaningfy-ws/rdf-persistence/pull/1205)): a
  collection filter is applied inside the database query, for a collection with no membership rule and
  no request for nested collections.
- **Stage 2** ([pull request 1216](https://github.com/meaningfy-ws/rdf-persistence/pull/1216)): a
  page of referring items builds only the items it shows; a refused delete reads the references twice
  instead of once per item.
- **Stage 3** ([pull request 1221](https://github.com/meaningfy-ws/rdf-persistence/pull/1221)): the
  stream was measured. It was already inside its target, so its code was not changed; tests were added.
- **Stage 4** ([pull request 1225](https://github.com/meaningfy-ws/rdf-persistence/pull/1225)):
  collections with a membership rule and requests for nested collections are applied inside the query
  too.

## 3. How it was done

Each path was profiled first, then changed, then measured again three times on a real Fuseki database.
Tests compare the new answers with those of the old way, including items the caller may not see.

## 4. Decisions to vet

The full text is in [`decisions-log.md`](decisions-log.md).

- **D-9:** an imported member whose address the toolkit's addressing rules would not have made is now
  counted as held. You accepted this on 2026-12-23.
- **D-8, D-16:** changes to a shared internal function, rated high risk by the code analysis, were
  accepted; the comparison tests guard it. Recommendation: keep.
- **D-11:** the "does not hold" page was merged although it could miss 300 ms. At stage 4 it measured
  under (section 5). Recommendation: confirm on an idle machine.
- **D-14:** the referring-items page was merged over 300 ms. What remains is reading and checking every
  referring item, which the total and hidden counts need. Recommendation: set its budget from an
  idle-machine figure; changing what the total means would break clients.
- **D-13:** a refused delete still counts references from items the caller cannot read, as before; the
  plan's text was corrected to match. Recommendation: keep.
- **D-15:** the planned change to the stream was not made and no budget was re-set. Recommendation: keep.
- **D-19:** a test showed that a nested request could list members the caller may not learn of. Fixed,
  which departs from the plan. Recommendation: keep.
- **D-20** (departs from the plan): a "holds" page over 1,000 sub-collections was refused (503) where
  it was answered before stage 4. The query was rewritten. Recommendation: keep.
- **D-21** (departs from the plan): two more pages were refused (503): the rule-based page at 10,000
  and the nested "does not hold" page over 1,000 sub-collections. Rewritten. Recommendation: keep.
- **D-22:** stage 4 was merged with the nested and rule-based pages over 300 ms; their two speed tests
  stay failing. Recommendation: merge was right; choose a budget or a deeper change.
- **D-23:** one more file may read with full rights, to walk the nested collections; it applies the
  caller's hidden data itself. Recommendation: keep.
- **D-17, D-18, D-24, D-25:** how stage 4 was built and checked (workers, code moved for the module
  size limit, one case tested at a lower level, the order of the final checks). Recommendation: keep.
- Review findings below critical were not fixed; they are listed in
  [issue 1206](https://github.com/meaningfy-ws/rdf-persistence/issues/1206).

## 5. Demo and assessment

Fuseki in a test container, three runs, median of each. The plan (DEC-6) asks for an idle machine for
acceptance; **no run was on one**, so these figures are indicative only. Sources:
[`figures.md`](figures.md), "Demo" (stages 1 to 3, commit `87340a973`, load 3.6 to 23) and "Stage 4,
after" (commit `16e751e2d`, load 2.4 to 4.1 before each run, 12.8 after the third).

| Criterion | Target | Measured, median ms | Result |
|---|---|---|---|
| Page of 50 that a collection of 10,000 holds | at most 300, growing no faster than the collection | 110 to 124 (stage 4); 117 to 165 (stages 1 to 3) | pass |
| Page of 50 that it does not hold | same | 251 to 259 (stage 4); 279 to 353, over in 2 of 3 runs (stages 1 to 3) | **open**: under on the latest runs; exception D-11 still recorded |
| First page of referring items, 10,000 of them | at most 300 | 509 to 681, before 1,290 to 1,532 | **fail** (D-14) |
| Refused delete of 499 authors | wholly below before; budget 10,400 | 6,020 to 7,396, before 8,897 to 9,537 | pass |
| Stream of 1,226 summaries | at most 1,045 | 523 to 700 | pass |
| Nested ("deep") page of 50, 10,000 held | at most 300, growing no faster than the collection | 369 to 395, before 723 to 731 | **fail** (D-22) |
| Rule-based page of 50, 10,000 held | same | 279 to 351, before 3,347 to 3,420; over in 1 of 3 runs | **fail** (D-22) |
| Same answers as before (DEC-3) | equal items, order, counts, refusals | comparison tests; 686 container tests and the full check passed (pull request 1225) | pass, except D-9 |
| Figures from an idle machine (DEC-6) | required | none taken | **not met** |

Sizes of 100,000 are not a criterion (DEC-5).

To run a row: `uv run pytest tests/perf/store/<file> -m perf -s -p no:randomly`, with
`test_profile_listing.py` (the four collection pages), `test_profile_referrers.py` (referring items
and delete) or `test_catalogue_budgets.py` (stream).

## 6. Measurements

The measured values against each target are in section 5. The stream took 1,880 ms when this work was
shaped and 706 to 791 ms before stage 3; the query change of stage 1 is the likely reason, which was
not measured on its own. On one stage 4 timing run at load 15.3 to 17.6, about 92 % of a nested or
rule-based page was the database answering the query.

One collection of 1,000 sub-collections (reported only, no target): the nested page takes 5.1 to
6.7 seconds; before stage 4 it took 16.8 seconds (one run).

## 7. Left open

- **OQ-3**, your choice of a budget or a deeper change: the referring-items page, the "does not hold"
  page, and the nested and rule-based pages.
- No figure from an idle machine, and the before and after figures of stages 1 to 3 come from
  different sessions.
- A collection with a plain text value among its members, a data fault, is still resolved the old way.
- A related older gap, not caused by this work: [issue
  1193](https://github.com/meaningfy-ws/rdf-persistence/issues/1193).

## 8. Your answer

Reply `accept listing-query-cost` or `reject listing-query-cost: <what is wrong>`.
