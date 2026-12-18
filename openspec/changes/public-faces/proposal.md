<!-- Parents: openspec/specs/rp-package-boundaries (the public names), rp-service-api
     (`install_service`, the router), rp-access (the rules a first project needs); the archived
     `split-the-session` (B4), `split-the-api-kit` (DEC-3, DEC-10, DEC-11) and `generator-boundary`.
     Seeds: inputs/seed.md, inputs/code-facts.md. -->

# EPIC: One public face for the library, one for the service kit

> Shaped 2026-12-18 by the shaping lead from #860, #946 and #782 (portfolio review, the seed in
> `inputs/seed.md`). The owner delegated the decisions, so every DEC is the lead's choice and the
> owner may overrule it at the PLAN's sign-off (see Open questions). Not planned: the PLAN is
> derived in its own session.

**Golden-thread parent:** `rp-package-boundaries` ("Consumers use the public API only"),
`rp-service-api` (`install_service`, the router's routes), `rp-access` (`creator_role` and the
role definitions); toolkit critical review findings F-P0-004, F-P1A-007, F-P1B-003, F-P7-012;
`split-the-api-kit` DEC-3, DEC-10, DEC-11 (archived); `generator-boundary` (archived, it decided
what the schema configures).

**Starts after:** split-the-themes

## Appetite

**MEDIUM** (3 stages). One capability, the public surface of the package, cut in two faces, plus
the composition root that uses it: the faces and the lists that declare them (stage 1), the
signature of `install_service` and `ServiceKit` with a default for `rules` (stage 2), the router's
one mount site and its public helpers (stage 3). Neighbours are touched lightly: the testkit's
two `api` imports, the guards of the public names, the tutorial and the how-tos that build a
composition root. Not SMALL: two stages change a public signature and every composition root
changes with them. Not LARGE: no boundary moves between themes, no module splits and nothing
migrates but the callers of the moved names. The stages follow the wait of `split-the-themes` in
whole (DEC-8).

## Why

