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

## Amendment (#643, #644, #645), planner, 2026-12-01

| Id | Input, state or order under which the PLAN fails | Outcome | Went to |
|---|---|---|---|
| A-12 | #644 names the subclass, but `located` gives an address only to a served root by its own name: a holder typed `Shelf` and `SpecialShelf` would lose its `shelves` address the moment the name becomes `SpecialShelf`. | flaw, fixed | D-13: the address from `Documents.served_class` (the router's own rule); D-13 table row 2; Q-14 |
| A-13 | A planner-made "most specific" or "nearest served" rule disagrees with `Documents` (mixins, or two served roots): the route names or addresses a holder otherwise than `GET` reads it (gate run 3, A and B). | flaw, fixed | D-13 reuses `Documents.most_specific` and `served_class`, "descends" is `family`; `rp_path` is read from the class's own annotations (`schema_structure.py:75-83`), so table row 3's `SpecialShelf` is not a served root |
| A-14 | Two unrelated collection classes on one head (`Shelf`, `BookCollection`): "most specific" has two leaves. | defined | first by name, as today and as `Documents._most_specific`; D-13 table row 4 |
| A-15 | #643 drops tests whose fixture `held` the kept tests use; or drops a test that is a scenario's only mapping. | checked | the fixture stays (D-14); each dropped test's scenario has its `tests/feature/test_collections_of_route.py::…` row in `scenario-map.csv` |
| A-16 | #643 lowers `make test-unit`'s 80 % floor: the route's code was covered by the dropped unit tests. | low | the kept 403, sees-nothing, 500 and T4 tests run the whole route; `make check-all` decides |
| A-17 | #645's `database` named a database the store lacks: today `fake_session` creates `"fake"` when absent; a served tenant's bucket exists already. | defined | D-12: created when absent, as for `"fake"` |
| A-18 | Stage 3 tasks in parallel would edit `test_collections_route.py` together. | order | 3.4 → 3.5 → 3.6, one builder (tasks.md stage 3 header) |
| A-19 | Q-11 b (#644 out). | moot | the owner chose Q-11 a |

Rows A-12 to A-14 were written against the first plan (`Documents` reused from the router); the
re-plan below supersedes their "went to" where it names `Documents.most_specific` as the home.

## Re-plan on the owner's Round 2 answers (stage 3), planner, 2026-12-01

| Id | Input, state or order under which the PLAN fails | Outcome | Went to |
|---|---|---|---|
| A-20 | `collection_class` and `located` live in `collaboration/services`; reusing `Documents` there would import `api/services` from `collaboration`, inverting `api → collaboration`. | flaw, fixed | the rule moves to `schema/services/specificity.py` (DEC-9, D-13), which both import already |
| A-21 | The rule placed in `schema_structure.py` makes every pytest session stop until `make generate` (a manifest input). | avoided | a new module; 3.2's acceptance: neither the generator nor `schema_structure.py` imports it |
| A-22 | `located` through `served_root` moves a served root's address: a root whose family holds a more specific served root. | checked | `served_root(name)` takes the roots whose family holds `name`; a served root's more specific served subclass does not hold the root's own name, so a root resolves to itself (D-17); T16, the referrer route tests unchanged |
| A-23 | `StudyShelf` is in `Shelf`'s family: `GET …/shelves/{id}` and the shelves listing now also answer study shelves, and the `shelves` POST body becomes a family `anyOf`. | expected | the router already serves a family (`SpecialIssue` under `magazines`); D-15 table names the golden and OpenAPI changes; the lead reads the diff |
| A-24 | A test that enumerates the toy's classes or paths, not found by reading, goes red after `make generate`. | gap, covered | D-15's table is a reading; 3.1's acceptance: `make check-all` green, any other red fixed in 3.1 and added to the table |
| A-25 | Builders start before the lead's `make generate` lands: every pytest session stops on the stale toy manifest. | order | 3.1 is wave A alone, committed before any builder (tasks.md stage 3 note) |
| A-26 | `collection_class`'s red test depends on rdflib's iteration order of two types: may be green today by chance. | accepted | T15 says which order is red, or that it is a characterisation; T15b's decode case is the behaviour proof |
| A-27 | `SpecialShelf` cannot be created over HTTP (the JSON body cannot name a subclass). | fallback | the step stores it as `tests/unit/api/subclass_issue.py:61-68` does (task 3.4) |
| A-28 | `generic-api-client-types` regenerates the same goldens before stage 3. | order risk | RISK-7: take `develop`'s side, regenerate |
| A-29 | A consumer store holds collections with two types: their decode class changes. | low | RISK-8; *Fixed* entry |
| A-30 | `named` lists a two-type referrer twice, even after `located` is fixed. | out of scope | Q-20 (follow-up issue) |

The assumption which, if false, sinks the amendment: **one function of the schema decides a stored
aggregate's class everywhere** (DEC-9). It holds by construction once 3.2 lands: `Documents`,
the route, `located` and `collection_class` call `specificity.most_specific` / `served_root`, which
read only the schema view; 3.2's `ast-grep` check finds one definition.
