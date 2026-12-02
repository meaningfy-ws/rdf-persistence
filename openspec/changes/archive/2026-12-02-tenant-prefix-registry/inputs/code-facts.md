# Code facts of tenant-prefix-registry (secondary)

Read by the planner on `develop` at `b57109fbb`, 2026-12-01. The builder re-reads each anchor at
stage start (task 0.1); a moved anchor is followed by name.

## Model and generation

- Domain modules: `rdf_persistence/model/rp_*.yaml`; `rp.yaml` imports them all. `rp_collaboration.yaml`
  defines no class and imports `rp_collections`, `rp_discussion`, `rp_workflow`, generated together
  into `rdf_persistence.collaboration.domain.generated` (its `rp-manifest.json` lists the YAML inputs).
- `Comment` (`rp_discussion.yaml:60-91`): `mixins: [AggregateRoot, Tracked]`, annotations
  `rp_path: rp-comments`, `rp_iri_type: rp-comment`, `rp_writes: toolkit`. The precedent.
- Tenant-scoped unique keys: `unique_keys` with the `rp_unique_scope: tenant` annotation
  (`rp_core.yaml:402-408`); `rp_access.yaml:58-65` shows the `unique_keys` form. A clash at commit
  raises `KeyConflict(iris, keys)` (`core/domain/exceptions.py:43`).
- Technical schemas: `rp_api_entrypoints.yaml` (request bodies, `Problem` at `:67`, `InUseProblem` at
  `:84`, `ProblemSlug` at `:495`); `rp_collaboration_services.yaml` (the collaboration's read models,
  e.g. `MemberList`). Both are in `SERVED_SCHEMAS` (`schema/services/schema.py:35-44`), merged into
  the served TypeScript `rp_service.ts`. A slot `prefix` exists in `rp_iris_services.yaml:126`.
- Each imported toolkit domain module gets its own `rp_<module>.ts` in the toolkit-owning TypeScript
  target (`tests/fixtures/library/golden/served_typescript/rp_discussion.ts`, …).
- The toy imports toolkit modules in `tests/fixtures/library/library.yaml:12-22`
  (`rdf_persistence/model/rp_discussion` among them).

## Store, session, IRIs

- `is_toolkit_written` (`schema/services/schema_structure.py:311`); `served_roots` (`:412-424`)
  leaves such a class out of the generic router (PD-11).
- `Iris.mint_aggregate(tenant, cls_type, rp_path)` (`iris/services/iris.py:594`); `Iris.aggregate`
  (`:597-606`) raises `NotFound` for an id the policy cannot mint. `discussion.mint_iri`
  (`collaboration/services/discussion.py:59`) mints a toolkit-written IRI from `rp_path`.
- `dependent_records` (`discussion.py:53-58`) tests `view.get_class(COMMENT)`: the module-imported
  check to copy.
- `Session.add_graph` (`persistence/services/session.py:1157`), `replace_graph(iri, triples,
  if_version)` (`:1179`), `remove(iri, if_version)` (`:1295`), `get_graph` (`:803`), `heads`
  (`:876`), `graphs_with(predicate, obj)` (`:907`: every registered aggregate whose root has the
  predicate, one query, no access check).
- A tenant dump holds every named graph of the tenant's database (`tenancy/services/tenant_dump.py:3-4`).

## Access and service

- `AccessRules.require(caller, access, target_iri, action)` (`access/services/access.py:251`); every
  action implies `read`.
- `Gate.tenant(action)` (`api/entrypoints/auth.py:83-91`) answers a `CallerAccess`;
  `Gate.authorised(caller, access, target)` (`:74`) builds an `Authorised`.
- `ServiceKit.require_principal` (`api/entrypoints/kit.py:509`), `ServiceKit.collaboration`
  (`:733`), `ServiceKit.session` (`:888`).
- `Collaboration.__init__` (`collaboration/services/collaboration.py:43-104`) builds its
  sub-services (`ReferenceCollections`, `Discussion`, …); 327 lines.

## Routes and problems

- `add_tenant_routes` (`api/entrypoints/router.py:784-839`): each route is a closure on a gate
  dependency plus a `TenantOpenApi` doc whose `add_to` registers it; `set_label` uses `may_modify`
  (`:821`). `build_router` (`:1039`). `router.py` is 1 061 lines.
- `read_model` (`router.py:214`), `model_response` (`responses.py:23`), `matched_version`
  (`negotiation.py:200`: 428 without `If-Match`, 409 when no tag names the version).
- `ERROR_KINDS` (`problems.py:94-137`), `in_use_problem` (`:179`), `problem_response` (`:215`).

## Module sizes (the 300-line guard of `module-size-and-layers`)

`router.py` 1 061, `openapi.py` 914, `kit.py` 927, `collaboration.py` 327, `problems.py` 350,
`core/domain/exceptions.py` 238, `testkit/__init__.py` 104, `rdf_persistence/__init__.py` 514
(exempt).

## Re-read at stage start (task 0.1, `develop` at `dda336f8c`, 2026-12-01)

Neither `module-size-and-layers` nor `catalogue-port` has merged: `rp_access_services.yaml`,
`VerifiedCaller` and `CallerAccess` keep their homes, no ceiling applies (RISK-1, RISK-2 not
triggered). Every anchor holds by name; these line numbers moved:

- `router.py` (1 096 lines): `read_model` `:238`, `add_tenant_routes` `:819`, `build_router` `:1074`.
- `session.py`: `heads` `:902`, `graphs_with` `:933`, `add_graph` `:1183`, `replace_graph` `:1205`,
  `remove` `:1321`.
- `problems.py`: `ERROR_KINDS` `:93`, `mapped_error` `:306`.
