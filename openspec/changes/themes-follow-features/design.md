> Derives from: [themes-follow-features](proposal.md)

## Context

`rdf_persistence/collaboration/` holds four features and the code that composes them, in one theme
with one domain package (`rp_collaboration.yaml` root) and one technical services schema. A theme is
named in: `.importlinter` (`themes-layered`, `themes-ordered`, the parts contracts,
`toolkit-route-modules`), `ruff.toml`, `tests/changed.py` `THEMES`, `tests/unit/layout_table.py`,
`pyproject.toml` `[[tool.rp-generate]]`, `schema/services/schema.py` `SERVED_SCHEMAS`, the root
`__init__.py` lazy map and the generator's `library_interface.py`.

Measured on `92a191876`: between the four features and the rest, only two helpers point the wrong
way (`toolkit_writes`, `discussion.decode_typed`). GitNexus `impact` was run on the main checkout's
index, 606 commits behind: indicative only.

## Goals / Non-Goals

**Goals:** the theme map of the proposal (DEC-2), moved in three stages, every stage green.
**Non-Goals:** the proposal's No-gos (DEC-1, DEC-4).

## Decisions

### D-1 The theme map

Paths under `rdf_persistence/collaboration/`; each keeps its file name under the new theme.

| Theme | `services/` modules | Domain module | Services schema (classes) |
|---|---|---|---|
| `prefixes` | `prefixes` | `rp_prefixes` | `rp_prefixes_services` (`PrefixEntry`, `PrefixList`) |
| `discussion` | `discussion`, `comment_checks`, `comment_fields`, `comment_visibility` | `rp_discussion` | none |
| `workflow` | `workflows`, `workflow_checks`, `workflow_guard`, `workflow_states`, `transitions`, `assignments`, `assignee_release` | `rp_workflow` | `rp_workflow_services` (`Assignable`) |
| `reference_collections` | `reference_collections`, `collection_cascade`, `collection_check`, `collection_guard`, `collection_reads`, `collection_rules`, `collection_shape`, `nesting_walk` | `rp_collections` | `rp_reference_collections_services` (`MemberList`, and the slot `hidden_count`) |
| `collaboration` | every other `services/` module | none after stage 3 | `rp_collaboration_services` (`Referrer`, `ReferrerList`, `History`) |

- Each slot moves with its class. `hidden_count` is used by `MemberList` and `ReferrerList`, so it
  is defined in the lower schema, which `rp_collaboration_services` imports.
- Order, top first: `collaboration | events`; `prefixes | reference_collections | workflow`;
  `discussion`; `tenancy` (DEC-2). `workflow` imports `discussion` (`transitions` writes a
  `Comment`); no other new theme imports another.
- The shared helpers go down to `persistence/services/`: `toolkit_writes.py` moves whole;
  `decode_typed` moves to the new `persistence/services/typed_decoding.py`. Both are imported from
  there; the old modules do not re-export them (DEC-3).

### D-2 Stage 1: helpers and `prefixes`

`prefixes` proves the recipe (D-4) on one module, one domain module and two classes.

### D-3 Stages 2 and 3

Stage 2 moves `discussion`, then `workflow` (which needs it below). Stage 3 moves
`reference_collections`, then removes `rp_collaboration.yaml`, `collaboration/domain/` and its
generation target. Until then the root imports only the domain modules still in `collaboration`.

### D-4 The recipe for one theme

1. `rdf_persistence/<theme>/{domain,services}/__init__.py`; the theme added to `themes-layered`,
   `themes-ordered`, `toolkit-route-modules` (its `services`), `changed.py` `THEMES` and the pinned
   theme lists. A parts contract that lists a moved module is split so both halves keep their order.
2. Domain: the model's `python_package` names the theme; a new `[[tool.rp-generate]]` target
   (schema = the module file, `openapi = false`) before the targets that import it; `make generate`;
   the stale generated file in `collaboration` is deleted.
3. Services: `git mv`; every importer repointed, the generator's included; its `layout_table` row
   changes theme (its `old` path stays); `ruff.toml` ignores follow.
4. Technical schema, where D-1 names one:
   `model/technical/<theme>/rp_<theme>_services.yaml`, listed in `SERVED_SCHEMAS` before
   `COLLABORATION_SCHEMA`.
5. Tests whose subject is one moved theme move to `tests/unit/<theme>/`; its `conftest.py` imports
   the fixtures it needs from `tests.unit.collaboration.conftest`. Shared helper modules stay.
6. CHANGELOG (old → new), the docs pages that name a moved path, the generated reference,
   `make scenario-map`.

### D-5 Checks on what must not change

No new mechanism: `test_public_surface.py`, `test_openapi_served.py`, the TypeScript goldens and
the freshness check already compare. Only two assertions are new (INV-3, INV-4).

### D-6 Task size

**DEC-6** A move task changes more than `task_max_files` files and touches symbols whose `impact`
is CRITICAL by fan-in (`Workflows` 544, `PrefixRegistry` 404, `Discussion` 302,
`ReferenceCollections` 299). Because: with no shim, a move and its importers are one commit or the
tree is red. So: each task is one theme's one half (domain, services, tests), bodies unchanged
(DEC-4); the CRITICAL rating is RISK-1. Precedent: `split-the-themes` move tasks.

