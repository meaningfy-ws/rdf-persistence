> Derives from: EPIC `cascade-refusals-docs` (proposal.md), issue #572. Decisions: DEC-1 to DEC-7 (proposal.md), D-1 to D-6 (design.md).

One stage, one PR, branch `docs/cascade-refusals-docs` off `develop`. Every code task: the test
first, in the unit tier; narrow checks `uv run pytest <file>` and `make lint`; task gate
`make test-changed check-quality`, in the background; commit body
`Refs: cascade-refusals-docs <task> <DEC-n or D-n>`. Builders never commit. No file of this change
is an input of an `rp-manifest.json` (checked: `session.py`, `reference_collections.py`), so no
`make generate`.

**Guards for builders** (from `AGENTS.md`, word for word): never run by hand `make test-fast` (it
runs only as `make test-changed`'s fallback), `make test`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or
`uv sync` in a shared worktree.

**Built in parallel.** `toy-service-without-workarounds` may be built at the same time: it edits
the generic router and API (`router.py`, `rp_api_entrypoints.yaml`, the generated API module,
`reference/http-api.adoc`), not the cascade. This change stays off those files and off
`problems.py` (No-gos); the two share only `CHANGELOG.md` and `tests/audit/scenario-map.csv`
(RISK-1): the second to merge rebases.

## 1. The stage

- [ ] 1.1 **unit: the `RuntimeError` names the test-side way out** — [D-5](design.md#d-5), T3
  ([Tests](design.md#tests)). First the `match=` of
  `test_a_context_built_outside_a_transaction_fails_closed_on_an_absence_guard`
  (`tests/unit/persistence/test_session_absence_guard.py`) takes the new ending: red. Then the text
  of `_unwired_absence_guard` (`rdf_persistence/persistence/services/session.py`). Accept: red
  before, green after; `tests/unit/collaboration/test_write_guards.py` green (its `match` is the
  unchanged prefix).
- [ ] 1.2 **unit: the two pins** — DEC-1, DEC-3, DEC-7 ([proposal](proposal.md#key-decisions)),
  T1, T2 ([Tests](design.md#tests), [error matrix](design.md#error-matrix)), in
  `tests/unit/collaboration/test_collaboration_cascade.py`, beside T3 of guard-hardening (the
  helpers `before`, `gone`, `version`, `a_shelf`, `cascade_put`, `as_ada` exist). Success: both
  green. Failure proved: delete the loop at `reference_collections.py` l.280-282, T1 fails on its
  record of `_rely_on` (and only T1); restore the loop, `git diff` of the library empty. A T1 that
  stays green with the loop deleted, or a T2 that is red on unchanged code, stops the builder: the
  premise of DEC-3 or DEC-1 is false and the lead revises the PLAN. Accept: the mutation's output
  quoted in the report.
- [ ] 1.3 **unit: the rename** — DEC-4, [D-5](design.md#d-5), after 1.2. Serena `rename_symbol`
  `_require_nested_alike` → `_alike_nested_versions` in
  `rdf_persistence/collaboration/services/reference_collections.py`, its docstring as D-5. Accept:
  `grep -rn _require_nested_alike rdf_persistence tests docs` finds nothing;
  `test_collaboration_cascade.py` and `test_collaboration_nesting_adversarial.py` green.
- [ ] 1.4 **docs: the page** — [D-1](design.md#d-1), [D-2](design.md#d-2),
  [D-3](design.md#d-3), [D-4](design.md#d-4), [D-6](design.md#d-6), DEC-1, DEC-2, DEC-5, DEC-6
  (docs builder or lead).
  `docs/modules/ROOT/pages/howto/reference-collections.adoc` only: the ordered table of D-1 with
  its HTTP column, D-2, D-3, the terms of D-4, the layout of D-6; every status and line checked
  against the code, not copied from `design.md` alone. Then `CHANGELOG.md` *Unreleased* (DEC-5,
  the #572 line) and two rows of `tests/audit/scenario-map.csv` (T1, T2 → the two new scenarios,
  confidence high, evidence "name; spec scenario"). Accept: `make check-docs` and `make check-map`
  green.
- [ ] 1.5 **cold read** — the `@manual` scenario of `features/cascade_refusals_docs.feature`,
  answer key [D-1](design.md#d-1) to [D-4](design.md#d-4); the `technical-writing` skill's cold
  read; a fresh reader (subagent) gets
  the page's source alone, nothing of this change, and answers in writing: Q0 which refusals can a
  cascade give, in which order, and what is deleted; Q1 a Python caller passes a stale
  `if_version` and a member it may not delete: which error; Q2 the HTTP status and body of
  `NotFound`, `InvalidIri`, `Forbidden`, `StoredDataInvalid`, `CommitTooLarge`, `BadQuery`,
  `Conflict`, `InUse`, `LookupError`, `DatabaseGone`; Q3 is the root limit configurable, and what
  does it count; Q4 another writer removes a member during a cascade: what happens; Q5 what does
  the 403 tell an HTTP caller; Q6 what are `rp_writes: service`, a stored file, `max_roots`, a
  class that refuses deletion while referenced, the tenant root, `checked_target`,
  `StoredDataInvalid`. Success: the lead finds every answer equal to D-1 to D-4 (Q1:
  `Forbidden`; Q4: DEC-1's two moments). Failure: any answer wrong, hedged or from outside the
  page: fix the page, one re-read of the failed questions only. Accept: the answers and the
  verdict in `evidence/cold-read.md`.
- [ ] 1.6 **lead: gates and PR** — [Risks](design.md#risks--trade-offs); `make check-all` once, in the background; one review pass
  (P-0005, SMALL) over the diff, given the work, not this PLAN's conclusions; the fix pass if any,
  then `make check-all` again; `openspec validate cascade-refusals-docs --strict`; PR into
  `develop`, title `docs: order the cascade's refusals in the collections how-to`, body
  `Closes #572`. Accept: gates green on the PR's head.

## Roadmap

- [ ] 1.1 · [ ] 1.2 · [ ] 1.3 · [ ] 1.4 · [ ] 1.5 · [ ] 1.6

1.1, 1.2 and 1.4 touch disjoint files and may run in parallel; 1.3 follows 1.2; 1.5 follows 1.4.

## Open issues

Each is a todo: what is to be done, and why.

- [ ] **Owner decides DEC-1 to DEC-7** (`inputs/qa.md`, round 1). The PLAN defaults to each
  recommendation; a different answer re-opens the PLAN before task 1.2 (DEC-1, DEC-3), 1.3
  (DEC-4) or 1.4 (DEC-2, DEC-5, DEC-6, DEC-7).
- [ ] **Owner confirms RISK-1 to RISK-3** (`design.md`). Why: the planner answered them alone.
- [ ] **Owner decides the stale *Unreleased* section** of `CHANGELOG.md`: it still holds work
  released up to 0.22.0 (`release-please-config.json` has `skip-changelog: true`). Why: outside
  this change's scope (Rabbit-holes); DEC-5 only moves one entry within it.
- [ ] **#572**: closed by the PR; comment the DEC-1 and DEC-2 answers (the code was right on both).

## Verification

T1 to T3 and the existing cascade tests green; the mutation of task 1.2 recorded;
`make check-docs`, `make check-map`, `make check-all` green; the cold read passes (task 1.5);
`openspec validate cascade-refusals-docs --strict` passes.
