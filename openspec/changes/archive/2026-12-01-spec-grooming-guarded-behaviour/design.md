> Derives from: EPIC `spec-grooming-guarded-behaviour` (proposal.md), issue #635. Decisions:
> DEC-1 to DEC-8 (proposal.md), D-1 to D-4 (here).

## Context

`tests/audit/scenario-map.csv` maps each test to a capability, requirement or scenario;
`make check-map` (`tests/audit/refresh_map.py --check`) fails on a name no spec holds, reading the
living specs and every open change's deltas (a removed requirement stays known until the archive,
delivery-tooling-fixes D-2). Of its 752 `capability` rows, 26 are this change's (#635). The test
queue, seed and planner moved into the testkit in `test-control-testkit` (2026-11-26); their
requirements stayed in `rp-developer-checks`, and 82 rows of `tests/unit/testkit/` map there.

## Goals / Non-Goals

**Goals:** each of the 26 rows names a requirement or carries an `implementation detail:` reason;
no requirement states the test queue, seed or planner in both capabilities; `make check-map` exits
0 before and after the archive; no SHALL sentence is lost in a move.

**Non-Goals:** code, tests, docs pages; the other 726 `capability` rows (DEC-7); how a string
slot reads an IRI (DEC-6).

## Decisions

### D-1
**A scenario-level row only where a scenario names the test's case.** A row whose test asserts
part of a requirement and no scenario of it maps at requirement level, confidence `medium`; a row
whose test is a scenario's case maps there, `high`. Evidence: the confidence rule of the map's
existing rows (name and given/when match → `high`).

