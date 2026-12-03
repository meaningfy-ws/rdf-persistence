> Derives from: EPIC `toy-library-example` (proposal.md), issue #597. Decisions: DEC-1 to DEC-13 (proposal.md), D-1 to D-7 (design.md). DEC-1 to DEC-13, RISK-1 to RISK-6 and the scenarios were accepted by the owner on 2026-12-01, as recommended (`evidence/signoff.md`).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Commit body
`Refs: toy-library-example <task> <D-n>`. Builders never commit, never run by hand `make
test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest
--testmon`; wait for a long command through its completion notice, never `tail --pid`, `tail -f …
| grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv sync` in a
shared worktree. The builder of an example task may run `make check-example` (or `python3 -I
docs/tools/check_example.py examples/toy-library`): it syncs only `examples/toy-library/.venv`,
never the root environment (qa.md Q-16). Two stages, one PR each.

**`rp-manifest.json` inputs.** No task edits one: the generator package,
`rdf_persistence/schema/services/schema.py` and `schema_structure.py` are untouched. `make generate`
is not run by this change.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row (`test,level,capability,requirement,scenario,confidence,evidence`), each ADDED or MODIFIED
spec scenario is named by at least one row. A builder lists its new test ids in its report; the lead
adds the rows (1.5, 2.4).

## 0. Before stage 1