- **The root mixes two things (#860).** `rdf_persistence/__init__.py` lists the library's names
  (models, stores, sessions, tenancy) beside the service kit's (`install_service`, `ServiceKit`,
  `install_mcp`, the API's request and problem models, `ToolkitSettings`). A project that wants
  the library alone sees the HTTP names and the reverse. The testkit, which must test both, imports
  `api` at run time (`testkit/streams.py`, `LIFESPAN_STARTED`) and for a type
  (`testkit/access.py`, `ServiceKit`). The root is exempt from the size guard, so nothing stops it
  growing.
- **The root's three lists are kept by hand (#946, F-P7-012).** The `TYPE_CHECKING` block,
  `_LAZY_MODULES` and `__all__` say each name three times; the guards (`test_public_api.py`,
  `test_public_surface.py`) check them against one another after the fact.
- **A composition root has 26 keywords (#946, F-P1B-003).** `install_service` takes 26 after
  `app` (the issue says 23; later changes added more) and `ServiceKit` 20. Eleven of them are the
  consumer's rules and declined routes. The files carry a `PLR0913` entry in `ruff.toml`.
- **A first project needs a roles concept it may not want (#782).** `rules` is required. The
  tutorial (`tutorials/first-api.adoc`, step 4) has the reader write an `rp_policy` annotation and
  regenerate before the first call, for one role.
- **The router's interface is private names (#946).** Five route modules import `_last_segment`,
  `_media_type_of`, `_version_reader` and `_operation_marker` from `router.py`. Thread routes and
  assignee routes are mounted from two sites, each with its own `DocumentApi` of the same class.

Already done, so out of scope: the roles file is no longer written by hand (`generator-boundary`
generates `library.roles.yaml` from the schema's `rp_policy`); "after B10 decides what is
configured" is met, since that change is archived. The issues' counts are stale and the PLAN uses
the code's (`inputs/code-facts.md`).

## Solution outline

The first consumer builds one composition root and changes it once, for stages 1 and 2 together
(one CHANGELOG migration note, one release; assumed, DEC-8).

- **Stage 1: two faces** (#860, the lists of #946). The library's names stay at the top of
  `rdf_persistence`. The service kit's names (those defined under `rdf_persistence/api/`: the
  names listed in `inputs/code-facts.md`) move to the face of the `api` theme, `rdf_persistence.api`
  (DEC-1), loaded on first use so the library alone loads no HTTP code. Each face declares its
  names once, in one table the lazy map, the `__all__` and the editor's import block are derived
  from (DEC-2). The testkit imports no `api` module: the constant it reads moves below `api`
  (DEC-3). A contract test holds both faces. It succeeds when `make check-architecture` and the
  public-name tests pass, no name of the service kit is importable from the root, and a grep of
  `testkit/` for `rdf_persistence.api` finds nothing; it fails if a guard is loosened to pass.
- **Stage 2: the composition root** (#946 keywords, #782). `install_service` and `ServiceKit` take
  two bundles in place of nine keywords (DEC-4), and `install_service` takes `rules` optionally
  (DEC-5). It succeeds when a first project serves with no roles file and no `rules`, the tutorial
  loses its role step, and every existing test of a hook passes through its bundle with the same
  expected values.
- **Stage 3: the router** (#946, the router items). One mount site for the member routes, one
  `DocumentApi` per class; the helpers the route modules share become public names of their own
  module (DEC-6). It succeeds when the routes and the OpenAPI document are byte-equal before and
  after (the existing contract tests, unedited).

## Key decisions

- **DEC-1: the service kit's face is `rdf_persistence.api`, the theme package.** A name moves to
  it when `rdf_persistence/api/` defines it. The rule is by origin, so a new name has one home
  without a debate. `rdf_persistence.testkit` stays the tests' face.
  - Reason: `make check-architecture` rejects a module outside the layers, and the theme already
    exists; no new top-level module or distribution.
  - Rejected: `rdf_persistence.service` (a new module outside the themes); a second distribution
    (the seed says one wheel, `AGENTS.md`); two lists in one root (the root stays mixed).
- **DEC-2: one declaration per face.** Each face holds one table, name to defining module; the
  lazy `__getattr__`, `__all__` and the `TYPE_CHECKING` block come from it. The block stays
  literal where a type checker needs it, checked by a test against the table; the hand lists
  disappear. The root's size exemption stays only if the table needs it (`test_module_size.py`
  `EXEMPT`, assumed).
  - Rejected: only splitting the lists (the three-way duplication stays).
- **DEC-3: the testkit reads no `api` module.** `LIFESPAN_STARTED` moves to a module below the
  `api` theme that `api` and the testkit both import (the PLAN names it: `core/domain` is the
  assumed home); the testkit's `ServiceKit` type comes from the service face as a string
  annotation under `TYPE_CHECKING` only if `.importlinter` allows it, else it takes a Protocol of
  the two members it uses (the PLAN decides after reading the contract).
- **DEC-4: two bundles for nine keywords.** `ConsumerRules` (`grant_validators`, `root_validators`,
  `aggregate_validators`, `delete_validators`, `write_transformers`, `refusal_problems`) and
  `Declined` (`moves`, `routes`, `file_classes`); frozen, defaults empty, names assumed (the PLAN
  fixes them). Ports (`store`, `files`, `identity`, `verifier`, `bus`, `stores`, `event_bus`),
  `workflows` and the values (`settings`, `toolkit`, `prefix`, `migrations`, `id_source`,
  `publish_behaviour`) stay keywords. **BREAKING**, hard, no shim: the old keywords raise
  `TypeError`, as `split-the-themes` DEC-12 does for `Tenancy` (`rp-package-boundaries` D-26
  precedent). The CHANGELOG gives before and after. The count goes from 26 to 18 for
  `install_service`; the `PLR0913` entry stays, as 18 is still above the limit, and its removal is
  not this EPIC's aim.
  - Rejected: bundling the ports as well (a bundle of unrelated things); a shim for one release
    (see Open questions).
- **DEC-5: `rules` defaults from `settings.creator_role` (#782).** `rules=None` builds an
  `AccessRules` of one `RoleDefinition` at tenant level for `settings.creator_role` holding every
  member of `Action` (five today; the issue says four, the code has `annotate` too), so the
  creator can do everything on a tenant it made and nobody else is named. A real project passes
  its own. Start-up logs one warning line when the default is in use, so a deployment that forgot
  `rules` sees it. A workflow that names another role fails the kit's existing check
  (`InvalidWorkflow`), which already names the role. Only `install_service` gets the default;
  `ServiceKit` stays explicit.
  - Rejected: keep it required and explain in the error (the first hour still carries the extra
    step); the default on `ServiceKit` too (nothing asks for it).
- **DEC-6: the router's helpers are public in a module named for them.** The four private helpers
  of `router.py` move to one module of `api/entrypoints` under public names; `openapi.py`'s
  docstring names its two missing parts (`filter_openapi`, `route_doc_constants`). The thread
  routes mount from `aggregate_routes` beside the assignee routes with the same `DocumentApi`;
  `route_assembly.py` stops building the second. The `DocumentApi` members the route modules call
  become public. No route, status or document changes.
- **DEC-7: what #946 gives this EPIC, and what it keeps.** Taken: the keywords (DEC-4), the name
  lists (DEC-2), the router's shared helpers and the one mount site (DEC-6). Not taken, named
  under No-gos; #946 stays open for them, its taken boxes ticked when this EPIC archives.
- **DEC-8: waits and release.** Starts after `split-the-themes` in whole, because its task 2.5
  breaks `Tenancy`'s constructor and edits the root lists and the kit's construction, and its
  stage 3 changes the module rows of the root names. Stages 1 and 2 ship in one release, with
  one migration note, so a composition root changes once. `mcp-surface` stage 3 and later
  changes that add a root name or an `install_service` keyword do not block it: the second to land
  rebases, and adds its name to the table (assumed; the PLAN checks what is in flight).

## Rabbit-holes

- **The names that are both.** `ToolkitSettings` holds the `limits` and `events` the library's
  parts read, though it is defined under `api`. DEC-1's rule by origin puts it on the service
  face. If a library module needs it as a type, the PLAN moves its model to the lower theme
  instead of making the library import `api`.
- **A lazy face.** `rdf_persistence.api` must not import FastAPI when only the library is used
  (PD-8c, the root's docstring). A test imports `rdf_persistence` and checks `fastapi` is not in
  `sys.modules`.
- **Generated code reads the root.** A consumer's generated modules import `RpModel` from the
  root; the library face keeps it. The generator's templates and the fixtures that import a moved
  name change in the same PR; `make generate` runs once, by the lead.
- **`public-surface.json` and `NAMES`.** Both move with every name; `split-the-themes` edits the
  same files, which is why DEC-8 waits.
- **A default that grants too much.** The default names the creator role only. The warning line
  and the docs say it is for a first project.
- **The bundle's reach.** Two bundles of values and rules, not a configuration object that grows;
  a new keyword needs its own reason.

## No-gos

- No new name beyond the two bundles and the default's helper; no rename of a name that stays.
- No deprecation alias at the old root for a moved name (DEC-1, `rp-package-boundaries` D-26).
- No change to a route, a status, a problem or the OpenAPI document (stage 3 is a move).
- Not taken from #946, left open there: the entrypoints' deep imports (route the existing
  handlers through `api/services`, F-P1B-008); the parts of `Documents` talking through public
  names and the parameter objects for `Documents.parse` and `BodyParser.parse`; `component_roots`
  per mounted family. Each is its own piece of work; this EPIC is the composition root and the
  faces.
- No grouping of ports or of `workflows`, and no `rules` default on `ServiceKit`.
- No removal of the `PLR0913` entries; no new size guard on the faces.
- No consumer term in package code, tests or pages.

## Open questions (for the owner)

The owner is away and delegated these; each took the recommended option. Overrule at the PLAN's
sign-off.

- **Q-1 (DEC-1): where the service kit's face lives.** (a) `rdf_persistence.api`, the theme
  package, **recommended**: it exists, passes the architecture contract, and the rule is by
  origin. (b) a new top-level `rdf_persistence.service`: a clearer name but outside the themes,
  so the contract changes. (c) two lists in one root: cheapest, but the root stays mixed.
- **Q-2 (the seed's question): do the moved names stay at the root as aliases for one release?**
  (a) no, a hard break with a CHANGELOG list, **recommended**: it is what `rp-package-boundaries`
  D-26 and `split-the-themes` DEC-12 chose, and the first consumer changes one import line per
  name. (b) aliases that warn for one release: kinder, but a second list to keep and delete, and
  the root stays mixed for that release.
- **Q-3 (DEC-4): how the hooks are grouped.** (a) two bundles, rules and declined routes,
  **recommended**: each is one concept. (b) one bundle of the eleven: shorter, but mixes a mapping
  of callables with a list of route names. (c) leave the keywords and only document them: no
  breaking change, and the 26 stay.
- **Q-4 (DEC-5, the seed's question): #782's default.** (a) the default from `creator_role`, with
  a start-up warning, **recommended**: it removes a step from the first hour and grants nothing
  the creator did not already get by the setting. (b) keep `rules` required and say why in the
  error: no silent default, the step stays. The annotation route remains for real projects in both.
- **Q-5 (DEC-8): the wait.** (a) after `split-the-themes` in whole, **recommended**: the roadmap
  rule is that EPICs wait on EPICs, and both edit the root lists and the kit. (b) after its stage 3
  only: earlier, but the PLAN could not say so (no task names another EPIC's stage), so the
  roadmap needs a split of that change first.
- **Q-6 (DEC-7): the share of #946.** (a) the keywords, the lists and the router items,
  **recommended**: they share one signature change and one set of files. (b) all eight boxes:
  larger than MEDIUM and mixes the `Documents` parts, which nothing here needs.

## What Changes

- **BREAKING** The service kit's names leave the root of `rdf_persistence` for
  `rdf_persistence.api` (DEC-1, DEC-2): `install_service`, `install_mcp`, `ServiceKit`,
  `limited_body`, `expected_version`, `matched_version`, `settings_from_env`, `remove_with_files`,
  the API's generated models and `SseSettings`, `ToolkitSettings`. The testkit imports no `api`
  module (DEC-3).
- **BREAKING** `install_service` and `ServiceKit` take `ConsumerRules` and `Declined` in place of
  nine keywords (DEC-4).
- `install_service`'s `rules` is optional: the creator role holds every action on its tenant
  (DEC-5).
- The router's shared helpers are public, and the member routes mount from one site (DEC-6).
- The lists of names derive from one table per face; the public-name guards, the lazy-import test
  and a face contract test follow (DEC-2).
- `CHANGELOG.md`: before and after for each moved name and each moved keyword.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-package-boundaries`: MODIFIED "Consumers use the public API only"; ADDED "The service kit
  has its own face".
- `rp-service-api`: ADDED "A consumer's rules and declined routes are two bundles"; ADDED "The
  access rules default from the creator role". The PLAN also rewrites each requirement of this
  capability that names a moved keyword (`aggregate_validators`, `delete_validators`,
  `write_transformers`, `refusal_problems`, `declined_moves`, `declined_routes`,
  `declined_file_classes`, grant and root validators) in its own delta.

## Impact

`rdf_persistence/__init__.py`, `rdf_persistence/api/__init__.py`,
`rdf_persistence/api/entrypoints/{service,kit,kit_wiring,kit_arguments,kit_files,router,
aggregate_routes,route_assembly,thread_routes,document_api,file_routes,tenant_routes,
tenant_dump_routes,transaction_routes,openapi}.py`, `testkit/{streams,access}.py`, the module
that takes `LIFESPAN_STARTED`, `tests/unit/package/`, `tests/fixtures/public-surface.json`,
`.importlinter`, `ruff.toml` (only if a file leaves the debt list), `examples/first-api/`,
`tutorials/first-api.adoc`, the how-tos that build a composition root (`howto/serve.adoc`,
`howto/test.adoc`, `howto/tenants.adoc`), `reference/python-api.adoc`, `CHANGELOG.md`. The first
consumer: one composition root changes, an import line per moved name and the nine keywords.
