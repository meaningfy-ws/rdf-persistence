# Design: one public face for the library, one for the service kit

> Derives from: EPIC `public-faces` (proposal.md), DEC-1 to DEC-3, DEC-5, DEC-7 to DEC-9 (DEC-4 and
> DEC-6 cut); #860, #946 (the name lists only), #782. Capabilities `rp-package-boundaries`,
> `rp-generation`, `rp-service-api`. SMALL, two stages, after `split-the-themes` in whole (DEC-8).

## Context

The root `rdf_persistence` lists 202 names (re-grounded 2026-12-21; the earlier split of 98 imported at once and 99 lazy is
not re-counted). The lazy names load on first use through `_LAZY_MODULES` and `__getattr__`,
repeated in a `TYPE_CHECKING` block and in a literal `__all__`. 21 of the lazy names are defined under `rdf_persistence/api/`:
the service kit. Stage 1 moves those 21 to `rdf_persistence.api` and derives each face's lists
from one table. Stage 2 makes `install_service`'s `rules` optional.

The 21 names (DEC-1, all lazy today): `install_service`, `install_mcp`, `ServiceKit`,
`limited_body`, `expected_version`, `matched_version`, `settings_from_env`, `remove_with_files`,
`SseSettings`, `ToolkitSettings`, and the 11 API models `Authorised`, `LabelUpdate`, `MemberPage`,
`Problem`, `ProblemKind`, `ReferrerPage`, `TenantCreate`, `WriteBatch`, `WriteBatchResult`,
`WriteOperation`, `WriteResult`. No library module uses `ToolkitSettings` as a type, so the
proposal's rabbit-hole "the names that are both" does not fire.

### Anchors (develop d5188e9dd; Read, grep, an AST scan)

"After split" is the path once `split-the-themes` has merged. Where that change's PLAN does not
settle it, the row says **Assumed:** and task 1.1 re-grounds it.

