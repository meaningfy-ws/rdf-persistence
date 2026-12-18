<!-- SECONDARY INPUT: preserved, never groomed. What the shaping read in the code, 2026-12-18,
     on branch docs/shape-epic-candidates (develop at 7c5d1b882). -->

# Code facts for public-faces

## #860, the root package and the testkit

- `rdf_persistence/__init__.py` is one module with three hand-kept lists: the `TYPE_CHECKING`
  import block, `_LAZY_MODULES` (name to defining module, filled with `dict.fromkeys` groups) and
  `__all__`. `tests/unit/tooling/test_module_size.py` exempts it (`EXEMPT`, "the table of the
  library's public names").
- Names defined under `rdf_persistence/api/` and listed at the root: `install_service`,
  `install_mcp`, `ServiceKit`, `limited_body`, `expected_version`, `matched_version`,
  `settings_from_env`, `remove_with_files`, the eleven generated models of
  `rp_api_entrypoints` (`Authorised`, `LabelUpdate`, `MemberPage`, `Problem`, `ProblemKind`,
  `ReferrerPage`, `TenantCreate`, `WriteBatch`, `WriteBatchResult`, `WriteOperation`,
  `WriteResult`) and `SseSettings`, `ToolkitSettings` of `rp_api_settings`.
- The testkit imports `api` twice: `testkit/streams.py` imports `LIFESPAN_STARTED` from
  `api.entrypoints.service` at run time (a string constant, set on `app.state` by
  `api/entrypoints/service_startup.py`); `testkit/access.py` imports `ServiceKit` under
  `TYPE_CHECKING` only.
- `rdf_persistence/api/__init__.py` holds a docstring only. `.importlinter` lists `rdf_persistence.api`
  as the top theme (`themes-ordered`); `testkit` sits outside the contracts.
- `tests/unit/package/test_public_api.py`: `INDEXED_NAMES` is now eight names; the long
  parametrised list is `rdf_persistence.__all__` itself.
  `tests/unit/package/test_public_surface.py` holds `NAMES` (a count, 197) and reads
  `tests/fixtures/public-surface.json` (name to defining module).
- `openspec/specs/rp-package-boundaries/spec.md`: "Consumers use the public API only" says every
  name is exported from the top-level package; "The public names survive the move" has a scenario
  that imports `ServiceKit` from `rdf_persistence`.

## #946, the interface debt (state today)

- `install_service` (`api/entrypoints/service.py`) takes 26 keywords after `app` (the issue says
  23; `declined_file_classes`, `declined_routes`, `declined_moves`, `publish_behaviour` and
  `bus` came with later changes). `ServiceKit.__init__` (`api/entrypoints/kit.py`) takes 20; both
  files, `kit_wiring.py`, `kit_arguments.py`, `kit_files.py` and others carry a `PLR0913` entry in
  `ruff.toml`.
- Of those, eleven are the consumer's rules and hooks: `grant_validators`, `root_validators`,
  `aggregate_validators`, `delete_validators`, `write_transformers`, `refusal_problems`,
  `declined_moves`, `declined_routes`, `declined_file_classes`, plus `workflows` and `bus`.
  `generator-boundary` is archived (2026-12-05), so "after B10 decides what is configured" is met.
- Router, still open: `_last_segment`, `_media_type_of`, `_version_reader`, `_operation_marker`
  are private names of `api/entrypoints/router.py` imported by `file_routes`, `tenant_routes`,
  `tenant_dump_routes`, `transaction_routes` and `document_api`. `filter_openapi.py` and
  `route_doc_constants.py` exist as modules.
- Two mount sites, still open: `aggregate_routes.py` builds one `DocumentApi` per class and mounts
  `add_assignee_routes` with it; `route_assembly.py` builds a second `DocumentApi` for the same class
  and mounts `add_thread_routes`.
- Not verified here (left out of scope): the issue's claims on `Documents`, `BodyParser`,
  `DocumentClasses._part_predicates` and `DocumentScope`. `_tagged` is still imported privately by
  `api/services/double_values.py`.

## #782, a default for rules

- `install_service` takes `rules: AccessRules | AccessPolicy | Path`, required, keyword-only;
  a `Path` is read by `access/services/policy_file.py` `load_policy`. `ServiceKit` takes
  `rules: AccessRules | AccessPolicy`, required.
- `ServiceSettings.creator_role` (`iris/services/generated/rp_iris_services.py`, model in
  `model/technical/iris/rp_iris_services.yaml`) is a required string: the role a caller gets on a
  tenant it creates.
- `Action` (`access/domain/generated/rp_access.py`) has five members: `read`, `modify`, `delete`,
  `administer` and `annotate`. The issue lists four.
- `RoleDefinition(role, level, actions, relation)` and `AccessRules(role_definitions, iris)` are
  the pieces a default is built from (`access/services/access.py`).
- Already done: `generator-boundary` made the roles file generated. `examples/first-api/app.py`
  passes `Path("library/domain/generated/library.roles.yaml")`, and
  `tutorials/first-api.adoc` step 4 has the reader write an `rp_policy` annotation in the schema and
  run `rp-generate`. The issue's hand-written `library.roles.yaml` no longer exists. What is left of
  the issue is the annotation step and the required argument.

## What `split-the-themes` will move

- Task 2.5 (open): `Tenancy`'s constructor takes `SessionInvariants` and a new root name
  `TenantSessionOptions`; it edits `rdf_persistence/__init__.py` (the root name, the lazy map and
  the `TYPE_CHECKING` import), `public-surface.json`, `NAMES` and the kit's `Tenancy` construction.
  Open issue #863 may add a `catalogue` keyword there.
- Stage 3 (open): iris, schema, core, access modules; `design.md` says "root names unchanged";
  its edits to root files are the moved modules' lines in the lists. The EPIC's No-gos keep
  `public-surface.json` changes to DEC-12 and module rows.
- `split-the-themes` does not touch `install_service`, the router or the testkit's `api` imports.
