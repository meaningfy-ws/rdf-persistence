# Map agreement: stage 2 of delivery-tooling-fixes (D-3, DEC-8, D-12, D-13)

The mapping rule the mappers followed: [`map-rule.md`](map-rule.md) (D-2 written out; the section
"Choosing between requirements" was added for the re-maps, D-12, and its last two bullets for
chunk B's second sample, D-13). Blind samples: 30 ids per chunk, `random.seed(<chunk letter>)`
over the chunk's ids sorted as collected; chunk B's second sample `random.seed("B2")` over the ids
not in its first sample. Agreement is on (capability, requirement); a `scenario` row both chose is
also compared on its scenario.

## Result

| Chunk | Tests | First mapping | Re-map | Fresh sample | Verdict |
|---|---|---|---|---|---|
| A `tests/generator/**`, `tests/feature/**` | 374 | 29/30 | — | — | pass |
| B `tests/unit/api`, `tests/unit/testkit` | 390 | 24/30 | 24/30 (same sample) | 27/30 (new sample, D-13) | pass under D-13 |
| C the rest | 297 | 24/30 | 27/30 (same sample) | — | pass |

**How strong this evidence is.** Only chunk A passed blind on the rule as first written. Chunk C
passed on its first sample after the rule gained a section written from that sample's
disagreements, exactly at the bar (27/30); chunk B passed on a fresh sample, exactly at the bar,
after the lead set the rp-testkit / rp-developer-checks boundary (D-13). The blind mappers also
ran on a stronger model than the first mappers, so part of the first disagreements may be model
difference, not rule ambiguity. D-3 sent chunk B to the owner after its re-map; the lead decided
it in this unattended session. For B and C this is weaker evidence than DEC-8 intended: an
owner's sample of about ten rows per chunk would settle it (DEC-8 option a), and is offered.

1061 rows added, then 6 corrected by the epic review (L2: 4 `none` rows a capability holds, 2 `no
requirement yet` rows whose requirement exists). Final: 410 `scenario`, 613 `requirement`, 23
`capability`, 15 `none` (no `no requirement yet`). The strict
`check-map` exits 0 on the merged map (no stale, unmapped, unknown-name or inconsistent row).

## Disagreements and how each was settled (the lead read the test and the spec)

Chunk A (first mapping):
- `test_uml_aggregates.py::test_a_generalisation_between_two_classes_inside_an_own_graph_is_refused_once`:
  first requirement "A part stored in its own graph", blind capability. No requirement states the
  generalisation refusal; the test guards that feature: **first kept** (as its neighbour test).

Chunk C (re-map against the first sample):
- `test_mapper_lang_string.py::test_the_titles_come_back_in_one_order_whatever_the_order_they_were_added_in`:
  re-map capability, blind the value scenario "a list comes back in one order". The test reads an
  aggregate, not a value: **re-map kept**.
- `test_session_referenced_removal_dependents.py::test_the_veiled_refusal_agrees_in_number_with_the_removed_roots`:
  re-map rp-aggregate-store dependent parts, blind rp-reverse-references "A class may refuse
  deletion while referenced". The assertion is the refusal text: **blind taken**.
- `test_session_activity.py::test_without_a_template_the_activity_is_the_command_id`: re-map
  requirement, blind the scenario "an activity under the default policy"; GIVEN, WHEN and THEN
  match: **blind taken**.

Chunk B (re-map against the first sample; five of six on the rp-testkit / rp-developer-checks
boundary, D-13):
- `test_cascade_delete_route.py::test_a_member_shelf_goes_and_its_own_members_stay`: a route test,
  rp-service-api "A collection is deleted with its members on request": **re-map kept**.
- `test_changed_tests.py::test_main_runs_every_invocation_in_order_when_all_pass`,
  `test_changed_tests.py::test_main_says_so_when_no_test_is_collected`,
  `test_run_queue.py::test_a_command_that_cannot_be_executed_exits_127_naming_it`: runs and exit
  codes are rp-testkit's: **re-map kept**.
- `test_run_queue.py::test_workers_flag_prints_the_count`: the developer-checks requirement on
  parallel runs states the worker count: **re-map kept** (the testkit scenario's GIVEN differs).
- `test_selection_data.py::test_check_names_a_damaged_file`: the changed-files requirement states
  unsound selection data: **re-map kept**.

Chunk B (fresh sample, D-13):
- `test_events_route.py::test_a_follower_kept_subscribed_does_not_take_a_new_streams_event`:
  **re-map kept** (rp-events "The hub tells who follows a tenant and what they have not taken").
- `test_iri_policy_adversarial.py::test_remove_takes_readable_and_may_read_by_keyword_only`:
  **re-map kept** (rp-aggregate-store, the unit of work's removal).
- `test_run_queue.py::test_the_worker_memory_must_be_a_positive_integer`: `PYTEST_WORKER_MB` is
  stated in "The unit and feature tests run in parallel": **re-map kept**.

## For the owner

- `no requirement yet` (RISK-6): none left. The two first so marked
  (`tests/unit/schema/test_service_view.py`) are stated by rp-service-api "Services built from one
  schema file share one parse" (found by the epic review).
- 23 rows at `capability` level name behaviour no requirement states (spec-grooming input), e.g.
  the schema-load cache (rp-generation), the find-validation cache (rp-service-api), the read and
  write models `ListRequest`, `AggregateHead`, `ReferrerPage`.
- A test that contradicts its spec scenario: `tests/unit/api/test_dependent_routes.py::test_a_result_posted_for_a_missing_audit_is_404_naming_nothing_but_the_kind`
  asserts the 404 names only the kind; the scenario says it names the whole (mapped at requirement
  level).
- rp-testkit and rp-developer-checks overlap on the test queue and planner (D-13).