| Anchor (path today → after split) | What holds there |
|---|---|
| `rdf_persistence/__init__.py` (same path) | 591 lines; eager imports, `TYPE_CHECKING` block, `_LAZY_MODULES` (built with `dict.fromkeys`), `__getattr__` (unknown name: `AttributeError`; else import, cache in `globals()`), literal `__all__`. Exempt from the size guard (`tests/unit/tooling/test_module_size.py` `EXEMPT`, limit 300). After split: gains `TenantSessionOptions` (its task 2.5); the rows of `AggregateReader`, `AggregateValidator`, `DeleteValidator`, `WriteTransformer` point to `collaboration/services/rule_types`, `state_iri`, `state_name` to `workflow_states`, `Work` to `bus_work`, `load_role_definitions` to `policy_file`, `load_caller_access` to `caller_access`. All library names: they stay on the root. |
| `rdf_persistence/api/__init__.py` (same) | One docstring line. Becomes the service face. Importing any `rdf_persistence.api.*` module runs it first, so it must import nothing at run time. |
| `api/entrypoints/service.py` (same; split edits its import lines only, its task 4.2) | 301 lines. `install_service(app, *, ..., rules: AccessRules \| AccessPolicy \| Path, settings, ...)`; turns a `Path` into `AccessPolicy.from_document(load_policy(rules))` in the `ServiceKit(...)` call; `__all__` re-exports `LIFESPAN_STARTED`. No logger. |
| `api/entrypoints/service_startup.py` (same) | Defines `LIFESPAN_STARTED = "rp_lifespan_started"`, set on `app.state` by the lifespan. |
| `api/entrypoints/kit_arguments.py` (same; split edits import lines, its task 4.2) | 101 lines, "the kit's constructor arguments, checked and turned into what the kit wires". Imports `AccessRules`, `Problem`. Home of the `rules` default (D-8). |
| `core/domain/` (same) | `base`, `exceptions`, `lang_string`, `media`, `sparql`, `sparql_check`, `sparql_parsing`, `sparql_patterns`, `generated`; each a row of `tests/unit/layout_table.py` `LAYOUT`. |
| `testkit/streams.py`, `testkit/access.py` (same; split touches neither) | `streams.py` imports `LIFESPAN_STARTED` from `api.entrypoints.service`. `access.py`'s `prohibit(kit: "ServiceKit", ...)` and `_scope` use `kit.tenancy`, `kit.iris`, `kit.set_grants`; `ServiceKit` imported under `TYPE_CHECKING`. |
| `testkit/public_imports.py` (same) | `_is_private`: any `rdf_persistence.<submodule>` is private, so `from rdf_persistence.api import X` is refused today. |
| `.importlinter` (same) | `themes-layered`, `themes-ordered` (api highest), four `layers-across-themes` forbidden contracts. Forbidden contracts check indirect imports unless `allow_indirect_imports = true`; an import under `TYPE_CHECKING` counts. The testkit sits outside the layer contracts. |
| `rdf_persistence_generation/library_interface.py` (same) | `LIBRARY = "rdf_persistence"`, `FACADE_READERS = ("rdf_persistence_generation.technical_checks",)`; `is_allowed` lets only a facade reader import `LIBRARY` itself; `rdf_persistence.api` is refused today (not generated, not in the tables). |
| `rdf_persistence_generation/technical_checks.py` (same) | `_exported_names()` reads `rdf_persistence.__all__`; `unexported_technical`, `refuse_unsupported_extensions` ("which rdf_persistence does not export"). |
| `rdf_persistence_generation/extensions/pydantic_split/` (same; a package since `generator-layers`: `generator.py` holds `generate_module_import` and `before_render_template`, `modules.py` holds `public_package` and `target_module`) | `generate_module_import` returns `public_package()` (`rdf_persistence`, from `rp.yaml`) for a toolkit technical schema in a consumer run; `before_render_template` calls `drop_imports(..., unexported_technical(sv), only=public_package())`. `target_module(schema)` is the schema's `python_package` plus its name: `rp_api_entrypoints` is under `rdf_persistence.api.entrypoints.generated`, `rp_api_settings` under `rdf_persistence.api.entrypoints.generated.settings`. A generator input: editing it stales every `rp-manifest.json`. |
| `docs/tools/reference.py` (same) | Renders `reference/public-api.adoc` and `python-api.adoc` from `rdf_persistence` and `rdf_persistence.testkit`; reads `_LAZY_MODULES` and the import sites with `ast` (`asname or name`). `make docs-reference` writes, `make check-docs` checks. |
| Guards (same) | `tests/unit/package/test_public_api.py` (`INDEXED_NAMES`, over `rdf_persistence.__all__`), `test_public_surface.py` (`NAMES = 202`, `tests/fixtures/public-surface.json`, `home_of` reads `_LAZY_MODULES` by name), `test_lazy_exports.py` (`HEAVY` holds `rdf_persistence.api`, httpx, anyio), `tests/unit/api/test_environment.py` (imports `ToolkitSettings`, `SseSettings`, `settings_from_env` from their defining modules; it does not assert the root `__all__`). |
| Importers of a moved name from the root | An AST scan, `.worktrees` left out: 43 Python files (tests/unit 19, tests/integration 5, tests top level 4, tests/e2e 3, tests/feature 2, generated fixtures 2, examples 2, tests/generator 1, tests/perf 5); `test_consumer_problem.py` also reads `rdf_persistence.Problem`. Docs: 11 how-tos plus `architecture/api.adoc` and `architecture/index.adoc` `[#public-api]`. Re-run by task 1.1 on develop 2b8be4b16 (`evidence/re-ground-1-1.md`). |
| Stage 2 (same paths) | `examples/first-api/app.py` passes `rules=Path("library/domain/generated/library.roles.yaml")`; settings `creator_role="librarian"`, `tenant_creator_roles=["founder"]`; `models/library.yaml` carries a top-level `rp_policy` (librarian, tenant level, read, modify, delete, administer). The example's `pyproject.toml` pins `tag = "v0.41.0"`. `make check-example` (PR job "example") and `make check-example-release` (nightly "example-release", the pinned tag) run `docs/tools/check_example.py`. Tutorial step 4 `[#roles]` writes the annotation. |
| Access types (same; split keeps `AccessRules` at `access/services/access.py`, `load_policy` in `policy_file`) | `AccessRules(role_definitions, iris=DEFAULT_IRIS)`; `RoleDefinition(role, level, actions, relation=None)`, `RoleLevel.TENANT`, `Action` (five members) in `access/domain/generated/rp_access.py`. `Workflows` raises `InvalidWorkflow` for a role `rules` lacks. Tenant creation reads `settings.tenant_creator_roles`, not `rules`. |

