> Derives from: EPIC `react-layer` (proposal.md), backlog B11 of the toolkit critical review. Decisions: DEC-1 to DEC-14 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-13 ([design.md#decisions](design.md#decisions)). Q-B11-1 to Q-B11-6 answered (a) each by the developer, 2026-12-05 ([inputs/qa.md](inputs/qa.md)). Inputs: [inputs/](inputs/). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only), `npx --prefix
tests/fixtures/library/web vitest run <file>` for a component test, and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Commit body `Refs: react-layer <task>
<D-n>`. Builders never commit, never run by hand `make test-fast`, `make test`, `make test-changed`,
`make check-all`, `make test-seed` or `pytest --testmon`; wait for a long command through its
completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout` around a wait; only the
lead runs `make generate` or `uv sync` in a shared worktree. Three stages, one PR each (LARGE);
review set for LARGE per `epic-delivery`.

**`rp-manifest.json` inputs (RISK-3).** Tasks 1.1 (the toolkit schema), 1.2, 1.3, 1.4 and every
stage-2 task but 2.0 and 2.7 edit files listed under `inputs` of every `rp-manifest.json` (the
generator package, its templates, `rdf_persistence/model/`): a task that edits a file listed under
`inputs` of an `rp-manifest.json` stops every pytest session until `make generate` runs; its builder
works in its own worktree, runs `make react-copy` in the red-green loop and `make generate` at the
task's end; the regenerated files go into its work. Those tasks run one after another, never at
once. Task 3.1 adds `pytest-playwright` to the development group: the lead runs `uv lock` and `uv
sync`.

**Node.** Every task from 1.4 needs Node 20 or later and `make web-deps`. Stage 3 needs `make
ui-browsers` once per machine. A builder's narrow check is its own test file; `make test-ui` is the
lead's, once per stage (it runs every journey).

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new pytest
test gets its row; each ADDED scenario of `specs/` is named by at least one row. Component tests and
journeys are named through the pytest test or the pytest-bdd scenario that runs them. Builders list
their new test ids; the lead adds the rows at each stage's close.

**Tests moved or rewritten** (each still runs in CI in the lane named):

| Test | Change | Lane | Still proves |
|---|---|---|---|
| B7's loopback server fixture, `tests/integration/client/conftest.py` | its body moves to `tests/loopback.py` `serve_on_loopback` (3.1); the conftest calls it | `client` | the client run tests start the toy on loopback as before |
| `make test-containers` selection | `and not ui` added beside B7's `and not client` (3.1) | containers | no container lane needs a browser |
| the toy's golden OpenAPI document | refreshed with the two routes (1.1) | the contract test's lane | the service keeps to its document, the two routes included |
| shape snapshots and golden files of the toy | regenerated with `rp:references` (1.3) | generator | the SHACL step's whole output equals the committed tree |
| `tests/generator/unit/test_ext_typescript.py::test_the_output_equals_the_committed_tree` | its committed-file globs (`:37`, `web/src/domain/generated/*.ts`, not recursive) gain `web/src/domain/generated/rp_react/*` (1.4), since `assert_matches_toy` walks the produced tree recursively | generator | the TypeScript step's output equals the committed tree, `rp_react/` included |
| B7's `tests/client/tsconfig.json` | `"exclude": ["**/rp_react/**"]` (1.4) | `client` | the client compiles over the toy's other generated files |
| the walkers over `tests/` (`check_docs.py` `code_files`; `test_timeouts.py:138`, `test_no_cross_test_imports.py:60`, `test_library_tests_stay_apart.py:82`, `test_markers.py:38`) | skip paths holding `node_modules`; `check_docs.py` also reads `.ts` and `.tsx` (1.4) | quality, docs | each check over every repository file it read before, and the consumer-term check over the layer and the app |

No test is removed and no assertion is dropped.

## 0. Before the stages

- [x] 0.1 EPIC and PLAN written, the PLAN attacked and gated, logged in
  [evidence/clarity-gate.md](evidence/clarity-gate.md) (planner, 2026-12-05). Accept: gate at or
  above 8.8 (R-0005).
- [x] 0.2 The developer answers Q-B11-1 to Q-B11-6 (lead); the planner folds each answer other
  than (a) into the DEC, D-n and tasks it names; the developer signs off the scenarios in `specs/`,
  recorded in `evidence/clarity-gate.md` before stage 1 is briefed.

## 1. Stage 1: the served data, the key and the shape reader

Wave A: 1.0. Wave B: 1.1, then 1.2, then 1.3 (each a manifest input, one after another). Wave C: 1.4.
Wave D: 1.5.

- [x] 1.0 Stage start (lead): confirm B10 stage 3, B7 stage 1 and B6 stage 3 are on `develop`; read
  `FORM_TERMS` (`extensions/shacl.py`), `rp_client.ts`'s exports, `_refuse_client_owner`,
  `CLIENT_MODULE`, `route_assembly.py` (`add_context_route`, `build_router`), `component_roots`;
  grep every `rglob` over `tests/` for task 1.4's neighbours list; fold drift into D-1 to D-3 and D-10
  (RISK-2); `make reindex`; GitNexus impact on `build_router`,
  `_write_typescript`, `_toml_entries` and the SHACL step's entry. Accept: facts hold or are folded
  in; a HIGH or CRITICAL impact goes to the developer.

- [x] 1.1 The two routes ([D-1](design.md#d-1), DEC-5). Layer: library (entrypoint, collaboration
  service, toolkit schema). Files: `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`
  (`ServedWorkflows`, `ServedWorkflowClass`); `openapi_components.py` (`component_roots`);
  `collaboration/services/workflows.py` (`Workflows.followed`); `api/entrypoints/route_assembly.py`
  (`add_shapes_route`, `add_workflows_route`, the constants); the golden OpenAPI document (its make
  target); tests in `tests/unit/api/test_behaviour_routes.py` (new, unit, the toy over the fakes)
  and `tests/unit/collaboration/test_workflows.py` (`followed`); `api/entrypoints/service.py`
  (`install_service(publish_behaviour: bool = True)`, passed to `build_router`). Own worktree,
  `make generate`. Test first: TC-1.1-1 red (404). Accept: table green; `make check-architecture`
  green.

  Spec. In `route_assembly.py`, beside `add_context_route` and called right after it by
  `build_router` when `publish_behaviour` is true: `add_shapes_route(router, kit)` (`GET
  /shapes.ttl`, 200 `text/turtle; charset=utf-8`, body `kit.documents.shapes.serialize(format=
  "turtle")` computed once) and `add_workflows_route(router, kit, declined_moves)` (`GET
  /workflows.json`, 200 `application/json`, a `ServedWorkflows` built once); constants
  `SHAPES_FILE`, `WORKFLOWS_FILE`, `SHAPES_ROUTE`, `WORKFLOWS_ROUTE` beside `CONTEXT_FILE`; both
  documented as the context route is, the second with `#/components/schemas/ServedWorkflows`. In
  `rp_api_entrypoints.yaml`, listed in `component_roots`:

  | Class | Slot | Range | Card. |
  |---|---|---|---|
  | `ServedWorkflows` | `workflows` | `Workflow` (`rp_workflow.yaml:24`), inlined list, by `workflow_name` | 0..* |
  | `ServedWorkflows` | `followed_by` | `ServedWorkflowClass`, inlined list, by `class_name` | 0..* |
  | `ServedWorkflowClass` | `class_name`, `workflow_name` | string | 1 each |
  | `ServedWorkflowClass` | `moves_served` | boolean; false when `declined_moves` names the class (`router.py:975`) | 1 |

  `Workflows.followed() -> list[tuple[str, Workflow]]` gives the `(class name, workflow)` pairs of
  `_by_class`, sorted by class name; the route keeps the pairs whose class is the `name` of a value
  of `documents.aggregates` (keyed by `rp_path`, `documents.py:158-163`). The golden OpenAPI
  document is refreshed by its make target (`Makefile:160`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1-1 | `GET /shapes.ttl`, no token | 200 `text/turtle`; the body parses as Turtle and is isomorphic to the toy's `shapes.ttl` |
  | TC-1.1-2 | `GET /workflows.json`, no token | 200 JSON; `workflows` holds `review`; `followed_by` holds `{class_name: "Book", workflow_name: "review"}` and every other toy class under it, sorted by name |
  | TC-1.1-3 | a service built from a schema with no workflow | `{"workflows": [], "followed_by": []}` |
  | TC-1.1-4 | the OpenAPI document | both operations, `ServedWorkflows` in the components, no security requirement on them |
  | TC-1.1-5 | `Workflows.followed()` on two classes, one inheriting | both pairs, sorted by class name |
  | TC-1.1-6 | a service mounted at `/v1` | `/v1/shapes.ttl` and `/v1/workflows.json` answer |
  | TC-1.1-7 | the toy installed with `declined_moves=["Book"]` | `Book`'s row has `moves_served: false`; the others `true` |
  | TC-1.1-8 | the keys of the `/workflows.json` body, at every level | exactly a set literal in the test: top `{workflows, followed_by}`; a row `{class_name, workflow_name, moves_served}`; a workflow and a transition the keys the toy's delivered workflow has (task 1.0 reads them); a slot added to `Workflow` fails it naming the key |
  | TC-1.1-9 | the toy installed with `publish_behaviour=False` | `/shapes.ttl` and `/workflows.json` answer 404 and are absent from the OpenAPI document; `/context.jsonld` still answers |

- [x] 1.2 The key and the step ([D-2](design.md#d-2), DEC-2, DEC-12). Needs B7's key on `develop`.
  Layer: generator (config, TypeScript step). Files: `model/rp_generation.yaml` (`react_layer`),
  `config.py` (`_refuse_react_owner`), `extensions/typescript.py` (`REACT_MODULE`,
  `REACT_LAYER_PINS`, the reserved name), `steps.py` (`_write_typescript` writes `rp_react/`), new
  `templates/typescript/rp_react/index.ts` (`export * from "./shapes";`, the reader lands in 1.4);
  tests in `tests/generator/unit/test_react_layer_module.py` (new, unit). Own worktree, `make
  generate` (the toy does not set the key yet: no toy output changes but the manifests' inputs).
  Test first: TC-1.2-1 red. Accept: table green.

  Spec. Slot `react_layer` beside B7's `typescript_client`: boolean, absent false, title "React
  layer", TOML key `react-layer`, no `cli_flag`. `_refuse_react_owner(targets, project)`, called
  after B7's `_refuse_client_owner`, raises `ConfigError("<schema>: react-layer needs
  typescript-client on the same [[tool.rp-generate]] entry in <project>")`. `_write_typescript`
  makes one `GeneratedFile` per file of `templates/typescript/rp_react/` (sorted) and stages them
  with `stage(run, folder / REACT_MODULE, files)` (plain names; `pipeline.py:89-101`, `:166`).
  Header: `// Generated by rp-generate (react-layer); tested with <pins>. Do not edit.`, after
  `"use client";` in `.tsx`; `<pins>` is `REACT_LAYER_PINS` (`name@version` of `react`,
  `react-hook-form`, `@tanstack/react-query`, `n3`, `eventsource-parser`, joined by `, `).
  `REACT_MODULE = "rp_react"` joins `reserved_modules` beside `CLIENT_MODULE`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2-1 | render a target with `typescript-client` and `react-layer` | the folder `rp_react/` holds one file per template file, by plain name (staged through `stage(run, folder / REACT_MODULE, …)`), each starting with the header of this task's spec (after `"use client";` for `.tsx`) |
  | TC-1.2-2 | `react-layer = true` without `typescript-client` | `ConfigError` "…react-layer needs typescript-client on the same [[tool.rp-generate]] entry…" |
  | TC-1.2-3 | the same target without `react-layer` | no `rp_react/`; every other file byte-identical to TC-1.2-1's |
  | TC-1.2-4 | render twice | `rp_react/` byte-identical (PD-19) |
  | TC-1.2-5 | a schema module named `rp_react` | the "reserved by the served types" failure naming it |
  | TC-1.2-6 | the domain `index.ts` of TC-1.2-1 | does not name `rp_react` |

- [x] 1.3 The reference and read-only hints ([D-3](design.md#d-3), DEC-13, DEC-14). Layer:
  generator (SHACL step). Files: `extensions/shacl.py` (the `references` row of `FORM_TERMS`; the
  triple for a slot whose range is a class and that `is_held` says is not held; the read-only hint
  for `is_internal` slots and for the state and assignee slots of a class under a workflow), B10's
  `reference/form-hints.adoc` rows; B10's contract row ("What B7 and B11 receive", Shapes): drop
  `sh:class`, add `rp:references` and the widened read-only rule, in `generator-boundary/design.md`
  if that change is not archived yet, else only on the reference page (RISK-13); tests in
  `tests/generator/unit/test_ext_shacl.py`. Own worktree, `make generate` (the toy's shapes and
  snapshots change). Test first: TC-1.3-1 red. Accept: table green; every pyshacl validation suite
  green unchanged (the hints do not validate).

  Spec. "A class under a workflow" is the rule `Workflows.for_class` keeps: the class or an `is_a`
  ancestor carries the `workflow` annotation (`books.yaml:52`); the `UnderWorkflow` mixin alone does
  not count. Its state and assignee slots are those whose `slot_uri` is the workflow vocabulary's
  status and assignee IRIs (`ADMS:status`, `rp:assignedTo` in the toy's context; the builder names
  the vocabulary constants it uses).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3-1 | the toy's `Book.sequel_of` | its property shape has `rp:references` the IRI of `Book` |
  | TC-1.3-2 | an owned part (`Book.chapters`) and a literal slot (`Book.label`) | no `rp:references` |
  | TC-1.3-3 | a multivalued reference of the toy (task 1.0 names one; if none, a two-class fixture schema in the test) | one `rp:references` triple on its property shape |
  | TC-1.3-4 | a book whose `sequel_of` names an IRI stored in another aggregate | the write validates as before |
  | TC-1.3-5 | `Book`'s `workflow_status` and `assigned_to`, and an `internal` slot of the toy | each has the read-only hint |
  | TC-1.3-6 | a fixture schema: class A with the `UnderWorkflow` mixin and no `workflow` annotation; class B `is_a` a class annotated `workflow` | A's state and assignee slots: no read-only hint from this rule; B's: the hint |

- [x] 1.4 The web project and the reader ([D-3](design.md#d-3), [D-10](design.md#d-10), DEC-1,
  DEC-10). Layer: generator template, tests, tooling. Files: `tests/fixtures/library/pyproject.toml`
  (the domain entry gains `react-layer = true`; the lead runs `make generate`); new
  `templates/typescript/rp_react/shapes.ts`; new `tests/fixtures/library/web/{package.json,
  package-lock.json, tsconfig.json, vite.config.ts, index.html}`; `.gitignore` (the three of this task's spec);
  `tests/fixtures/library/web/src/layer-tests/shapes.test.ts` (new); new
  `tests/integration/client/test_react_layer.py` (`test_the_component_tests_pass`, the Node guard);
  new `tests/generator/unit/test_react_pins.py` (moved from `tests/unit/tooling/`, DD-4); `Makefile` (`web-deps`, `typecheck-web` in
  `check-types`, `react-copy`); the rows of "Tests moved or rewritten" marked (1.4): the TypeScript
  golden globs, B7's tsconfig, the `node_modules` skips and `.ts`/`.tsx` in `check_docs.py`. Own
  worktree. Test first: TC-1.4-1 red. Accept: table green; `make
  check-types` green.

  Spec, the reader (`rp_react/shapes.ts`, imports `Parser`, `Store` from `n3`, nothing from React).
  Exports: `FieldKind` (`text`, `multiline`, `boolean`, `integer`, `decimal`, `date`, `datetime`,
  `url`, `choice`, `reference`, `langText`, `part`, `other`); `Field` `{ key; path; title; help?;
  order; group?: Group; kind; required; multiple; minCount; maxCount?; minLength?; maxLength?;
  pattern?; min?; max?; choices?: string[]; target?: string; readOnly; editor?; viewer? }`; `Group`
  `{ iri; label; order }`; `ClassForm` `{ name; classIri; title; help?; fields }`; `readShapes(turtle,
  context, keys?) => Map<string, ClassForm>`; `ShapeError`. Rules: class name = local name of the
  node shape IRI, `classIri` its `sh:targetClass`, `title` `rdfs:label`, `help` `rdfs:comment`; key =
  the one context term whose `@id`, expanded (absolute; `prefix:local` by the prefix terms; a bare
  word by `@vocab`), equals `sh:path`; no term → skipped with one `console.warn`; two →
  `ShapeError("<shape>: <path> is the IRI of terms <a>, <b>; name the key in keys")` unless
  `keys["<class>.<path>"]`. Kind, first match: `sh:node` → `part`; `sh:in` → `choice` (each IRI as
  its scoped-context term, else compacted by the prefixes, else the IRI); `sh:nodeKind sh:IRI` →
  `reference` (`target` from `rp:references`); `rdf:langString` → `langText`; `xsd:string` → `text`
  (`multiline` by editor); `xsd:boolean`; `xsd:integer`, `int`, `long`, `short`,
  `nonNegativeInteger`, `positiveInteger` → `integer`; `xsd:decimal`, `double`, `float` →
  `decimal`; `xsd:date`; `xsd:dateTime` → `datetime`; `xsd:anyURI` → `url`; else `other`.
  `required` = `sh:minCount` ≥ 1; `multiple` = no `sh:maxCount` or > 1; `minLength`, `maxLength`,
  `pattern`, `sh:minInclusive`, `sh:maxInclusive` copied; hints from `HINT_IRIS` (the `FORM_TERMS`
  IRIs); fields ordered by group order (ungrouped first), `sh:order`, key. No `sh:path` or no
  `sh:targetClass` → `ShapeError` naming it.

  Spec, the project. `tests/fixtures/library/web/`: `package.json` (private, ESM; dependencies
  `react`, `react-dom`, `react-router`, `@tanstack/react-query`, `react-hook-form`, `n3`,
  `eventsource-parser`, `openapi-fetch` at B7's pin; development `vite`, `@vitejs/plugin-react`,
  `typescript` 5.9.3, `vitest`, `@testing-library/{react,dom,user-event}`, `jsdom`, `axe-core`,
  `openapi-typescript` 7.13.0, `@types/{react,react-dom,n3}`), `package-lock.json`, `tsconfig.json`
  (`strict`, `jsx: react-jsx`, `moduleResolution: Bundler`, `src/**`), `vite.config.ts` (`base:
  "/app/"`, `outDir: "dist"`, Vitest `jsdom`, `include: ["src/layer-tests/**/*.test.ts?(x)"]`),
  `index.html`; git-ignored `node_modules/`, `dist/`, `src/api/paths.ts`. Make: `web-deps` (file
  target on the lock, `npm ci --prefix tests/fixtures/library/web` only when it is newer);
  `typecheck-web` (openapi-typescript on the golden to `src/api/paths.ts`, then `tsc -p … --noEmit`;
  in `check-types`); `react-copy` (copies the templates with their header into the toy's
  `rp_react/`, no manifest). `test_the_component_tests_pass` runs `npx --prefix
  tests/fixtures/library/web vitest run` once (`timeout=300`, output on failure). Neighbours: B7's
  `tests/client/tsconfig.json` gains `"exclude": ["**/rp_react/**"]`; the tree walkers skip
  `node_modules`, and `check_docs.py` `CODE_SUFFIXES` gains `.ts`, `.tsx`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4-1 | `readShapes` on the toy's served shapes and context: `Book` | fields include `label` (`text`, required), `titles` (`langText`, multiple), `genre` (`choice`, choices `fiction`, `nonfiction`, `poetry`), `published` (`date`), `sequel_of` (`reference`, target `Book`), `chapters` (`part`); ordered by `sh:order` |
  | TC-1.4-2 | a property with the read-only hint; one with an editor hint | `readOnly: true`; `editor` the name |
  | TC-1.4-3 | grouped properties (the toy after B10, or a fixture shape with two `sh:PropertyGroup`s) | ungrouped first, then by group order; `group.label` set |
  | TC-1.4-4 | a context where two terms share one IRI; then the same with `keys` naming one | `ShapeError` naming both terms; then the named key |
  | TC-1.4-5 | a property whose IRI no term has | skipped; one warning naming the path |
  | TC-1.4-6 | a node shape without `sh:targetClass` | `ShapeError` naming it |
  | TC-1.4-7 | `test_the_component_tests_pass` with `PATH` lacking `node` | fails "install Node 20 or later" |
  | TC-1.4-8 | `REACT_LAYER_PINS` with `react@0.0.0` | `test_react_pins.py` fails naming both versions (edit undone) |
  | TC-1.4-9 | `make typecheck-web` | `paths.ts` written from the golden; `tsc --strict` passes over `src/**` |
  | TC-1.4-10 | `readShapes` on the toy: `workflow_status`, `assigned_to` | `readOnly: true` (1.3's hint) |
  | TC-1.4-11 | `make typecheck-client` (B7's) after the toy sets the key | passes; `rp_react/` not compiled there |
  | TC-1.4-12 | the two locks (`tests/client/` and the web project) made to differ in `openapi-fetch`, then `openapi-typescript`, then `typescript` | `test_react_pins.py` fails each time naming the package and both versions (edits undone) |
  | TC-1.4-13 | a `node_modules/x.py` holding a test-like function under `tests/fixtures/library/web/` (temporary) | the four tooling walkers and `check_docs.py` ignore it (file removed) |

- [x] 1.5 Stage close (lead): `make check-all`; scenario-map rows for 1.1 to 1.4; CHANGELOG
  `[Unreleased]` (the two routes, the key, the hint; the one regeneration of a consumer's
  `paths.ts`, RISK-10); PR.

## 2. Stage 2: the components

One task at a time (each edits a template, RISK-3): 2.0, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7. Each
builder: own worktree; tests in `tests/fixtures/library/web/src/layer-tests/` with a fake `fetch`
(D-10); `make react-copy` in the loop; `make generate` at the end.

- [x] 2.0 Stage start (lead): confirm B7 stage 2, B6 stage 5 and B5 are on `develop`; read the
  toy's listing item `id` form, the `workflow_status` key and value form, the comment and
  transition bodies, `Held-Roles` for an assignee; fold drift into D-4 to D-9. Accept: D-4 to D-9
  match `develop`.

- [x] 2.1 Data and the provider ([D-4](design.md#d-4)). Files: `templates/typescript/rp_react/
  resources.ts`, `index.ts`; `layer-tests/resources.test.tsx`. Test first: TC-2.1-1 red.

  Spec. `ResourceRoutes` `{ collection; member; comments?; transitions? }` (path templates);
  `defineResources<P>(r)` (identity; each path must be `keyof P`); `RpLayerProvider` props `{
  client; resources; params: Record<string,string>; baseUrl; token: () => string | undefined;
  events?; renderers?; keys?; onUnauthorised?: () => void; children }` (needs a
  `QueryClientProvider` above it); `useBehaviour()` → `{ status: "loading" | "ready" | "error";
  forms; workflows; error? }` (key `["rp","behaviour"]`, `staleTime: Infinity`, plain `fetch` of the
  three files from `baseUrl`); `useResourceList(className, { filters, cursor, limit })` → `{ items;
  nextCursor; status; problem }` (key `["rp", className, "list", filters, cursor, limit]`);
  `useResource(className, id)` → `{ body; version; allowed: Set<string>; heldRoles: string[];
  status; problem }` (`versionOf`; the two headers split on commas, trimmed, absent = empty);
  `useCreate`, `useReplace`, `useRemove`, `useMove`, `useComment` (invalidate `["rp", className]`).
  Templates: `{aggregate_id}` ← the id, any other `{name}` ← `params[name]`, else `Error("no value
  for {<name>} in <path>")`. An item's id: last segment of its `id`, URI-decoded. The layer sets no
  `retry`. A 401 anywhere calls `onUnauthorised` once.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1-1 | provider over a fake `fetch` serving the toy's three files | `useBehaviour` goes `loading` → `ready`; `forms.get("Book")` set; each file fetched once for two consumers |
  | TC-2.1-2 | `useResource("Book", "b1")` answered with `ETag "v3"`, `Allowed-Actions: read, modify`, `Held-Roles: ` | `version` `"v3"`; `allowed` {read, modify}; `heldRoles` [] |
  | TC-2.1-3 | `useResourceList("Book", {filters: {genre: "fiction"}, limit: 20})` | the request is `GET /libraries/t1/books?genre=fiction&limit=20` with the bearer token |
  | TC-2.1-4 | a template `/x/{shelf}/books` with `params` lacking `shelf` | `Error("no value for {shelf} in /x/{shelf}/books")` |
  | TC-2.1-5 | `useResourceList("Nope", …)` | `Error("Nope is not a registered class with a shape")` |
  | TC-2.1-6 | the shapes answer 500 | `status: "error"`; the provider shows "The service's model could not be read." |
  | TC-2.1-7 | `defineResources<paths>` with a path not in `paths` (`types/misuse` file, `@ts-expect-error`) | `make typecheck-web` passes; removing the directive fails it (edit undone) |
  | TC-2.1-8 | a read answered 401, with `onUnauthorised` given | the problem's title in `role="alert"`; `onUnauthorised` called once |

- [x] 2.2 Fields ([D-5](design.md#d-5), DEC-4, DEC-7). Files: `rp_react/fields.tsx`;
  `layer-tests/fields.test.tsx`; `tests/generator/unit/test_react_hint_tables.py` (new). Test
  first: TC-2.2-1 red.

  Spec. Renderer order: `renderers.byKey[key]`, else `renderers.byEditor[editor]`, else the default
  of `EDITOR_KINDS[editor] ?? kind`; `EDITOR_KINDS`, `VIEWER_KINDS` map every `FORM_TERMS` editor and
  viewer name to a kind (textarea-like → `multiline`). A field with an editor is enabled even if
  read-only. Defaults (one value / several): `text`, `url` → `<input type="text"|"url">` with
  `maxLength`, `pattern` / one per value with Add and Remove; `multiline` → `<textarea>`; `boolean` →
  checkbox; `integer`, `decimal` → `<input type="number" step="1"|"any">` with `min`, `max`; `date`,
  `datetime` → `type="date"|"datetime-local"`; `choice` → `<select>` (empty option unless required) /
  checkboxes; `reference` with a registered target → a search box listing the target's items whose
  label contains the text (`label~`, first 10), by label, value the item's `id` / chips plus the box;
  unregistered → `<input type="url">`; `langText` → rows of text and language (`^[a-zA-Z]{2,3}
  (-[a-zA-Z0-9]+)*$`); `part`, `other` → not in a form. Each input: a `<label>` with the title,
  `aria-describedby` to help and error, `data-testid="rp-field-<key>"`, `aria-invalid` in error.
  `FieldRenderer = (p: { field; name; control: Control; disabled }) => ReactNode`; `ViewRenderer =
  (p: { field; value }) => ReactNode`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2-1 | each kind of this task's spec, one value and several | the default input it names, labelled by the title, `data-testid="rp-field-<key>"`, help linked by `aria-describedby` |
  | TC-2.2-2 | `renderers.byKey.label` and `renderers.byEditor[<name>]` both apply to `label` | the `byKey` renderer is used |
  | TC-2.2-3 | a field with the read-only hint and an editor | rendered by the editor, enabled (DEC-7) |
  | TC-2.2-4 | a reference with a registered target; type "Du" | `GET …/books?label~=Du&limit=10`; the items listed by label; picking one sets its `id` |
  | TC-2.2-5 | an unknown editor name | the datatype's default; one warning |
  | TC-2.2-6 | `FORM_TERMS` against `EDITOR_KINDS`, `VIEWER_KINDS` and `HINT_IRIS` (pytest reads the TypeScript tables by pattern) | passes; a name added to `FORM_TERMS` alone fails naming it (edit undone) |

- [x] 2.3 The form ([D-6](design.md#d-6)). Files: `rp_react/form.tsx`; `layer-tests/form.test.tsx`.
  Test first: TC-2.3-1 red.

  Spec. `useResourceForm(className, id?)` → `{ form, fields, submit, problem, conflict, status }`;
  `<ResourceForm className id? onCreated onSaved onCancel />`. Create shows every field but `part`,
  `other` and read-only ones without an editor; edit shows the same as inputs and the read-only ones
  as text. Messages: "<title> is required"; "<title> needs at least <n> values"; "<title> holds at
  most <n> values"; "<title> holds at most <n> characters"; "<title> needs at least <n>
  characters"; "<title> does not have the expected form"; "<title> must be at least <n>" / "at most
  <n>"; checked on submit, then on change. Create body: keys with a value (empty strings and lists
  dropped); 201 → `onCreated(memberIdOf(response))`. Edit body: the body read without its read-only keys (DD-8), edited keys replaced,
  a cleared value or emptied list removes the key; `If-Match` the version read; 200 →
  `onSaved(versionOf(response))`. Refusals: 409 `…/problems/conflict` or 412 → `conflict`, "This was
  changed since you opened it. Reloading discards your edits." and Reload (re-read, reset); 422, 400
  → `detail` else `title` in `role="alert"`; other 409 → its `title` there; 403 → "You may not
  change this."; otherwise the `title`, else "The service did not answer." Submit disabled while a
  request runs.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.3-1 | create a book with no label | "Label is required"; no request |
  | TC-2.3-2 | create with label and genre | `POST` body `{label, genre}` only; `onCreated("<id>")` from `Location` |
  | TC-2.3-3 | edit a book read with `chapters` and `ETag "v3"`, change `genre` | `PUT` with `If-Match: "v3"`, the body read with `genre` replaced, `chapters` unchanged |
  | TC-2.3-4 | edit answered 409 of type `…/problems/conflict`; then 412; then 409 of type `…/problems/key-conflict` | "This was changed since you opened it." and "Reload" for the first two, Reload re-reads and resets; the third's title above the form |
  | TC-2.3-5 | edit answered 422 with a `detail` | the detail in `role="alert"`; the values kept |
  | TC-2.3-6 | edit answered 403 | "You may not change this." |
  | TC-2.3-7 | (S8) the same `<ResourceForm className="Book">` over shapes with one added optional text property `edition` (and its context term) | an "Edition" input shows; a create sends `edition` |
  | TC-2.3-8 | a read-only field on edit | shown as text, not sent changed |

- [x] 2.4 The list ([D-7](design.md#d-7)). Files: `rp_react/list.tsx`; `layer-tests/list.test.tsx`.
  Test first: TC-2.4-1 red.

  Spec. `<ResourceList className state onState onOpen filters? columns? limit? />`, `state = {
  filters: Record<string,string>; cursors: string[] }`; `listStateToSearch`, `listStateFromSearch`
  exported. Default columns: the first four fields in form order with one value, not read-only, of
  kind `text`, `choice`, `date`, `datetime`, `boolean`, `integer` or `decimal`; a named `reference`
  column shows the id as a button calling `onOpen(target, id)`. A filter name ending `~` → a text
  input "<title> contains"; another → its field's single-value input; applied on Apply or Enter,
  cursors reset. `limit` default 20; Next when `next_cursor` (push), Previous when `cursors` is not
  empty (pop). Rows `<tr data-testid="rp-row-<id>" tabIndex=0>`, click or Enter → `onOpen(className,
  id)`; empty → "Nothing here yet."; refusal → title in `role="alert"`; loading → `aria-busy`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.4-1 | three books, no `columns` | the default columns of D-7; one `rp-row-<id>` each |
  | TC-2.4-2 | `filters: ["genre", "label~"]`, set both, Apply | one request with both; `onState` with the filters and no cursors |
  | TC-2.4-3 | a page with `next_cursor` "c2"; Next; then Previous | the second request has `cursor=c2`; Previous returns to the first page |
  | TC-2.4-4 | Enter on a focused row | `onOpen("Book", "<id>")` |
  | TC-2.4-5 | an empty page; a 403 | "Nothing here yet."; the problem's title in `role="alert"` |
  | TC-2.4-6 | `listStateToSearch` then `listStateFromSearch` | the same state |

- [x] 2.5 The detail and the delete ([D-8](design.md#d-8)). Files: `rp_react/detail.tsx`;
  `layer-tests/detail.test.tsx`. Test first: TC-2.5-1 red.

  Spec. `<ResourceDetail className id onOpen onEdit onDeleted />`. Ungrouped fields first, then each
  group under an `<h3>` of its label; each field a `<dt>` title and `<dd>` value: the viewer's
  renderer, else by kind (`langText` "text (lang)"; a registered `reference` a button `onOpen(target,
  id)`, else the IRI; `part` the count and labels; `other` JSON); empty fields left out. Edit when
  `allowed` has `modify`; Delete when it has `delete`: a `div role="dialog"` "Delete <label or
  id>?", confirm → `DELETE` with `If-Match`; 204 → `onDeleted()`; 409 `…/problems/in-use` → each
  referrer by `referrer_label`, else "<referrer_class> <referrer_id>", a button
  `onOpen(referrer_class, referrer_id)` when registered, then "and <more_count> more", "<hidden_count>
  you cannot see" when not zero; 409 `…/problems/conflict` or 412 → as the form's conflict; 403 →
  "You may not delete this."

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.5-1 | a book with two groups | ungrouped fields first, then each group under its label, in order; empty fields absent |
  | TC-2.5-2 | `Allowed-Actions: read` | no Edit, no Delete |
  | TC-2.5-3 | `read, modify, delete`; Delete, confirm | `DELETE` with `If-Match`; `onDeleted` |
  | TC-2.5-4 | an author's delete answered 409 of type `…/problems/in-use` with two `Book` referrers, `more_count` 1, `hidden_count` 2 | "Book <id>" twice, each opening it through `onOpen`; "and 1 more"; "2 you cannot see" |
  | TC-2.5-5 | a viewer hint with `renderers.byViewer` | that renderer shows the value |
  | TC-2.5-6 | a `langText` value and a `part` | "Dune (en)"; the parts' count and labels |

- [x] 2.6 The panels and live refresh ([D-9](design.md#d-9)). Files: `rp_react/panels.tsx`,
  `live.ts`; `layer-tests/panels.test.tsx`, `live.test.ts`. Test first: TC-2.6-1 red.

  Spec. `<Transitions className id />` when `followed_by` names the class: state = the last segment
  of the body's `workflow_status` (after `/` or `#`; 2.0 confirms the key); one "Move to <to_state>"
  per transition from it whose `transition_roles` meet `heldRoles`, none when `moves_served` is
  false; `comment_required` → a required textarea first; `POST {transitions}` with `If-Match` and
  `{target_state, comment}`; refusals as the form; no button → "No move is open to you."; the history
  `GET {transitions}?limit=20`, oldest first, "<from> → <to>, <when>" and the comment.
  `<Discussion className id />` when the class's routes name `comments`: the thread (`limit=50`,
  "Show more" adds `offset`), each comment's text (no author or time: not served, DD-5) and Reply (sets `replies_to`); Post
  sends `body_value`, `replies_to`; 403 → "You may not comment here." `useLiveRefresh()` when
  `events` is set: `fetch` with the token and `Accept: text/event-stream`, the body through
  `eventsource-parser`, each event invalidates `["rp"]` (debounced 250 ms); on error or end one retry
  after 2 s with `Last-Event-ID`, then `offline`; 401 → `offline` at once; unmount aborts.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.6-1 | a book in `in_review`, `Held-Roles: reviewer`, edges to `accepted` and `draft` naming `reviewer` | "Move to accepted", "Move to draft"; the second asks a comment first |
  | TC-2.6-2 | the same with empty `Held-Roles` | no button; "No move is open to you." |
  | TC-2.6-3 | Move to accepted | `POST …/transitions` with `If-Match` and `{target_state: "accepted"}`; the book refetched |
  | TC-2.6-4 | a thread of two; Reply to the first; Post | `POST …/comments` with `body_value` and `replies_to` the first's id |
  | TC-2.6-5 | a fake stream sending one event | `["rp"]` queries invalidated once (debounce); status `live` |
  | TC-2.6-6 | the stream fails twice | one retry with `Last-Event-ID`; then `offline` |
  | TC-2.6-7 | unmount during the stream | the request aborted |
  | TC-2.6-8 | `Book` with `moves_served: false`; the stream answered 401 | the history and no move button; the stream `offline` with no retry |

- [x] 2.7 Stage close (lead): `make check-all`; scenario-map rows; PR.

## 3. Stage 3: the real attempt

Wave A: 3.0. Wave B: 3.1. Wave C: 3.2. Wave D: 3.3, 3.4, 3.5 in parallel (separate feature and page
files; `pages.tsx` and `resources.ts` are 3.2's and not edited after). Wave E: 3.6, 3.7. Wave F: 3.8.

- [x] 3.0 Stage start (lead): confirm B3 on `develop` (B8 is not awaited, DD-1); read the toy's delivered policy and
  review workflow (RISK-9: a `reviewer` with `relation: assignee`, the edges naming it), the comment
  role (`annotate`), the lane names B3 left; fold into D-10 to D-12; if the review workflow has no
  edge naming `reviewer`, add `reviewer` to its two `in_review` edges (additive), run `make
  generate`, and record it in `## Delivery decisions` (RISK-9), all before wave D. Accept: D-10 to
  D-12 match `develop`; the toy has an assignee-bound `reviewer` on the review edges.

- [x] 3.1 The `ui` lane ([D-10](design.md#d-10), DEC-10). Layer: tooling and tests. Files:
  `pyproject.toml` (`pytest-playwright`; the lead locks and syncs); `tests/loopback.py` (moved from
  B7's conftest, which now calls it); `tests/integration/ui/{conftest.py, a11y.py,
  a11y-accepted.json}`; `tests/conftest.py` (the `integration/ui/` row, the `ui` marker);
  `Makefile` (`build-web`, `ui-browsers`, `test-ui` in `check-all`, `test-containers` `and not
  ui`); `tests/unit/tooling/test_lanes.py` (`test-ui` in `LANES` and `QUEUED_LANES`; the `ui` job
  sets up Node); `.github/workflows/ci.yaml` (job `ui`); `AGENTS.md` (the `UI tests:` line);
  `develop/testing.adoc` (the lane); the durations table in `develop/index.adoc` (a `test-ui` row
  with the measured time); `tests/integration/ui/test_lane.py` (new). Test first: TC-3.1-1 red.
  Accept: table green.

  Spec. Make: `build-web` (`typecheck-web`, then `npm run build --prefix
  tests/fixtures/library/web`); `ui-browsers` (`uv run playwright install chromium`, `--with-deps`
  in CI); `test-ui` = `TEST_QUEUE_LABEL=$@ PYTEST_N=2 $(PYTEST) $(TEST_PATH)/integration/ui -m "ui
  $(NOT_QUARANTINE)"` (two workers, each its own server and browser; prerequisite `build-web`; in
  `check-all`). `_MARKERS_BY_DIR` gains `integration/ui/` → `("integration", "ui")`; `ui` declared;
  `test-containers` adds `and not ui`. Playwright: Chromium, 1280 by 720, headless, no retries.
  CI job `ui`: Node 20 with npm cache on the web lock, `timeout-minutes: 20`, `make ui-browsers
  build-web test-ui`. `tests/loopback.py` `serve_on_loopback(build) -> Iterator[str]` (the app built
  in the server's thread; yields the base URL), called by B7's conftest and the `ui` conftest, which
  adds `/app/assets` (`StaticFiles` of `web/dist/assets`) and `GET /app/{rest:path}` →
  `web/dist/index.html`. `a11y.py` `assert_accessible(page)` injects
  `web/node_modules/axe-core/axe.min.js`, runs `axe.run()`, fails on each `critical` or `serious`
  violation (rule, target) not in `a11y-accepted.json` (`[{rule, selector, issue, date}]`, empty).
  `AGENTS.md`: `UI tests: Playwright (Python), through pytest-playwright; component tests: Vitest.`

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.1-1 | `test_lane.py`: the fixture serves `web/dist/index.html` (a built stub: 3.1's `index.html` with an `<h1>` and no app yet) at `/app/` and `/app/any/deep/path`, the toy's routes beside it | both answer the page; `GET /libraries` still answers the toy's listing |
  | TC-3.1-2 | a fixture page with an image lacking `alt` (`tests/integration/ui/fixtures/no-alt.html`, served at `/app/` in that test only) | `assert_accessible` fails naming `image-alt` |
  | TC-3.1-3 | `test_lanes.py` with `test-ui` | the quarantine and queue rules pass for it; each fails if the recipe drops `$(NOT_QUARANTINE)` or the queue prefix (edit undone) |
  | TC-3.1-4 | `pytest --collect-only -m "(integration or e2e) and not client and not ui"` | collects nothing under `tests/integration/ui/` |
  | TC-3.1-5 | the lane without the browser installed | fails "run make ui-browsers" |
  | TC-3.1-6 | B7's client run tests after the move | pass unchanged |

- [x] 3.2 The app and S1 ([D-11](design.md#d-11), [D-12](design.md#d-12), DEC-11). Layer: the app
  (toy fixture) and tests. Brief: DEC-11 (public docs, generated files, the layer's reference draft
  only; `evidence/friction.md`). Files: `web/src/app/{main.tsx, resources.ts, pages.tsx, filters.ts,
  Layout.tsx}`; `tests/integration/ui/s1_screens.feature` and `test_s1_screens.py`. Test first: the
  S1 scenario red. Accept: table green with an axe check on each page; broken-screen check
  (CHK-148) run twice and recorded for the PR.

  Spec. `main.tsx`: a `QueryClient` (`retry: false`), `createRpClient<paths>({ baseUrl:
  location.origin, token: () => sessionStorage.getItem("rp-token") ?? undefined })`, the router
  (`basename: "/app"`), `RpLayerProvider` with `params: { t }` and `events:
  "/libraries/{t}/rp-events"`. `resources.ts`: one `defineResources<paths>` line per served root
  class. `pages.tsx`: `/libraries/:t/:className` (list, state in the URL), `…/new`, `…/:id` (detail,
  Transitions, Discussion), `…/:id/edit`. `filters.ts`: one line per class with filters.
  `Layout.tsx`: `<nav>` of the classes, `<main>`, the live status. The test puts the token in
  `sessionStorage` before load (UI-2); one new tenant per scenario through the API (UI-6).
  `evidence/app-share.md`: `wc -l` over `src/app/` by file and kind.

  | ID | Journey (as a librarian of a new library) | Expected |
  |---|---|---|
  | TC-3.2-0 | open `/app/` | the layout's navigation lists the registered classes; `assert_accessible` passes |
  | TC-3.2-1 | open each registered class's list from the navigation | each list shows its heading and "Nothing here yet." or rows |
  | TC-3.2-2 | create a book "Dune", genre fiction, sequel picked by typing "Dun" for an existing book | the detail of "Dune" shows fiction and the sequel as a button |
  | TC-3.2-3 | edit its genre to poetry; then delete it | the detail shows poetry; the list no longer has it |
  | TC-3.2-4 | delete an author two books name as written by | the dialog lists both books |
  | TC-3.2-5 | `pages.tsx` and `Layout.tsx` | name no class of the toy (a pytest check over the source, against the toy's class names) |

- [x] 3.3 S2 ([D-12](design.md#d-12)). Files: `web/src/app/ScanUpload.tsx`;
  `tests/integration/ui/s2_submit.feature`, `test_s2_submit.py`. Test first: TC-3.3-1 red. Accept:
  as 3.2.

  | ID | Journey | Expected |
  |---|---|---|
  | TC-3.3-1 | a librarian creates a book, then uploads `scan.pdf` (256 bytes) as a scan of it | the scan's detail names the book and offers its content |
  | TC-3.3-2 | create a book with no label | "Label is required"; still on the form |
  | TC-3.3-3 | two pages edit one book; the second saves after the first | the second shows "This was changed since you opened it." |

- [x] 3.4 S3 and S4 ([D-12](design.md#d-12)). Files: `web/src/app/Assignees.tsx`;
  `tests/integration/ui/{s3_discuss.feature, s4_decide.feature}` and their test modules. Test
  first: TC-3.4-1 red. Accept: as 3.2.

  | ID | Journey | Expected |
  |---|---|---|
  | TC-3.4-1 | the reviewer, granted `reviewer` and assigned to the book through the API (B5: `annotate` holds for an assignee), comments on it; the librarian replies to it | the reviewer's page shows both, the reply under the comment |
  | TC-3.4-2 | the librarian assigns reviewer A (Assignees page) and moves the book to `in_review` | the detail shows `in_review` |
  | TC-3.4-3 | reviewer A opens it; reviewer B (not assigned) opens it | A sees "Move to accepted" and "Move to draft"; B sees "No move is open to you." |
  | TC-3.4-4 | A moves it to accepted | the detail shows `accepted` and no move |

- [x] 3.5 S5 and S6 ([D-12](design.md#d-12)). Files: `web/src/app/Export.tsx`;
  `tests/integration/ui/{s5_live.feature, s6_history.feature}` and their test modules. S5 opens two
  browser contexts (author and reviewer). Test first: TC-3.5-1 red. Accept: as 3.2.

  | ID | Journey | Expected |
  |---|---|---|
  | TC-3.5-1 | the librarian keeps a book in review open; the assigned reviewer accepts it in another context, with the comment "fine" (the librarian's earlier move to review carried "please review") | the librarian's page shows `accepted` without a reload |
  | TC-3.5-2 | the librarian filters the books with "label contains" `un` | only the books whose label holds "un" |
  | TC-3.5-3 | the book's history after TC-3.5-1 | both moves listed, oldest first, with "please review" and "fine" |
  | TC-3.5-4 | an administrator exports the library | a download named `<t>.tar.gz`, not empty |

- [x] 3.6 The ledger ([D-12](design.md#d-12), DEC-9). Files: `evidence/story-ledger.md`,
  `evidence/app-share.md` (task 3.2's count), `evidence/friction.md` gathered. Accept: each story's
  steps carry a status and a test id or an EPIC; every served step is proved; the bespoke lines per
  story counted.

- [x] 3.7 Docs ([D-13](design.md#d-13)). Files: new `reference/react-layer.adoc`,
  `howto/react-layer.adoc` (its code taken by tag from the app); `questions.adoc`; the nav;
  `architecture/api.adoc`; `howto/generate.adoc`; CHANGELOG. Accept: `make check-docs` green; no
  consumer term.

- [x] 3.8 Stage close (lead): `make check-all` (with `test-ui`); scenario-map rows; the PR body
  lists the broken-screen lines and the ledger's summary; the consumer trace (D-12 of the repo): one
  line for the first consumer's change to name `react-layer`; PR.

## Open issues (R-0012)

- [x] Q-B11-1 to Q-B11-6: answered (a) each by the developer, 2026-12-05 (`inputs/qa.md`).
- [x] The scenario sign-off (task 0.2): signed off by the developer, 2026-12-06
  (`evidence/clarity-gate.md`).
- [x] Moved to #1006 (owner, 2026-12-08): structured per-field problems (a `violations` list on a 422). Why: the form shows the
  server's refusal as one string (proposal Rabbit-holes, error-matrix row 14).
- [x] B10's contract row promises `sh:class` (RISK-13): corrected by task 1.3 on
  `reference/form-hints.adoc` (`#contract`), since `generator-boundary` is archived.
- [x] Moved to #1007 (owner, 2026-12-08): `rp-generate --check` ignores a stray file added to a generated folder (DD-4; a strict xfail
  in `test_react_layer_config_adversarial.py`). Why: a hand-added file in `rp_react/` survives the
  freshness check; a fix belongs to the generator's check, outside this change.
- [x] Stage 1's review items under the floor (DD-4): `readField`'s split and the n3 parse error
  done in 2.1; `sh:pattern` safety in 2.3; the `react-layer` and `rp_react` docs in task 3.7. Why:
  kept out of stage 1's fix pass.
- [x] Stage 2's review items under the floor (DD-7): the generated types instead of hand-written
  ones and casts (L3 W6), `resources.tsx` split (L3 W4), shared helpers out of the components
  (L3 W2, W3), context stability (L3 W5), the missing several-value and chip tests (L2 W6): all
  paid in stage 3 (`ee2c3fa3e`, DD-11). Why: kept out of stage 2's fix pass.
- [x] `make check-map CHANGE=react-layer`: 13 ADDED `rp-react-layer` scenarios no test names yet
  (at stage 2's close; the same before it, since stage 2 changed no spec). Name them at 3.8: the
  journeys by their pytest-bdd scenarios (D-12), and "a field added to the model" through
  `test_the_component_tests_pass` (TC-2.3-7). Why: the change's ADDED scenarios must each be named
  before the archive. Done at 3.8: seven named by 3.2 to 3.5, five by marks on the component and
  opt-in tests, "the ledger is complete" by `tests/unit/tooling/test_story_ledger.py`.
- [x] A scenario "a replace without the read-only keys keeps their values" in `rp-service-api`
  (DD-8). Why: `test_replace_keeps_read_only.py` is traced to the nearest requirement only; the
  behaviour the layer relies on has no scenario of its own. Done at the archive (owner,
  2026-12-08): a MODIFIED requirement in `specs/rp-service-api/spec.md`; the test is marked with
  the scenario.
- [x] ~~`readShapes` reads an expanded `@prefix: true` context term as a plain term (DD-4, L2 S6).~~
  Dropped (owner, 2026-12-08): the layer reads only the context the toolkit's generator writes,
  which never emits `@prefix: true`; reopen when a generated context gains one.
- [x] Scenario markers for this change's rp-generation scenarios on the stage 1 generator tests,
  and TC-1.1-2 asserting every served class under `review` (DD-4, checker): fixed in stage 1.
- [x] ~~Editing owned parts in the form.~~ Dropped (owner, 2026-12-08): a no-go of this EPIC
  (DEC-3), with no measured demand (inputs/generic-share.md).
- [x] ~~An end-to-end S8 run over a second model version.~~ Dropped (owner, 2026-12-08): S8 is
  proved elsewhere (DEC-9), and a journey needs a second toy model version, which DEC-8 rejected.
- [x] Moved to #1008 (owner, 2026-12-08): comment audience and references in the Discussion panel.
  Why: left out (D-9).
- [x] Moved to #978 for the service (the time asked there too) and #1008 for the panel (owner,
  2026-12-08): a comment's author and time in the thread page. Why: `ThreadPage` serves neither (DD-5), so
  the Discussion panel shows the text only; serve them in the collaboration API (B6's thread),
  then show them in the panel.
- [x] Moved to #1009 (owner, 2026-12-08): a reference's label in the detail and a referrer's label in the delete dialog (DD-10). Why:
  both show the id, since the service serves no label (DD-5); serve `referrer_label`, or let the
  layer read the target's label.
- [x] Moved to #1010 (owner, 2026-12-08): deprecate the synchronous `ServiceKit.authorise`, which does not count a relation role, in
  favour of its async variant (DD-12 B). Why: fixing it in place breaks its signature for every
  caller; the owner chose the variant now and the deprecation later.
- [x] Moved to #1011 (owner, 2026-12-08): a file's content in `ResourceDetail` (DD-12). Why: the app needed a bespoke page to offer a
  scan's content (TC-3.3-1).
- [x] Moved to #1012 (owner, 2026-12-08): a hook that gives the provider's typed client (friction, 3.3 to 3.5). Why: three bespoke pages
  built a second `createRpClient` with their own token reader; `Assignees.tsx` also copies the
  layer's internal query key to refresh the book (DD-14, L3 W4): give an invalidate helper too.
- [x] Moved to #1013 (owner, 2026-12-08): name each Vitest-proved scenario on a test that runs that Vitest test alone (DD-14, L2 W1 to
  W3). Why: five scenarios are named on the whole component run, "the toy's book" on every S1
  journey and the save outline on its 409 row only; deleting the proving test keeps the map green.
- [x] Moved to #1014 (owner, 2026-12-08): the gate reads an aggregate's relations for `read` too (DD-14, L1 W3). Why: a relation never
  decides a read, so each GET by a relation-role holder costs a store round trip, and a store
  error can replace the policy's `NotFound` (it still fails closed).
- [x] Moved to #1015 (owner, 2026-12-08): a write invalidates the whole class (DD-14, L5 W3). Why: a comment or a move refetches every
  list and member of the class, while a delete may leave another class's referrers stale.
- [x] Moved to #1016 (owner, 2026-12-08): the reference picker sends one request per keystroke (DD-14, L5 W4). Why: no debounce and no
  previous data in `Suggestions`; the list empties on each key.
- [x] Moved to #1017 (owner, 2026-12-08): the live refresh gives up after one retry (DD-14, L5 W5). Why: a restart or a blip of more
  than 2 s ends live updates until a reload, and a reconnect does not reread what was missed.
- [x] Moved to #1018 (owner, 2026-12-08): the refusal and Reload are written three times (DD-14, L5 W9; L4 W1, W2). Why: a change to
  conflict handling must be made in the form, the moves panel and the detail.
- [x] Moved to #1019 (owner, 2026-12-08): small layer and app robustness (DD-14, L1 S2, S3): `ScanUpload.tsx` never revokes its object
  URL; `itemId`'s `decodeURIComponent` throws on a malformed id and unmounts the list.
- [x] Moved to #1020 (owner, 2026-12-08): the how-to on its own, for a project started from nothing (checker's cold read, stage 3).
  Why: it names neither the router nor the bundler packages, `index.html` and the render, nor how a
  first token is obtained; it relies on the example app beside it.
- [x] Moved to #1021 (owner, 2026-12-08): one reader of an aggregate's relations (DD-14, L3 W1). Why: `CallerGuard._relations`,
  `Discussion._relations` and `transitions.roles_held` read the assignees three ways; the next
  relation must be added in three places.
- [x] Moved to #1022 (owner, 2026-12-08): a workflow state's label in the detail (friction, 3.4). Why: the "Workflow status" field
  shows the served CURIE (`review:in_review`), not the state's name; the journeys match it with an
  optional prefix.
- [x] Moved to #1012 (owner, 2026-12-08): whether the layer's query keys (`["rp", <class>, …]`) are public API (task 3.7). Why: the
  reference documents the prefix, since an app's own page must refresh the layer's reads after a
  write; a hook that invalidates would hide them.
- [x] Moved to #1023 (owner, 2026-12-08): one warning for an unknown viewer name (error-matrix row 10; task 3.7). Why: only an unknown
  editor warns, and `VIEWER_KINDS` maps no viewer name; the detail falls back to the field's kind.
- [x] Moved to #1023 (owner, 2026-12-08): the moves panel when no move is served (error-matrix row 22; task 3.7). Why: the matrix says
  "history only", the panel also says "No move is open to you."; the docs describe the code.
- [x] ~~Bulk actions and column sorting in the list.~~ Dropped (owner, 2026-12-08): a no-go of
  this EPIC (DEC-3); two places and none in the measurement.
- [x] ~~A consumer on React 18.3.~~ Dropped (owner, 2026-12-08): the layer pins React 19 and says
  so (RISK-8).
- [x] S7 (the assistant over MCP) proved by B8's MCP tests, its ledger row moved from "waits" to
  "proved elsewhere" (DD-1). Why: the owner put B8 after this change (2026-12-06), so the story
  is owed to B8 and checked when B8 lands. Done at the archive (owner, 2026-12-08): B8's stage 2
  is on develop; `evidence/story-ledger.md` names its three `mcp_surface.feature` scenarios.
- [x] Moved to #1020 (owner, 2026-12-08): the tutorial on the layer (B17, G2). Why: the tutorial example is not the attempt (DEC-8).

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 1.0 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] 2.0 · [x] 2.1 · [x] 2.2 · [x] 2.3 · [x] 2.4 · [x] 2.5 · [x] 2.6 · [x] 2.7 · [x] 3.0 · [x] 3.1 · [x] 3.2 · [x] 3.3 · [x] 3.4 · [x] 3.5 · [x] 3.6 · [x] 3.7 · [x] 3.8

## Verification

Each stage: its TC tables green, `make check-all` once before the PR (with `typecheck-web` from
stage 1, the component tests in the `client` lane from stage 1, `test-ui` in stage 3);
`openspec validate react-layer --strict`; the clarity gate in evidence/clarity-gate.md; stage 3's
ledger with every served step proved.
