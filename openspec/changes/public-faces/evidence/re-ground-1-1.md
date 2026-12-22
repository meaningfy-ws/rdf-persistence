# Task 1.1: re-ground on develop 2b8be4b16 (2026-12-21)

Read, grep and an AST scan on the stage worktree (branch `feat/public-faces-1`, develop
`2b8be4b16`; `split-the-themes` merged as `5ce4055f4`, PR #1127). Not run: `make reindex-graph` and
GitNexus `impact` (builders run none; the lead holds the reindex slot). `impact` on
`install_service`, `_exported_names`, `generate_module_import`, `assert_public_imports`, `prohibit`
is still to run by the lead.

## Verdict: drift, yes. Back with the planner; `design.md` and `tasks.md` are not edited, 1.1 is not ticked.

### Drift (a claim that no longer holds, or a number the briefs name)

| # | Anchor | PLAN says | Found |
|---|---|---|---|
| 1 | Guards, `test_public_surface.py` | `NAMES = 197` (tasks 1.6, briefs 1.2 to 1.8) | `NAMES = 202`; `rdf_persistence.__all__` has 202 entries; `public-surface.json` has 202 keys. The 21 names are among them. |
| 2 | Importers of a moved name | 39 files; tests/perf 1 | 43 files: tests/perf **5** (`test_dependents_cost`, `catalogue_fixture`, `conftest`, `test_catalogue_budgets`, `test_batch_class_reads_cost` under `tests/perf/store/`, plus others the scan counts), the rest as planned (unit 19, integration 5, top level 4, e2e 3, feature 2, fixtures 2, examples 2, generator 1). `test_consumer_problem.py` still reads `rdf_persistence.Problem` (the only attribute use). Task 1.7's "37 importers" follows (43 minus the 2 fixtures of 1.3 and `test_consumer_problem` handled in 1.3, to be recounted by the planner). Docs not re-counted. |
| 3 | Guards, `tests/unit/api/test_environment.py` | asserts `ToolkitSettings`, `SseSettings`, `settings_from_env` in the root `__all__` | It does not: it imports them from `api.entrypoints.environment` and `api.entrypoints.generated.settings.rp_api_settings`; no `__all__` assertion. The task that "moves" this assertion (test strategy: "Moved names ... `test_environment.py`") has nothing to move. |
| 4 | `extensions/pydantic_split.py` | one module; `generate_module_import`, `before_render_template`, `target_module`, `public_package` in it | RISK-7 has fired: `generator-layers` merged; it is the package `extensions/pydantic_split/`: `generator.py:81` `generate_module_import` (uses `public_package()` at :90), `generator.py:121` `before_render_template` (`drop_imports(..., only=public_package())` :134), `modules.py:27` `public_package`, `modules.py:89` `target_module`. Task 1.3's file list (`extensions/pydantic_split.py`) is stale. |
| 5 | `core/domain/` | `base, exceptions, lang_string, media, sparql, sparql_parsing, generated` | Also `sparql_check`, `sparql_patterns` (`ls rdf_persistence/core/domain`). Task 1.4 adds `lifespan.py` beside them; the `LAYOUT` row set of `tests/unit/layout_table.py` should be re-read for the two. |
| 6 | Line counts | root 569; `service.py` 276; `kit_arguments.py` 91 | 591; 301; 101. Counts only; the claims about content hold (see below). |

### Held

- `rdf_persistence/__init__.py`: lazy table, `TYPE_CHECKING` block, `dict.fromkeys` rows, literal `__all__`; after-split rows present: `TenantSessionOptions` (`tenancy.services.tenant_sessions`), `AggregateReader`/`AggregateValidator`/`DeleteValidator`/`WriteTransformer` to `collaboration/services/rule_types`, `state_iri`/`state_name` to `workflow_states`, `Work` to `bus_work`, `load_role_definitions` to `policy_file`, `load_caller_access` to `caller_access` (all four **Assumed:** root rows confirmed). `EXEMPT` row in `test_module_size.py` holds.
- All 21 names are lazy on the root, mapped to `api.entrypoints.*` (`ServiceKit` to `kit`, `install_mcp` to `mcp_server`, `install_service` to `service`, `limited_body` to `router`, `expected_version`/`matched_version` to `negotiation`, `settings_from_env` to `environment`, `remove_with_files` to `api/services/file_removal`, `SseSettings`/`ToolkitSettings` to the settings models, the 11 API models to the generated entrypoints module).
- `api/__init__.py` is 1 line. `service.py`: `rules: AccessRules | AccessPolicy | Path`, `AccessPolicy.from_document(load_policy(rules)) if isinstance(rules, Path)` (:245); `__all__` = `LIFESPAN_STARTED`, `install_service`, `require_same_principals` (re-exports `LIFESPAN_STARTED`; the claim holds). `kit_arguments.py` imports `AccessRules` and `Problem`.
- `service_startup.py:19` defines `LIFESPAN_STARTED`; `testkit/streams.py:20` imports it from `api.entrypoints.service`.
- `testkit/access.py`: `prohibit(kit: "ServiceKit")`, `_scope`, `ServiceKit` under `TYPE_CHECKING` from `api.entrypoints.kit`. `testkit/public_imports.py` has `_is_private`, `assert_public_imports`.
- `.importlinter`: `themes-layered`, `themes-ordered`, four `layers-across-themes` contracts, `allow_indirect_imports = true` present (at :102, in one contract; not re-read which).
- `library_interface.py`: `LIBRARY = "rdf_persistence"`, `FACADE_READERS = ("rdf_persistence_generation.technical_checks",)`, `is_allowed` as described. `technical_checks.py`: `_exported_names` (:28), `unexported_technical` (:55), the "which rdf_persistence does not export" text (:89).
- `docs/tools/reference.py` reads `_LAZY_MODULES` and `asname or name`. `test_lazy_exports.py` `HEAVY` holds `rdf_persistence.api`, httpx, anyio. `test_public_api.py` `INDEXED_NAMES` exists.
- Stage 2 rows: `examples/first-api/app.py` `rules=Path("library/domain/generated/library.roles.yaml")` (:41), `creator_role="librarian"`, `tenant_creator_roles=["founder"]`; `pyproject.toml` pin `v0.41.0`; `make check-example`, `check-example-release` exist; `AccessRules(role_definitions, iris=DEFAULT_IRIS)`; `RoleDefinition`, `RoleLevel`, `Action` in `access/domain/generated/rp_access.py`; `tenant_creator_roles` read in `kit_access.py` and `kit.py`.

### Not checked

`models/library.yaml` `rp_policy` and the tutorial `[#roles]` step (outside the files read); doc-page counts (11 how-tos); exact `.importlinter` contract bodies; GitNexus `impact`.

### Scan method

`temp/scan.py` (ast, `from rdf_persistence import <one of the 21>`, `.worktrees`, `.venv`, `temp` left out).
