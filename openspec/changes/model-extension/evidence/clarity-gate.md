# Clarity gate of model-extension

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`. Acceptance at 8.8 or above (R-0005). At most two runs; run 2
reads only the gaps run 1 listed. The attack (step 7 of `epic-planning`) ran in the same pass as
run 1, by the same fresh reviewer, which read the code, not the planner's conclusions.

run 1, 2026-12-05, 8.35/10, fail (fresh reviewer, read-only, code at `9e2de5aa6`)

| Criterion | Weight | Run 1 |
|---|---|---|
| Actionability | 0.25 | 8.5 |
| Specificity | 0.20 | 8.5 |
| Consistency | 0.15 | 8.0 |
| Structure | 0.15 | 9.0 |
| Disambiguation | 0.15 | 7.5 |
| Reference clarity | 0.10 | 8.5 |

## Run 1: items and fixes

Each blocking item verified in the code by the planner before folding it in.

| # | Item (kind) | Verified | Fix |
|---|---|---|---|
| C1 | A valid extension fails `rp-generate`'s project IRI check: two classes on `oa:Annotation` (blocker) | yes: `checks/project_iris.py:48-54`, `:70-75`, `_is_clash` `:94-97` | D-7 "The project IRI check": an exemption for a toolkit class and its declared extension only; task 3.2 edits `project_iris.py`; TC-3.2-10, -11; error-matrix row |
| C2 | Compact IRIs expanded in `_term` come after the checks that read the raw value (`not_aggregates`, the collection write guard, the validators) (blocker) | yes: `session.py:896-898`; callers before the mapper | D-5 rewritten: `Mapper.expanded` at the start of `UnitOfWork.commit` (`mapper.py:560`), by `holds_iri_value`; the verbs' string arguments and `id` not expanded, stated; DEC-5 and the `rp-aggregate-store` delta follow; TC-1.5-1 to -7; three error-matrix rows |
| C3 | The history's order is lost by the outer SPARQL query; a short page looks like the last (blocker) | yes: no order guarantee across a subquery; rows arrive per triple | D-6: the session returns graphs and the selected count; `Collaboration.history` sorts by `(moment_of, id)`; `History(items, next_offset)`, `HistoryPage.next_offset`; TC-2.1-1, -2, TC-2.2-1, -1b; the `rp-service-api` delta |
| C4 | No test checks an anchored comment against the generated closed shapes | n/a (a missing test) | TC-1.1-6 (pyshacl, worked example 1) |
| C5 | A blank-node subject could pass as an anchor source; an anchored part removed between read and write | yes: `get_graph` holds blank nodes | D-2 step 2 `URIRef` only; two error-matrix rows (the second accepted under DEC-3) |
| C6 | Which class mints an extended comment's IRI | n/a | D-9: minted from `Comment` as today (`discussion.py:292`) |
| C7 | D-10's condition caught stereotype and loaded-graph leave-outs; the class name was the drawn one | yes: `classification.py:42-45`, `:52-59` | D-10 conditions on `drawn_toolkit`, names the toolkit class, matches by `slot_by_uri`; TC-3.6-1, -2 renamed to `Comment.…`, TC-3.6-4; the `rp-uml-import` delta |
| N1 | Citations: `Principal`'s mappings, `hard.py:533`, `classification.py` | yes | corrected in D-4, D-7, D-10 |
| N2 | The history's warning said "as `_decode` does"; `_decode` logs nothing | yes: `aggregate_activities.py:42-51` | D-6 and D-11 say the warning is new |
| N3 | Docs tasks and 0.2 had no `design.md#d-n` anchor | yes | anchors added |
| N4 | Task 0.1 ticked with no evidence file | yes | this file |

run 2, 2026-12-05, 8.85/10, pass under R-0005 (a second fresh reviewer, reading only the rows
above against the code)

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 8.5 | 9.0 |
| Specificity | 0.20 | 8.5 | 9.0 |
| Consistency | 0.15 | 8.0 | 8.5 |
| Structure | 0.15 | 9.0 | 9.0 |
| Disambiguation | 0.15 | 7.5 | 8.5 |
| Reference clarity | 0.10 | 8.5 | 9.0 |

Run 2 found C1 partly closed and two contradictions the fixes made; all small, folded in without a
third run (R-0005):

| # | Gap | Fix |
|---|---|---|
| R2-1 | D-6 gave `Collaboration.history` two return types | D-6: `-> History` |
| R2-2 | Task 3.2's exemption used `extension_of`, created only in 3.4; `_is_clash` has no view | `extension_of` created in task 3.2 (TC-3.4-1 written there); D-7: `project_iri_problems` works out the pairs from its views and passes `allowed_pairs` to `_is_clash` |
| R2-3 | Expanding at `add` dropped a caller's edits after `add` (models allow assignment) | D-5, DEC-5, the `rp-aggregate-store` delta: expansion at the start of `UnitOfWork.commit` (`mapper.py:560`), before every guard, validator and `to_triples`; TC-1.5-7 tests an edit after `add` |
| R2-4 | No test for a blank-node anchor source | TC-1.2-8b |
| R2-5 | How a bare role becomes the IRI D-10 matches | D-10: `_end_name`'s local part; a prefixed role expanded with the model's prefixes; `none` otherwise |
| R2-6 | `discussion.py:291` one line off | `:292` |

No gap is accepted as a `DEC-`; the PLAN proceeds at 8.85 under R-0005. The developer signs off
the spec scenarios at each stage's start (tasks.md § Verification).
