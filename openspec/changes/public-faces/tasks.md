> Derives from: EPIC `public-faces` (proposal.md), DEC-1 to DEC-3, DEC-5, DEC-7 to DEC-9 (DEC-4, DEC-6 cut); issues #860, #946 (the name lists only), #782. Decisions: D-1 to D-8 ([design.md#decisions](design.md#decisions)). Owner questions: Q-1 to Q-6 (proposal.md), each taken as recommended. DECs: [proposal.md#key-decisions](proposal.md#key-decisions); risks: [design.md#risks](design.md#risks).

Appetite SMALL: two stages, review set and checker per `epic-delivery` for SMALL. Starts after
`split-the-themes` in whole (DEC-8).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit. Guards, word
for word from `AGENTS.md`: never run by hand `make test-fast`, `make test`, `make test-changed`,
`make check-all`, `make test-seed` or `pytest --testmon`; wait for a long command through its
completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout` around a wait; only
the lead runs `make generate` or `uv sync` in a shared worktree; stop a process by PID only, never
`pkill -f` or any kill by pattern. A task that edits a file listed under `inputs` of an
`rp-manifest.json` (the generator package and the library modules in
`rdf_persistence_generation/library_interface.py` `READING`) stops every pytest session until
`make generate` runs: its brief says so, and its builder works in its own worktree and runs
`make generate` there. Here that is task 1.3. Commit body `Refs: public-faces <task> <D-n>`.

**Tests moved or rewritten** (each still runs in the lane named, and proves what is said):

| Test | Lane | Proves after the change |
|---|---|---|
| `tests/generator/unit/test_consumer_problem.py` | generator | a consumer problem imports `Problem` from `rdf_persistence.api` and subclasses `rdf_persistence.api.Problem` |
| `tests/generator/unit/test_library_interface.py` (facade-reader test) | generator | a facade reader uses only names of the two faces' `__all__` |
| `tests/generator/unit/test_ext_pydantic_split.py` (consumer-run imports) | generator | an api-theme technical class is imported from `rdf_persistence.api`, any other from `rdf_persistence` |
| `tests/unit/package/test_public_api.py`, `test_public_surface.py` | unit | the root lists the library names only; the 21 moved rows are gone from `public-surface.json` |
| `tests/unit/package/test_lazy_exports.py` | unit | neither face loads `fastapi` on import |
| `tests/unit/testkit/test_public_imports.py` | unit | `from rdf_persistence.api import X` is public, `rdf_persistence.api.entrypoints` is not |
| the 41 importers by rewrite, `test_mcp_install.py`'s probe string, the 2 generated fixtures by `make generate` (D-6) | unit, feature, generator, e2e, perf, and integration in `make test-containers` | unchanged behaviour; only import lines change |

**Scenario map.** Builders list their new test ids with the scenario each marks
(`@pytest.mark.spec("<capability>", "<requirement>", "<scenario>")`); the lead adds the rows to
`tests/audit/scenario-map.csv` at each close.

GitNexus `impact` was read before writing (read-only, index 14 commits behind HEAD, so stale):
`SplitPydanticGenerator.generate_module_import` LOW, 2 direct callers, one call site unresolved;
`install_service` not found in the index. Task 1.1 re-runs it on a fresh index.

## 1. Stage 1: two faces

- [x] 1.1 **Re-ground (lead).** Done 2026-12-21 on develop 2b8be4b16: `evidence/re-ground-1-1.md`;
  its drift is folded into this PLAN (NAMES 202, 43 importers, `pydantic_split/` package). The
  reindex and `impact` calls stay with the lead. `split-the-themes` merged into `develop`; branch
  `feat/public-faces-1`. `make reindex-graph` once the coordinating session grants the slot, then
  GitNexus `impact` on `install_service`, `_exported_names`, `generate_module_import`,
  `assert_public_imports`, `prohibit`; HIGH or CRITICAL goes to the owner. Re-read each anchor row
  of design.md on the merge commit; check the **Assumed:** rows: the root's rows for
  `TenantSessionOptions`, `rule_types`, `workflow_states`, `bus_work`, `policy_file`,
  `caller_access`; the AST scan of root importers of the 21 names (43 files today); `NAMES` (202
  today). · D-1 · DEC-8
  - Done when: each anchor holds, or its drift (a claim that no longer holds) is back with the
    planner; the numbers named in every brief of 1.2 to 1.8.

- [x] 1.2 **The service face** (builder; after 1.1). [D-1](design.md#d-1) · DEC-1 · DEC-2 · small 60
  - Test first (unit) `tests/unit/package/test_faces.py` (new): `rdf_persistence.api.__all__` is
    the 21 names, sorted; each resolves to the object at its defining module; the
    `TYPE_CHECKING` block's (module, name) pairs equal `_LAZY_MODULES`, every import in alias form;
    `rdf_persistence.api.nope` raises `AttributeError`. Red: the face is one docstring.
  - Files: `rdf_persistence/api/__init__.py`.
  - Keep: the 21 names stay on the root too until 1.7; no run-time import in the face.
  - Done when: the test green; `make lint check-quality`; `make check-architecture`.

- [x] 1.3 **The generator reads both faces** (builder, own worktree, the generate guard; after 1.2).
  [D-5](design.md#d-5) · DEC-9 · small 40
  - Test first (generator) `test_ext_pydantic_split.py`: a consumer run imports a class of
    `rp_api_entrypoints` from `rdf_persistence.api` and a class of a lower theme from
    `rdf_persistence`. `test_library_interface.py`: `is_allowed("rdf_persistence_generation.technical_checks", "rdf_persistence.api")`
    is true, from any other generator module false. `test_consumer_problem.py`: the generated
    `library_problems.py` holds `from rdf_persistence.api import`, and `HeldKeyProblem` subclasses
    `rdf_persistence.api.Problem`; a class neither face exports is refused with the new text.
  - Files: `rdf_persistence_generation/library_interface.py`, `technical_checks.py`,
    `extensions/pydantic_split/generator.py` (`generate_module_import`, `before_render_template`),
    `extensions/pydantic_split/modules.py` (`public_package`, `target_module`, read only unless the
    face name needs a helper there).
  - Done when: the three test files green; `make generate` run in the worktree (the two fixtures
    `library_problems.py`, `loan_checks_response.py` import from `rdf_persistence.api`);
    `make lint check-quality`.
  - Return: the lead merges 1.3's worktree into the stage branch only when no other builder is
    mid-task (1.4, 1.5 and 1.6 returned), because the merge stops every pytest session there
    until `make generate` runs; then runs `make generate` once in the stage worktree, before
    briefing 1.7.
  - Marks: `rp-generation` "a consumer problem"; `rp-package-boundaries` "a facade reader reads
    the service face".

- [x] 1.4 **`LIFESPAN_STARTED` below `api`** (builder; after 1.1; parallel to 1.2).
  [D-2](design.md#d-2) · DEC-3 · small 10
  - Test first (unit) `tests/unit/layout_table.py` gains the row (core, domain, `lifespan`); the
    layout test reds until the module exists.
  - Files: new `rdf_persistence/core/domain/lifespan.py`; `api/entrypoints/service_startup.py`;
    `testkit/streams.py`.
  - Keep: `service.py`'s `__all__` still lists `LIFESPAN_STARTED`; `test_event_wiring.py` and
    `test_streams.py` unchanged and green.
  - Done when: the layout test and both kept tests green; `make lint check-quality`.

- [x] 1.5 **The testkit's kit type and the public-import check** (builder; after 1.2).
  [D-3](design.md#d-3), [D-4](design.md#d-4) · DEC-3 · small 40
  - Test first (unit) `tests/unit/testkit/test_public_imports.py`: a file with
    `from rdf_persistence.api import install_service` passes; one with
    `from rdf_persistence.api.entrypoints.service import install_service` fails naming it.
  - Files: `rdf_persistence/testkit/access.py`, `rdf_persistence/testkit/public_imports.py`.
  - Keep: `prohibit`'s callers pass a `ServiceKit` unchanged; mypy accepts them (`make lint`).
  - Done when: the test green; `grep -rn "rdf_persistence.api" rdf_persistence/testkit/` finds
    only `public_imports.py`'s strings; `make lint check-quality`.

- [x] 1.6 **The root derives its lists** (builder; after 1.2). [D-1](design.md#d-1) · DEC-2 · small 250
  - Test first (unit) `test_faces.py`: the root's `__all__` equals its eager names plus its table;
    the root's `TYPE_CHECKING` pairs equal its table; every eager and block import in alias form;
    no subpackage (`access`, `core`, ...) is in `__all__` (D-1's module test). Red: the root's
    imports are plain.
  - Files: `rdf_persistence/__init__.py`.
  - Keep: the same 202 names (or the 1.1 count), `public-surface.json` unchanged; `EXEMPT` row
    stays.
  - Done when: `test_faces.py`, `test_public_api.py`, `test_public_surface.py`,
    `test_lazy_exports.py` green; `make lint check-quality`.

- [x] 1.7 **The 21 names leave the root** (builder; after 1.3 to 1.6). [D-6](design.md#d-6),
  [D-3](design.md#d-3) · DEC-1 · Q-2. The one stated exception to `task_max_files`: 41 importers
  change an import line each, in one reviewed diff; the 2 generated fixtures changed in 1.3 by
  `make generate`, never by hand.
  - Test first (unit) `test_faces.py`: no name is on both faces; `rdf_persistence.install_service`
    raises `AttributeError`. `test_lazy_exports.py`: `HEAVY` gains `fastapi`; fresh
    `import rdf_persistence` and `import rdf_persistence.api` load no `fastapi`. Red: the names are
    on the root.
  - Files: `rdf_persistence/__init__.py` (21 rows and block lines out), `.importlinter` (forbidden
    contract `rdf_persistence.testkit` → `rdf_persistence.api`, indirect imports checked); then the
    41 importers by one ast-grep rewrite, `ruff` after; the string hit
    `tests/unit/api/test_mcp_install.py` (`"rdf_persistence.install_mcp;"` →
    `"rdf_persistence.api.install_mcp;"`); the guards `public-surface.json` (its 21 rows out, on
    purpose, D-6), `NAMES` (1.1 count minus 21), `INDEXED_NAMES` (`test_environment.py` asserts no root name: no edit).
  - Keep: no `allow_indirect_imports`, no allow-list entry, no skip; a chain the contract finds
    goes to the lead.
  - Done when: every edited test file green by `uv run pytest <file>`; both parts of D-6's scan
    (the AST scan and the `rdf_persistence\.<name>` grep) find no root use of a moved name;
    `make check-docs` may stay red until 1.8 (D-7); `make check-architecture`; `make lint check-quality`.
  - Marks: `rp-package-boundaries` "a service name at the root", "the library alone", "the
    testkit and the api", "the public names", "a name used by the toy library".

- [x] 1.8 **Docs** (builder; after 1.7). [D-7](design.md#d-7) · DEC-1 · DEC-9
  - Files: `docs/tools/reference.py` (third section, `rdf_persistence.api`); then
    `make docs-reference`; the pages `howto/{access,files,mcp,serve,settings,store-and-read,tenant-stores,test,typescript-client,uml-to-linkml,workflow}.adoc`,
    `architecture/{api,index}.adoc`, `reference/python-api.adoc` (import lines and the
    `[#public-api]` text), each with `:page-checked:` moved. A docs task, so the page count is not
    held to `task_max_files`.
  - Done when: `make check-docs` green (the checker).

- [x] 1.9 **Close (lead).** [D-6](design.md#d-6), [D-7](design.md#d-7) · DEC-1 · DEC-8 · DEC-9 ·
  RISK-1. The last code edit in: `make reindex-graph` (slot granted), GitNexus
  `detect_changes`; `make check-all`; `make test-containers` (integration importers changed);
  review set per `epic-delivery`; scenario-map rows; the stage 1 PR names RISK-1 (nightly
  "example-release" red until the release) and asks for the release after stage 2.
  - Done when: all green, review findings closed, PR merged into `develop`.

## 2. Stage 2: the default for `rules`

**Stage start (lead).** Stage 1 merged; branch `feat/public-faces-2`; re-read the stage 2 rows of
design.md's anchors (`kit_arguments.py`, `service.py`'s `rules` line, the example, the tutorial).

- [x] 2.1 **`rules` optional** (builder). [D-8](design.md#d-8) · DEC-5 · small 40
  - Test first (unit) `tests/unit/api/test_kit_arguments.py` (new): `service_rules(None, settings)`
    gives one `RoleDefinition` for `settings.creator_role`, `RoleLevel.TENANT`, every `Action`, and
    logs one warning (caplog); a `Path` gives an `AccessPolicy` as before; given rules are returned
    as they are, no warning.
  - Test first (feature) `tests/feature/test_default_rules.py` (new, the pytest style of
    `test_application_data.py`): `installed(app, toy, rules=None, workflows=[])` from
    `tests/toy_service.py`, then `made(client, headers)` with a caller in `tenant_creator_roles`
    creates a tenant and writes a book, and the book reads back; with
    `workflows=[REVIEW_WORKFLOW]` (`tests/toy.py`, the file
    `tests/fixtures/library/domain/generated/workflows/review.workflow.yaml`, whose transitions name
    `reviewer` beside the toy's creator role `librarian`), `installed(...)` raises
    `InvalidWorkflow` naming `reviewer`.
  - Files: `rdf_persistence/api/entrypoints/kit_arguments.py`,
    `rdf_persistence/api/entrypoints/service.py`.
  - Keep: `ServiceKit` unchanged; `service.py` under 300 lines; `test_log_calls.py` green.
  - Done when: both test files green; `make lint check-quality`.
  - Marks: `rp-service-api` "a first project with no rules", "a project that passes its own".

- [x] 2.2 **The first project loses its role step** (builder; after 2.1). [D-8](design.md#d-8) · DEC-5
  - Files: `examples/first-api/app.py` (no `rules=`), `examples/first-api/models/library.yaml`
    (no `rp_policy`), `docs/modules/ROOT/pages/tutorials/first-api.adoc` (step 4 out, steps
    renumbered, the settings table's `creator_role` wording); `howto/{serve,access}.adoc` say
    `rules` may be left out for a first project.
  - Done when: `make check-example` green (try_it's tenant, write and read unchanged);
    `tests/generator/integration/test_first_api_example.py` green; `make check-docs` (the checker).

- [x] 2.3 **Close (lead).** `make check-all`; review set; scenario-map rows; `CHANGELOG.md`
  *Unreleased*: the BREAKING list of the 21 moved names before and after, regenerate generated
  code (DEC-9), `rules` optional; #860 and #782 closed by the PR, #946's name-list box ticked
  (DEC-7).
  - Done when: all green, PR merged; the lead asks for the release (RISK-1).