- [x] 0.1 Branch `feat/toy-library-example` from `develop`, re-read
  [inputs/code-facts.md](inputs/code-facts.md) on it (routes, `file_key`), `make reindex`. RISK-1
  to RISK-6 are those of [design.md#risks--trade-offs](design.md#risks--trade-offs) (the one
  numbering; the EPIC's shaping risks are superseded by them). Accept: the facts still hold; a
  drifted one is folded into this PLAN first.

## 1. Stage 1: the example and its gate

Wave A: 1.1 ∥ 1.2. Wave B: 1.3 (needs both). Wave C: 1.4. Wave D: 1.5, 1.6 (lead).

- [x] 1.1 The drawing test and `models/` (generator tests; [D-4](design.md#d-4), DEC-1). Files:
  `tests/generator/uml_toy_library.py` (new helper), `tests/generator/integration/test_toy_library_example.py`
  (new, T4), `examples/toy-library/uml/prefixes.yaml` (the page's five lines; the test reads it),
  `examples/toy-library/models/` (written by
  `RP_REFRESH_GOLDEN=1 uv run pytest tests/generator/integration/test_toy_library_example.py`).
  The helper is ported from [inputs/draw_tutorial.py](inputs/draw_tutorial.py).
  Test first: T4 red (no `models/`). Accept: T4 green without the variable;
  `models/library.uml-report.txt` equals the five lines of `toy-service.adoc` step 3.
- [x] 1.2 The runner (tooling; [D-2](design.md#d-2), DEC-3, DEC-8). Files:
  `docs/tools/check_example.py` (new), `tests/unit/tooling/test_check_example.py` (new; loads the
  script as `test_check_docs.py` does). Test first: T1, T2, T3, `subprocess.run` replaced by a fake
  recording calls and returning scripted results. Accept: they pass; the script imports only the
  standard library; no `os.environ` or `os.getenv`.
- [x] 1.3 The example project (example; [D-1](design.md#d-1), DEC-2, DEC-4, DEC-6, DEC-11, DEC-13),
  after 1.1 and 1.2. Files: `examples/toy-library/{pyproject.toml, uv.lock, .gitignore, app.py,
  try_it.py, try_it.expected, sign_token.py}`, with the tags of D-1
  (`app.py`: `setup`, `service`, `main`; `pyproject.toml`: `project`, `generate`). The lock by `uv
  lock --directory examples/toy-library`. Test first: `check_example.py examples/toy-library` red
  (no `app.py`). Accept: it prints `check-example: passed`; with line 3 of `try_it.expected`
  edited to `ada: in_review 201` it fails naming line 3 (edit undone); `git status` shows no
  `generated/`, `migrations/`, `.venv` or `toy-key.pem`; `make lint` green over `examples/` (the
  code is ruff-formatted, so it may differ in layout from the page's literal text; judged on
  behaviour and names, D-6's changes aside).
- [x] 1.4 The wiring (tooling, CI; [D-3](design.md#d-3), DEC-3, DEC-7), after 1.3. Files:
  `Makefile` (`check-example`, `check-all`, `lock`, `PYTHON_PATHS`), `.github/workflows/ci.yaml`
  (job `example`), `release-please-config.json`, `docs/tools/check_docs.py` (`CODE_DIRS`, the
  `.venv` skip), `tests/unit/tooling/test_check_docs.py` (a planted term under `examples/` is found,
  one under `examples/x/.venv/` is not), `tests/changed.py` and `tests/unit/tooling/test_changed.py`
  (a path under `examples/` selects nothing and hints `make check-example`),
  `tests/unit/tooling/test_lanes.py` (l.507's job list becomes six; T8 new). Test first: those
  test changes. Accept: they pass; `make check-example` passes; `make lint` covers `examples/`;
  `make help` lists `check-example`.
- [x] 1.5 Spec, map, CHANGELOG (lead; [design.md#tests](design.md#tests), DEC-9), after 1.4. Files: `tests/audit/scenario-map.csv` (rows for
  T1 to T4, T8 and the 1.4 tests; the scenarios of *The toy-library example runs as its tutorial
  shows it* named; *a change to the example only* mapped to T8), `CHANGELOG.md` *Unreleased* (the example, `make check-example`, the CI job). Accept:
  `make check-map` green.
- [x] 1.6 Gates and the time budget (lead; [D-3](design.md#d-3), RISK-4 in
  [design.md#risks--trade-offs](design.md#risks--trade-offs)). `make check-all` (it runs `check-example`); PR. The PR's first
  run is cold by construction (no cache yet under `cache-suffix: example`): record its job time,
  and a second, warm run's, in `evidence/ci-time.md`. Then a scratch branch off the PR renames the
  `…/transitions` path in `rdf_persistence/api/entrypoints/router.py`; record that job `example`
  turns red naming line 3; delete the branch. Accept: job `example` green within 3 min cold
  (RISK-4: over it, a cache fix before any step is cut); the scratch run red as recorded.

## 2. Stage 2: the page includes the example

Wave A: 2.1 ∥ 2.2. Wave B: 2.3. Wave C: 2.4 (lead).

- [x] 2.1 The include check (tooling; [D-5](design.md#d-5), [D-7](design.md#d-7), DEC-5, DEC-12).
  Files: `docs/tools/check_docs.py` (`check_includes`, in `main`), `tests/unit/tooling/test_check_docs.py`
  (T5), `docs/modules/ROOT/pages/user-manual/generate.adoc` l.260 escaped. Test first: T5 red.
  Accept: T5 green; `make check-docs` green on the tree (it failed on l.260 before the escape).
- [x] 2.2 The page (docs; [D-6](design.md#d-6), DEC-5, DEC-6, DEC-13), after stage 1 merged. Files:
  the symlink `docs/modules/ROOT/examples/toy-library`, `docs/modules/ROOT/pages/tutorials/toy-service.adoc`,
  `docs/modules/ROOT/pages/develop/testing.adoc`; also (stage-1 review W1) `develop/index.adoc`
  l.77–80 (a `check-example` row, `check-all` runs it, the `example` job) and `testing.adoc`
  l.101–103 (the PR gate's jobs). Accept: no code, model, report or output block of
  the page is literal except the git sources line, the shell commands and the `curl` calls; `make
  check-docs` green; the lead builds the site from a fresh `git clone` of the branch under `temp/`
  (`make install-antora build-docs`; Antora refuses a linked worktree, P8; a clone leaves the
  shared main checkout alone) and sees the includes
  rendered; the drawing
  prose of step 2 unchanged; no consumer term.
- [x] 2.3 The docs workflow (CI; [D-3](design.md#d-3), [D-7](design.md#d-7)), after 2.1. Files:
  `.github/workflows/docs.yaml` (`examples/**` in both `paths`), `Makefile` (`build-docs`
  `--log-failure-level=warn`), `tests/unit/tooling/test_lanes.py` (T7). Test first: T7 red.
  Accept: T7 green; the PR's docs run is green; a scratch branch with a missing
  tag turns `check-docs` red (recorded in the PR).
- [x] 2.4 Map, CHANGELOG, acceptance (lead; [design.md#tests](design.md#tests) M1, DEC-8). Files: `tests/audit/scenario-map.csv` (T5 and T7
  rows; the scenarios of *Every docs include resolves* named, *a warning in the docs build* by T7), `CHANGELOG.md`, `evidence/acceptance.md` (M1
  run once: scenario, pass or fail, date, machine). Accept: `make check-all` green; `git diff --stat
  develop -- tests/fixtures tests/toy_service.py` empty over both stages.

## Roadmap

- [x] 0.1 · [x] 1.1 ∥ [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] review (MEDIUM: two grouped runs)
  ∥ checker · [x] fix to the floor · [x] 1.6 · [x] 2.1 ∥ [x] 2.2 · [x] 2.3 · [x] review ∥ checker ·
  [x] fix · [x] 2.4 · [x] PR · [ ] the issue todos below

## Open issues

Each is a todo: what is to be done, and why.

- [x] **Owner decides DEC-1 to DEC-13, RISK-1 to RISK-6**: decided on 2026-12-01, as recommended
  (`evidence/signoff.md`).
- [x] **Owner signs off the scenarios** of `features/` and the spec delta: signed off on
  2026-12-01.
- [x] **EPIC text aligned with the PLAN** (planner, 2026-12-01, at the lead's request): banner,
  `sign_token.py`, Q-6 vs DEC-6, *What Changes*, *Impact*, appetite, rabbit-holes, risks, success
  row 1. Why: the EPIC contradicted DEC-6, DEC-11 and the PLAN's files.
- [ ] **#597**: let the stage-2 PR close it, saying how Q-1, Q-3 and Q-6 were decided. Why: the
  issue named them.
- [ ] **#344**: comment that the tutorial's workarounds are gone and its code is tested. Why: the
  workarounds were found while writing it.
- [ ] **Getting-started pins `v0.7.0`**: open an issue (EPIC todo, DEC-10). Why: a reader who copies
  it gets an old toolkit.
- [ ] **`make build-docs` in a linked worktree** (P8): open an issue. Why: Antora refuses a linked
  worktree as a content source, so agents in `.worktrees/` cannot build the site.

## Verification

Builders: their test files and `make lint check-quality`; the lead: `make check-all` per stage (no
adapter change, no `make test-containers`); the checker: `make check-docs`, `make check-map`;
`openspec validate toy-library-example --strict`. Success: T1 to T8 green, the `example` job green
within budget, every spec scenario mapped, M1 recorded. Failure shows as an edited `try_it.expected`
line that leaves the runner green (1.3), a missing tag that leaves `check-docs` green (2.3), or a
diff under `tests/fixtures`.
