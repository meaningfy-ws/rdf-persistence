# The owner's sample of chunks B and C (DEC-4)

Task 1.7. Twenty rows of the 1062 that stage 2 of `delivery-tooling-fixes` added to
`tests/audit/scenario-map.csv` (PR #581, `git diff bd0be963d^1 bd0be963d`), as they stand on this
PR's head. Chunk B is `tests/unit/api` and `tests/unit/testkit` (390 ids); chunk C is the rest,
without chunk A's `tests/generator` and `tests/feature` (298 ids; the archived design counted
297; the one-id difference is not traced). Ids sorted,
`random.seed("owner-B")` and `random.seed("owner-C")`, `random.sample(pool, 10)` each; a second
run of the same lines drew the same rows.

The rule each row was judged by: [the mapping rule](../../archive/2026-11-30-delivery-tooling-fixes/design.md#d-2)
(`test-suite-care`, per test function: the most specific level that the test's evidence supports).

**Verdict per row:** *agree*, or the level, requirement or scenario it should name.

| # | Chunk | Test | Level | Capability | Requirement | Scenario | Confidence | Evidence | Owner's verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1 | B | `tests/unit/api/test_transactions_route.py::test_a_delete_with_a_content_type_is_refused_with_its_index` | requirement | rp-service-api | A batch operation carries a JSON-LD body |  | high | name; requirement text (a DELETE with a content_type answers 422 with its index) |  |
| 2 | B | `tests/unit/testkit/test_changed_tests.py::test_a_good_worker_count_is_taken` | requirement | rp-developer-checks | The tests of the changed files run on their own |  | high | name; requirement text (at most PYTEST_CHANGED_N workers) |  |
| 3 | B | `tests/unit/testkit/test_selection_data.py::test_the_messages_are_the_decided_ones` | requirement | rp-developer-checks | The tests of the changed files run on their own |  | medium | spec: data absent when packages differ; covered code (MESSAGES) |  |
| 4 | B | `tests/unit/testkit/test_run_queue.py::test_alone_the_token_equals_the_workers_rule` | requirement | rp-developer-checks | The unit and feature tests run in parallel |  | high | name; docstring TC-0; spec: the worker count rule |  |
| 5 | B | `tests/unit/api/test_write_transformers_route.py::test_a_json_ld_body_is_derived_as_its_json_and_stored_as_the_json_is` | scenario | rp-service-api | A consumer derives slots on the generic writes | a JSON-LD body is derived as its JSON | high | name; spec scenario text |  |
| 6 | B | `tests/unit/api/test_write_transformers_route.py::test_a_json_ld_replace_keeps_the_part_it_names` | scenario | rp-service-api | A consumer derives slots on the generic writes | a JSON-LD replace keeps its named parts | high | name; spec scenario text |  |
| 7 | B | `tests/unit/testkit/test_selection_data.py::test_seed_without_a_command_is_a_usage_error` | requirement | rp-testkit | A project queues and selects its tests with the testkit |  | medium | exit codes are the testkit's; covered code (selection_data.main) |  |
| 8 | B | `tests/unit/api/test_transactions_route.py::test_json_ld_and_json_operations_share_a_batch` | scenario | rp-service-api | A batch operation carries a JSON-LD body | JSON-LD and JSON operations in one batch | high | name; spec scenario text |  |
| 9 | B | `tests/unit/api/test_collection_members_route.py::test_a_deep_read_of_three_levels` | scenario | rp-service-api | The router serves a collection's members | a deep read of three levels | high | name; setup matches |  |
| 10 | B | `tests/unit/api/test_kit_without_identity.py::test_a_consumer_route_that_uses_the_missing_identity_answers_an_internal_error` | scenario | rp-identity | A kit may be built without an identity | the fault reaches a route | high | name; setup matches |  |
| 11 | C | `tests/unit/tooling/test_lanes.py::test_the_seed_writes_its_own_data_file` | requirement | rp-developer-checks | The lead seeds the test selection of a worktree |  | medium | covered code (seed data file replaced in one step) |  |
| 12 | C | `tests/unit/collaboration/test_assignee_release_service.py::test_a_retry_that_finds_nothing_to_release_stores_no_record_and_warns_nothing` | requirement | rp-workflow | Losing read access releases an assignment |  | high | name; spec text a root that loses a race is tried once more; covered code (release_unreadable) |  |
| 13 | C | `tests/unit/tooling/test_lanes.py::test_test_changed_runs_the_module_and_falls_back_on_75_only` | requirement | rp-developer-checks | The tests of the changed files run on their own |  | medium | docstring (agent-test-control PD-4); text (fallback to make test-fast) |  |
| 14 | C | `tests/unit/persistence/test_session_dependent_cascade.py::test_the_cascade_is_a_span_inside_the_commit_that_names_no_part` | requirement | rp-observability | The toolkit's own work is traced |  | medium | spans carry no identifiers (PD-10); span inside commit span |  |
| 15 | C | `tests/unit/access/test_access_roles.py::test_a_key_given_twice_is_an_invalid_role_definition` | scenario | rp-access | The role definitions file is read as UTF-8 and refused whole when it cannot be | a key given twice | high | name; spec scenario text; covered code (load_role_definitions) |  |
| 16 | C | `tests/unit/tooling/test_check_docs.py::test_a_target_outside_the_root_is_broken_and_only_an_inside_one_is_fixed` | scenario | rp-developer-checks | Relative links in the living specs resolve | the fixer repairs the depth | high | name (part: a target outside the root is broken); spec id delivery-tooling-fixes T3 T4 F-1 |  |
| 17 | C | `tests/unit/collaboration/test_find_adversarial.py::test_find_items_refuses_a_dotted_slot_even_with_a_list_value` | requirement | rp-service-api | A consumer rule finds the aggregates that hold a value |  | high | name; spec text a dotted slot path raises BadQuery |  |
| 18 | C | `tests/unit/persistence/test_mapper_lang_string.py::test_the_titles_come_back_in_one_order_whatever_the_order_they_were_added_in` | capability | rp-aggregate-store |  |  | medium | covered code (Mapper list order); no requirement states the order of an aggregate's list |  |
| 19 | C | `tests/unit/persistence/test_mapper_lang_string.py::test_a_boolean_slot_round_trips_as_before` | capability | rp-aggregate-store |  |  | medium | name; covered code (Mapper); no requirement states the plain slot kinds |  |
| 20 | C | `tests/unit/tenancy/test_session_activity.py::test_a_second_commit_of_the_same_served_command_is_refused_as_today` | scenario | rp-messages | Activity records are kept | a reused activity IRI | high | name; given and when match; Conflict names the IRI |  |