## Goals and non-goals

Goals: the two faces, their derived lists and guards; the generator importing from the face that
exports a class (DEC-9); a testkit free of `api`; every importer, page and example on the new
face; `rules` optional on `install_service`. Non-goals: the proposal's no-gos; a deprecation
alias; any change to a route, problem or OpenAPI document; a `rules` default on `ServiceKit`.

## Decisions

<a id="d-1"></a>**D-1: the shape of a face** (DEC-2). Each face is one module of this form:

```python
from typing import TYPE_CHECKING, Any

_LAZY_MODULES = {"install_service": "rdf_persistence.api.entrypoints.service", ...}  # the table

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.service import install_service as install_service

def __getattr__(name: str) -> Any: ...  # unchanged body

__all__ = sorted(_LAZY_MODULES)
```

- Every import a face re-exports uses the redundant alias form `from m import A as A`. `mypy.ini`
  sets `implicit_reexport = False`; a probe (mypy 1.20.2) showed a computed `__all__` makes mypy
  report "does not explicitly export" for plain imports and accept the alias form; `ruff check`
  accepts it.
- The root keeps its eager block in the alias form, then derives `__all__` as the eager names
  plus the table. Right after the imports and the `TYPE_CHECKING` block (no statement may sit
  between imports: ruff `E402` is on), `_EAGER = [name for name, value in globals().items() if not
  name.startswith("_") and name not in _STDLIB and not isinstance(value, ModuleType)]`, where
  `_STDLIB` names the five standard-library imports (`TYPE_CHECKING`, `Any`, `ModuleType`,
  `import_module`, `version`; `from types import ModuleType` is the one new import). The module
  test is needed: importing the eager block binds the subpackages `access`, `collaboration`,
  `core`, `files` and `provenance` on the package. `__all__ = sorted((*_EAGER, *_LAZY_MODULES))`.
  `__version__` is set after `_EAGER` and stays out of `__all__`, as today. A literal tuple of
  eager names was rejected: it is the second list DEC-2 removes. Measured on develop d5188e9dd
  with a read-only `uv run python -c`: the `ast` count of names in the root's `from rdf_persistence…`
  imports is 98; the recipe over `vars(rdf_persistence)` (the five module values and the 99 table
  names left out) also gives 98, and equals `set(__all__) - set(_LAZY_MODULES)`. 97 of the 98 are
  classes (`LangString` is not), so a rule by type would not do.
- The `TYPE_CHECKING` block stays literal (a type checker cannot read a table). A test parses each
  face with `ast` and checks: the block's (module, name) pairs equal the table's; no name twice in
  the table, or in the table and the eager block; `__all__` equals eager plus table.
