# Design: review-floor-sweep

> Derives from: EPIC `review-floor-sweep` (`proposal.md`; #620, #608, #607, #516). DEC-1 to DEC-6
> are cited, not restated. D-n are decided by the owner on 2026-12-01, as recommended. Items and
> anchors: [inputs/triage.md](inputs/triage.md); exact texts and signatures:
> [inputs/design-details.md](inputs/design-details.md). No `rp-manifest.json` input or schema
> changes: no `make generate`.

**Goals:** the triage's 26 "b" items; the MODIFIED requirement; every existing test unchanged
unless a task names it. **Non-Goals:** the No-gos; any change of what a route, method or check answers.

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

## Algorithm / approach

Worked example (D-6). A batch `[POST books, a PUT of shelves with no id]`: `mark(0)`, `mark(1)`,
`_written_class` refuses: 422, `Operation-Index: 1`, as today. A good batch: `mark(None)` after
planning; `write_all` calls `at(0)`, `at(1)`, `at(None)`; a commit `Conflict` naming the shelf
calls `at(1)`: 409, `Operation-Index: 1`, as today.

Worked example (D-5). Flat policy: shelf created at `T/<id>`; `…/books/<id>/transitions` asks
`T/<id>`, a `Shelf`: 404; the shelf's graph unchanged.

| Don't | Do instead | Why |
|---|---|---|
| Change a message while refactoring | keep each text byte for byte | existing tests prove no change |
| Move `_written_class`'s id check | `if … raise` in place (D-6) | the order decides the `detail` (A-1) |
| Fix what T8 finds | stop, report | DEC-6 |
| Hand-edit a generated file | none is touched | No-gos |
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
| `in-use` body validated as base `Problem` | `isinstance(…, InUseProblem)` | `model` (D-9) | T10 |

## Risks / Trade-offs

- **RISK-1** #630 splits `router.py`/`aggregates.py` first. Medium; a rebase. Stage 2 last
  (DEC-5); re-apply D-6/D-7 on the new layout.
- **RISK-2** #635 edits the same requirement or the map. Medium, low impact. The second to merge
  re-copies the living block.
- **RISK-3** T8 finds a write that stores. Low; a real defect. Accepted stop, new issue (DEC-6).
- **RISK-4** The `in-use` body does not fit its model. Low; reported, not fixed here.
- **RISK-5** A consumer calls `DocumentApi.transitions` with `caller`. Very low (not public). Accepted.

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

Moved or rewritten: the folder case leaves `test_a_too_deep_spec_link_is_reported` (unit lane,
same claim, own name); the "another class" and "a deleted book" tests are rewritten in place
(unit lane, now prove what their names claim).

## Open Questions

None. The owner answered `inputs/qa.md` Q-1 to Q-10 on 2026-12-01, as recommended.