### D-2
**Evidence text.** A re-mapped row's evidence becomes `groomed (spec-grooming-guarded-behaviour
<D-n or rule>); <the old evidence>`; an implementation-detail row's evidence becomes
`implementation detail: <reason>; <the old evidence>`.

### D-3
**The overlap rows move by folder** (DEC-4): a row of a moved or split requirement goes to
`rp-testkit` when its test is under `tests/unit/testkit/`, else to the `rp-developer-checks`
requirement that now states this repository's part. Its scenario stays when a scenario of that
name is in the target requirement, else the row drops to requirement level. Table: R-1 to R-9.
One exception: `test_the_listing_is_empty_on_the_base_branch_with_a_clean_tree` maps to the
planner's scenario "no changed path"; "nothing changed" stays with `make test-changed` in
`rp-developer-checks`, so no scenario name is in both capabilities.

### D-4
**The re-map is a table, applied by a throw-away script** under `temp/` that rewrites only the
`capability`, `requirement`, `scenario`, `level`, `confidence` and `evidence` columns of the rows
the tables name, run once by the lead, its diff read before commit; where the shell-edit hook
refuses it, the rows are edited with the Edit tool. No row is added or deleted.

## Algorithm / approach

### <a id="rows"></a>The 26 rows

Outcome: **N** new or extended requirement (delta of this change), **E** an existing requirement,
**I** implementation detail, **Q** question for the owner. `→` gives requirement / scenario.

| # | Test (file::name, shortened) | Out | Target |
|---|---|---|---|
| 1 | `test_mapper_lang_string::…every_other_slot_kind_round_trips…` | N | aggregate-store "An aggregate's slots map to and from its graph" / each slot kind round-trips |
| 2 | `…::test_a_boolean_slot_round_trips_as_before` | N | same / each slot kind round-trips |
| 3 | `…::test_a_scan_reference_is_left_as_it_was` | N | same / a reference comes back as the IRI it holds |
| 4 | `…::test_an_iri_among_the_objects_of_a_string_slot…order` | Q | same, requirement level (DEC-6) |
| 5 | `…::test_the_titles_come_back_in_one_order…` | N | same / a list comes back in one order |
| 6 | `test_mapper_values::…two_equal_literals…as_one_value` | N | same / equal values of a list come back as one |
| 7 | `test_ext_typescript::…served_schemas_are_built_once_per_process` | I | a memo of the TypeScript extension; nothing a caller sees but speed |
| 8 | `test_hard_check::test_rp_loaded_graph_on_a_slot_takes_a_boolean_only` | N | generation "An annotation the toolkit reads takes only its allowed values" / a loaded-graph flag that is not a boolean |
| 9 | `test_schema_load_cache::…stat_changed_is_parsed_again` | N | generation "A generation run parses each schema file once…" / an import edited during the run |
| 10 | `…::…second_view_of_an_unchanged_import…from_the_cache` | N | same / a second view of an unchanged import |
| 11 | `…::…kept_as_pickled_bytes_and_keeps_its_source_file` | I | the form of a cache entry (a cost choice); its effect on output is the cold/warm row on "Generated output is reproducible" |
| 12 | `…::test_the_cache_is_off_outside_the_block` | N | same / outside a run |
| 13 | `…::…private_hbreader_attribute_the_cache_sets_still_exists` | I | a canary on a private attribute of a dependency |
| 14 | `…::…process_cache_lives_for_one_run…same_size_edit…` | N | same / an edit between two runs |
| 15 | `…::test_two_views_do_not_share_the_schemas_they_hold` | N | same / two views of one import |
| 16 | `test_schema_structure::…declares_rp_loaded_graph_with_its_description` | N | metamodel "The metamodel declares the annotation tags the toolkit reads" / the loaded-graph tag |
| 17 | `test_vocabulary::…plumbing_iri_is_its_literal_iri…` | N | metamodel "The toolkit's own predicates keep fixed IRIs" / a plumbing predicate |
| 18 | `test_documents::…json_ld_body_setting_an_internal_slot_is_refused` | N | service-api "A write body is a bounded JSON object that sets no internal slot" / a JSON-LD body that sets an internal slot |
| 19 | `…::…plain_body_is_a_json_object_within_the_bound` | N | same, requirement level (two scenarios: not an object, over the bound) |
| 20 | `…::…field_names…without_the_internal_slots` | N | same / the slots a client writes |
| 21 | `test_referrer_page::…list_request_pages_with_typed_defaults` | N | service-api "Listings are filtered and paged" / the default page (worded at the request model, as the test builds `ListRequest()`) |
| 22 | `test_referrer_page::…aggregate_head_without_head_version_fails` | I | a required slot of an internal services model, generated from LinkML; no client sees it |
| 23 | `test_tenancy::test_caller_access_is_what_the_record_holds` | I | a projection of the tenant record; the access it feeds is `rp-access` "Access is decided per tenant and per aggregate" |
| 24 | `test_uml_records::…model_holds_compositions_and_diagrams` | E | uml-import "Aggregates are drawn as compositions", requirement level, as its siblings |
| 25 | `test_iris::…rule_breach_is_an_invalid_iri_and_still_a_value_error` | N | iri-policy "Only IRIs the policy would mint are accepted" / a caller that catches ValueError |
| 26 | `test_iris_policy::test_an_iris_is_frozen` | N | iri-policy "Each kind of IRI follows its configured template" / an Iris once built |

Totals: N 19, E 1, I 5, Q 1. Every row keeps its capability.

### <a id="overlap"></a>The overlap rows (R-1 to R-9, D-3)

| R | Requirement removed from `rp-developer-checks` | `tests/unit/testkit/` rows → `rp-testkit` | other rows → `rp-developer-checks` |
|---|---|---|---|
| 1 | A bad worker count is a usage error | 2 → same name | – |
| 2 | A test worker releases memory between test modules | 8 → same name | – |
| 3 | A worktree reuses a green seed of its commit | 15 → same name | 1 → The lead seeds a worktree with the testkit's seed |
| 4 | The whole seed cycle runs inside one queued run | 3 → same name | 1 → The lead seeds a worktree with the testkit's seed |
| 5 | The lead seeds the test selection of a worktree | 7 → The seed swaps its data in only when its run completed | 2 → The lead seeds a worktree with the testkit's seed |
| 6 | Heavy test runs queue on the machine | 15 → The test queue shares a machine's core slots among one user's runs | 8 → The heavy lanes run through the testkit's queue |
| 7 | The unit and feature tests run in parallel | 8 → The test queue shares … | 4 → The unit and feature lanes run on the queue's worker count |
| 8 | The changed-files run neither syncs nor hides its hints | 1 → The planner prints its hints before its fallback reasons | 1 → The changed-files run does not synchronise the environment |
| 9 | (MODIFIED) The tests of the changed files run on their own | 23 → The planner runs what a project's classifier selects, the same way every time | 33 stay |

82 + 17 = 99 rows. A scenario row keeps its scenario (all move with their names) except
`test_a_hint_goes_to_stderr_and_is_not_a_fallback` ("a changed container test" stays in
`rp-developer-checks`), which drops to requirement level.

### Moved sentences (DEC-8): the table is [`inputs/moves.md#moves`](inputs/moves.md#moves).

