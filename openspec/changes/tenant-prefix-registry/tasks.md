> Derives from: EPIC `tenant-prefix-registry` (proposal.md), issue #653. Decisions: DEC-1 to DEC-11 (proposal.md), D-1 to D-7 (design.md); questions in inputs/qa.md (Q-1 to Q-14).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (red first, then green) and `make lint`; task gate
`make lint check-quality`, once, in the background, after the task's edited test files are green;
no `make test-changed`, no `make test-seed` (P-0049). Commit body `Refs: tenant-prefix-registry
<task> <D-n>`. Builders never commit. Two stages, one PR each, one release (DEC-11).

**Guards for builders**, word for word from `AGENTS.md`:

- **Guards for builders** (the machine is shared; the heavy lanes share the machine's core slots,
  [`develop/testing.adoc#test-control`](docs/modules/ROOT/pages/develop/testing.adoc)): never run
  by hand `make test-fast` (it runs only as `make test-changed`'s fallback), `make test`,
  `make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long command through its
  completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout` around a wait; only
  the lead runs `make generate` or `uv sync` in a shared worktree. A task that edits a file listed
  under `inputs` of an `rp-manifest.json` (the generator package, `rdf_persistence/schema/services/`
  `schema.py` and `schema_structure.py`) stops every pytest session until `make generate` runs: its
  brief says so, and its builder works in its own worktree and runs `make generate` there.

**`rp-manifest.json` inputs.** Tasks 1.1 and 2.1 edit schemas listed under `inputs` of
`rdf_persistence/core/domain/generated/rp-manifest.json` (`rp.yaml`),
`rdf_persistence/collaboration/domain/generated/rp-manifest.json` (`rp_collaboration.yaml`, the new
`rp_prefixes.yaml`), `rdf_persistence/collaboration/services/generated/rp-manifest.json`
(`rp_collaboration_services.yaml`) and `rdf_persistence/api/entrypoints/generated/rp-manifest.json`
(`rp_api_entrypoints.yaml`): until `make generate` runs, every pytest session in that worktree
stops. The lead does 1.1 and 2.1 alone, in the stage's own worktree, runs `make generate` and the
refresh targets there, and commits before any builder starts. No task edits the generator package,
`schema.py` or `schema_structure.py`.

**Module size.** New modules stay under 300 lines. If `module-size-and-layers` has merged, a task
that grows a listed module (`router.py`, `collaboration.py`, `problems.py`) raises its ceiling in
its own diff (design RISK-1).

**Scenario map.** Every new test gets its `tests/audit/scenario-map.csv` row; builders list their
test ids in their report; the lead adds the rows in 1.8 and 2.7.

## 0. Before the stages

- [ ] 0.0 TODO (R-0012): the owner confirms or changes DEC-1 to DEC-11 and D-1's field names and
  BMP-only patterns (inputs/qa.md Q-1 to Q-14), and Q-15 (four reserved served names) and Q-16
  (`rp_prefixes.ts` for every consumer); every decision is provisional until then. A changed DEC-1,
  DEC-3, DEC-4, Q-15 or Q-16 re-plans stage 1 or 2 before it starts.
- [ ] 0.1 Lead: branch `feat/tenant-prefix-registry` from `develop`; re-read the anchors of
  [inputs/code-facts.md](inputs/code-facts.md) and note which of `module-size-and-layers` and
  `catalogue-port` have merged (RISK-1, RISK-2). If `module-size-and-layers` has merged, record in
  `code-facts.md` the new path `rp_access_callers.yaml` (was `rp_access_services.yaml`), the new home
  `access.adapters.generated.callers` of `VerifiedCaller`/`CallerAccess` (imported by 1.3, 1.4, 2.3),
  the edited import at `rp_api_entrypoints.yaml:24` (2.1 adds its import beside it) and the ceilings
  of `router.py`, `collaboration.py`, `problems.py`; `make reindex`; GitNexus impact on
  `Collaboration.__init__`, `build_router`, `ERROR_KINDS` (HIGH or CRITICAL goes to the owner).
  Accept: the anchors hold or are updated in `code-facts.md`.

## 1. Stage 1: the registry in Python

Wave A: 1.1 (lead, alone). Wave B: 1.2 ∥ 1.3. Wave C: 1.4. Wave D: 1.5 ∥ 1.6. Wave E: 1.7, 1.8.

- [ ] 1.1 Model (lead; [D-1](design.md#d-1), [D-2](design.md#d-2) its `PrefixEntry`/`PrefixList`).
  Files: `rdf_persistence/model/rp_prefixes.yaml` (new; patterns from
  [plan-detail §1](inputs/plan-detail.md#1-the-patterns-design-d-1), in `PrefixDeclaration`'s
  `slot_usage` only), `rp.yaml`, `rp_collaboration.yaml`,
  `model/technical/collaboration/rp_collaboration_services.yaml` (imports `rp_prefixes`; `PrefixEntry`
  with `prefix_id`),
  `tests/fixtures/library/library.yaml` (import the module); then `make generate`,
  `make refresh-snapshot`, `make refresh-surface`, `make refresh-served-golden`. Test first, unit
  `tests/unit/collaboration/test_prefix_rules.py`: [plan-detail §3](inputs/plan-detail.md#3-the-rule-table-of-t1-design-test-design)'s
  table against the generated `PrefixDeclaration` (T1). Accept: T1 passes; each regenerated diff adds
  only the module's class, its slots, `PrefixEntry`, `PrefixList`, and `rp_prefixes.ts`; the two
  schema locks, `rdf_persistence/model/migrations/schema.lock.json` and
  `tests/fixtures/library/migrations/schema.lock.json`, gain only the class, read as "class added",
  rule SAFE (`rdf_persistence_generation/lock.py:266`), with no migration asked.
- [ ] 1.2 Errors (domain; [D-4](design.md#d-4) first half). File `rdf_persistence/core/domain/exceptions.py`.
  Test first, unit `tests/unit/core/test_prefix_errors.py`: `InvalidPrefixDeclaration` is an
  `InvalidBody` carrying `field`; `PrefixTaken` is a `KeyConflict` with `field == "prefix_name"`.
  `tests/unit/api/test_problems.py` collects every class of `exceptions.py` (l.26-30) and needs a
  `ROWS` row for each (l.116-117): add the two rows (and their `TITLES`) with stage 1's answers,
  `InvalidPrefixDeclaration` 400 `invalid-body`, `PrefixTaken` 409 `key-conflict`. Accept: both
  files pass.
- [ ] 1.3 Core (services; [D-3](design.md#d-3), `PrefixDeclarations`), after 1.1. File
  `rdf_persistence/collaboration/services/prefixes.py` (new). Test first, unit
  `tests/unit/collaboration/test_prefixes.py` on `fake_session(keys=aggregate_keys(view))` (T2,
  T3): W1, W2 of [design.md#worked-examples](design.md#worked-examples); E1, E2, E3 (create and
  rename), both fields wrong names `prefix_name`; E6 (bad id, missing, another class), E9 (an
  undecodable graph planted with the fake store), E10 (a keyless `fake_session` given one prefix
  twice), E11 (a fake session whose `graphs_with` sees a replace and a removal made after its
  `heads`: the entry keeps the older version, the removed one is dropped); sorted entries; another
  tenant's mapping empty. Also the row `collaboration.services.prefixes` in
  `tests/unit/layout_table.py` (`_rows("collaboration", "services", …)`; else "has no row in
  LAYOUT", l.487-500). Accept: passes, `test_theme_layout.py` too; module < 300 lines.
- [ ] 1.4 Face and collaboration (services; [D-3](design.md#d-3) `PrefixRegistry`,
  `Collaboration.prefixes`), after 1.2, 1.3. Files: `prefixes.py`, `collaboration.py` (its
  `__init__` gains `self._mapper = mapper`, which it receives but does not store today). Test first,
  unit `tests/unit/collaboration/test_prefix_registry_access.py` (T4): reader lists, reader's write
  refused `Forbidden`, member writes; W3 through `require_principal`; `LookupError` naming the module
  on a schema without it (E8). Accept: passes; `collaboration.py` grows ≤ 12 lines.
- [ ] 1.5 Testkit ([D-6](design.md#d-6)), after 1.4. Files `rdf_persistence/testkit/prefixes.py`
  (new), `testkit/__init__.py`. Test first, unit `tests/unit/testkit/test_declare_prefixes.py` (T8).
  Lead: `make refresh-surface`. Accept: passes; the export is in the public-surface diff only.
- [ ] 1.6 Exports ([D-3](design.md#d-3), [D-4](design.md#d-4)), after 1.4: `PrefixDeclaration`, `PrefixEntry`, `PrefixList`,
  `InvalidPrefixDeclaration`, `PrefixTaken` in `rdf_persistence/__init__.py`. Test first: the
  public-surface fixture check fails, then passes after `make refresh-surface` (lead). Accept: passes.
- [ ] 1.7 Feature ([design.md#test-design](design.md#test-design) F1–F8), after 1.5: copy F1 (service read only), F2, F3, F6, F7 and F8's service step of
  `features/prefix_registry.feature` verbatim to `tests/feature/prefix_registry.feature`, steps in
  `tests/feature/test_prefix_registry.py`, driven through `collaboration.prefixes`; the route
  scenarios are tagged `@stage2` and skipped with that reason. Accept: the stage-1 scenarios pass.
- [ ] 1.8 Lead: scenario-map rows; `make check-all`; the MEDIUM review set; fixes; PR 1.

## 2. Stage 2: the routes

Wave A: 2.1 (lead, alone). Wave B: 2.2. Wave C: 2.3. Wave D: 2.4 ∥ 2.5 ∥ 2.6. Wave E: 2.7.

- [ ] 2.1 Models and kinds (lead; [D-2](design.md#d-2) its `rp_api_entrypoints.yaml` half,
  [D-4](design.md#d-4) its `_ROWS` entries). In `rp_api_entrypoints.yaml`: the import of
  `rdf_persistence/model/rp_prefixes`, `PrefixDeclarationBody`, `PrefixProblem` (`problem_field`,
  `alias: field`), and `ProblemSlug` values `invalid_prefix_declaration`, `prefix_taken`. In the
  **same commit**, `problems.py` gains the two `_ROWS` entries and the constants
  `INVALID_PREFIX_DECLARATION`, `PREFIX_TAKEN` (`_kind` at `problems.py:68` reads `_ROWS` for every
  slug at import, so a slug without its row stops `problems.py` from importing). Then `make generate`
  and the refresh targets. Test first, unit `tests/unit/api/test_prefix_models.py`:
  `PrefixDeclarationBody` takes `a.` (no pattern); `PrefixProblem` refuses a missing
  `problem_field` and dumps it by alias as `field`; `problems.INVALID_PREFIX_DECLARATION` is 422
  `invalid-prefix-declaration`, `problems.PREFIX_TAKEN` 409 `prefix-taken`. Accept: passes; the
  diff adds only the D-2 models, the two slugs and the two kinds.
- [ ] 2.2 Problems ([D-4](design.md#d-4) `ERROR_KINDS` rows, `prefix_problem`, the `mapped_error`
  branch at `problems.py:308-334`), after 2.1. File `problems.py`. Test first, unit
  `tests/unit/api/test_problems.py`: each new error answers its status, slug, `field` and its detail
  (the 409 too, though 409 is not in `_EXPLAINED`); a plain `KeyConflict` still answers
  `key-conflict` with no detail; the gap-listing test still passes. In the same file, 1.2's two
  `ROWS` rows move to `invalid-prefix-declaration` 422 and `prefix-taken` 409, and the check at
  l.125 validates those answers as `PrefixProblem` (a plain `Problem` forbids the `field` key).
  Accept: passes.
- [ ] 2.3 Routes ([D-5](design.md#d-5)), after 2.2. Files `api/entrypoints/prefix_routes.py` (new),
  `router.py` (one call), `tests/unit/layout_table.py` (the row `api.entrypoints.prefix_routes`).
  Test first, unit `tests/unit/api/test_prefix_routes.py` (T5, T6): each row of D-5's table; E4 (415
  and 400), E5 (including `If-Match: *`, read through `heads`), E6, E7; no route without the module.
  Accept: passes, `test_theme_layout.py` too.
- [ ] 2.4 OpenAPI ([D-5](design.md#d-5) `PrefixOpenApi`), after 2.3: `PrefixOpenApi`; test first in `test_prefix_routes.py`: the four
  operations, their problems, absent without the module. Lead: `make refresh-served-golden`, reads the
  diff (only these operations and models). Accept: passes; `make typecheck-openapi-ts` passes.
- [ ] 2.5 Integration ([D-5](design.md#d-5), E3 of [design.md#error-matrix](design.md#error-matrix)), after 2.3: `tests/integration/api/test_prefix_routes_fuseki.py` (T7), two
  concurrent creates of one prefix on Fuseki. Accept: `make test-containers` passes it (lead).
- [ ] 2.6 Docs ([D-7](design.md#d-7)). Accept: `make check-docs` passes.
- [ ] 2.7 Lead: F1, F4, F5, F8 route steps un-skipped and passing; scenario-map rows;
  `make check-all`; `make test-containers`; the review set; fixes; PR 2; acceptance; release note
  naming the consumer's one import line.

## Roadmap

0.0 → 0.1 → 1.1 → (1.2 ∥ 1.3) → 1.4 → (1.5 ∥ 1.6) → 1.7 → 1.8 → 2.1 → 2.2 → 2.3 → (2.4 ∥ 2.5 ∥ 2.6) → 2.7

## Verification

Every scenario of both spec deltas has a passing test; `make check-all` and `make test-containers`
pass; `openspec validate tenant-prefix-registry --strict` passes.

## Tests moved or rewritten

- `tests/unit/api/test_problems.py` (rewritten in place, 1.2 and 2.2): two `ROWS`/`TITLES` rows
  added, and the check at l.125 validates a prefix problem as `PrefixProblem`. It stays in the unit
  lane and still proves that every error class answers its status and problem type.
- `tests/unit/layout_table.py` (two rows added, 1.3 and 2.3): `test_theme_layout.py` still runs it
  in the unit lane and still proves every hand-written module has its layer row.
- The goldens (OpenAPI, served TypeScript, public surface, model shape) are refreshed, not moved;
  their tests run in the unit lane as before.
