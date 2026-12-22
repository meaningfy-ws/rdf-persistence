<!-- Parents: openspec/specs/rp-package-boundaries (the public names), rp-service-api
     (`install_service`, the router), rp-access (the rules a first project needs); the archived
     `split-the-session` (B4), `split-the-api-kit` (DEC-3, DEC-10, DEC-11) and `generator-boundary`.
     Seeds: inputs/seed.md, inputs/code-facts.md. -->

# EPIC: One public face for the library, one for the service kit

> Shaped 2026-12-18 by the shaping lead from #860, #946 and #782 (portfolio review, the seed in
> `inputs/seed.md`). The owner delegated the decisions, so every DEC is the lead's choice and the
> owner may overrule it at the PLAN's sign-off (see Open questions). The PLAN was derived on
> 2026-12-19.

> **Cut 2026-12-19 by owner decision** ("apply the recommended cuts and order changes"): the two
> bundles for nine keywords of `install_service` and `ServiceKit` (DEC-4) and the router stage
> (DEC-6) are out. The two faces (DEC-1, DEC-2, DEC-3) and the default for `rules` (DEC-5) stay,
> as two stages. The cut items stay on #946, which this change does not close.

**Golden-thread parent:** `rp-package-boundaries` ("Consumers use the public API only"),
`rp-service-api` (`install_service`'s `rules`), `rp-access` (`creator_role` and the
role definitions); toolkit critical review findings F-P0-004, F-P1A-007, F-P7-012;
`split-the-api-kit` DEC-3, DEC-10, DEC-11 (archived); `generator-boundary` (archived, it decided
what the schema configures).

**Starts after:** none (its one wait, split-the-themes, was archived 2026-12-21)

## Appetite

