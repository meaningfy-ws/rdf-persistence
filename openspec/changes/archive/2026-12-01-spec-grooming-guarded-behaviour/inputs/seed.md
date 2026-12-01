# Seed of spec-grooming-guarded-behaviour (secondary; never deleted or groomed)

Source: GitHub issue #635, copied verbatim from `temp/issues/635.md` of the main checkout on
2026-12-01 (created 2026-12-01T09:07:16Z; no comments). Issue #632 was its duplicate and is closed.
The direction was decided by the owner in the archived change `tooling-and-changelog-hygiene`
(DEC-5, DEC-6; `openspec/changes/archive/2026-12-01-tooling-and-changelog-hygiene/proposal.md`),
the overlap boundary by the lead in `delivery-tooling-fixes` D-13
(`openspec/changes/archive/2026-11-30-delivery-tooling-fixes/design.md`).

---

# #635 docs: groom the specs for behaviour the tests guard but no requirement states
created 2026-12-01T09:07:16Z



## Why

Mapping every test to the specs (`delivery-tooling-fixes`, PR #581) left 23 tests at the
`capability` level: each guards behaviour that no requirement of its capability states. A reader
of the specs cannot learn that behaviour, and `check-map` cannot tell whether a change to it is
intended. The mapping also found two capabilities, `rp-testkit` and `rp-developer-checks`, that
both state parts of the test queue and planner.

Raised by #584 (items 18 and 19), decided by the owner in `tooling-and-changelog-hygiene`
(DEC-5, DEC-6). The grooming runs by `spec-stewardship`.

## What

### 1. Behaviour no requirement states (23 rows)

For each group: write the requirement (and its scenarios) the tests guard, or decide that the
behaviour is an implementation detail and say so in the row's evidence. Then re-map the rows.

**rp-aggregate-store** (5): the plain slot kinds round-trip, a reference slot is left as it was,
and the order of an aggregate's list.

| Test |
|---|
| `tests/unit/persistence/test_mapper_lang_string.py::test_a_book_of_every_other_slot_kind_round_trips_as_before` |
| `tests/unit/persistence/test_mapper_lang_string.py::test_a_boolean_slot_round_trips_as_before` |
| `tests/unit/persistence/test_mapper_lang_string.py::test_a_scan_reference_is_left_as_it_was` |
| `tests/unit/persistence/test_mapper_lang_string.py::test_an_iri_among_the_objects_of_a_string_slot_does_not_break_the_order` |
| `tests/unit/persistence/test_mapper_lang_string.py::test_the_titles_come_back_in_one_order_whatever_the_order_they_were_added_in` |

**rp-generation** (9): the schema-load cache (7), the served schemas built once per process, the
`rp_loaded_graph` hard check.

| Test |
|---|
| `tests/generator/unit/test_ext_typescript.py::test_the_served_schemas_are_built_once_per_process` |
| `tests/generator/unit/test_hard_check.py::test_rp_loaded_graph_on_a_slot_takes_a_boolean_only` |
| `tests/generator/unit/test_schema_load_cache.py::test_a_file_whose_stat_changed_is_parsed_again` |
| `tests/generator/unit/test_schema_load_cache.py::test_a_second_view_of_an_unchanged_import_is_served_from_the_cache` |
| `tests/generator/unit/test_schema_load_cache.py::test_an_import_read_with_a_base_folder_is_kept_as_pickled_bytes_and_keeps_its_source_file` |
| `tests/generator/unit/test_schema_load_cache.py::test_the_cache_is_off_outside_the_block` |
| `tests/generator/unit/test_schema_load_cache.py::test_the_private_hbreader_attribute_the_cache_sets_still_exists` |
| `tests/generator/unit/test_schema_load_cache.py::test_the_process_cache_lives_for_one_run_so_a_same_size_edit_is_seen_by_the_next` |
| `tests/generator/unit/test_schema_load_cache.py::test_two_views_do_not_share_the_schemas_they_hold` |

**rp-metamodel** (2): the `rp_loaded_graph` annotation tag, the plumbing IRIs.

| Test |
|---|
| `tests/unit/schema/test_schema_structure.py::test_the_metamodel_declares_rp_loaded_graph_with_its_description` |
| `tests/unit/schema/test_vocabulary.py::test_a_plumbing_iri_is_its_literal_iri_in_the_metamodels_namespace` |

**rp-service-api** (5): the documents' body rules (internal slots, the size bound, the field
names) and the read and write models `ListRequest`, `AggregateHead`.

| Test |
|---|
| `tests/unit/api/test_documents.py::test_a_json_ld_body_setting_an_internal_slot_is_refused` |
| `tests/unit/api/test_documents.py::test_a_plain_body_is_a_json_object_within_the_bound` |
| `tests/unit/api/test_documents.py::test_the_field_names_of_a_class_are_its_json_names_without_the_internal_slots` |
| `tests/unit/api/test_referrer_page.py::test_a_list_request_pages_with_typed_defaults` |
| `tests/unit/api/test_referrer_page.py::test_an_aggregate_head_without_head_version_fails` |

**rp-tenancy** (1): the caller's access is what the tenant record holds.

| Test |
|---|
| `tests/unit/tenancy/test_tenancy.py::test_caller_access_is_what_the_record_holds` |

**rp-uml-import** (1): a model holds compositions and diagrams.

| Test |
|---|
| `tests/generator/unit/test_uml_records.py::test_a_model_holds_compositions_and_diagrams` |

**Three more, from `tooling-and-changelog-hygiene`'s re-judging** (DEC-9, D-7): two `none`
rows that a capability holds, and one row moved off the value requirement.

| Capability | Test |
|---|---|
| rp-iri-policy | `tests/unit/iris/test_iris.py::test_an_iri_rule_breach_is_an_invalid_iri_and_still_a_value_error` |
| rp-iri-policy | `tests/unit/iris/test_iris_policy.py::test_an_iris_is_frozen` |
| rp-aggregate-store | `tests/unit/persistence/test_mapper_values.py::test_two_equal_literals_in_a_list_come_back_as_one_value` |

### 2. rp-testkit and rp-developer-checks overlap

Both capabilities state parts of the test queue and the test planner, so a test of either can be
mapped to both. Proposal (the boundary `delivery-tooling-fixes` D-13 applied while mapping):
**rp-testkit owns the planning, the pytest runs, the exit codes and the locks; a
rp-developer-checks requirement wins only where its text states the asserted property** (for
example the worker count, `PYTEST_WORKER_MB`, unsound selection data). Grooming moves each
overlapping statement to the capability that owns it under that rule, and re-maps the rows that
change.

## Done when

Each of the 26 rows names a requirement or carries a reason in its evidence; the overlap is
removed from one of the two capabilities; `make check-map` exits 0.

Refs: #584


