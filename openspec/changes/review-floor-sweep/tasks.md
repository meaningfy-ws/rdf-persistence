> Derives from: EPIC `review-floor-sweep` (proposal.md), issues #620, #608, #607, #516; amendment #643, #644, #645 and Q-13 b. Decisions: DEC-1 to DEC-6 (proposal.md), D-1 to D-11 (design.md), decided by the owner on 2026-12-01, as recommended; amendment DEC-7, DEC-8 and DEC-9's scope decided by the owner on 2026-12-01 (`inputs/qa.md` Round 2), DEC-9's module and DEC-10 provisional (Round 3); D-12 to D-17.

Every task: the failing test first, in the tier named, seen red for the reason the test names (a
characterisation or a behaviour-preserving refactor is proven by tests that stay green: say so in
the report); narrow checks: the edited test file only (`uv run pytest <file>`), `make lint`; task
gate `make lint check-quality`, after the edited test files are green (P-0049); commit body
`Refs: review-floor-sweep <task> <D-n>`. **Builder guards (AGENTS.md, word for word):** never run
by hand `make test-fast` (it runs only as `make test-changed`'s fallback), `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long
command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout`
around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree. Builders never
commit. Three stages, one PR each (DEC-5, DEC-10).

**`rp-manifest.json` inputs.** No task of stages 1 and 2 edits one (no generator file, no
`schema.py`, no `schema_structure.py`, no LinkML schema): no `make generate` there. Stage 3's
task 3.1 edits the toy schema, an input: see stage 3's note (the lead, its own worktree,
`make generate`).

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row; each new or modified spec scenario is named by at least one row. Builders list their new
and renamed test ids in the report; the lead writes the rows in 1.6 and 3.7.

## 0. Before the stages

- [ ] 0.1 Branch `chore/review-floor-sweep-s1` (lead; the anchors of [D-1](design.md#d-1) to
  [D-11](design.md#d-11))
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
owner). Wave A: 2.1. Wave B (one builder, same file): 2.2. Wave C: 2.3. Wave D: 2.4 (lead). The
amendment's tasks, first planned here as 2.5 to 2.7, are stage 3 (DEC-10).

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
- [ ] 2.4 Gate and PR (lead; [D-6](design.md#d-6), [D-7](design.md#d-7)). `CHANGELOG.md` *Unreleased*, *Changed*, one line: the batch route's
  internals tidied, no behaviour change. `make check-all` once; review (one pass); GitNexus
  `detect_changes` before the last commit; PR into `develop`. Accept: green; the review's Critical
  findings fixed, the rest recorded under *Delivery decisions* in `design.md`.

## 3. Stage 3: one most-specific rule, the subclass collections, and the collections follow-ups

Amendment (#643, #644, #645, Q-13 b; DEC-7 to DEC-10). After stage 2 merges (2.2 and 3.4 both edit
`router.py`). Branch `fix/review-floor-sweep-s3`; `make reindex`; GitNexus impact on
`Documents._most_specific`, `Documents.served_class`, `collection_class`, `located`,
`collection_items`, `fake_session` (a HIGH or CRITICAL goes to the owner).

**`rp-manifest.json` input (stage 3 only).** Task 3.1 edits `tests/fixtures/library/books.yaml`, an
input of the toy's `rp-manifest.json` (`tests/fixtures/library/domain/generated/rp-manifest.json`):
every pytest session stops until `make generate` runs. The lead does 3.1 alone, in its own
worktree, runs `make generate` there and commits it before any builder starts; no builder edits
the toy schema or runs `make generate`. `schema/services/specificity.py` (3.2) is a new module and
no input (the generator and `schema_structure.py` must not import it).

Wave A: 3.1 (lead, alone). Wave B: 3.2 ∥ 3.3 (disjoint files). Wave C: 3.4 → 3.5 → 3.6 (one
builder, in order: 3.4 and 3.6 edit `tests/unit/api/test_collections_route.py`, 3.4 and 3.5 the
shared rule's callers). Wave D: 3.7 (lead).

- [ ] 3.1 The toy's subclass collections (lead; fixture schema, generated; [D-15](design.md#d-15);
  Q-12). Files: `tests/fixtures/library/books.yaml` (two classes, design details D-15), then
  `make generate`, `make refresh-served-golden`, `make refresh-snapshot`; and every test of the
  D-15 table (`test_documents.py`, `test_openapi.py`, `test_allowed_actions_adversarial.py`,
  `tests/read_bodies.py`, `test_ext_jsonld_context.py`). No new behaviour test (a fixture change);
  the proof is the D-15 table's tests green and the diffs read. Accept: `make check-generated
  check-freshness` green; the goldens' diff holds only the two classes and what derives from
  them (`study-shelves` operations, the `shelves` family, two frames); no new schema version and no
  migration drafted; the D-15 table's test files green when run narrowly (`uv run pytest
  tests/unit/api/test_documents.py tests/unit/api/test_openapi.py
  tests/unit/api/test_allowed_actions_adversarial.py tests/feature/test_read_body_round_trip.py
  tests/generator/unit/test_ext_jsonld_context.py tests/generator/unit/test_ext_typescript.py
  tests/unit/api/test_collections_route.py`). No `make check-all` here: 3.7 runs it once; a red
  there outside the D-15 table is fixed in the fix pass and added to the table.
- [ ] 3.2 One most-specific rule (services; [D-13](design.md#d-13), DEC-9). Files:
  `rdf_persistence/schema/services/specificity.py` (new), `rdf_persistence/api/services/documents.py`
  (`_most_specific` delegates; nothing else), `tests/unit/schema/test_specificity.py` (new). Test
  first: T17, red on the missing module. Accept: T17 green; `tests/unit/api/test_documents.py`
  unchanged and green; `ast-grep` finds one definition of the rule (`def most_specific`, in
  `specificity.py`; `Documents._most_specific` only calls it); `make check-architecture` green
  (the lead's `make check-all`); `rdf_persistence_generation/` and `schema_structure.py` do not
  import `specificity`.
- [ ] 3.3 `fake_session` opens a named database (testkit; [D-12](design.md#d-12); #645). Files:
  `rdf_persistence/testkit/fakes.py`, `tests/unit/testkit/test_fakes.py`,
  `docs/modules/ROOT/pages/user-manual/test.adoc` (the signature row). Test first: T12, red on the
  unknown keyword. Accept: T12 and every `test_fakes.py` test green; no existing call of
  `fake_session` changed. (The 500 test switches to it in 3.6.)
- [ ] 3.4 The collections route and `located` (entrypoints, services; [D-13](design.md#d-13),
  [D-17](design.md#d-17); #644, Q-13 b, Q-14), after 3.2. Files: `router.py` (`collection_items`
  and its docstring only), `rdf_persistence/collaboration/services/referrer_naming.py` (`located`),
  `tests/unit/collaboration/test_referrer_location.py`, `tests/unit/api/test_collection_holder_class.py`
  (new), `tests/feature/collection_holder_class.feature` and `tests/feature/test_collection_holder_class.py`
  (new; the change's `features/collection_holder_class.feature`, verbatim), the referrer outline of
  `tests/feature/subclass_holders.feature` and `tests/feature/test_subclass_holders.py` (new). Test
  first: T13a and T16's feature examples (the special shelf: red, no address), T13b rows 4 and 5
  and T16's `located` unit case for `SpecialShelf` (red). A special shelf is created through
  `POST …/shelves` with its type (a create may name a class of the route's family,
  `documents.py:600-603`); if the body cannot name it, the step stores it as
  `tests/unit/api/subclass_issue.py:61-68` does. Accept: T13a, T13b, T16 green; T6, the referrer
  route tests (`tests/unit/api/test_referrers_route.py`) and `test_collections_of_route.py`
  unchanged and green (a served root's address does not move).
- [ ] 3.5 `collection_class` (services; [D-16](design.md#d-16); Q-13 b), after 3.4. Files:
  `rdf_persistence/collaboration/services/reference_collections.py` (`collection_class` and its two
  calls), `rdf_persistence/collaboration/services/write_guards.py` (its two calls),
  `tests/unit/collaboration/test_collection_class.py` (new), the nesting outline of
  `tests/feature/subclass_holders.feature` and its steps. Test first: T15 (red for the order rdflib
  yields the parent first; the report says which order, or that it is a characterisation), T15a
  (a pin over HTTP), T15b. Accept: they pass; every existing test of `tests/unit/collaboration/`
  and the nesting and cascade feature tests unchanged and green; no call of `collection_class`
  left without the view.
- [ ] 3.6 #643 and #645's use (unit; [D-14](design.md#d-14), [D-12](design.md#d-12)), after 3.3 and
  3.5. Files: `tests/unit/api/test_collections_route.py`. No new test: drop the four tests of
  D-14, keep the rest and the `held` fixture; the 500 test uses `fake_session(…, database=…)`
  instead of `open_session(…)`; rewrite the module docstring to say what stays and why (P-0048).
  Accept: `uv run pytest tests/unit/api/test_collections_route.py
  tests/feature/test_collections_of_route.py` green; the report lists the dropped test ids for the
  lead's map edit (the `scenario-map.csv` rows of those four test ids go; the rows of
  `tests/feature/test_collections_of_route.py::…` still name each scenario).
- [ ] 3.7 Map, CHANGELOG, gate and PR (lead; [D-11](design.md#d-11) for the rows,
  [D-12](design.md#d-12) to [D-17](design.md#d-17) for the CHANGELOG lines). `scenario-map.csv`: rows for T12, T13a, T13b, T15,
  T15a, T15b, T16, T17 (the feature and unit rows `scenario` for the four new spec scenarios:
  "a holder of a subclass collection", "… with a path of its own", "a holder stored as a class and
  its parent", "a referrer of a subclass with no path of its own", "a nesting subclass collection
  holds its own kind only", "a collection stored as a class and its parent is read as the
  class"), 3.6's dropped rows removed. `CHANGELOG.md` *Unreleased*: *Added* and *Fixed* as design
  details D-12 and D-13 word them. `make check-all` once; review (MEDIUM: two grouped runs, L1+L2
  and L3+L4+L5); GitNexus `detect_changes` before the last commit; PR into `develop`. Accept: green;
  the review's Critical findings fixed, the rest recorded under *Delivery decisions*.

## Roadmap

- [x] owner answers Q-1 to Q-10 (2026-12-01, as recommended) · [ ] 0.1 · [ ] 1.1 ∥ 1.2 ∥ 1.4 ∥ 1.5 (wave A) · [ ] 1.3 · [ ] 1.6 (wave B) ·
  [ ] stage 1 PR · [x] owner answers Q-11 to Q-17 · [ ] owner answers Q-18 to Q-20 · [ ] 2.1 ·
  [ ] 2.2 · [ ] 2.3 · [ ] 2.4 · [ ] stage 2 PR · [ ] 3.1 (lead) · [ ] 3.2 ∥ 3.3 · [ ] 3.4 · [ ] 3.5 ·
  [ ] 3.6 · [ ] 3.7 · [ ] stage 3 PR · [ ] the issue todos below · [ ] archive

## Open issues

Each is a todo: what is to be done, and why.

- [x] **Owner answers `inputs/qa.md` Q-1 to Q-10**: all as recommended, 2026-12-01 (stage 2 in;
  516-2 won't do for the code, plus the `serve.adoc` sentence; the issue proposals approved).
- [x] **Owner answers `inputs/qa.md` Q-11 to Q-17** (2026-12-01): Q-11 a, Q-12 changed (the toy
  gains subclass collections, proven over HTTP), Q-13 changed to b (fix `collection_class` and
  `located` here), Q-14 a, Q-15/Q-16 a, Q-17 a plus (4). Re-planned: stage 3, D-15 to D-17.
- [x] **Owner answers `inputs/qa.md` Q-18 to Q-20** (2026-12-01, as recommended): stage 3 and
  MEDIUM (DEC-10), `schema/services/specificity.py` (DEC-9), a follow-up issue for the referrer
  listed twice (Q-20).
- [ ] **Q-20 follow-up issue** (lead, after stage 3 merges): a referrer stored with two types is
  listed twice in the referrers listing. Why: decided as a follow-up, not fixed here.
- [x] **Scenario sign-off** (2026-12-01, `evidence/signoff.md`): the lead brings `features/collection_holder_class.feature`
  and `features/subclass_holders.feature` and the six new spec scenarios to the owner and appends the
  sign-off to `evidence/signoff.md`. Why: they are new behaviour (DEC-2 no longer covers stage 3).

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
- [ ] **#643, #644, #645** (after the stage 3 merge, amendment): the lead closes them, citing the
  PR. Why: each is done by 3.6, 3.4 and 3.3.
- [ ] **Referrer listed once per type** (after the stage 3 merge, if Q-20 a): the lead opens an
  issue for `named` (`referrer_naming.py:56-70`) listing a two-type referrer twice. Why: the same
  rule's last user, out of scope by Q-20 (design details D-17).
- [ ] **RISK-3 found** (2.1 stores something) → a new issue with the failing case. Why: DEC-6
  forbids fixing it here.

## Verification

Builders: their edited test files, `make lint check-quality`. The lead: `make check-all` once per
stage on the rebased head (no adapter change: no `make test-containers`); the checker:
`make check-docs`, `make check-map`; `openspec validate review-floor-sweep --strict`; stage 3 also
`make check-generated`. Success: T1 to T17 green, every existing test unchanged and green (except
the four 3.6 drops and the D-15 table's enumerations), the OpenAPI golden unchanged in stages 1-2
and changed in stage 3 only by D-15's two classes, the new spec scenarios mapped. Failure shows as
an edited expected text in an existing test, a golden diff outside D-15, a red T5 under the flat
policy, a T8 case that stores, a served root's address that moves, a second definition of the
rule, or a spec scenario left unmapped after 3.6.