**MEDIUM** (2 stages; SMALL from 2026-12-19 until the PLAN showed its size: three capabilities
modified, a generator change, 41 importers repointed, consumers regenerate once). One capability, the public surface of the package, cut in two faces, plus
a default for `rules`: the faces and the lists that declare them (stage 1), the optional `rules`
of `install_service` (stage 2). Neighbours are touched lightly: the testkit's two `api` imports,
the guards of the public names, the tutorial and the how-tos that build a composition root. It was
MEDIUM with three stages; the owner cut the bundles (a signature change every composition root
would follow) and the router stage, so no public signature changes and only the callers of the
moved names migrate. Not LARGE: no boundary moves between themes and no module splits. The stages
follow the wait of `split-the-themes` in whole (DEC-8).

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
- **A composition root has 26 keywords (#946, F-P1B-003), not this EPIC's any more.**
  `install_service` takes 26 after `app` (the issue says 23; later changes added more) and
  `ServiceKit` 20. Eleven of them are the consumer's rules and declined routes. The files carry a
  `PLR0913` entry in `ruff.toml`. The owner cut the bundles (DEC-4); the item stays on #946.
- **A first project needs a roles concept it may not want (#782).** `rules` is required. The
  tutorial (`tutorials/first-api.adoc`, step 4) has the reader write an `rp_policy` annotation and
  regenerate before the first call, for one role.
- **The router's interface is private names (#946), not this EPIC's any more.** Five route
  modules import `_last_segment`, `_media_type_of`, `_version_reader` and `_operation_marker` from
  `router.py`. Thread routes and assignee routes are mounted from two sites, each with its own
  `DocumentApi` of the same class. The owner cut the router stage (DEC-6); the items stay on #946.

Already done, so out of scope: the roles file is no longer written by hand (`generator-boundary`
generates `library.roles.yaml` from the schema's `rp_policy`); "after B10 decides what is
configured" is met, since that change is archived. The issues' counts are stale and the PLAN uses
the code's (`inputs/code-facts.md`).

## Solution outline

The first consumer builds one composition root and changes it once, for the two stages together
(one CHANGELOG migration note, one release; assumed, DEC-8).

- **Stage 1: two faces** (#860, the lists of #946). The library's names stay at the top of
  `rdf_persistence`. The service kit's names (those defined under `rdf_persistence/api/`: the
  names listed in `inputs/code-facts.md`) move to the face of the `api` theme, `rdf_persistence.api`
  (DEC-1), loaded on first use so the library alone loads no HTTP code. Each face declares its
  names once, in one table the lazy map, the `__all__` and the editor's import block are derived
  from (DEC-2). The testkit imports no `api` module: the constant it reads moves below `api`
  (DEC-3). A contract test holds both faces. It succeeds when `make check-architecture` and the
  public-name tests pass, no name of the service kit is importable from the root, and no module of
  `testkit/` imports `rdf_persistence.api`; it fails if a guard is loosened to pass.
- **Stage 2: the default for `rules`** (#782). `install_service` takes `rules` optionally
  (DEC-5). It succeeds when a first project serves with no roles file and no `rules`, and the
  tutorial loses its role step.

Cut, not in the stages: the two bundles (DEC-4) and the router (DEC-6); see No-gos.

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
  the members it uses (the PLAN decides after reading the contract; its choice is design D-3).
- **DEC-4: two bundles for nine keywords.** **Cut 2026-12-19 (owner):** a breaking change that
  leaves 18 keywords, still above the lint limit, with no new behaviour. The keywords of
  `install_service` and `ServiceKit` stay as they are; the item stays on #946.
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
- **DEC-6: the router's helpers are public in a module named for them.** **Cut 2026-12-19
  (owner):** an internal refactor whose routes and OpenAPI document are byte-equal before and
  after. The one mount site, one `DocumentApi` per class and the public shared helpers stay on
  #946.
- **DEC-7: what #946 gives this EPIC, and what it keeps.** Taken: the name lists (DEC-2). Not
  taken: the keywords (DEC-4), the router items (DEC-6) and the items named under No-gos; #946
  stays open for them, its taken box ticked when this EPIC archives.
- **DEC-8: waits and release.** Waits for `split-the-themes` in whole (archived 2026-12-21), because its task 2.5
  breaks `Tenancy`'s constructor and edits the root lists and the kit's construction, and its
  stage 3 changes the module rows of the root names. Both stages ship in one release, with
  one migration note, so a composition root changes once. `mcp-surface` stage 3 and later
  changes that add a root name or an `install_service` keyword do not block it: the second to land
  rebases, and adds its name to the table (assumed; the PLAN checks what is in flight).
- **DEC-9: generated code imports a toolkit class from the face that exports it** (planner's
  choice, 2026-12-19, open to the owner's overrule). The generator writes `from rdf_persistence
  import ...` for a toolkit technical class a consumer's schema uses (`rp-generation`, "A consumer
  class extends a toolkit technical class the package exports"). After DEC-1, `Problem`,
  `Authorised` and the other API models are names of `rdf_persistence.api` only, so the generator
  writes `from rdf_persistence.api import ...` for a class whose module sits under
  `rdf_persistence/api/`, the same rule by origin as DEC-1, and its facade readers read both
  faces' `__all__`. A consumer regenerates once, in the same upgrade as its composition root.
  - Reason: without it, every generated module that names an API model fails to import after
    stage 1; the proposal's rabbit-hole "Generated code reads the root" saw only `RpModel`.
  - Rejected: keep the API models on the root as well (a name on two faces, against DEC-1 and
    the face test); import from the deep module path (the generator would read past the face,
    against `generator-boundary`).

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

## No-gos

- No new name beyond the default's helper; no rename of a name that stays.
- No deprecation alias at the old root for a moved name (DEC-1, `rp-package-boundaries` D-26).
- No change to a route, a status, a problem or the OpenAPI document.
- Cut 2026-12-19 by the owner, left open on #946: the two bundles for nine keywords of
  `install_service` and `ServiceKit` (DEC-4), and the router (DEC-6: one mount site, one
  `DocumentApi` per class, the shared helpers made public).
- Not taken from #946, left open there: the entrypoints' deep imports (route the existing
  handlers through `api/services`, F-P1B-008); the parts of `Documents` talking through public
  names and the parameter objects for `Documents.parse` and `BodyParser.parse`; `component_roots`
  per mounted family. Each is its own piece of work; this EPIC is the composition root and the
  faces.
- No grouping of keywords, of ports or of `workflows`, and no `rules` default on `ServiceKit`.
- No removal of the `PLR0913` entries; no new size guard on the faces.
- No consumer term in package code, tests or pages.

## Open questions (for the owner)

The owner is away and delegated these; each took the recommended option. Overrule at the PLAN's
sign-off. Q-3 and Q-6 of the first shaping are settled by the cut and kept as headings only.

- **Q-1 (DEC-1): where the service kit's face lives.** (a) `rdf_persistence.api`, the theme
  package, **recommended**: it exists, passes the architecture contract, and the rule is by
  origin. (b) a new top-level `rdf_persistence.service`: a clearer name but outside the themes,
  so the contract changes. (c) two lists in one root: cheapest, but the root stays mixed.
- **Q-2 (the seed's question): do the moved names stay at the root as aliases for one release?**
  (a) no, a hard break with a CHANGELOG list, **recommended**: it is what `rp-package-boundaries`
  D-26 and `split-the-themes` DEC-12 chose, and the first consumer changes one import line per
  name. (b) aliases that warn for one release: kinder, but a second list to keep and delete, and
  the root stays mixed for that release.
- **Q-3 (DEC-4): how the hooks are grouped.** Settled 2026-12-19 by the owner's cut: the keywords
  stay, no bundle.
- **Q-4 (DEC-5, the seed's question): #782's default.** (a) the default from `creator_role`, with
  a start-up warning, **recommended**: it removes a step from the first hour and grants nothing
  the creator did not already get by the setting. (b) keep `rules` required and say why in the
  error: no silent default, the step stays. The annotation route remains for real projects in both.
- **Q-5 (DEC-8): the wait.** (a) after `split-the-themes` in whole, **recommended**: the roadmap
  rule is that EPICs wait on EPICs, and both edit the root lists and the kit. (b) after its stage 3
  only: earlier, but the PLAN could not say so (no task names another EPIC's stage), so the
  roadmap needs a split of that change first.
- **Q-6 (DEC-7): the share of #946.** Settled 2026-12-19 by the owner's cut: the name lists only;
  the keywords and the router items stay on #946.

## What Changes

- **BREAKING** The service kit's names leave the root of `rdf_persistence` for
  `rdf_persistence.api` (DEC-1, DEC-2): `install_service`, `install_mcp`, `ServiceKit`,
  `limited_body`, `expected_version`, `matched_version`, `settings_from_env`, `remove_with_files`,
  the API's generated models and `SseSettings`, `ToolkitSettings`. The testkit imports no `api`
  module (DEC-3).
- **BREAKING** for generated code: a consumer module generated against a moved API model
  imports it from `rdf_persistence.api` (DEC-9); the consumer regenerates.
- `install_service`'s `rules` is optional: the creator role holds every action on its tenant
  (DEC-5). Not breaking: a caller that passes `rules` is unchanged.
- The lists of names derive from one table per face; the public-name guards, the lazy-import test
  and a face contract test follow (DEC-2).
- `CHANGELOG.md`: before and after for each moved name.

Still BREAKING after the cut: only the first item, the move of the service kit's names off the
root, hard and with no alias (Q-2). The keywords and the router do not change.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-package-boundaries`: MODIFIED "Consumers use the public API only", "The public names
  survive the move, the old deep paths do not" (its scenario imports `ServiceKit` from the root)
  and "The generator imports the library only across its interface" (two faces); ADDED "The
  service kit has its own face".
- `rp-generation`: MODIFIED "A consumer class extends a toolkit technical class the package
  exports" (from the face that exports it, DEC-9).
- `rp-service-api`: ADDED "The access rules default from the creator role". No requirement that
  names a keyword changes.

## Impact

The two faces, the service kit's start-up and `rules` modules, the testkit, `.importlinter`, the
generator's facade readers and import rule (DEC-9), the public-name guards, the test and example
modules that use a moved name, the reference generator, the first-api example, the tutorial and
the pages that import a moved name, and `CHANGELOG.md` (the lead, at close). The files, by task,
are in `tasks.md`; the anchors in `design.md`. The first consumer: one composition root changes, an import line per moved name, and its
generated code is regenerated. Not touched: the router modules, the kit's keyword files and
`ruff.toml` (cut with DEC-4 and DEC-6). `howto/tenants.adoc`, named here before, builds no
composition root and is not touched.
