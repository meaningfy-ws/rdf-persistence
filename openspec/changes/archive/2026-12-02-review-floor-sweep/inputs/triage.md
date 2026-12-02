# Triage: the review-floor issues on `develop` at `6561fd18a` (2026-12-01)

Planner's triage, provisional; the owner decides at review and the lead edits the issues. Every
open item of #620, #608, #607, #516, #252, #192, #189 and #125 was checked against the code on
`develop` (this worktree's head). Verdicts:

- **a** already done (evidence: commit, PR or `file:line`);
- **b** still open and worth doing now: in this change (`review-floor-sweep`), task id given;
- **c** trigger-gated or not worth doing (why);
- **moved** out of scope by the brief, owned elsewhere.

Item ids are the planner's (`<issue>-<n>`), in the issue's own order; the letters the
`review-floors` comments use are given where they exist.

## #620 tooling-and-changelog-hygiene floor

| Item | Verdict | Evidence | Action |
|---|---|---|---|
| 620-1 fixer case with a link after an inline code span | b (task 1.1) | `tests/unit/tooling/test_check_docs.py:331` `_DEEP` puts the link before the code span; no case puts it after; `docs/tools/check_docs.py:273-283` `part_at` untested there | tick on merge |
| 620-2 `check_changelog` parses twice, hard-codes `[Unreleased]` | b (task 1.1) | `docs/tools/check_docs.py:417` re-scans with `CHANGELOG_SECTION` though `sections` (l.387) holds them; `\[Unreleased\]` literal at l.419 beside `UNRELEASED` (l.366); the repeated-heading loop inline (l.401-409) | tick on merge |
| 620-3 `_check_main` parses the map twice | b (task 1.1) | `tests/audit/refresh_map.py:337` `len(_records(map_text)[1])` after `check` (l.326) parsed it | tick on merge |
| 620-4 directory-link case in `test_a_too_deep_spec_link_is_reported` | b (task 1.1) | `tests/unit/tooling/test_check_docs.py:276` `("[a](../../../docs)", True)` under the map row "a link the archive left one level too deep" (`scenario-map.csv:5513`) | tick on merge |

**#620 proposal: close** when the change merges (all four in it).

## #608 cascade-refusals-docs floor

| Item | Verdict | Evidence | Action |
|---|---|---|---|
| 608-1 `delete_cascade` docstring: skip moment, `Conflict` "or was removed" | b (task 1.2) | `rdf_persistence/collaboration/services/reference_collections.py:233` "A member that is already gone is skipped"; `Conflict` entry (l.254-255) has no "removed" | tick on merge |
| 608-2 `_alike_nested_versions` summary on two lines | b (task 1.2) | same file l.323-324 | tick on merge |
| 608-3 "only 400 and 413 add a `detail`" vs step 3's 422 | b (task 1.2) | `docs/modules/ROOT/pages/howto/reference-collections.adoc:409` (422 in the step-3 row) and l.430 | tick on merge |
| 608-4 `If-Match: *` reads the current version, so 404 first | b (task 1.2) | `rdf_persistence/api/entrypoints/negotiation.py:35` `ANY_VERSION = "*"`, `matched_version` l.200; how-to route-order list l.474-482 silent | tick on merge |
| 608-5 step 5's 400 and 404 answered by the route first | b (task 1.2) | how-to l.411 row 5 gives "404; 400 `bad-query`" with no note; the route checks class (`_require_stored`) and `cascade` first (l.474-482) | tick on merge |
| 608-6 `Conflict.iris` and "no version explains the refusal" not introduced | b (task 1.2) | how-to l.421 | tick on merge |
| 608-7 the `checked_target` sentence inside the `members` paragraph | b (task 1.2) | how-to l.149-152 | tick on merge |
| 608-8 skip moment has no spec scenario; stray line break | b (task 1.3, spec delta; map row 1.6) | `openspec/specs/rp-reference-collections/spec.md:68-71` ("deleted. A" / "refusal"); tests mapped as `requirement` (`scenario-map.csv:1715,1717`) | tick on merge |

**#608 proposal: close** when the change merges.

## #607 toy-service-without-workarounds floor

| Item | Verdict | Evidence | Action |
|---|---|---|---|
| 607-1 "another class" tests store nothing at the IRI they ask | b (task 1.4) | `tests/unit/api/test_transition_route.py:130-136`, `tests/unit/api/test_transitions_route.py:103-110` swap `/shelves/` for `/books/` under the default template; precedent for a flat policy: `tests/unit/api/test_cascade_delete_route.py:225` | tick on merge |
| 607-2 "a deleted book" deletes a book never moved | b (task 1.4) | `test_transitions_route.py:113-118`; spec scenario "a deleted book" (`rp-service-api/spec.md:1547`) says "with two moves" | tick on merge |
| 607-3 map rows over-claim; two scenarios unmapped | b (task 1.6) | `scenario-map.csv:6046,6058` (claim "another class"); 6045 maps the refusal table as `requirement` only; spec scenarios l.1485, l.1496 have no `scenario` row | tick on merge |
| 607-4 "a reader with no edge role" not proven | b (task 1.4) | `test_transitions_route.py:35` comment; `REVIEW_FOR_REVIEWERS` (`tests/unit/api/transition_scene.py:13`) gives the reader the `in_review` edges | tick on merge |
| 607-5 (rejected in PR #606, for the record) | c | rejected by its own review: proven a tier lower (P-0048) | tick as record (the box is unticked, `temp/issues/607.md:27`) |
| 607-6 unused `caller` in `DocumentApi.transitions` and its closure | b (task 2.2) | `rdf_persistence/api/entrypoints/router.py:317-319` (never read), l.815-820 | tick on merge |
| 607-7 the move's refusal table omits 403 (gate), 406, 413 | b (task 1.5) | `docs/modules/ROOT/pages/howto/workflow.adoc:232-241` | tick on merge |
| 607-8 (answered, no action) | a | the issue says so (P-0049) | tick as record (the box is unticked) |

**#607 proposal: close** when the change merges.

## #516 generic-api-collection-routes floor

| Item | Verdict | Evidence | Action |
|---|---|---|---|
| 516-1 cascade's service-written check into `delete_cascade` | a | ticked; guard-hardening #566 (owner's comment 2026-11-30) | none |
| 516-2 L1-2 commit `InUse`/`KeyConflict` may point `Operation-Index` at an operation that did not fail | c | `rdf_persistence/api/services/aggregates.py:356-359` picks the lowest write named in `error.iris`, so a commit conflict between two writes of one batch still carries `Operation-Index` (the first of them). `user-manual/serve.adoc:385-388` says the header is absent "when no single operation is at fault" and does not cover this case. A cross-operation key or reference conflict involves two writes; either is a fair hint. No caller harmed; a code fix needs a per-error rule for which IRI "failed". | close as won't do for the code (reason in the issue); the doc gap is fixed by one `serve.adoc` sentence in this change (design D-10, task 1.5) |
| 516-3 L4+L5-4 `write_all` fills a missing field with `""` | b (task 2.1, characterisation) | `aggregates.py:373,388,408` (`planned_iri or ""`, `planned_body or ""`, `planned_version or ""`). Read: a `""` version never equals a stored one, so the commit's version check (`session.py:1614` and the commit guard) gives `Conflict`; `""` IRI and body should be refused too. Not yet proven by a test. | tick on merge |
| 516-4 L4+L5-2 a batch reads each PUT/DELETE aggregate twice | a (measured, accepted) | `openspec/changes/archive/2026-12-01-batch-class-reads/evidence/measurement.md:42` "no production code changes … #594 closes"; DEC-2 threshold not met | tick, citing batch-class-reads |
| 516-5 L4+L5-3 referrers route reads and judges every referrer on every page | c (trigger: a profile under load) | cost only; same class as 252-b/c (`review-floors` OPEN-2: wait for a profile) | move to #252 (the referrer query costs, Q-2) |
| 516-6 L3-1/L4+L5-5 `TenantApi._plan` reaches into `DocumentApi(kit, cls)._version_of` | b (task 2.2) | `router.py:596` | tick on merge |
| 516-7 L3-2 an `assert` in `TenantApi._plan` | b (task 2.2) | `router.py:591` | tick on merge |
| 516-8 L3-3 `request.state.operation_index` set and cleared by hand in two places | b (task 2.2) | `router.py:548-557` | tick on merge |
| 516-9 L3-4 `write_all`'s `_plan`/`_apply` repeat `create`'s minting and part-naming rule and `replace`'s kept-values merge | b (task 2.3) | `aggregates.py:219,225` vs `375,396`; `279-280` vs `410-411` | tick on merge |
| 516-10 tests: "nothing written" read a listing or JSON | a in part, c for the rest | graph comparison exists and is used where a batch replaces (`tests/unit/api/test_transactions_route.py:178` `stored()`, l.243, 253, 297 `same(before, …)`); the listing counts left (l.266-269, 366-369, 733, 754, 774) follow all-`POST` batches, where "no aggregate was created" is the whole claim and a count proves it | tick |
| 516-11 tests: tier overlaps and reused fixture field names | c | the overlaps were planned by that change's PLAN; the names cause no wrong result | untick-close as won't do |
| 516-12 `assert_problem` cannot validate an `in-use` body | b (task 1.5) | `tests/toy_service.py:297-302` validates `Problem` only; seven files call `InUseProblem.model_validate` directly | tick on merge |
| 516-13 suggestions (L1-4, L3-5..L3-8, L4+L5-6..8) | c, and moved for one | suggestions with no defect behind them; `router.py`'s size (947 lines) is #630's (module-size-and-layers) | close as won't do; size: moved to #630 |
| 516-14 docs: cascade-over-http assumes `delete_cascade`, `max_roots`, `ReferenceCollection`; no auth header; `If-Match` source | a in part, b for the rest (task 1.2) | `delete_cascade` and the root limit are now introduced above it (`howto/reference-collections.adoc:398-446`); the example at l.498-501 still has no `Authorization` and does not say the `If-Match` is the `ETag` of a GET | tick on merge |
| 516-15 docs: `collab.referrers` used without introducing `collab` | a | `howto/reverse-references.adoc:29-30` (`async with kit.collaboration(checked) as collab:`), commit `9fe55cba4` | tick |
| 516-16 docs: `serve.adoc#transactions` cold-read notes | a in part, b for the rest (task 1.5) | done: `rp_path` said (l.356), `if_match` is "the `ETag` you read" (l.357), why a cycle is caught and "in use" is not (l.398-405). Left: `max_roots` and `max_body_bytes` not linked to settings (l.385-386); no "what to do instead" for a new IRI (l.407-409); no word on a caller without tenant `read` (404, no `Operation-Index`) | tick on merge |

**#516 proposal: close** when the change merges, after moving 516-5 to #252 and the `router.py`
size note to #630.

## #252 referrer guard follow-ups

| Item | Verdict | Evidence | Action |
|---|---|---|---|
| a `_types_of` of an untyped root | a | floor-behaviour-fixes, PR #511 (comment 2026-11-29) | none |
| b the generic DELETE opens a collaboration for every class | c (trigger: a profile under load) | `review-floors` OPEN-2, accepted by the owner 2026-11-25 (`archive/2026-11-25-review-floors/inputs/qa.md:22-26,98-99`) | keep |
| c a refused cascade's diagnosis reads every row | c (trigger: a profile under load) | same | keep |
| d `Aggregates.remove(readable)` keyword-only | a | PR #511 | none |
| e `more_count` / `hidden_count` one home | a | both in `rdf_persistence/model/technical/collaboration/rp_collaboration_services.yaml`; review-floors PRs #393/#400/#401 | none |
| f import contract: `referrer_naming`, `referenced_removals` | a | `.importlinter:195-203` | none |
| g1, g2, g4 small tidy-ups; g3 the `InUse` number | a | review-floors (g1, g2, g4), PR #511 (g3) | none |
| h1-h3 docstrings and the `in-use` slug text | a | review-floors | none |
| i1, i2 `author_iri`, shared session-test helpers | a | `tests/toy.py:121`; review-floors | none |
| j1, j2 `KeyConflict` over `InUse`, PD-5 type read skipped | a | `tests/unit/persistence/test_session_referenced_removal.py`; review-floors | none |

The 2026-11-29 comment's "the structure, docs and tests items were not in this change's scope"
reads as if they were open; they were delivered earlier by `review-floors` (its 2026-11-25
comment). **#252 proposal: keep open, trimmed** to b and c plus 516-5 (the referrers route
judges every referrer on every page): the three referrer query costs that wait for a profile
under load (Q-2).