- The name `_LAZY_MODULES` is kept: `reference.py` and `test_public_surface.home_of` read it.
- The service face has no eager block and imports nothing at run time (Context, `api/__init__.py`).
- The root stays in `EXEMPT` (about 330 lines after the change; DEC-2 left it to the table's size).

<a id="d-2"></a>**D-2: `LIFESPAN_STARTED` moves to `core/domain/lifespan.py`** (DEC-3). A new
one-constant module, a row in `layout_table.py` `LAYOUT` (core, domain). `service_startup.py`
imports it from there; `service.py` keeps it in its `__all__` (two tests import it from there:
`tests/unit/api/test_event_wiring.py`, `tests/unit/testkit/test_streams.py`); `testkit/streams.py`
imports it from `core.domain.lifespan`.

<a id="d-3"></a>**D-3: the testkit types the kit by a Protocol** (DEC-3). An import under
`TYPE_CHECKING` counts for import-linter, so a string annotation does not help. `testkit/access.py`
declares a private `_Kit(Protocol)` with read-only properties `tenancy: Tenancy` and
`iris: Iris` (the types `ServiceKit` sets them to, from `kit_wiring`'s parts) and
`async def set_grants(self, tenant: str, grants: GrantSet, if_version: str, principal: Principal) -> str`
(`ServiceKit.set_grants`'s signature); `prohibit(kit: _Kit, ...)`. Mypy checks that a
`ServiceKit` satisfies it wherever a test passes one.
`.importlinter` gains a forbidden contract, source `rdf_persistence.testkit`, forbidden
`rdf_persistence.api`, indirect imports checked (task 1.7, once the root no longer imports `api`;
today the chain `testkit._moved` → `rdf_persistence` → `rdf_persistence.api` exists).

<a id="d-4"></a>**D-4: `assert_public_imports` knows the service face.** In `_is_private`,
`rdf_persistence.api` and `rdf_persistence.api.<X>` are public unless `<X>` is a module of
`rdf_persistence/api/` (`entrypoints`, `services`, ...), by the same `_submodules` reading the
testkit branch uses. The docstring names the face.

<a id="d-5"></a>**D-5: the generator reads both faces** (DEC-9).
- `library_interface.py`: `SERVICE_FACE = f"{LIBRARY}.api"`; `is_allowed` lets a facade reader
  import `LIBRARY` or `SERVICE_FACE`.
- `technical_checks._exported_names()`: the union of both faces' `__all__`; the refusal text says
  "which neither rdf_persistence nor rdf_persistence.api exports".
- `pydantic_split.generate_module_import`: for a toolkit technical schema in a consumer run,
  return `SERVICE_FACE` when `target_module(schema)` starts with `SERVICE_FACE + "."`, else
  `public_package()`. `before_render_template` runs `drop_imports(..., only=...)` once per face.
- The generated fixtures `tests/fixtures/library/services/generated/library_problems.py` and
  `loan_checks_response.py` then import from `rdf_persistence.api` after `make generate`.

<a id="d-6"></a>**D-6: one mechanical repoint.** Of the 43 Python importers, 41 change by one
rewrite: each `from rdf_persistence import (...)` that names a moved name is split into a root
import and a `from rdf_persistence.api import ...`. One ast-grep rule (or a hand edit where the
rule cannot reach), run once, reviewed as one diff, with `ruff` sorting the imports after. The
other 2, `tests/fixtures/library/services/generated/library_problems.py` and
`loan_checks_response.py`, are generated: they change only by `make generate` (task 1.3), never by
hand. The scan has two parts: the AST scan of imports, and a grep of `rdf_persistence\.<name>`
for each moved name in `.py`, `.adoc`, `.ts`, `.yaml`, `.json` and `.toml` files (`.worktrees`,
`openspec/`, `CHANGELOG.md` left out), for strings and attribute reads. Run on develop d5188e9dd,
the grep finds three hits: `tests/unit/api/test_mcp_install.py` (a subprocess probe string
`"rdf_persistence.install_mcp;"`), and `tests/generator/unit/test_consumer_problem.py` twice (its
module docstring and `issubclass(HeldKeyProblem, rdf_persistence.Problem)`, both rewritten in
task 1.3). Each hit becomes `rdf_persistence.api.<name>`. This is the one stated
exception to `task_max_files` = 3: the change per file is an import line, and splitting it across
tasks would leave the suite red between them. The guards change in the same task: the moved rows
of `public-surface.json`, `NAMES` (its value at stage start minus 21), `INDEXED_NAMES`,
`HEAVY` (+ `fastapi`). The 21 rows leave `public-surface.json`
on purpose: that file pins the root's surface, and the service face is pinned by `test_faces.py`
(its `__all__` is the 21 names); no second surface file is added.

<a id="d-7"></a>**D-7: the docs follow the code.** `reference.py` renders a third section for
`rdf_persistence.api` beside the two; `make docs-reference` rewrites the partials. The 11 how-tos
and `architecture/api.adoc` change their import lines; `architecture/index.adoc` `[#public-api]`
names the two faces and says generated code imports a toolkit class from the face that exports it;
`reference/python-api.adoc` stops saying "Both lists". Each changed page's `:page-checked:` moves.
The CHANGELOG migration note is the lead's, at close (DEC-8). Between tasks 1.7 and 1.8
`make check-docs` is red on the stage branch (`reference.py --check` finds the rendered partials
stale once the root loses 21 names); it is green at the stage close (task 1.9),
and no commit between them leaves the PR.

<a id="d-8"></a>**D-8: the `rules` default** (DEC-5).
- `install_service`: `rules: AccessRules | AccessPolicy | Path | None = None`; the `ServiceKit(...)`
  call passes `rules=service_rules(rules, settings)`.
- `kit_arguments.service_rules(rules, settings)`: `None` gives
  `AccessRules([RoleDefinition(role=settings.creator_role, level=RoleLevel.TENANT, actions=list(Action))])`
  and logs one warning, then returns; a `Path` gives `AccessPolicy.from_document(load_policy(rules))`
  (moved unchanged from `service.py`); anything else is returned as it is.
- Logging, per `tests/unit/package/test_log_calls.py`: module `log = logging.getLogger(__name__)`,
  one constant message (`"install_service uses the default access rules: the creator role holds every action on its tenant"`),
  `extra=log_extra(LogContext(step="default-rules"))`. "Start-up" in the spec is the
  `install_service` call, before the app serves.
- `ServiceKit` is unchanged. The example drops `rules=` and its `rp_policy` annotation; the
  tutorial drops step 4 and its table's "`creator_role` from the roles file" wording.

## Anti-patterns

- A name on both faces "for one release" (Q-2 chose no alias; the face test refuses it).
- An eager import in `rdf_persistence/api/__init__.py`: every `api.*` import would load FastAPI and
  could cycle.
- Loosening a guard to pass: `allow_indirect_imports` on the testkit contract, a name added to an
  allow list, a test skipped. A chain the contract finds goes back to the lead.
- A plain import in a face with a computed `__all__` (mypy fails consumers, D-1).
- The generator importing `rdf_persistence.api.entrypoints.generated...` directly for a consumer
  run (reads past the face, against `generator-boundary`).
- A default that names any role but `creator_role`, or a `rules` default on `ServiceKit`.

## Invariants

The rows await the owner's confirmation.

| Id | Invariant | Example (holds; breaks) | Create | Update | Replace | Delete | Bulk or import | Internal |
|---|---|---|---|---|---|---|---|---|
| INV-1 | A public name sits on exactly one face, and that face's `__all__`, table and `TYPE_CHECKING` block agree | holds: `install_service` in `rdf_persistence.api.__all__` only; breaks: `Problem` in both `__all__` | `test_faces.py` | `test_faces.py` | none | `test_faces.py`, `test_public_surface.py` | none | none |
| INV-2 | No module of `rdf_persistence/testkit/` imports `rdf_persistence.api`, directly or through another module | holds: `streams.py` imports `core.domain.lifespan`; breaks: `access.py` imports `ServiceKit` under `TYPE_CHECKING` | the `.importlinter` testkit contract | the `.importlinter` testkit contract | none | none | none | none |
| INV-3 | With `rules` left out, the rules name `settings.creator_role` and no other role | holds: one `RoleDefinition` for `librarian`; breaks: a default granting `reader` | `test_kit_arguments.py`, `test_default_rules.py` | none | none | none | none | none |

Write paths. INV-1: create is a name added to a face's table, update a row's module changed,
delete a name dropped; a face is source code, so nothing replaces, bulk-loads or writes it
internally. `test_faces.py` is built in tasks 1.2, 1.6 and 1.7. INV-2: create is a new testkit
module, update a changed import; the other kinds do not exist for an import graph. The contract is
added in task 1.7 and runs in `make check-architecture`. INV-3: the default is built once, at the
`install_service` call, by `service_rules` (task 2.1); `AccessRules` is immutable after it, and no
other path builds it.

## Error matrix

| Case | Result |
|---|---|
| `rdf_persistence.install_service` (any moved name at the root) | `AttributeError` from `__getattr__`, as for any unknown name |
| `rdf_persistence.api.nope` | `AttributeError` naming `rdf_persistence.api` |
| A face's block and table disagree | the face test fails naming the name and both modules |
| A consumer schema extends a toolkit class neither face exports | `SchemaGenerationError` naming both classes, nothing written |
| `rules=None`, a workflow names another role | `InvalidWorkflow` naming the role (existing check) |
| `rules=None`, a caller outside `tenant_creator_roles` creates a tenant | refused as today: the default does not touch tenant creation |
| `rules=Path` to a bad file | `InvalidRoleDefinition`, as today |
| `rules=None`, `settings.creator_role` blank | cannot happen: `ServiceSettings.creator_role` is required with pattern `^.+$` (`rp_iris_services.yaml`), so building the settings raises pydantic's `ValidationError`, as today |
| `rules=None`, `settings.creator_role` holds a comma | `RoleDefinition.role` has pattern `^[^,]+$` (`rp_access.py`), so `service_rules` raises pydantic's `ValidationError` at the `install_service` call; no new check |

## Risks

- **RISK-1: the nightly "example-release" goes red** from the stage 1 merge until the release:
  it runs the tree's `check_example.py` against the pinned `v0.41.0`, while the tree's example
  imports from `rdf_persistence.api`, which that tag lacks (`check_example.py`: `--against=release`
  keeps the git-tag source, `--against=tree` rewrites it to the checkout). The example cannot wait (the PR job "example" checks
  the tree). Mitigation: the lead names it in the stage 1 PR and asks for a release soon after
  stage 2 (DEC-8 ships both in one).
- **RISK-2: typed consumers depend on the alias form.** A plain import slipping into a face passes
  every runtime test and fails only a consumer's mypy. The face test checks the alias form.
- **RISK-3: consumers must regenerate** (DEC-9): generated code that imports an API model from the
  root fails at import. The freshness check names it stale after the toolkit's version changes;
  the CHANGELOG note says so.
- **RISK-4: in-flight changes add root names.** `mcp-surface` and others may add a name or a test
  importing a moved name. The second to land rebases; task 1.7's scan is re-run on the stage
  branch before the PR.
- **RISK-5: `split-the-themes`' spec says the root names "SHALL stay the same objects".** Read as
  scoped to that change's split; this change's delta "The public names survive the move" adds
  the service face's sentence. If the owner reads it otherwise, it is a question, not a fix.
- **RISK-6: the default grants `annotate` too** (five actions, the issue said four). It is what
  "every member of `Action`" says (DEC-5); the warning names the default.
- **RISK-7 (fired): `generator-layers` split `extensions/pydantic_split.py` into a package.** It
  merged first: `generate_module_import` and `before_render_template` are in
  `extensions/pydantic_split/generator.py`, `public_package` and `target_module` in `modules.py`
  (task 1.1 re-read them on develop 2b8be4b16).

## Migration

One release for both stages (DEC-8). A consumer changes each import of a moved name to
`rdf_persistence.api`, regenerates its generated code, and may drop `rules=` on a first project.
The lead writes the CHANGELOG before-and-after list at the close of stage 2.

## Test strategy

- Face shape and agreement: unit, `tests/unit/package/test_faces.py` (new), both faces.
- Lazy loading: unit, `test_lazy_exports.py`: a fresh `import rdf_persistence` and a fresh
  `import rdf_persistence.api` load no `fastapi`.
- Moved names: unit, `test_public_api.py`, `test_public_surface.py` (`test_environment.py` asserts no root name, so it has nothing to move).
- Generator: generator lane, `test_consumer_problem.py`, `test_library_interface.py`,
  `test_ext_pydantic_split.py`.
- Testkit: unit, `tests/unit/testkit/test_public_imports.py`, the `.importlinter` contract through
  `make check-architecture`.
- Default rules: unit, `tests/unit/api/test_kit_arguments.py` (new); feature, a first-project test
  through `TestClient` (the two scenarios of `rp-service-api`); the example through
  `make check-example`.
