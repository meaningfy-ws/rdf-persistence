# Clarity gate of search

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite MEDIUM. Acceptance at 8.8 or above (R-0005, the
developer's rule in force; the skill's bar is 9). At most two runs; run 2 reads only the gaps run 1
listed.

Run 1 was a fresh read-only reviewer (P-0006: an attack on the PLAN against the code at
`9e2de5aa6` and B4, B5, B6's designs, then the gate). Run 2 was the planner, on run 1's gaps only,
each load-bearing one checked in the code before the fold-in.

run 1, 2026-12-05, 8.60/10, fail
run 2, 2026-12-05, 9.0/10, pass (planner)

## Scores

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 8.5 | 9 |
| Specificity | 0.20 | 9 | 9 |
| Consistency | 0.15 | 8 | 9 |
| Structure | 0.15 | 9 | 9 |
| Disambiguation | 0.15 | 8.5 | 9 |
| Reference clarity | 0.10 | 8.5 | 9 |

## Run 1 gaps and their fold-in

| # | Severity | Gap | Fold-in |
|---|---|---|---|
| 1 | blocker | Task 1.2 edited `schema_structure.py` (an input of every `rp-manifest.json`) and `books.yaml` (an input of `tests/fixtures/library/domain/generated`) in a shared worktree beside 1.3 | Checked (`grep` of the manifests). 1.2 merged into 1.1, the one generator task in its own worktree with `make generate`; the preamble names both files; stage 1 renumbered (1.1 to 1.4) |
| 2 | gap | D-7 functions did not cover every TC; the query-count check is fake-only | D-7 lists one function per TC-1.2-1 to -11; the count check is in the fake's test only |
| 3 | gap | No test for "a search right after a write" | TC-1.3-10 (service) and TC-2.1-10 (REST) |
| 4 | gap | B5's `readable_slots` answers `None`, so TC on unreadable slots had no real caller | TC-1.3-6 uses a stub `AccessPolicy` |
| 5 | gap | The OpenAPI text lives in `TenantOpenApi.lookup()` (`openapi.py:496`, `router.py:1157`); where `Searches` is wired was unsaid | Checked. D-6 adds `TenantOpenApi.search()` and `KitLookup.searches`; task 2.1's files list them |
| 6 | gap | Whether the label-group test applies the language filter | D-4: in every word and label EXISTS; TC-1.2-14 proves it |
| 7 | gap | Word filters evaluated once per label row | D-4: inner `SELECT DISTINCT` for the match, `$key` joined outside |
| 8 | gap | Task 0.1 ticked without this file | this file |
| 9 | nit | Slot aliases deferred | D-1 names `types`, `rows` (`rp_persistence_services.yaml:481`, `:495`) |
| 10 | nit | `hidden` is a set: query text not deterministic | D-5 sorts it; TC-1.3-7 |
| 11 | nit | `casefold` against `LCASE` | D-5 uses `str.lower` |
| 12 | nit | `LANG_TAG` took one letter | `{2,8}`; TC-1.3-4 refuses `e` |
| 13 | nit | Probe's path and language unsaid | D-8: through `SparqlCatalogue` with a `FusekiStore` client; "desert planet" in the English description |
| 14 | nit | `_lookup_reason`'s identifier wording speaks of lookup | D-2: `_search_reason`; TC-1.1-5 |

Also folded: the word count (1 to 8) is the service's check, not a LinkML cardinality, because no
schema in the repository uses `maximum_cardinality` yet (run 1, "not checked"); TC-1.1-2 changed.

## Fresh reviewer (lead's), 2026-12-05, 8.7/10, fail

Each item checked in the PLAN and the code before the fold-in; not re-scored by the planner.

| # | Severity | Gap | Fold-in |
|---|---|---|---|
| 1 | blocker | No test proved a hidden hit cannot leak through `has_more`: TC-1.2-7, TC-1.3-7, TC-2.1-6 and the spec scenario ran at the default limit | Checked (no `limit` in them). TC-1.2-7 at `limit=1`, B2 hidden: B1, `has_more` false; TC-1.3-7 is the policy worked example (`limit=1`, offsets 0 and 1); TC-2.1-6 at `limit=1`, no `next_offset`; the spec scenario "a hidden book in the search" adds `limit=1`; an error-matrix row |
| 2 | gap | RISK-2 claimed accented text tested on both stores; the dotted-capital-I example unverified | TC-1.2-4b (`WÜSTE` against "wüste"), conformance function `accented_case_is_ignored`; RISK-2 names no unverified letter |
| 3 | gap | No proof a word is not a pattern | TC-1.2-4c (`a.c` finds "a.c", not "abc"), function `a_word_is_no_pattern`; error-matrix row |
| 4 | gap | D-8 probe: four words, machine state, command, trigger wording | D-8: `long description catalogue entry` (from `DESCRIBE`, `catalogue_fixture.py:49-50`), idle machine, the exact `uv run --all-extras python …` line, "any row's median over 1,000 ms at 12,260" opens the text-index EPIC; task 2.4 uses the same wording |
| 5 | gap | Task 2.3 had no failing-first test, and the builder ran a perf test against the guards | Checked (`make test-perf`, `Makefile:306`, not in `check-all`). TC-2.3-2 first, in new `tests/perf/store/test_catalogue_fixture.py` (no store fixture); the builder writes the guard with the constant `None` (skips); the lead runs `make test-perf` and the probe; the stage-end gates name `make test-perf` |
| 6 | gap | Unicode normalisation undecided | No-go in the proposal and an error-matrix row (NFC against NFD not found, on both stores) |
| 7 | gap | Task 2.2 had no design anchor; task 0.3's D-3, D-5, D-6 not links | Both linked |
| - | loose | `PAGE` path; the fake's query count | D-5 names `rdf_persistence/persistence/services/listing.py:65`; TC-1.2-10 and D-7 name `FakeStore.sent("query")` (`testkit/fakes.py:86`; the reviewer's `:87` is the docstring) |