## #192 domain-model-per-theme floor

| Item | Verdict | Evidence | Action |
|---|---|---|---|
| a E-2 closure check | a | floor-behaviour-fixes, PR #511 | none |
| b `is_stored_file` scanned per call | a | review-floors b ("computed once per caller") | none |
| c theme targets recognised three ways; partial artefacts | moved to #630 | still so: `rdf_persistence_generation/steps.py:166-190` (`METAMODEL_ROOT` name, `_stores_its_roots_here`); generator structure, `review-floors` OPEN-6 "a later EPIC on the generator's structure"; #630 surveys `steps.py` and the generator outside `uml/` | move |
| d `_toolkit_packages`/`_metamodel_root_names` re-read `pyproject.toml` (ignoring `--project`) | moved to #630 | `steps.py:136-172` read `run.base / PYPROJECT`; `cli.py:26,108` takes `--project`; only the toolkit's own run is affected | move |
| e-h, i, j1, j2, k, m | a | review-floors comment 2026-11-25; `rdf_persistence_generation/config.py:28` `toolkit_roots()`, `schema_structure.py:354` `is_generated_with`, `tests/generator/theme_map.py`, no `PT018` left in `tests/` | none |
| g (resolved-path comparison) | moved to #630 | names done; the resolved paths left with c and d (OPEN-6) | move |
| l `v0.6.0` fixtures | a | `tests/unit/package/test_combined_artefacts.py:1-35` compares frame names only, the Turtle pin dropped on purpose | none |

