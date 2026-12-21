# Acceptance report: delete-with-referenced

Checked 2026-12-21 on `develop` at 8304105d2 (after PR #1129). Verdict by the lead: every
criterion passes.

## 1. In short

A record that names two roots, such as an audit result that depends on one root and only points at
another, used to block the delete of the second root, and the caller had to remove the record by
hand first (#967). A model author can now mark that pointer with `rp_delete_with_referenced: true`.
Deleting the root then removes the marked records in the same request, under the caller's own
rights, and still refuses if any unmarked record points at the root.

## 2. What was done

One stage, [PR #1129](https://github.com/meaningfy-ws/rdf-persistence/pull/1129): the annotation
and its generator check; the toy example's auditors for testing; the delete sweeping marked records
before the guard that refuses a referenced root; route and triple-store tests; the how-to pages and
the CHANGELOG.

## 3. How it was done

The mark is model data read by the existing dependence code, not a hook. The delete adds the marked
records to its removal set, all or nothing, then lets the referrer guard judge what is left. The
generator rejects the mark anywhere it could not mean anything.

## 4. Decisions to vet

None open. DEC-1 to DEC-3 are the shaping decisions of `proposal.md`; D-1 in
`decisions-log.md` records only how the stage was delivered.

## 5. Demo and assessment

No demo: SMALL appetite, no screen. The check is the tests below, run on `develop` on 2026-12-21
(unit, generator and route tests: 296 passed, 0 failed; the two triple-store tests, run against a
Fuseki container: passed; `make check-docs`: passed).

| # | Criterion | Evidence (each test exists on `develop` and passes) | Result |
|---|---|---|---|
| 1 | DEC-1: the annotation exists and takes a boolean only | `tests/unit/core/test_annotations.py::test_rp_delete_with_referenced_is_an_annotation_the_toolkit_reads`; `tests/generator/unit/test_hard_check.py::test_rp_delete_with_referenced_on_a_slot_takes_a_boolean_only` | pass |
| 2 | DEC-3: generation fails on a class with no `rp_dependent_on`, a slot that is no reference, the pointer slot, a subclass that marks unlike its base; a multivalued reference passes | `tests/generator/unit/test_dependence_check.py` (whole file) | pass |
| 3 | DEC-2: all or nothing, under the caller's access | `tests/unit/persistence/test_session_delete_with_referenced.py::test_a_record_the_caller_may_not_delete_refuses_without_an_iri`, `::test_an_unmarked_referrer_refuses_and_nothing_is_removed` | pass |
| 4 | #967 case 1: the records go with the root | `test_session_delete_with_referenced.py::test_removing_the_root_removes_the_marked_records_in_one_request`; Fuseki: `tests/integration/store/test_dependent_aggregates.py::test_it_removing_a_root_removes_the_marked_record_and_its_part` | pass |
| 5 | #967 case 2: another referrer still refuses | `test_an_unmarked_referrer_refuses_and_nothing_is_removed`; route: `tests/unit/api/test_delete_with_referenced_route.py::test_the_route_refuses_for_an_unmarked_referrer` | pass |
| 6 | #967 case 3: a record the caller may not delete refuses | `test_a_record_the_caller_may_not_delete_refuses_without_an_iri`; route: `test_the_route_refuses_without_the_right_on_a_result` | pass |
| 7 | A root that does not refuse still takes its marked records | `test_a_root_that_does_not_refuse_still_takes_its_marked_records` | pass |
| 8 | A record naming two roots goes with the first removed; a record reached by pointer and by mark goes once | `test_a_record_naming_two_roots_goes_with_the_first_removed`; `test_a_record_reached_by_pointer_and_by_mark_is_cascaded_once`; Fuseki: `test_dependent_aggregates.py::test_it_a_record_reached_by_pointer_and_by_mark_goes_once` | pass |
| 9 | A record written after the read, or in the same commit, is a Conflict | `test_a_record_written_after_discovery_is_a_conflict_naming_the_root`; `test_a_record_added_in_the_commit_that_removes_its_root_is_a_conflict_unsent` | pass |
| 10 | The 413 limit counts the swept records | `test_the_removal_and_the_swept_records_over_max_roots_are_too_large` (session level) | pass |
| 11 | The route deletes an auditor with its results | `test_delete_with_referenced_route.py::test_the_route_deletes_an_auditor_with_its_results` | pass |
| 12 | No mark, no change | `test_with_no_mark_the_discovery_and_the_guards_are_the_unmarked_ones` | pass |
| 13 | Docs carry the rule | `howto/model.adoc` and `howto/store-and-read.adoc#refuse-referenced`; `make check-docs` passed | pass |

## 6. Measurements

No measure defined.

## 7. Left open

- No route-level test for the 413 of a swept delete (a nit from review); the session-level test
  covers the rule.
- `reference/rules-and-checks.adoc`, named in `proposal.md` under Docs, is not in the handover's
  evidence; whether it is owed is for the docs decision at accept.

## 8. Your answer

Reply `accept delete-with-referenced` or `reject delete-with-referenced: <what is wrong>`.
