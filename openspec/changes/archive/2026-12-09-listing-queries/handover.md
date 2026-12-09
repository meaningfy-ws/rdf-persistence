# Hand-over: listing-queries, closed and archived

Stage 1 is merged (#962). Stage 2 (#771) is built, reviewed, checked and closed on
`feat/listing-queries-2`, rebased on `develop` `cb80e24ce`; the change is archived in the stage 2
PR. The EPIC ends with that PR's merge; only the comments after the merge remain.

## Done in stage 2

- **2.0:** anchors re-read, design.md § "Anchors re-read at 2.0" (D-8, D-9); impact at stage
  start, no HIGH or CRITICAL outside the plan.
- **2.1:** `held_by`, `not_held_by`, `held_deep` on `ListRequest`; `plan_held_by`,
  `plan_not_held_by`, `plan_held_deep`, `held_iris`, `excluded_iris` on `ListPlan`; the three
  reserved names and their refusals in `list_parameters.py` (TC-9).
- **2.2:** `Listings.plan` copies the three; `plan_terms` adds `VALUES ?root` / `NOT IN` by addition
  (`term_models_sparql.json` unchanged); the fingerprint takes the three only when set, never the
  resolved IRIs (TC-8, TC-10). D-8: the hop loop moved to `any_of_patterns.nested_hops`;
  `listing.py`'s ceiling lowered 334 → 331.
- **2.3:** `api/entrypoints/listing_membership.held_plan` (Gate, `kit.authorise` read,
  `Collaboration.members`), called in `DocumentApi.listing` after the plan; OpenAPI parameters when
  a served class is a collection; served goldens refreshed (TC-11, TC-12).
- **2.4 so far:** TC-13's membership part on Fuseki, 27 tests green. RISK-1 timing, 1,000 books, 50
  per page: `held_iris` median 0.076 s per page (max 0.169 s), `excluded_iris` median 0.137 s
  (max 0.221 s); the query alone, not the membership walk. Docs (`http-api.adoc`,
  `howto/reference-collections.adoc`) and the CHANGELOG `### Added` entry committed.
- **Review:** L1+L2 and L3+L4+L5, no Critical; S2-1 to S2-8 under the floor (design.md § Stage 2
  review). **Checker:** 7 of 7 met; `make check-docs` passed. `openspec validate --strict` valid;
  `make check-map CHANGE=listing-queries` clean.
- **Owner, 2026-12-07:** D-9 confirmed (the scope guard reads no membership slot); the member cap
  is a follow-up, #963.

## The close (2026-12-09)

- **Rebase** onto develop (0.41.0, #1038, #1044): conflicted manifests deleted and regenerated
  (P-0003); CHANGELOG entry moved back under `## [Unreleased]` (a rebase had put it in 0.41.0);
  `held_parameters` reuses develop's `_query`; served goldens refreshed: ours plus the
  `Assignable` interface develop's golden lacked since #1038 (own commit).
- **Fixes the gates found**, each by a builder: `document_api.py` 301 → 298 lines (the ceiling
  stays); develop's PD-8 cross-test-import guard (`collections_schema.py` helper, `RecordingGuard`
  from `scope_guard_helpers`); the exact listing-parameter test takes the three filters.
- **Gates:** `detect_changes` CRITICAL, every symbol within the plan (coordinator told,
  P-0064). `make check-all` green (12,889 unit, 536 feature, 2,971 generator); `make
  test-containers` green (478); `openspec validate --strict` valid; `check-map` clean.
- 2.4 ticked; proposal reconciled (as delivered, #963 not delivered); archived.

## Next

After the merge: comment on #771, #879, #881 with the release that carries them. The
coordinator updates the backlog row in `openspec/changes/README.md`. Follow-ups: #963 (member
cap), the F8 second half and S2-2 to S2-8 (tasks.md § Open issues).
