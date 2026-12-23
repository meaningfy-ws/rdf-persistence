# Acceptance report: listing-query-cost (stages 1 to 3)

Date: 2026-12-23. This report gives no verdict; the owner does.

## 1. In short

Four ways of reading lists got slower as the data grew: a list filtered by what a collection holds or
does not hold, the list of items that refer to one item, a refused delete of a collection with its
members, and the streamed list of all summaries. All four are now faster and give the same answers,
with one exception in section 4. Two of the four still miss their time target.

## 2. What was done

- **Stage 1** ([pull request 1205](https://github.com/meaningfy-ws/rdf-persistence/pull/1205)): a
  collection filter is now applied inside the database query, for a collection with no membership
  rule and no request for nested collections.
- **Stage 2** ([pull request 1216](https://github.com/meaningfy-ws/rdf-persistence/pull/1216)): a
  page of referring items builds only the items it shows; a refused delete reads the references twice
  instead of once per item.
- **Stage 3** (branch `feat/listing-query-cost-3`, no pull request yet): the stream was measured. It
  was already inside its target, so its code was not changed; one test was added.
- **Stage 4** (rules and nested collections inside the query) is planned and **not built**.

## 3. How it was done

Each path was profiled first, then changed, then measured again three times on a real Fuseki database.
Tests compare the new answers with those of the old way, including items the caller may not see.

## 4. Decisions to vet

- An imported member whose address the toolkit's addressing rules would not have made is now counted
  as held. You accepted this on 2026-12-23.
- The change to a shared internal function, rated high risk by the code analysis, was accepted by the
  lead; the comparison tests guard it. Recommendation: keep.
- The filtered "does not hold" page was merged although it can miss 300 ms. Recommendation: decide on
  an idle-machine figure, after stage 4's profile.
- The referring-items page was merged over 300 ms. What remains is reading and checking every
  referring item, which the total and hidden counts need. Recommendation: set its budget from an
  idle-machine figure; changing what the total means would break clients.
- A refused delete still counts references from items the caller cannot read, as before; the plan's
  text was corrected to match. Recommendation: keep.
- The planned two-read change to the stream was not made and no budget was re-set, because the
  measured cause did not meet the plan's condition. Recommendation: keep.
- Review findings below critical were not fixed; they are listed in
  [issue 1206](https://github.com/meaningfy-ws/rdf-persistence/issues/1206).

## 5. Demo and assessment

Run on 2026-12-23 at commit `87340a973`, three times per test file, on a **loaded** machine. The plan
asks for an idle machine for acceptance, so these figures are indicative only.

| Criterion | Target | Measured, median ms | Result |
|---|---|---|---|
| Page of 50 that a collection of 10,000 holds | at most 300, growing no faster than the collection | 117 to 165 | pass |
| Page of 50 that it does not hold | same | 279 to 353; over in 2 of 3 runs | **fail** (recorded exception) |
| First page of referring items, 10,000 of them | at most 300 | 509 to 681 | **fail** (recorded exception) |
| Refused delete of 499 authors | clearly faster than before | 6,020 to 7,396, before 8,897 to 9,537 | pass |
| Stream of 1,226 summaries | at most 1,045 | 523 to 700 | pass |

To run a row: `uv run pytest tests/perf/store/<file> -m perf -s -p no:randomly`, with
`test_profile_listing.py` (first two rows), `test_profile_referrers.py` (next two) or
`test_catalogue_budgets.py` (last). The full table is in [`figures.md`](figures.md).

## 6. Measurements

The measured values against each target are in section 5. The stream took 1,880 ms when this work was
shaped and 706 to 791 ms before stage 3; the query change of stage 1 is the likely reason, which was
not measured on its own.

## 7. Left open

- The before and after figures come from different sessions, and none from an idle machine.
- The two missed targets: choose a budget from a measured figure, or a deeper change.
- A list filtered by a collection with a membership rule takes about 4.5 seconds at 10,000 members,
  and one with nested collections about 0.9 seconds. Stage 4 addresses both.
- Sizes of 100,000 mostly could not be set up in the test database.

## 8. Your answer

Reply `accept listing-query-cost` or `reject listing-query-cost: <what is wrong>`.
