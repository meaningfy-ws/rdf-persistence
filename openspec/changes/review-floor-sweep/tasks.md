> Derives from: EPIC `review-floor-sweep` (proposal.md), issues #620, #608, #607, #516. Decisions: DEC-1 to DEC-6 (proposal.md), D-1 to D-11 (design.md). Decided by the owner on 2026-12-01, as recommended (`inputs/qa.md`).

Every task: the failing test first, in the tier named, seen red for the reason the test names (a
characterisation or a behaviour-preserving refactor is proven by tests that stay green: say so in
the report); narrow checks: the edited test file only (`uv run pytest <file>`), `make lint`; task
gate `make lint check-quality`, after the edited test files are green (P-0049); commit body
`Refs: review-floor-sweep <task> <D-n>`. **Builder guards (AGENTS.md, word for word):** never run
by hand `make test-fast` (it runs only as `make test-changed`'s fallback), `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long
command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout`
around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree. Builders never
commit. Two stages, one PR each (DEC-5).

**`rp-manifest.json` inputs.** No task edits one (no generator file, no `schema.py`, no
`schema_structure.py`, no LinkML schema): no `make generate`, and pytest never stops for a stale
manifest.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row; each new or modified spec scenario is named by at least one row. Builders list their new
and renamed test ids in the report; the lead writes the rows in 1.6 and 2.4.

## 0. Before the stages

- [ ] 0.1 Branch `chore/review-floor-sweep-s1`
  from `develop`; re-read the anchors of `inputs/triage.md` on it; `make reindex`; GitNexus impact
  on `check_changelog`, `delete_cascade` (docstring only: expected LOW). Accept: every anchor
  still names the code the triage quotes, or the drift is noted in the stage's report.

## 1. Stage 1: tests, docs, tooling and the spec (no production code but docstrings)

Wave A (parallel, disjoint files): 1.1, 1.2, 1.4, 1.5. Wave B: 1.3 and 1.6 (lead).

- [ ] 1.1 Tooling (tooling; [D-1](design.md#d-1), [D-2](design.md#d-2), [D-3](design.md#d-3);
  620-1 to 620-4). Files: `docs/tools/check_docs.py`, `tests/audit/refresh_map.py`,
  `tests/unit/tooling/test_check_docs.py`, `tests/unit/tooling/test_refresh_map.py`. Test first:
  T1 (red only if `part_at` is wrong: then stop and report a defect); the folder case as its own
  test; a test that `checked` returns the row count of the map it parsed. Accept: T1, T2, T3
  green; no message of `check_changelog` or `refresh_map` changes (`git diff` of the tests shows
  no edited expected text).
- [ ] 1.2 The cascade's docstrings and how-to (services docstrings, docs; [D-4](design.md#d-4);
  608-1 to 608-7, 516-14). Files: `rdf_persistence/collaboration/services/reference_collections.py`
  (docstrings only), `docs/modules/ROOT/pages/howto/reference-collections.adoc`. No test (text
  only). Accept: `git diff` of the `.py` touches docstrings only; each D-4 bullet is in the page;
  `make check-docs` green (the lead or checker runs it).
- [ ] 1.3 The spec delta (lead; spec; DEC-2, [D-11](design.md#d-11) for its map rows; 608-8). Files: none in the code: the change's
  `specs/rp-reference-collections/spec.md` is already written; the lead checks it against the
  living requirement (`openspec/specs/rp-reference-collections/spec.md:60-119`): every scenario
  copied, only the line break mended and the new scenario added. Accept:
  `openspec validate review-floor-sweep --strict` passes; T4's two tests exist with the names the
  map will cite.
- [ ] 1.4 The transition route tests (unit; [D-5](design.md#d-5), DEC-3; 607-1, 607-2, 607-4).
  Files: `tests/unit/api/transition_scene.py`, `tests/unit/api/conftest.py`,
  `tests/unit/api/test_transition_route.py`, `tests/unit/api/test_transitions_route.py`. Test
  first: T5 (each first asserts the IRI the book route asks is the shelf's own IRI: red under the
  default policy, green under the flat one), T6, T7, T11. Accept: they pass; the shelf's graph is unchanged after
  the refused move (graph compare); no production file changes.
- [ ] 1.5 `assert_problem` and the move and batch docs (tests helper, docs; [D-9](design.md#d-9),
  [D-10](design.md#d-10); 516-12, 516-16, 607-7); no file shared with 1.4. Files:
  `tests/toy_service.py`, `tests/unit/api/test_delete_in_use.py` (one call), the other unit and
  feature callers of `InUseProblem.model_validate` where the switch is one line (not
  `tests/integration/`), `docs/modules/ROOT/pages/howto/workflow.adoc`,
  `docs/modules/ROOT/pages/user-manual/serve.adoc`. Test first: T10 (red until `model` exists).
  Accept: T10 green, its `isinstance(result, InUseProblem)` assert included; every D-10 sentence
  in the pages, the `Operation-Index` sentence for a two-operation commit conflict among them
  (516-2).
- [ ] 1.6 Map, CHANGELOG, full gate (lead; [D-11](design.md#d-11)). Files:
  `tests/audit/scenario-map.csv`, `CHANGELOG.md` (*Unreleased*, *Changed*, one line: the cascade,
  move and batch how-tos completed; the cascade's skip moment stated in `rp-reference-collections`). Then `make check-all` once.
  Accept: `make check-map`, `make check-docs`, `make check-all` green; review (SMALL: one pass);
  PR into `develop`.

## 2. Stage 2: the batch route's code tidies

After stage 1 merges, and after re-checking `router.py` and `aggregates.py` against #630's state
(RISK-1). Branch `chore/review-floor-sweep-s2`; `make reindex`; GitNexus impact on
`TenantApi._plan`, `TenantApi.transactions`, `DocumentApi._version_of`, `DocumentApi.transitions`,
`Aggregates.write_all`, `Aggregates.create`, `Aggregates.replace` (a HIGH or CRITICAL goes to the
owner). Wave A: 2.1. Wave B (one builder, same file): 2.2. Wave C: 2.3. Wave D: 2.4 (lead).

- [ ] 2.1 The characterisation (unit; [D-8](design.md#d-8), DEC-6; 516-3). Files:
  `tests/unit/api/test_write_all.py`. Test first: T8, the six cases of D-8. Accept: each raises the toolkit
  error the builder pins and stores nothing (graph compare); **a case that stores stops the task**
  and goes to the lead (RISK-3).
- [ ] 2.2 The router (entrypoints; [D-6](design.md#d-6); 516-6, 516-7, 516-8, 607-6). Files:
  `rdf_persistence/api/entrypoints/router.py`, `tests/unit/api/test_transactions_route.py`. Test
  first: one characterisation case, a `PUT` with no id and no body answers 422 with the id rule's
  `detail` and `Operation-Index` (green before the edit, pins the order, attack A-1). Otherwise no
  new test (behaviour-preserving): T9 and T11 are the proof, run as `uv run pytest tests/unit/api/test_transactions_route.py
  tests/unit/api/test_transitions_route.py tests/unit/api/test_transition_route.py`. Accept: they
  pass unchanged; no `assert` left in `TenantApi`; no `._version_of` call outside `DocumentApi`;
  `operation_index` written in one function; the served OpenAPI golden unchanged (the lead's
  `make check-all` covers it).
- [ ] 2.3 `Aggregates`' shared rules (services; [D-7](design.md#d-7); 516-9), after 2.2. Files:
  `rdf_persistence/api/services/aggregates.py`. No new test: T8, T9 and the existing `create`/
  `replace` tests are the proof: `uv run pytest tests/unit/api/test_write_all.py
  tests/unit/api/test_replace_internal_values.py tests/unit/api/test_iri_policy_checks.py
  tests/unit/api/test_tenant_write_validators_adversarial.py`.
  Accept: they pass unchanged; `mint_aggregate`, "cannot name its parts" and `internal_values`
  each appear once in the file.
- [ ] 2.4 Gate and PR (lead). `CHANGELOG.md` *Unreleased*, *Changed*, one line: the batch route's
  internals tidied, no behaviour change. `make check-all` once; review (SMALL: one pass); GitNexus
  `detect_changes` before the last commit; PR into `develop`. Accept: green; the review's Critical
  findings fixed, the rest recorded under *Delivery decisions* in `design.md`.

## Roadmap

- [x] owner answers Q-1 to Q-10 (2026-12-01, as recommended) · [ ] 0.1 · [ ] 1.1 ∥ 1.2 ∥ 1.4 ∥ 1.5 (wave A) · [ ] 1.3 · [ ] 1.6 (wave B) ·
  [ ] stage 1 PR · [ ] 2.1 · [ ] 2.2 · [ ] 2.3 · [ ] 2.4 · [ ] stage 2 PR · [ ] the issue todos
  below · [ ] archive

## Open issues

Each is a todo: what is to be done, and why.

- [x] **Owner answers `inputs/qa.md` Q-1 to Q-10**: all as recommended, 2026-12-01 (stage 2 in;
  516-2 won't do for the code, plus the `serve.adoc` sentence; the issue proposals approved).

The issue edits below were approved by the owner on 2026-12-01; the lead carries them out on
GitHub after the merge, except #189 and #192, which the lead closes now.

- [ ] **#620, #608, #607** (after merge): the lead ticks the items (607-5 and 607-8 as record) and
  closes each when its stage's PR merges (triage.md). Why: every open item is in this change.
- [ ] **#516** (after merge): the lead ticks 516-3, 6 to 9, 12, 14, 16, closes 516-2 (no code
  change; its doc sentence is in D-10) and 516-11 as won't do, moves 516-5 to #252 and the
  `router.py` size note to #630, then closes. Why: nothing stays.
- [ ] **#252** (after merge): the lead trims the body to b, c and 516-5 with their trigger (a
  profile under load). Why: Q-2; the rest is done (triage).
- [ ] **#192** (now): the lead moves c, d, g to #630 and closes. Why: Q-3; the rest is done.
- [ ] **#189** (now): the lead closes it, citing review-floors. Why: every item is done; the
  2026-11-29 comment's "still open" list was already delivered.
- [ ] **#125** (after merge): the lead trims it to h1 to h5 and i3. Why: the other items are done (triage).
- [ ] **RISK-3 found** (2.1 stores something) → a new issue with the failing case. Why: DEC-6
  forbids fixing it here.

## Verification

Builders: their edited test files, `make lint check-quality`. The lead: `make check-all` once per
stage on the rebased head (no adapter change: no `make test-containers`); the checker:
`make check-docs`, `make check-map`; `openspec validate review-floor-sweep --strict`. Success: T1
to T11 green, every existing test unchanged and green, the OpenAPI golden unchanged, the new spec
scenario mapped. Failure shows as an edited expected text in an existing test, a golden diff, a
red T5 under the flat policy, or a T8 case that stores.