### Worked example
Row 6, before: `…test_two_equal_literals…,capability,rp-aggregate-store,,,medium,covered code (…)`.
After: `…,scenario,rp-aggregate-store,An aggregate's slots map to and from its graph,equal values of a
list come back as one,high,groomed (spec-grooming-guarded-behaviour D-1); covered code (…)`.
R-6, a row of `test_run_queue.py` on "Heavy test runs queue on the machine", scenario "a run is
killed": capability becomes `rp-testkit`, requirement "The test queue shares a machine's core
slots among one user's runs", scenario kept.

### Anti-patterns
| Don't | Do instead | Why |
|---|---|---|
| Reword a moved sentence past DEC-8 | Only the target → module change, each listed in `inputs/moves.md#moves` | a moved text loses detail silently (spec-stewardship) |
| Map a row to a scenario it only resembles | Requirement level, `medium` | `check-map` cannot judge intent; D-1 |
| Write the reading of an IRI in a string slot into a scenario | Leave it to Q-3 | it may be a defect (DEC-6) |
| Archive before the rows are re-mapped | Re-map, `check-map`, then archive | removed names vanish at archive (RISK-2) |
| Edit `openspec/specs/` by hand | Deltas, then the archive | No-go |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A delta is malformed or drops a scenario | `openspec validate --strict` | fix the delta before any row moves |
| A row names a requirement or scenario no spec holds | `make check-map`, "unknown names" | correct the row against the tables |
| A row's level, columns and confidence disagree | `make check-map`, "inconsistent rows" | D-1, D-2 |
| A row still names a removed requirement after the archive | `make check-map` after task 2.4 | re-map it by R-1 to R-9 |
| A move loses a SHALL sentence | the checker's sentence-by-sentence comparison (task 2.6) | restore it in the target delta |
| The archive's relative links are too deep | `make fix-spec-links`, `make check-docs` | rerun the fixer |
| Another merged change edits the same rows or requirements | rebase conflict, `openspec validate` | rebase, re-apply the table rows |

## Risks / Trade-offs

- **RISK-1** A split loses a sentence. Likelihood low, impact medium (a rule vanishes from the
  truth). Mitigation: the table `inputs/moves.md#moves`, old sentence → new home and wording; the planner's
  probe (A-1); the checker compares against the table (task 2.6).
- **RISK-2** `check-map` passes before the archive and fails after it. Likelihood medium, impact
  low. Mitigation: task 2.4 reruns it after the archive in the same PR.
- **RISK-3** A new requirement states more than the code does. Likelihood low, impact medium.
  Mitigation: each scenario is drawn from its test's assertions (rows table); the checker reads
  each test against its scenario.
- **RISK-4** Parallel changes (five worktrees open today) edit `scenario-map.csv` or
  `rp-service-api`. Likelihood high, impact low (textual conflicts). Mitigation: rebase before
  each PR; `collections-of-route` touches no requirement of this delta.
- **RISK-5** The moved `@manual` memory scenarios name this repository's files. Accepted.

## Tests

No test is added, moved or rewritten; every lane runs what it ran. The proof per scenario is its
test in the rows table. The checks: `openspec validate --strict`, `make check-map` (before and
after the archive), `make check-docs`.

## Delivery decisions

- **D-5** (stage 1, checker 1.4, Critical by RISK-3, lead-fixed) Two scenarios claimed more than
  their tests assert; each is narrowed to its test. `rp-service-api` "a JSON-LD body that sets an
  internal slot" drops "and nothing is written" (the test calls `framed` only, before any write).
  `rp-iri-policy` "an Iris once built" keeps only the refused attribute set; the settings half
  stays in the requirement's text, guarded by
  `test_changing_the_settings_after_building_changes_nothing_that_is_minted` at requirement level,
  which DEC-7 leaves as a candidate.
- **D-6** (stage 2, checker 2.6: 33 rows, 24 met, 9 findings, none a lost SHALL) Seven are
  wordings the moves table did not list, each a DEC-8 generalisation a test of the module asserts
  or the `@manual` titles the proposal names (Rabbit-holes): listed now in
  `inputs/moves.md#delivered`. S1 is a reference from `rp-developer-checks` to the planner's hint
  order, not a second statement: accepted. P1 states "`PYTEST_N` SHALL override it" in both
  capabilities; the fix is a hand edit of a living spec (a no-go here), so it goes to the owner as
  a one-line groom.
- Under the floor (checker notes, no change): rows 1 to 3 cover their two scenarios together, not
  one test each; row 24's test also builds diagrams, which its requirement does not mention.

## Open Questions

None: Q-1 to Q-8 (`inputs/qa.md`) decided by the owner on 2026-12-01, as recommended. Row 4's
reading of an IRI is left to a follow-up issue, #656 (`tasks.md` 0.2).