**DEC-7** The planner wrote the spec deltas inline, not a subagent. Because: the planning brief
allows only the gate and attack agents.

## Algorithm / approach

A sequence of pure renames. Worked example, stage 1:
`rdf_persistence.collaboration.services.prefixes.PrefixRegistry` →
`rdf_persistence.prefixes.services.prefixes.PrefixRegistry`; `from rdf_persistence import
PrefixEntry` keeps working and returns the class now defined in
`rdf_persistence.prefixes.services.generated.rp_prefixes_services`. Re-running `make generate` is
idempotent; a half-done move is discarded with the branch, no data is written.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Leave a re-export at the old path | repoint the importer | DEC-3 |
| Edit a golden or the public-surface key set | fix the schema or the export | the guard is the proof |
| Tidy a moved body | note it under the task | DEC-4 |
| Edit a generated file | edit the model, `make generate` | AGENTS principle 2 |
| Drop a module from a contract that no longer matches | list it under its new theme | INV-3 |

## Invariants

Proposed by the planner, not confirmed by the owner (inputs/qa.md Q-5). The write paths are those of
a structural change: no data write path (create, update, replace, delete, bulk or import) can break
them, so those are "none" in every row; "internal" is what the tooling does by itself.

| Id | Invariant | Example | Write paths that can break it | Test |
|---|---|---|---|---|
| INV-1 | Every root name of `rdf_persistence` stays, and is the object its module defines | holds: `PrefixEntry` from the root is the moved class; breaks: a lazy entry still names the old module | create: none; update: none; replace: none; delete: none; bulk or import: none; internal: the lazy map, `make refresh-surface` | internal: `tests/unit/package/test_public_surface.py`; the key set of `public-surface.json` unchanged |
| INV-2 | The served OpenAPI document, the TypeScript and the combined core shapes, context and frames are unchanged | holds: the golden matches after the schema split; breaks: the component of `MemberList` loses `hidden_count` | create: none; update: none; replace: none; delete: none; bulk or import: none; internal: `make generate` | internal: `tests/unit/api/test_openapi_served.py`, the TypeScript golden test; `git diff` of `core/domain/generated/` shows manifests only |
| INV-3 | Every moved module stays under the import contracts and lint rules that covered it | holds: a route module importing `rdf_persistence.prefixes.services` breaks `toolkit-route-modules`; breaks: the contract still names only `collaboration.services` | create: a new theme folder; update: a contract edit; replace: none; delete: a removed contract line; bulk or import: none; internal: none | create, update, delete: one planted-import test per new theme in `tests/unit/package/test_theme_contracts.py` |
| INV-4 | A moved module or generated class has one home; the old path does not import | holds: `import rdf_persistence.collaboration.services.prefixes` raises; breaks: a stale generated `rp_prefixes.py` stays in `collaboration` | create: a copy instead of a move; update: none; replace: none; delete: none; bulk or import: none; internal: a stale generated file | create, internal: one parametrised test in `tests/unit/package/test_theme_layout.py` over the moved module names |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| An importer is missed | `make lint check-quality`, import error in tests | repoint it |
| A string patch target or logger name still names the old module | the test fails, or silently patches nothing | grep the old dotted path over the repo before closing the task; zero hits outside CHANGELOG and archives |
| A stale generated file stays in `collaboration` | INV-4 test, `make check-freshness` | delete it |
| The split schema reorders or drops an OpenAPI component | `test_openapi_served.py` | fix schema import order; never refresh the golden |
| A new technical schema is not in `SERVED_SCHEMAS` | served golden, `test_hard_check.py` package list | add it |
| pytest refuses to start after a generator input moved | freshness message | `make generate` |
| A moved test loses a fixture | pytest "fixture not found" | import it in the folder's `conftest.py` |
| `scenario-map.csv` names old test paths | `make check-map` | `make scenario-map` |
| `listing-query-cost` or `oversized-modules` adds a module to `collaboration` before delivery | at stage start, list `collaboration/services/` against D-1 | a module of one feature joins that theme; anything else stays; log it |
| A consumer imports an old deep path | `ModuleNotFoundError` on upgrade | CHANGELOG old → new; regenerate once (DEC-3) |

Retries: every step is a file edit or a regeneration; safe to repeat.

## Risks / Trade-offs

- **RISK-1** CRITICAL fan-in on the moved classes: a missed importer breaks much. Likely low (import
  errors are loud), bad medium. Mitigate: full gate per stage.
- **RISK-2** `make test-changed` selects by folder: a change to a moved module no longer selects the
  face tests left in `tests/unit/collaboration/`. Accept: CI's unit lane runs all.
- **RISK-3** A consumer's generated code imports `collaboration.domain.generated` and fails until it
  regenerates. Likely certain, bad low. Accept (DEC-3); CHANGELOG says it.
- **RISK-4** Delivery waits on two other EPICs; the module list in D-1 may be stale by then.
  Mitigate: the stage-start check in the error matrix.
- **RISK-5** A new `python_package` changes the metamodel's manifests; whether it also changes the
  migrations lock is unverified. Mitigate: stage 1 stops and asks if `make generate` changes the
  lock or the schema version.

## Open Questions

Q-1 to Q-5 of [inputs/qa.md](inputs/qa.md): the plan assumes each recommendation.