**#192 proposal: close**, with c, d, g moved to #630 (the lead adds them there).

## #189 target-kind-from-the-model floor

| Item | Verdict | Evidence | Action |
|---|---|---|---|
| S2 (n), S3 (o) | a | PR #511 | none |
| S4 redundant `TargetKind(kind)` | a | no `TargetKind(kind)` left in `rdf_persistence_generation/`; review-floors p | none |
| S1 spec scenario wording | a | `openspec/specs/rp-generation/spec.md:342-345` "the toolkit's or a consumer's"; review-floors q | none |
| S5 one `Then` asserting three things | a | `tests/feature/technical_models.feature:33-36`; review-floors r | none |
| six config-parsing tests without a layer | a | `tests/generator/unit/test_generate_config.py:19-90`, `test_freshness.py:28-33,249-255,346`, `test_generation_inputs.py:80` use `.domain.generated`; review-floors s | none |
| getting-started cold read (`domain/__init__.py`, terms, `cd library`) | a | `docs/modules/ROOT/pages/tutorials/getting-started.adoc:31,36,118,134,136`; review-floors t | none |
| route shapes rule; TypeScript re-emission | a | review-floors u; #402 / PR #425 | none |

The 2026-11-29 comment lists S4, S1, S5, the config tests and the cold read as "still open"; all
were delivered by `review-floors` (its 2026-11-25 comment). **#189 proposal: close.**

