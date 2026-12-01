# Attack on the PLAN: review-floor-sweep (planner, 2026-12-01)

Each counterexample, what it breaks, and where it went.

| Id | Input, state or order under which the PLAN fails | Outcome | Went to |
|---|---|---|---|
| A-1 | D-6 first moved `_written_class`'s id check into `_plan`. A batch operation `PUT` with no id and no body: `_written_class` runs class, id, body, content-type checks in that order, so today the `detail` is the id rule; after the move it would be the body rule. Same status, different text: a behaviour change. | flaw, fixed | D-6 rewritten (the `assert` becomes an `if … raise` in place; `_written_class` untouched); task 2.2 pins the order with a characterisation case; anti-pattern row; error-matrix row |
| A-2 | T5's red-first check was "a GET of the shelf's own location is 200": green under both policies, so it proves nothing about the flat one. | flaw, fixed | D-5 and task 1.4: assert the book route's IRI equals the shelf's IRI (red under the default policy) |
| A-3 | D-2's `top` from `sections`: a `## ` heading without brackets (none today, `CHANGELOG.md:8,10`) would be taken as a version. | flaw, fixed | D-2: `_bracketed` skips it, as the old regex did |
| A-4 | Dropping `caller` (607-6) could drop authentication if `gate.aggregate` did not depend on `gate.caller`. Read: it does (`rdf_persistence/api/entrypoints/auth.py:96`). No 401 test of the history route exists. | gap, covered | T11 written in stage 1, kept green in stage 2; served OpenAPI golden in `make check-all` |
| A-5 | D-5's "no edge role" reader: a `reader` role carries the `in_review` edges in `REVIEW_FOR_REVIEWERS`; a direct `read` grant on the book alone may not pass the tenant gate. | assumption | D-5 allows the tenant `read` grant too (still no role, so no edge); error-matrix row |
| A-6 | 516-3: a `PUT` without `planned_iri` on a class with no descendants skips `_replace_class`'s read, parses a body rooted at `""`, and reaches `_apply`'s `get_graph("")`. If `get_graph("")` answered an empty stored graph instead of refusing, the replace could write. | assumption that sinks DEC-6 if false | RISK-3: the test proves it; a store stops the task, a new issue (tasks.md todo) |
| A-7 | #630 splits `router.py` between stage 1 and stage 2. | order risk | RISK-1: stage 2 last; re-apply D-6/D-7 on the new layout |
| A-8 | #635's spec grooming adds a scenario to the same cascade requirement; whichever merges second overwrites the other's MODIFIED block. | order risk | RISK-2: the second re-copies the living block |
| A-9 | `assert_problem`'s new `model` parameter switched in an integration test that a builder cannot run (it needs containers). | lane gap | D-9 and task 1.5: unit and feature lanes only |
| A-10 | The map allows several rows per test? If not, the two new `scenario` rows for one parametrised test fail `make check-map`. Read: duplicates exist today (`cut -d, -f1 scenario-map.csv \| sort \| uniq -d` lists three). | assumption, holds | D-11 |
| A-11 | The new spec scenario is not what the existing tests prove (wrong moment). Read both: `test_a_member_that_is_already_gone_is_skipped` removes b9 before the cascade; `…goes_after_the_heads_is_skipped_too` removes it between the head read and the removal; both assert the shelf and b1 are gone. Both are "before the cascade added its removal". | assumption, holds | spec delta |

The assumption which, if false, sinks the PLAN: **nothing in the b set changes behaviour** (DEC-2).
A-1 was the one place it was false; the rest are refactors pinned by unchanged tests, texts and
docs.
