EPIC: test-time-cuts (proposal.md). Decisions: proposal DEC-1 to DEC-8; design.md PD-1 to PD-7.

> Derives from: EPIC `test-time-cuts`. PD-n are in `design.md#decisions`, TC-n in
> `design.md#test-cases`, RISK-n in `design.md#risks--trade-offs`.

Every code task: the failing test named first, in its tier; task gate `make test-changed
check-quality`, run in the background and waited for through its notice; commit body
`Refs: test-time-cuts <task> <PD>`. Builders never commit; the lead does. One stage (MEDIUM, five
independent code tasks): 1.1 to 1.4 may run in parallel, each in its own files; 1.5 and 1.6
follow. No test is moved or rewritten, so no lane loses coverage.

## 1. Stage 1: less waiting for tests

- [x] 1.1 Manifest rule (PD-1, DEC-1), unit, `tests/changed.py`: TC-1 first, failing. Add the
  constant and the rule directly after the `NO_TEST_ROOTS` rule (PD-1); the hint names `make
  check-freshness`. Accept:
  TC-1 passes; the existing `test_changed.py` and `test_changed_tests.py` cases are unchanged.
- [x] 1.2 Seed cache (PD-2, PD-3, DEC-2 to DEC-4), unit,
  `rdf_persistence/testkit/selection_data.py` and the `test-seed` recipe: TC-2, TC-3, TC-4 and
  TC-5 first, failing. Factor `check` to take a path; add `store` (called inside `swap`'s exclusive
  section on exit 0 with a commit, from the folded seed), `restore` (the `main` case `restore`,
  exit 0 or 75, cleaning the seed files first and checking the copy), the red-seed warning;
  the cache directory a parameter defaulting to `run_queue.lock_path(os.environ).parent /
  "seeds"`; tests use `tmp_path` and set `XDG_CACHE_HOME`. Accept: the four TCs
  pass; the existing `test_selection_data.py` cases are unchanged; `make check-architecture`
  passes (the testkit imports neither the generator nor `tests`).
- [x] 1.3 Wide-run guard (PD-4, DEC-5), unit, new `rdf_persistence/testkit/wide_run.py`,
  registered in `tests/conftest.py`'s `pytest_plugins` and the ini option in `pytest.ini`:
  the lead first confirms no single test file collects more than 300 tests (PD-4), then TC-6
  first, failing (pytester). Accept: TC-6 passes; `make test-changed`, `make test-fast`,
  `make test-unit` and the refresh targets still run (they run under make); the public-surface
  snapshot gains the module (lead runs `make refresh-surface` if the snapshot test asks).
- [x] 1.4 Freshness shortcut (PD-5, DEC-7), lead first, then unit: the lead measures TC-8 on
  `develop` (ten narrow runs of one test file, idle and loaded, with and without
  `-p no:rdf_persistence_generation.testkit.freshness`, and the in-process check time). Below
  0.3 s saved per run: record the numbers in the change's `evidence/freshness.md` and close the
  task with no code. Otherwise TC-7 first, failing, in
  `tests/generator/unit/test_freshness_plugin.py`, then the snapshot in
  `rdf_persistence_generation/testkit/freshness.py`. Accept: TC-7 passes; `make check-freshness`
  still runs the full check.
- [x] 1.5 Rules (PD-6, DEC-6), lead: through `rules.py` (rulebook), update P-0022 and add the
  two rules (gate in the background; narrow check is the edited test file). Accept: `rules.py
  lint` exits 0; `rules.py load --activity coding --brief` prints the three.
- [x] 1.6 Docs, lead or writer, after 1.1 to 1.5: `AGENTS.md` (the narrow-check row: the edited
  test file; the gate row: in the background), `develop/agents.adoc#brief` (the two rules word
  for word), `develop/testing.adoc` (the cache, the guard, the manifest rule),
  `user-manual/test.adoc#test-control-for-your-project` (enabling the guard and the cache in a
  consumer project), `develop/index.adoc` durations (a cached seed; the measurement of 1.4).
  Accept: `make check-docs` passes; `make check-bindings` passes.
- [x] 1.7 Generator inputs in a brief (PD-7, DEC-8), lead, with 1.5 and 1.6: add the rule
  through `rules.py`; `develop/agents.adoc#brief` gains it word for word; the `AGENTS.md`
  builder guard names the exception (`make generate` in the builder's own worktree). Accept:
  `rules.py lint` exits 0; `rules.py load --activity coding --brief` prints it; `make check-docs`
  and `make check-bindings` pass.

## Roadmap

1.1, 1.2, 1.3, 1.4 (in parallel; builders run narrow checks and `make check-quality` only, D-4)
→ 1.5, 1.7 → 1.6 → the lead's full gates (`make check-all`, once) → review set (D-5) → PR.
Acceptance demo: skipped by the developer (D-7, `evidence/acceptance.md`). As planned it was (lead, after merge, in two fresh worktrees on the same develop commit):
`make test-seed` in the first seeds and stores; in the second it reuses in seconds; a generator or
template change's `make test-changed` runs no `test-fast`; `uv run pytest tests/unit/api` stops with the
hint.

## Verification

`make check-all` green; `npx openspec validate test-time-cuts --strict` passes; the clarity gate
≥ 9/10 (`evidence/clarity-gate.md`); the acceptance demo skipped (D-7,
`evidence/acceptance.md`); TC-8 in `evidence/freshness.md` (D-3).
