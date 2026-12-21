# Hand-over: delete-with-referenced, after stage 1

**Close, step 1 (accept):** `evidence/acceptance.md` written under the standing accept; every
criterion of the report reads pass. Next: the docs decision (`reference/rules-and-checks.adoc` has
no row for the delete's referrer refusal or the mark: owed), then archive with spec sync, then
closeout.

## Done

- **Stage 1, the only stage** (tasks 1.1 to 1.7, branch `feat/delete-with-referenced-1`): the
  `rp_delete_with_referenced` slot annotation and its generator check (DEC-1, DEC-3); the toy
  auditors (`Auditor`, `Audit.led_by`, `AuditResult.checked_by`); the mark read into the
  dependence link (`swept_pointers`, `swept_classes`); the delete sweeps the marked records with
  the root they name, all or nothing, before the referrer guard (DEC-2); the route and Fuseki
  tests; the docs (`howto/model.adoc`, `howto/store-and-read.adoc#refuse-referenced`) and the
  CHANGELOG. Delivered as seven builder commits plus a fix pass. D-1 in
  `evidence/decisions-log.md`.
- **Stage 1 gates:** local `make check-all` PASS on the PR head (13469 unit, 3009 generator, 565
  feature passed, one run after the fixes); `make test-containers` PASS (483 passed, on the head
  before the closer's test-only fixes; no adapter code changed after). GitNexus
  `detect_changes` against `develop`: risk medium, no HIGH or CRITICAL.

## Decided since the PLAN

- D-1 (`evidence/decisions-log.md`): how stage 1 was delivered. No other decision.

## Open

None.

## Next

**Accept `delete-with-referenced`** (the owner's only). The acceptance report
`evidence/acceptance-report.md` (the close PR) shows all 13 criteria passing, each test run on
`develop` on 2026-12-21. Once the owner has said `accept` and the close PR is merged, a fresh
session adds `evidence/acceptance.md` and merges it after the local gates; then the docs stage
(`reference/rules-and-checks.adoc` does not mention the annotation, so it is probably owed: decide
and write `evidence/docs-owed.md`); then the archive (spec sync per spec-stewardship) and the
close-out. Do not merge the close PR before the owner accepts. The criteria and their evidence:

- DEC-1, the annotation: `tests/unit/core/test_annotations.py::test_rp_delete_with_referenced_is_an_annotation_the_toolkit_reads`,
  `tests/generator/unit/test_hard_check.py::test_rp_delete_with_referenced_on_a_slot_takes_a_boolean_only`.
- DEC-3, the generator checks it: `tests/generator/unit/test_dependence_check.py` (class that
  depends on nothing, slot that is no reference, the pointer slot, a subclass that marks unlike
  its base, a multivalued reference passes).
- DEC-2, all or nothing under the caller's access: `tests/unit/persistence/test_session_delete_with_referenced.py`
  (`test_a_record_the_caller_may_not_delete_refuses_without_an_iri`,
  `test_an_unmarked_referrer_refuses_and_nothing_is_removed`).
- #967 case 1, the records go with B: `test_removing_the_root_removes_the_marked_records_in_one_request`
  and, on Fuseki, `tests/integration/store/test_dependent_aggregates.py::test_it_removing_a_root_removes_the_marked_record_and_its_part`.
- #967 case 2, another referrer still refuses: `test_an_unmarked_referrer_refuses_and_nothing_is_removed`,
  route `test_the_route_refuses_for_an_unmarked_referrer`.
- #967 case 3, a record the caller may not delete: `test_a_record_the_caller_may_not_delete_refuses_without_an_iri`,
  route `test_the_route_refuses_without_the_right_on_a_result`.
- A root that does not refuse still takes its records: `test_a_root_that_does_not_refuse_still_takes_its_marked_records`.
- A record naming two roots: `test_a_record_naming_two_roots_goes_with_the_first_removed`; a record
  reached by pointer and by mark goes once: `test_a_record_reached_by_pointer_and_by_mark_is_cascaded_once`
  (and on Fuseki).
- A record written after the read, or in the same commit, is a Conflict:
  `test_a_record_written_after_discovery_is_a_conflict_naming_the_root`,
  `test_a_record_added_in_the_commit_that_removes_its_root_is_a_conflict_unsent`.
- The 413 of a swept delete: `test_the_removal_and_the_swept_records_over_max_roots_are_too_large`
  (session level; a route-level test is left, a nit).
- The route deletes an auditor with its results: `tests/unit/api/test_delete_with_referenced_route.py::test_the_route_deletes_an_auditor_with_its_results`.
- No mark, no change: `test_with_no_mark_the_discovery_and_the_guards_are_the_unmarked_ones`.
- Docs: `make check-docs` green; `howto/model.adoc` and `howto/store-and-read.adoc` carry the rule.

## Prompt

Lead the close of the change `delete-with-referenced` of meaningfy-ws/rdf-persistence, per
`epic-delivery` (stage loop, *The close*): read `openspec/changes/delete-with-referenced/handover.md`;
the next step the note names (accept, then docs if owed, then archive); one step per session; work in a new worktree under `.worktrees/`.
