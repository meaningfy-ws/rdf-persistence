<!-- Parents: openspec/specs/rp-service-api (listings), openspec/specs/rp-catalogue (search).
     Predecessors: search (B13, stage 2 merged as #968, archive pending), listing-queries (its DEC-9
     left #880 out). Seeds: inputs/seed.md and inputs/issues/. -->

# EPIC: A list screen with a search box keeps its count and its sort

> **Status 2026-12-18 (portfolio review):** PLAN gated (9.33, pass), not started. Its wait is met:
> `listing-queries` stage 2 merged (#1045) and the change is archived (2026-12-09). Ready to
> deliver.

> Shaped 2026-12-08 by the coordinator from #992 and #880. Every DEC is the coordinator's choice;
> the owner may overrule any at the PLAN's sign-off. Not planned: the PLAN is derived in its own
> session. A new change rather than a stage 3 of `search`: that change is built and waits only for
> its archive.

**Golden-thread parent:** the listings of `rp-service-api`, and `rp-catalogue`'s search.

## Appetite

**SMALL** (1 stage). One listing filter added beside the existing ones, and a docs answer.

## Why

A list screen shows "N items", pages by number and sorts by its columns. When its search box
switches to `rp-search` (0.40.0), it loses all three: search answers best first, with no total and
no sort (#992). The listing's `~` filter keeps them, but it reads one slot only, while a search box
spans a name and a file name (#880).

## Solution outline

A listing takes one text matched in any of several named string slots. It is counted in `total`,
paged, sorted and combined by AND like every filter. This is #992's option 2: a list screen uses
the listing, and `rp-search` stays the relevance-ordered search across classes. The docs say which
route serves which screen.

## Key decisions

- **DEC-1: answer #992 with the listing, not with a total and sort on `rp-search`.**
  - Reason: counting after the access check means reading every match. The search keeps its cost
    bound by stopping at 1,000, so `total` there would remove the bound it was designed around.
  - The listing already counts after access, sorts and pages.
  - Rejected: `total` and `sort` on `rp-search`.
- **DEC-2 (#880): the filter's shape.** `q=<text>&q_in=<slot>,<slot>` matches a case-insensitive
  substring, like `~`, in any named slot.
  - Each slot must be a listable string slot of the listed class. Anything else answers
    `400 bad-query`, like every listing filter (the owner, 2026-12-08, Q-1; was 422).
  - The typed client and the OpenAPI document carry the two parameters.
- **DEC-3: the docs answer.** `howto/summaries-lookup-and-streams.adoc` gains "Which route serves a
  list screen", and #992 is answered with it.

## Rabbit-holes

- **`listing-queries` s2 (#771) edits the same listing code.** This change starts after it merges.
- **Substring match over several slots** is a `FILTER` with `||` over optional patterns. Check its
  cost on the perf fixture against the one-slot `~`.

## No-gos

- No change to `rp-search`.
- No relevance ranking in listings.
- No full-text index.
- No match across referenced aggregates.

---

## What Changes

- The listing filter `q` with `q_in` on every aggregate listing (REST, kit, typed client).
- The docs section and the answer to #992.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: the multi-slot text filter on listings.

## Impact

Code: `persistence/services/listing.py` (`_root_patterns`), the listing parameters in the API kit,
the OpenAPI golden, the typed client.
Position: after `listing-queries` s2.
