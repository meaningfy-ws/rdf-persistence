# Design: review-floor-sweep

> Derives from: EPIC `review-floor-sweep` (`proposal.md`; #620, #608, #607, #516). DEC-1 to DEC-6
> are cited, not restated. D-n are decided by the owner on 2026-12-01, as recommended. Items and
> anchors: [inputs/triage.md](inputs/triage.md); exact texts and signatures:
> [inputs/design-details.md](inputs/design-details.md). Stages 1 and 2 change no `rp-manifest.json`
> input. Amendment (#643-#645, Q-13 b): D-12 to D-17, stage 3, re-planned on the owner's answers
> of 2026-12-01 (Q-11 to Q-17); DEC-10 (stage 3, MEDIUM) and DEC-9's module decided (Round 3). Stage 3
> edits the toy schema (D-15): lead only, own worktree, `make generate`. Budget: MEDIUM, 12 288 bytes.

**Goals:** the triage's 26 "b" items, #643-#645 and Q-13 b; the MODIFIED requirements; every
existing test unchanged unless a task names it. **Non-Goals:** the No-gos; any other change of
what a route, method or check answers.

## Decisions

Each D-n: the decision here, its texts in [design-details](inputs/design-details.md) under the same id.

### D-1
(620-1, 620-4) A fixer test with the link after a code span; the folder link gets its own test.

### D-2
(620-2) `top` from the parsed sections via `_bracketed`; `[Unreleased]` built from `UNRELEASED`;
`_repeated_headings` extracted. Messages unchanged.

### D-3
(620-3) `checked()` returns report and count; `check` keeps its signature (rejected: changing its
return type, which rewrites every test of it).

### D-4
(608-1 to 608-7, 516-14) Two docstrings and six how-to fixes, texts as listed.

### D-5
(607-1, 2, 4; DEC-3) `served(iri_policy=…)` and a `flat_reviewed` fixture; the "another class"
tests ask an IRI that holds a shelf; "a deleted book" is moved twice first; a principal with
`read` and no role reads the history.

### D-6
(516-6, 7, 8; 607-6) `_version_reader`, `_operation_marker`, `caller` dropped. The `assert`
becomes an `if … raise` with `_written_class`'s text, in place; `_written_class` is untouched,
because its order (class, id, body, content type) decides the `detail`. Rejected (attack A-1):
moving the id check into `_plan`.

### D-7
(516-9) `_new_iri`, `_require_no_parts`, `_replacement` shared by `create`/`replace` and
`_plan`/`_apply`; `_require_class` still runs once per write.

### D-8
(516-3, DEC-6) Six characterisation cases over the three `""` fallbacks; each refused, nothing
stored. A case that stores stops the builder (RISK-3).

### D-9
(516-12) `assert_problem(…, model=Problem)`; proven at run time (mypy skips `tests/`).

### D-10
(607-7, 516-16, 516-2) The move's table gains 403, 406, 413; `serve.adoc#transactions` gains the
settings links, the create-first recipe, the 404 without tenant `read`, and one sentence: a
two-operation commit conflict names the first in `Operation-Index`.

### D-11
(607-3, 608-8, 620-4) Map rows fixed and added; `make check-map` decides.

### D-12
(#645) `fake_session(…, database=FAKE_DATABASE)`, keyword-only, additive.

### D-13
(#644; DEC-7 to DEC-9) One rule: `Documents._most_specific` moves down to a new
`schema/services/specificity.py` (`most_specific`, `served_root`; "descends" is `family`), which
`Documents` delegates to and `collaboration` can import (it must not import `api`). Descent is
compared by class IRI, as `Documents` does. The route names a holder by `most_specific` and
addresses it at that class's own served root (`located`), not `served_class` over all types.

### D-14
(#643) Four route tests and their map rows go; the feature tests prove those scenarios.

### D-15
(Q-12) The toy gains `SpecialShelf` (is_a `Shelf`, no path) and `StudyShelf` (is_a `Shelf`,
`study-shelves`). Lead only: `make generate`, `make refresh-served-golden`, `make refresh-snapshot`;
the tests that enumerate the toy's classes or paths are listed and edited with it.

### D-16
(Q-13 b) `collection_class` takes the view and returns `most_specific` of the graph's collection
types; its four callers keep their logic.

### D-17
(Q-13 b) `located` resolves the path through `served_root`: a served root keeps its own path; a
subclass with no path gets its nearest served ancestor's. Referrers, `in-use` and the route share it.

## Algorithm / approach

Worked example (D-6). A batch `[POST books, a PUT of shelves with no id]`: `mark(0)`, `mark(1)`,
`_written_class` refuses: 422, `Operation-Index: 1`, as today. A good batch: `mark(None)` after
planning; `write_all` calls `at(0)`, `at(1)`, `at(None)`; a commit `Conflict` naming the shelf
calls `at(1)`: 409, `Operation-Index: 1`, as today.

Worked example (D-5). Flat policy: shelf created at `T/<id>`; `…/books/<id>/transitions` asks
`T/<id>`, a `Shelf`: 404; the shelf's graph unchanged.

Worked example (D-13, D-17). A special shelf names book b1. Today `GET …/books/b1/collections` and
`…/referrers` give it class `SpecialShelf` and no address; after, `shelves` and its id, and `GET
…/shelves/<id>` returns it. A holder stored as `Shelf` and `StudyShelf`: today `Shelf`, `shelves`;
after `StudyShelf`, `study-shelves` (design-details D-13, six rows).

| Don't | Do instead | Why |
|---|---|---|
| Change a message while refactoring | keep each text byte for byte | existing tests prove no change |
| Move `_written_class`'s id check | `if … raise` in place (D-6) | the order decides the `detail` (A-1) |
| Fix what T8 finds | stop, report | DEC-6 |
| Hand-edit a generated file | `make generate` after D-15 (lead) | LinkML is the source |
| A fourth "most specific" | `specificity.py` only | one rule (gate run 3, A) |
| Import `api` from `collaboration` | the rule in `schema/services` | layers |
| Compare "nothing changed" by listing | graph compare | brief rule |

## Error matrix

| Failure mode | Detected by | Handling | Test |
|---|---|---|---|
| Fixer offset wrong after a code span | T1 red | report a defect | T1 |
| Changelog refactor changes a message | existing tests | keep texts | T2 |
| `checked` count differs | `test_refresh_map` | one parse | T3 |
| Spec delta loses a scenario | `openspec validate --strict`, diff | copy the whole block | T4 |
| Flat policy breaks another toy route | fixture used by two tests only | scoped fixture | T5 |
| Delete after the moves with a stale `ETag` | 409 | `ETag` of the last move | T6 |
| A direct `read` grant fails the gate | 403/404 | add tenant `read`, still no role | T7 |
| A planned write missing a field stores | T8 graph compare | stop, RISK-3 | T8 |
| The `assert`'s replacement changes status, `detail` or index | batch shape tests | same text, order kept | T9 |
| No id and no body | 2.2's case: `detail` names the id rule | order kept | T9 |
| Dropping `caller` drops authentication | T11; OpenAPI golden | gate depends on the caller | T11 |
| `_replacement` checks the class twice | review | one call | T9 |
| Holder typed with a class and its parent | D-13 table | the leaf, its served root | T13b |
| Subclass holder or referrer with no path of its own | no address today | nearest served root | T13a, T16 |
| A served root's address moves after D-17 | `located` tests, referrer route tests | a root resolves to itself | T16 |
| Collection with two types decoded as the parent | graph order | `most_specific` | T15, T15b |
| `Documents` answers differently after delegating | `test_documents.py` | same rule | T17 |
| A test enumerating the toy goes red after D-15 | `make check-all` | edit it in 3.1 | D-15 table |
| `specificity.py` becomes a manifest input | `make check-freshness` | not imported by the generator or `schema_structure.py` | 3.2 |
| `in-use` body validated as base `Problem` | `isinstance(…, InUseProblem)` | `model` (D-9) | T10 |

## Risks / Trade-offs

- **RISK-1** #630 splits `router.py`/`aggregates.py` first. Medium; a rebase. Stage 2 last
  (DEC-5); re-apply D-6/D-7 on the new layout.
- **RISK-2** #635 edits the same requirement or the map. Medium, low impact. The second to merge
  re-copies the living block.
- **RISK-3** T8 finds a write that stores. Low; a real defect. Accepted stop, new issue (DEC-6).
- **RISK-4** The `in-use` body does not fit its model. Low; reported, not fixed here.
- **RISK-5** A consumer calls `DocumentApi.transitions` with `caller`. Very low (not public). Accepted.
- **RISK-6** A client keyed on a subclass holder's parent name (#644). Low; *Fixed* entry
  (accepted by the owner, Q-16).
- **RISK-7** `generic-api-client-types` regenerates the same toy goldens. Medium; a rebase. Never
  hand-merge a generated file: take `develop`'s side, `make generate` and the refresh targets again.
- **RISK-8** A collection stored with two types is now taken as the subclass (D-16): its decoding,
  the holders the C-1 check sees and the collections the cycle walk follows. Low (the write path
  writes one type); *Fixed* entry names it.

## Tests

Unit tier unless named; new tests seen red first where they can be (T8 is a characterisation).

| Id | Proves | File |
|---|---|---|
| T1 | link after a code span fixed; folder link reported | `tests/unit/tooling/test_check_docs.py` |
| T2 | changelog checks unchanged (existing) | same |
| T3 | same pass line and count; `checked` | `tests/unit/tooling/test_refresh_map.py` |
| T4 | the new scenario: the two skip tests, re-mapped | `tests/unit/collaboration/test_collaboration_cascade.py` |
| T5 | 404 for an IRI holding a shelf (move, history) | `tests/unit/api/test_transition_route.py`, `test_transitions_route.py` |
| T6 | a book moved twice, deleted: 404 | `test_transitions_route.py` |
| T7 | `read`, no edge role: reads the history | `test_transitions_route.py` |
| T8 | six missing-field cases store nothing | `tests/unit/api/test_write_all.py` |
| T9 | batch, routes, `Aggregates` tests unchanged | `test_transactions_route.py`, `test_write_all.py`, `test_transition_route.py`, feature `test_write_transactions.py` |
| T10 | `in-use` validated, `InUseProblem` returned | `tests/unit/api/test_delete_in_use.py` |
| T11 | history route 401 without a token | `test_transitions_route.py` |
| T12 | `fake_session` writes the database given | `tests/unit/testkit/test_fakes.py` |
| T13a | feature: holder class and address over HTTP (D-13 rows 1-3) | `tests/feature/collection_holder_class.feature` |
| T13b | two-type holders (D-13 rows 4-6) | `tests/unit/api/test_collection_holder_class.py` (new) |
| T14 | trimmed file green; feature lane unchanged | `test_collections_route.py` |
| T15 | `collection_class` most specific | `tests/unit/collaboration/test_collection_class.py` (new) |
| T15a | feature: a nesting special shelf holds its own kind only | `tests/feature/subclass_holders.feature` |
| T15b | a two-type nested collection accepted, decoded and cascade-deleted as the subclass | `test_collection_class.py` |
| T16 | `located` via `served_root`; feature: referrers' address | `test_referrer_location.py`, `subclass_holders.feature` |
| T17 | `most_specific` (shared `class_uri` → None), `served_root`; `Documents` unchanged | `tests/unit/schema/test_specificity.py` (new), `test_documents.py` |

Moved or rewritten: the folder case leaves `test_a_too_deep_spec_link_is_reported` (unit lane,
same claim, own name); the "another class" and "a deleted book" tests are rewritten in place
(unit lane, now prove what their names claim). D-14's dropped tests: the feature lane, same
scenarios (design-details D-14).

## Open Questions

The owner answered Q-1 to Q-17 on 2026-12-01 (Q-12 and Q-13 changed from the recommendation),
and Round 3 (Q-18 to Q-20) the same day, as recommended (`inputs/qa.md`).

## Delivery decisions

The lead's, recorded during delivery (R-0007); the owner may overrule any.

### D-18
(Review set, P-0005.) Each stage gets one grouped review pass of L2 and L3; the full review (L1,
L2 and L3 as separate passes, L4 and L5 as one) runs once, on stage 3's PR, the epic's last.
`tasks.md`'s "SMALL: one pass" (1.6, 2.4) predates DEC-10 and reads as this pass.

### D-19
(Impact, stage 3.) GitNexus rates `Documents._most_specific` CRITICAL (2 direct callers, 11
flows: every read and write route). Task 3.2 keeps its logic (it delegates to `most_specific`); the
owner chose on 2026-12-02 to proceed as planned, proven by `test_documents.py` unchanged, T17 and
`make check-all`.

### D-20
(Impact, stage 2.) GitNexus rates `DocumentApi._version_of` CRITICAL (4 direct callers, 8 write
flows) and `Aggregates.replace` HIGH. The owner chose on 2026-12-02 to add an adversarial tester on
the diff of 2.2 and 2.3, after 2.3, attacking `If-Match` and the batch's refusal order; its
findings are decided with the review's, under the floor.

### D-21
(Stage 3, as built.) Two enumerations of the toy the D-15 table missed, fixed with it:
`test_openapi.py`'s cascade 409 (`InUseProblem`) set gains `study-shelves`;
`test_write_guards.py`'s "a class with no subclass" names `Author` (`Shelf` has two now). T17
was written after `specificity.py`, so not seen red (its red is the missing module). Observed by
the 3.4 builder, not changed (out of scope, as before the change): a `StudyShelf` created through
`POST …/shelves` gets a `shelves/` IRI, while its address is `study-shelves/<id>`, which answers
404 under the nested IRI policy; the steps create a study shelf through its own route.

### Stage 3: the epic's full review (D-18: L1, L2, L3, L4+L5)
Accepted, re-labelled Critical, one fix pass:
- **F1** (L4+L5-W2, L3-S3, L1 note) `Documents._most_specific` stops using `Documents._family` and `most_specific` rebuilds family IRIs per candidate pair, on every read and write route (D-19's path), against D-13's Cost note. Fix: `most_specific` computes each candidate's family IRIs once, and takes an optional source of them so `Documents` keeps its table.
- **F2** (L4+L5-W1) `served_root`'s `roots` has no caller; the Cost note citing it is false. Fix: drop it.
- **F3** (L2-W1) `architecture/api.adoc`, `howto/reverse-references.adoc`, `user-manual/store-and-read.adoc`, `reference/http-api.adoc`, `howto/reference-collections.adoc` state the old rule (an address only for a served root; the first collection class). Fix: the D-13/D-17 rule in each.
- **F4** (L2-W2) "of two unrelated served roots, the first by name" has no test. Fix: one T17 case.

Under the floor: L2-W3 (a `limit=1&offset=1` window after hiding, dropped with #643's tests: the signed-off feature is not edited); L2-S1 and D-21's observation (a `StudyShelf` created through `/shelves` is addressed at `study-shelves`: a follow-up issue proposed to the owner); L2-S2 (T17 not seen red, D-21); L3-S1 and L4+L5's note (`aggregate_validators._most_specific`, an older stricter rule outside the epic: a follow-up issue proposed); L3-S2/L4+L5-S2 (`served_root` shares a name with `Listings.served_root`); L4+L5-W3 (the id-rule text twice, as D-6 decided); L4+L5-S1 (one `class_iri` helper); L4+L5-S3 (`collection_class` over type IRIs). L1: no finding.

### Stage 2 review (L2+L3, D-18; tester D-20)
- **S2-W1, re-labelled Critical (accepted):** the kept probe `test_a_write_all_of_another_class_is_not_found_before_its_parts_are_judged` proves "nothing written" by counting store updates; the "Don't" table asks for a graph compare. Fix: assert with `same(before, snapshot)` as `test_write_all.py` does; moving the probe beside its kin there is the fixer's means (S2-S1 folds in).
- Under the floor: S2-S2 `DocumentApi._version_of`'s docstring repeats `_version_reader`'s.
- Tester: 16 probe cases in 6 tests, 0 findings; 5 tests (14 cases) deleted in the sort (each repeated a behaviour existing tests prove).
- After the fix pass (P-0049): the fixed test file, `make lint check-quality` and `make check-map`, not a second `make check-all`: the fix touches one test file. It was not enough: the fix imported a test module, which only `tests/unit/tooling/test_no_cross_test_imports.py` (in `make check-all`) catches; red on `develop` from #687 until #689.

### Checkers of stages 1 and 2 (late, after the archive, 2026-12-02)
- Stage 1 (#676): pass, no finding. Stage 2 (#687): pass; one finding for the owner: the fix-pass gate P-0049 allows (`make lint check-quality`) does not run `test_no_cross_test_imports`, so a fix that adds an import is not covered (the incident above).

### Stage 1 review (L2+L3, D-18): no Critical; under the floor
- S1-W1 T11 asserts 401 and the content type, not the problem `type` (`test_transitions_route.py:140`): the status already proves authentication.
- S1-W2 the generator lane re-run after a time limit: a gate state, not a defect; settled before the PR.
- S1-S3 `graph_stored` a third way to read a stored graph (`transition_scene.py:54`).
- S1-S4 the "another class" set-up repeated in two tests.
- S1-S5 `assert_problem` not generic on `model`, so callers narrow with `isinstance`.
- S1-S6 the move's status table puts 406 and 413 after 409 (`workflow.adoc:237-239`).
