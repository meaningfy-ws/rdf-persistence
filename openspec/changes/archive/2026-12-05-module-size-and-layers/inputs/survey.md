# Survey: module size and layer edges (phase 1, explore)

Secondary input, never groomed. Taken by the planner on 2026-12-01 at `origin/develop` `6561fd18a`
in the worktree `.worktrees/module-size-and-layers`. Probes (throw-away, under `temp/`, run with
`uv run --no-sync python -I`): `temp/probe_sizes.py` (lines, `ast.stmt` count, top-level
definitions), `temp/probe_edges.py` (the generator's internal edges), `temp/probe_uml_edges.py`
(the edges inside the converter's split packages). Churn: `git log --since=2026-10-01 --no-merges`.

## 1. Modules over 300 lines, outside `uml/`

42 modules are over 300 lines. Four are LinkML output under `generated/` (`rp_generation.py` 1135,
`rp_access_adapters.py` 374, `rp_api_entrypoints.py` 343, `rp_iris_services.py` 338): they are
written by `make generate`, never by hand (AGENTS.md principle 2), so no rule can split them. **38
hand-written modules remain**: 7 in the generator, 27 in the library's themes and package root, 4
in the library's testkit.

"Concerns" is an **estimate** read from the top-level definitions (names and grouping), not a
module map: each split change draws its own map, as `uml-converter-followups` did (its
`design.md#module-map`). `stmts` counts `ast.stmt` nodes. `churn` is commits since 2026-10-01
(measured for the 14 largest only; `-` = not measured).

### 1.1 The generator, outside `uml/` (7)

| Module | Lines / stmts | Concerns (estimate) | Churn |
|---|---|---|---|
| `extensions/pydantic_split.py` | 734 / 372 | 4: import aliasing; module and package naming; the split generator; override compatibility checks | 18 |
| `extensions/typescript.py` | 510 / 255 | 3: the generator; name-clash checks; served-module merging | 19 |
| `checks/hard.py` | 492 / 257 | 5: element and key rules; annotation and path rules; workflow rules; version rules; the stored-schema entry | 14 |
| `extensions/asciidoc.py` | 409 / 190 | 2: the doc generator; text and cell helpers | - |
| `checks/boundary.py` | 387 / 178 | 4: ownership, reference and direction; module placement; holding rules; kind folders | - |
| `lock.py` | 321 / 136 | 3: lock summary; lock changes (diff); migration draft | - |
| `steps.py` | 304 / 138 | 3: lint steps; check steps; output folders and writers | - |

### 1.2 The library's themes and package root (27)

| Theme | Module | Lines / stmts | Concerns (estimate) | Churn |
|---|---|---|---|---|
| persistence | `services/session.py` | 2188 / 857 | 6: bookkeeping triples (registry, marker, tracking); part writes; write guards; `Session`; `Transaction`; change text and filters | 36 |
| persistence | `services/mapper.py` | 662 / 341 | 3: generated-model registry; `Mapper`; `UnitOfWork` | 10 |
| persistence | `services/listing.py` | 608 / 273 | 4: request and paging; listable slots; condition patterns; query and result reading | 21 |
| api | `entrypoints/router.py` | 947 / 421 | 4: route helpers; `DocumentApi`; `TenantApi`; route registration | 28 |
| api | `entrypoints/kit.py` | 927 / 279 | 2: `ServiceKit` wiring; refusal and workflow helpers | 27 |
| api | `services/documents.py` | 902 / 486 | 2: `Documents`; serialisation and IRI checks | 19 |
| api | `entrypoints/openapi.py` | 900 / 319 | 4: route docs; tenant OpenAPI; aggregate OpenAPI; component pruning | 25 |
| api | `services/aggregates.py` | 446 / 180 | 1: `Aggregates` | - |
| api | `entrypoints/problems.py` | 350 / 132 | 2: problem mapping; handlers | - |
| tenancy | `services/tenancy.py` | 1047 / 475 | 3: store names; the `Tenancy` lifecycle; validators and step logs | 13 |
| tenancy | `services/tenant_dump.py` | 467 / 224 | 3: dump; restore; budget | - |
| tenancy | `services/migration_runner.py` | 338 / 136 | 1: running migrations | - |
| migrations | `services/migrations.py` | 543 / 266 | 3: chain loading; migration requests; stamp problems | - |
| collaboration | `services/aggregate_validators.py` | 738 / 333 | 3: aggregate validators; delete validators; write transformers | 18 |
| collaboration | `services/reference_collections.py` | 547 / 282 | 2: collection rules; `ReferenceCollections` | - |
| collaboration | `services/write_guards.py` | 462 / 253 | 1: `WriteGuards` | - |
| collaboration | `services/workflows.py` | 454 / 234 | 3: workflow files; state queries; `Workflows` | - |
| collaboration | `services/assignments.py` | 324 / 150 | 1 | - |
| collaboration | `services/collaboration.py` | 323 / 97 | 1: the facade | - |
| collaboration | `services/discussion.py` | 314 / 158 | 2: records and visibility; `Discussion` | - |
| messaging | `services/messagebus.py` | 327 / 161 | 2: commands; the bus and its bootstrap | - |
| iris | `services/iris.py` | 785 / 415 | 4: policy checks; policy differences; id drawing; `Iris` | 6 |
| schema | `services/schema_structure.py` | 782 / 349 | 4+: annotations; slot kinds; schema sets; refusals (76 small functions) — an `rp-manifest.json` input | 23 |
| schema | `services/vocabulary.py` | 305 / 137 | 1: the term sets | - |
| core | `domain/sparql.py` | 454 / 230 | 3: term rendering; pattern builders; parse checks | - |
| access | `services/access.py` | 411 / 173 | 3: role definitions; caller access; `AccessRules` | - |
| (root) | `__init__.py` | 514 / 91 | 1: the public-name table (lazy exports) | - |

### 1.3 The library's testkit (4)

| Module | Lines / stmts | Concerns (estimate) |
|---|---|---|
| `testkit/fakes.py` | 714 / 411 | 5: one fake per port (store, file store, identity, reader, bus) |
| `testkit/run_queue.py` | 425 / 272 | 4: worker counts; admission; lock records; settings and command line |
| `testkit/selection_data.py` | 409 / 219 | 3: seed lock; cache; seed, check and restore |
| `testkit/changed_tests.py` | 402 / 206 | 4: selection plan; git; pytest run; command line |

### 1.4 Totals

| Area | Modules over 300 | Lines in them |
|---|---|---|
| Generator outside `uml/` | 7 | 3,157 |
| Library themes and root | 27 | 17,065 |
| Library testkit | 4 | 1,950 |
| Generated (excluded) | 4 | 2,190 |

For scale: `uml-converter-followups` (LARGE, 8 stages) split 8 modules totalling 4,107 lines.

## 2. Layer edges

### 2.1 The import contracts today (`.importlinter`)

| Contract | Holds |
|---|---|
| `themes-layered` (layers, containers = 13 themes, exhaustive) | `(entrypoints) \| (adapters)` > `(services)` > `(domain)` |
| `themes-ordered` | the theme order |
| `layers-across-themes` 1/4 to 4/4 (forbidden) | domain imports no upper layer; services import no adapters or entrypoints; adapters import no entrypoints; entrypoints import no adapters |
| `domain-pure`, `runtime-without-extras`, `works-without-the-generate-extra`, `library-never-imports-the-generator`, `event-bus-libraries-in-one-module`, `api-services-never-import-the-bus`, `sparql-parser-only-through-the-wrappers` | libraries and package boundaries |
| `collaboration-layers`, `session-and-provenance-without-mapper`, `tenancy-without-the-runner` | module order inside the library's services |
| `uml-layers` (layers, container `uml`) | `entrypoints` > `services` > `adapters` > `models` (uml-layers-direction) |
| `uml-passes-are-pure` (forbidden) | the passes import neither the reader, the writer nor the command line |
| two test contracts | the domain tests and the tenant-move test |

**Packages with no `layers` contract:**

- `rdf_persistence_generation/` outside `uml/`: 14 top-level modules, `checks/` (9),
  `extensions/` (8), `testkit/` (4 and its `__init__`), `generated/`. No layer folders exist. Only
  `works-without-the-generate-extra` and `library-never-imports-the-generator` touch it.
- The six split packages of the converter (`adapters/qea`, `services/aggregates`,
  `services/classes`, `services/links`, `services/conventions`, `services/workflows`): their
  sibling edges are held by no contract (#629, S3-W1, S4-W3, S5-S3).
- `rdf_persistence/testkit/`: outside the layers by design (AGENTS.md principle 1).

### 2.2 The library's direction against the owner's rule

The owner's rule (#630 comment, AGENTS.md principle 1): only services import adapters; an adapter
never imports a service or an entrypoint. Today the library holds the reverse: `themes-layered`
lets adapters import services, and contract 2/4 forbids services importing adapters.

**Adapter → service edges today: 20 import lines in 7 modules**, of four kinds:

| Kind | Names | Imported by (adapters) | Also used by (non-adapter, non-generated, non-testkit) |
|---|---|---|---|
| Generated technical model, `core/services/generated` | `HttpSettings` | `core/adapters/_http`, `persistence/adapters/fuseki`, `files/adapters/s3`, `access/adapters/jwks`, `access/adapters/zitadel` | none (root `__init__`, testkit) |
| Generated technical model, `core/services/generated` | `LogContext` | `zitadel`, `s3`, `redis_events`, `persistence/adapters/sparql_protocol` | 16 services and entrypoints |
| Generated technical models, `access/services/generated` | `VerifiedCaller`, `AccountSummary`, `JwksSettings`, `DirectorySettings` | `jwks`, `zitadel` | `VerifiedCaller`: 12 modules; `AccountSummary`: `identity`; the settings: none |
| Generated technical models, `events/services/generated` | `EventEnvelope`, `EventSettings` | `events/adapters/redis_events` | `events`, `relay`, `event_hub`, `api/entrypoints/kit` |
| Hand-written helper | `log_extra` (`core/services/telemetry.py`, 75 lines) | `zitadel`, `s3`, `redis_events`, `sparql_protocol` | 15 modules |
| Port type (callable alias) | `Receive` (`events/services/events.py`), `EpochClock` (`access/services/tokens.py`) | `redis_events`, `jwks` | the ports `EventBus`, `TokenVerifier` |
| Service | `Iris`, `DEFAULT_IRIS` (`iris/services/iris.py`) | `jwks` (the `iris=DEFAULT_IRIS` default) | 7 modules |

The ports themselves (`Store`, `FileStore`, `EventBus`, `TokenVerifier`, `Identity`, …) are
`typing.Protocol`s in `services/`; no adapter imports them (structural typing), so they make no
edge. Services import no adapter (contract 2/4).

The first consumer constructs `JwksTokenVerifier(..., iris=Iris(settings))` in its bootstrap and
its test fakes, always passing `iris` (consumer `mwb2/bootstrap.py`, `tests/fakes.py`); it imports
nothing else from these paths but top-level names and `rdf_persistence_generation.testkit`.

**Where the old direction is written:** `.importlinter` (header, `themes-layered`, 2/4, 3/4),
`openspec/specs/rp-package-boundaries/spec.md` ("Layers import downward only", line 25),
`docs/modules/ROOT/pages/architecture/index.adoc:523`, `develop/index.adoc:41`,
`questions.adoc:38`, `tests/unit/package/test_theme_contracts.py` (the planted-import cases).

### 2.3 The generator's internal edges (outside `uml/`)

From `temp/probe_edges.py`: `generated.rp_generation`, `problems`, `exceptions`, `config` are the
leaves; `checks/*` import them and each other (`hard` → `application`, `boundary`,
`default_instance`, `toolkit_filled`); `extensions/*` import `config`, `exceptions`,
`templating`, `module_cycles`, `technical_checks` (and `asciidoc` imports `checks.boundary`);
`pipeline`, `steps`, `lock_step` orchestrate; `cli` is the composition root. I/O (paths, `yaml`,
`subprocess`, `linkml` generators) is spread through `checks`, `extensions`, `manifest`,
`lock_step`, `steps`. The only public paths a consumer uses are `rdf_persistence_generation.testkit`
and `.testkit.freshness`, plus the `rp-generate` script.

### 2.4 The converter's split packages: today's sibling order

From `temp/probe_uml_edges.py` (arrow = imports):

| Package | Order, top to bottom (`\|` = neither imports the other) |
|---|---|
| `adapters/qea` | `reading` > `class_rows \| connector_rows \| diagram_rows \| package_rows \| state_machines` > `subtree` > `database \| rows` |
| `services/aggregates` | `derivation` > `roots \| pointers` > `reach \| owned_ends` > `screening` > `findings` |
| `services/classes` | `enumerations \| classification \| generalisations` > `class_definitions` |
| `services/links` | `link_slots` > `refusals` > `dependent_parts` |
| `services/conventions` | `lines` > `drawings \| names \| notes` |
| `services/workflows` | `entries` > `statechart` > `placement` |

## 3. How `uml-converter-followups` did it (archived 2026-12-01)

- **DEC-7**: one concern and at most 300 lines per module; a guard test whose allow-list empties
  as stages land; 300 chosen over 400 because at 400 a three-concern module (361) passes.
- **DEC-8, D-13**: four layer packages and an import-linter `layers` contract; the order later
  became `entrypoints > services > adapters > models` (`uml-layers-direction`).
- **The guard** `tests/generator/unit/test_uml_module_size.py`: `LIMIT = 300`, `OVERSIZED`
  (started with 7, now empty), three tests (the rule on a `tmp_path` file at 300 and 301; the real
  tree; every listed module still exists and is still over). Lines by `splitlines()`.
- **D-8**: a helper two siblings share goes into the leaf one of them already imports; a
  one-helper module is refused (`AP-OVER-FRAGMENTATION`).
- **Cost**: LARGE, 8 stages, 8 PRs, for 8 modules (4,107 lines) and 21 moves.