## #125 aggregate-events floor

| Item | Verdict | Evidence | Action |
|---|---|---|---|
| h1 broker outage re-decodes the backlog | moved (waits on a real load) | brief | keep in #125 |
| h2 resume not paged | moved | brief | keep |
| h3 no cap on open streams | moved | brief | keep |
| h4 browser streams freeze in an outage | moved | brief | keep |
| h5 shutdown cannot end streams | moved | brief | keep |
| h6 timing knobs not exposed | a | `rdf_persistence/model/technical/api/rp_api_settings.yaml:33-35,58-74` (`access_ttl_seconds`, `keep_alive_seconds`, `resume_window_seconds`), `model/technical/events/rp_events_settings.yaml:28-29,63` (`relay_interval_seconds`) and `:31,79` (`hub_queue_size`, the issue's `max_queue`); commit `e0b40fc52` | none |
| i1 a test that fails without `relay.wake()`; i2 `claim_idle` redelivery | a | review-floors | none |
| i3 stop the Redis broker mid-test | moved (rabbit-hole, OPEN-8) | a restarted container gets a new port | keep |
| checker notes: `sse.py:1` path, router comment, `test_events.py` docstring, durations row | a | `rdf_persistence/api/entrypoints/sse.py:1` says `rp-events`; `tests/feature/test_events.py:3-5` names each pair; no `7287` in `develop/*.adoc` | none |

**#125 proposal: keep open**, trimmed to h1-h5 and i3 (the event stream's load items); the done
items struck through.

## Summary

| Issue | b items (this change) | Proposal |
|---|---|---|
| #620 | 4 | close on merge |
| #608 | 8 | close on merge |
| #607 | 6 | close on merge |
| #516 | 8 (516-3, 6, 7, 8, 9, 12, and the rest of 14 and 16) | close on merge; 516-5 to #252, size note to #630 |
| #252 | 0 | keep open, trimmed to b, c and 516-5 (trigger: a profile under load) |
| #192 | 0 | close now; c, d, g to #630 |
| #189 | 0 | close now |
| #125 | 0 | keep open, trimmed, as the load issue |
| #643, #644, #645 | 3 (amendment, below) | close on merge of stage 2 |

## Amendment (2026-12-01): the follow-ups of `collections-of-route`

Planner's triage, provisional; the owner decides at review. Checked on `develop` at `b57109fbb`,
against the archived change (`archive/2026-12-01-collections-of-route/design.md`, *Review
findings* W3, S7, F-2). The owner decided (Round 2): all three in, with Q-13 b (the same rule in
`collection_class` and `located`); re-planned as stage 3 (DEC-10, provisional), tasks 3.3 (#645),
3.4 (#644), 3.6 (#643). Task numbers in the table below are the first plan's (2.5, 2.6, 2.7).

| Item | Verdict | Evidence | Action |
|---|---|---|---|
| 643 trim the route unit tests the feature file repeats | b (task 2.7), still real | `tests/unit/api/test_collections_route.py:146-190` (by name and rule, pages and hidden, refused queries, 404 targets) repeat `tests/feature/collections_of_route.feature` (each spec scenario already mapped by its `tests/feature/test_collections_of_route.py::…` row in `scenario-map.csv`). Kept: l.66, 72 (the page models: no feature covers them; not route tests), l.193 (sees nothing), 199 (403), 204 (500), 222 (T4), 245, 268 (T3), 291 (T6), as the issue lists | drop 4 tests (8 cases) and their map rows (by test id, design-details D-14); close on merge |
| 644 name a holder by its most specific class | b (task 2.6), still real, a behaviour change | `router.py:129-136` takes `sorted(...)[0]` of the collection classes among `head_types`, and `located(…, names[0], …)` (`referrer_naming.py:30-37`) gives an address only when that class is itself a served root. The issue's two "rules": `Documents._most_specific` (`api/services/documents.py:222`) works on `Documents`' own class map; `collection_class` (`reference_collections.py:69`) takes the first type in graph order, so it is **not** most-specific. A second symptom found reading it: a holder typed only as a subclass with no path of its own gets no address, though it is served at its parent's path (`documents.py:167-173`). The toy has no subclass collection (`tests/fixtures/library/books.yaml:42-58`). Fix reuses `Documents.most_specific` and `served_class` (D-13, after gate run 3) | spec delta (`rp-service-api`), feature, DEC-7, DEC-8; close on merge |
| 645 `fake_session` opens a named database | b (task 2.5), still real, additive | `rdf_persistence/testkit/fakes.py:533-579` always uses `FAKE_DATABASE`; a keyword-only `database: str = FAKE_DATABASE` changes no existing call. Not in `tests/fixtures/public-surface.json`; `rp-testkit`'s requirement is unchanged (no delta); `user-manual/test.adoc:24` lists the signature | CHANGELOG *Added*; close on merge |