No gap accepted below the bar; no `DEC-` needed. Q-22 and Q-B13-1 to Q-B13-4 answered by the
developer, option (a) each, 2026-12-05 (`inputs/qa.md`); no re-score needed. Scenario sign-off: signed off by the developer, 2026-12-06 (the 15
scenarios of `specs/rp-catalogue`, `specs/rp-metamodel` and `specs/rp-service-api`, task 0.3).

## Re-score, 2026-12-06

The PLAN was first re-read against `develop` at `0353cee86` and the drift folded in as
[DD-1](../design.md#delivery-decisions) (B6 no longer a prerequisite; `GuardedCatalogue` in
`scope_guard.py`; `search_slots` in `served_structure.py`; line anchors). The 8.7 review's seven
findings and the loose item were each found resolved in the PLAN (table above; the spec scenario
"a hidden book in the search" carries `limit=1`, `specs/rp-catalogue/spec.md:77`).

Then a fresh read-only reviewer, given the PLAN files, the proposal, `specs/` and `inputs/qa.md`
only (not this file, not the planner's conclusion), with the 13-item checklist and the rubric.

run 3, 2026-12-06, 8.83/10, fail against 9; accepted by the owner ("good enough", R-0005)

| Criterion | Weight | Run 3 |
|---|---|---|
| Actionability | 0.25 | 8.5 |
| Specificity | 0.20 | 9.0 |
| Consistency | 0.15 | 8.5 |
| Structure | 0.15 | 9.5 |
| Disambiguation | 0.15 | 9.0 |
| Reference clarity | 0.10 | 8.5 |

Checklist: fail on 1 (actionable), 2 (current), 10 (test cases placed), 12 (deep links); pass on
the other nine. Minimums for MEDIUM met: 6 anti-patterns, 18 error rows, 3 worked examples.

Gaps, each checked in the code and folded in after the owner's acceptance (R-0005: fold in, no
re-run):

| # | Severity | Gap | Fold-in |
|---|---|---|---|
| 1 | blocker | `Searches(lookups, policy)` cannot reach the view or the class IRIs (`Lookups._view`, `_iri` private) | D-5: `Searches(view, lookups, policy)`, IRIs through `view.get_uri`; D-6 and task 1.3 |
| 2 | gap | D-8: "every entry matches" false; magazines and authors have no description search slot | D-8: books and pamphlets, 1,000 of 1,226, 10,000 of 12,260 |
| 3 | gap | D-8: lookup's guard does not skip on `None` | D-8: the skip is new to this guard; the 1.5× form is lookup's (`:31-32`) |
| 4 | gap | DEC-9 named `kit.caller_session`, D-6 its two calls | DEC-9 reworded |
| 5 | gap | "as listings map it" named no code | error matrix: 404 `not-found`, 503 `unavailable` (`problems.py:105`, `:135`) |
| 6 | gap | repeated query parameters unstated | D-6 `_search_asked`; error row; TC-2.1-3 |
| 7 | gap | the one-off probe had no `@manual` scenario | task 2.3: a `@manual` scenario and its map row |
| 8 | gap | `$key` with no `LABEL` row | D-4: empty, as `lookup_query._key`; TC-1.2-15 and its D-7 function |
| 9 | gap | no test of `DatabaseGone` / `StoreUnavailable` | TC-2.1-11 |
| 10 | nit | `next_offset` slot undefined | D-1: `rp:nextOffset`, integer, minimum 1 |
| 11 | nit | stale `:481` | `:495`, `:509` |
| 12 | nit | tasks 1.4, 2.4, 3.1 without a D anchor | anchors added |
| 13 | nit | two anti-patterns without "instead" | added |
| 14 | nit | the EPIC did not point to the PLAN's anti-patterns, matrix, TCs | one line in the proposal |
| 15 | nit | "a quarter" against "every fourth" | D-8 says both, the same set |
| 16 | nit | no error row for `require_listing` | row added (403) |

No `DEC-` needed: the owner accepted the score, not a gap.
