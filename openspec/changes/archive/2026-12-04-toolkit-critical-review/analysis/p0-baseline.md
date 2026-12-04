# P0 baseline: size, coupling, generation, tests

Pass P0 (task 2.3, member M3). Question: how big, how coupled, how much is generated, how long the
tests take? Every number below is measured at `1431881bb` (the worktree's code is identical:
`git diff --quiet 1431881bb HEAD -- rdf_persistence rdf_persistence_generation tests` exits 0).
Measured 2026-12-03. Scratch outputs are in `temp/M3/` of the worktree.

Conventions: "lines" are physical lines (`wc -l` semantics, blank and comment lines included).
"Hand-written" is every file that is neither an output listed in an `rp-manifest.json` nor inside a
`generated/` folder. Library "themes" are the second path segment (`rdf_persistence/<theme>/`).

## Summary

| Measure | Value |
|---|---|
| Hand-written Python, library `rdf_persistence/` | 163 files, 32,332 lines |
| Hand-written Python, generator `rdf_persistence_generation/` | 105 files, 15,017 lines |
| LinkML schemas (`rdf_persistence/model/*.yaml`) | 33 files, 6,527 lines |
| Generated, both packages | 56 Python files (5,024 lines) and 44,724 lines of other artefacts (TTL, JSON-LD, JSON, Mermaid) |
| Generated, test fixture model (`tests/fixtures/library`) | 98 outputs, 20,599 lines (incl. 23 TypeScript files, 2,395 lines) |
| Modules over 300 lines | 39 (32 library, 7 generator); the largest is `session.py`, 2,235 lines |
| Cyclomatic complexity | 3,457 blocks, average A (2.97 library, 3.61 generator); **no block ranks C or worse**; 46 blocks sit at the cap of 10 |
| Theme import graph | 14 library themes, acyclic; `core` is imported by 20 packages (library themes and generator packages), `schema` by 15; the library never imports the generator |
| History | 3,124 commits (2,572 non-merge) from 2026-11-03 to 2026-12-03; 1,789 rename entries |
| Tests | 562 test files, 6,602 test functions, 153,583 test lines (3.2 lines of test per line of hand-written Python); unit holds 78 % of the functions |
| BDD | 48 feature files, 283 scenarios and 66 outlines |
| Recorded unit time (`.test_durations`) | 7,601 unit test ids, 2,829 s serial (47 min); `tests/unit/api` alone 1,572 s (56 %) |
| CI (2026-12-03, PR #748, head `f944e3c24`) | PR gate 16.8 min wall, the feature job is the long pole |
| CI nightly (2026-12-02, `dbf64088e`, last green) | generator tests 27.2 min (long pole); 8 unit shards 6.7 to 11.0 min |

Top findings (table at the end):

1. `persistence/services/session.py` is the hotspot on every axis: largest module (2,235 lines),
   most complexity in one file (summed CC 334 over 119 functions), most commits (104 following
   renames) (F-P0-001).
2. The complexity gate caps every function at CC 10, so the per-function metric cannot rank
   hotspots: complexity has moved into module size and function count (F-P0-003).
3. The API surface (`api/entrypoints/router.py`, `kit.py`, `openapi.py`, `api/services/documents.py`)
   is the second hotspot: four modules of about 1,000 lines each, 49 to 89 commits each, and the
   theme with the widest fan-out (F-P0-002).
4. Test time is concentrated: `tests/unit/api` is 56 % of recorded unit time, two files 24 %
   (F-P0-009); the generator lane is the slowest CI job and failed in 2 of the last 3 nightly runs
   (F-P0-011).
5. `docs/.../develop/testing.adoc` says the PR gate takes "a few minutes in all"; the latest PR run
   took 16.8 min (F-P0-010).

Surprising: no block ranks C or worse (the gates forbid it); the whole history is one month long
with about 100 commits a day; path-based churn undercounts heavily because files were moved
often (session.py: 41 commits by path, 104 following renames); the shipped `testkit` carries
1,236 lines of this repository's own test-selection tooling.

Limits: the GitNexus index of this worktree was not listed when this pass ran (two `list_repos`
calls, 2026-12-03), so metric 4 rests on a static `ast` import walk, cross-checked with ast-grep;
GitNexus clusters are left for a later pass. `.test_durations` covers the unit tier only.

## 1. Lines per package and module

Command (Python `os.walk` over both packages, `__pycache__` skipped, output
`temp/M3/lines.txt`): count lines per `.py` file, split hand-written against generated as defined
above, group by theme.

Library `rdf_persistence/`, by theme (Python only):

| Theme | Hand files | Hand lines | Generated files | Generated lines |
|---|---|---|---|---|
| api | 23 | 7,227 | 4 | 483 |
| persistence | 21 | 6,020 | 8 | 368 |
| testkit | 31 | 5,270 | 2 | 192 |
| collaboration | 17 | 3,994 | 7 | 490 |
| tenancy | 10 | 2,483 | 2 | 114 |
| schema | 6 | 1,562 | 3 | 110 |
| core | 14 | 1,203 | 5 | 350 |
| access | 9 | 1,104 | 9 | 901 |
| iris | 5 | 905 | 4 | 399 |
| events | 8 | 622 | 4 | 142 |
| migrations | 3 | 545 | 2 | 112 |
| `__init__.py` (root) | 1 | 527 | 0 | 0 |
| messaging | 3 | 329 | 0 | 0 |
| files | 7 | 277 | 2 | 104 |
| provenance | 5 | 264 | 2 | 116 |
| **Total** | **163** | **32,332** | **54** | **3,881** |

Generator `rdf_persistence_generation/`:

| Package | Hand files | Hand lines | Generated files | Generated lines |
|---|---|---|---|---|
| uml | 65 | 7,008 | 0 | 0 |
| (top-level modules) | 15 | 2,697 | 0 | 0 |
| extensions | 9 | 2,605 | 0 | 0 |
| checks | 11 | 1,997 | 0 | 0 |
| testkit | 5 | 710 | 0 | 0 |
| generated | 0 | 0 | 2 | 1,143 |
| **Total** | **105** | **15,017** | **2** | **1,143** |

Hand-written non-Python files: library 7,239 lines, generator 3,370 lines (36 YAML, 12 Jinja
templates, plus a Dockerfile, shell and ini files; `find ... ! -name '*.py' ! -path '*/generated/*'`).
The LinkML model is 33 YAML files, 6,527 lines (`find rdf_persistence/model -name '*.yaml' | xargs wc -l`).

## 2. Hand-written against generated

Source: the `outputs` list of every `rp-manifest.json` (28 manifests; paths in the
`tests/fixtures/library` manifests are relative to that folder) and every file in a `generated/`
folder. Command: Python walk over the manifests, `json.load`, sum lines per extension
(`temp/M3/lines.txt`).

| Scope | Generated outputs | Lines |
|---|---|---|
| Package manifests, `.ttl` | 25 | 20,549 |
| Package manifests, `.jsonld` | 65 | 7,684 |
| Package manifests, `.py` | 55 | 5,024 |
| Package manifests, `.json` | 9 | 3,936 |
| Package manifests, `.mmd` | 9 | 202 |
| Other files in package `generated/` folders (not manifest outputs, e.g. `settings/`, `rows/`, `templates/` artefacts, `__init__.py`, the manifests themselves) | 126 | (in the totals below) |
| **Both packages, all generated** | | Python 5,024; non-Python 44,724 |
| Fixture model `tests/fixtures/library` (`.json` 5,667, `.ttl` 8,107, `.jsonld` 2,715, `.ts` 2,395, `.py` 1,142, `.adoc` 444, `.mmd` 129) | 98 | 20,599 |

Ratio: 6,527 lines of LinkML produce 49,748 generated lines in the packages, about 7.6 generated
lines per schema line. Generated Python is 9.6 % of all Python in the two packages
(5,024 of 52,373). 98 of the 261 package-manifest outputs resolve only under
`tests/fixtures/library` (relative paths); none is missing once resolved there.

## 3. Cyclomatic complexity

Command: `make complexity` (once, in the background; it runs `radon cc . -s -a` in each package),
output `temp/M3/complexity.txt` (3,707 lines), parsed to `temp/M3/cc.txt`.

| Package | Blocks | Average | A | B | C or worse |
|---|---|---|---|---|---|
| `rdf_persistence` | 2,297 | A (2.97) | 1,939 | 358 | 0 |
| `rdf_persistence_generation` | 1,160 | A (3.61) | 919 | 241 | 0 |

Distribution of block CC (both packages): 1: 1,138; 2: 598; 3: 469; 4: 375; 5: 278; 6: 180; 7: 194;
8: 118; 9: 61; 10: 46. Maximum 10.

**There are no blocks of rank C or below.** The cap is enforced twice: `ruff.toml` selects `C90`
with `[lint.mccabe] max-complexity = 10` (`ruff.toml:20`, `:37-38`), and `make check-quality` runs
`xenon --max-absolute B --max-modules A --max-average A` excluding `generated/`
(`Makefile:428-429`). 46 blocks sit exactly at 10 (24 library, 22 generator) and 107 at 9 or 10.

Worst blocks (CC 10, a sample of the 46): `persistence/services/session.py:1025`
`Session.relayed_since`; `api/services/documents.py:104` `Documents.__init__`;
`persistence/services/listing.py:199,345,562`; `persistence/services/sparql_catalogue.py:126,191`;
`persistence/services/jsonld.py:120,205`; `iris/services/iris.py:430,729`;
`migrations/services/migrations.py:412,451`; `access/adapters/jwks.py:164`;
`collaboration/services/discussion.py:223`; `rdf_persistence_generation/cli.py:109` (paths under
`rdf_persistence/` unless named).

Because per-block CC is capped, modules are ranked by summed block CC (functions and methods):

| Module | Summed CC | Functions | Rank-B blocks | Lines |
|---|---|---|---|---|
| `rdf_persistence/persistence/services/session.py` | 334 | 119 | 16 | 2,235 |
| `rdf_persistence/schema/services/schema_structure.py` | 270 | 86 | 8 | 901 |
| `rdf_persistence/api/services/documents.py` | 265 | 63 | 20 | 949 |
| `rdf_persistence/iris/services/iris.py` | 205 | 71 | 10 | 785 |
| `rdf_persistence_generation/checks/hard.py` | 194 | 39 | 14 | 666 |
| `rdf_persistence_generation/extensions/pydantic_split.py` | 182 | 47 | 15 | 733 |
| `rdf_persistence/persistence/services/listing.py` | 172 | 37 | 11 | 639 |
| `rdf_persistence_generation/extensions/typescript.py` | 170 | 41 | 11 | 576 |
| `rdf_persistence/testkit/fakes.py` | 165 | 62 | 8 | 737 |
| `rdf_persistence/collaboration/services/aggregate_validators.py` | 146 | 49 | 5 | 694 |

## 4. Import graph between packages

GitNexus: the index for this worktree (`path` exactly
`/home/lps/work/workspace-charm/rdf-persistence/.worktrees/toolkit-critical-review`) was not in
`list_repos` at either call on 2026-12-03; the only `rdf-persistence` entries were the main
checkout (`e7ef4e2bf`) and `workflow-route-control`, which the brief excludes. Clusters and
communities are therefore **not measured** here.

The static import edge list below is the coupling record; GitNexus clusters were not produced
because the worktree index never completed (design.md S-10).

Command (the accepted check): a Python `ast` walk of every module in both packages, collecting
absolute `import` / `from ... import` of `rdf_persistence*`, aggregated theme to theme
(`temp/M3/imports.txt`). Edge weight = number of import statements.

Library theme edges (source → target: statements):

| Source | Targets |
|---|---|
| api | core 55, persistence 41, access 30, collaboration 25, schema 17, tenancy 12, iris 10, events 7, provenance 6, files 5, messaging 2, migrations 1 |
| collaboration | core 37, persistence 33, access 19, schema 16, iris 9, provenance 5 |
| tenancy | core 35, persistence 15, iris 14, access 12, schema 6, files 5, migrations 5 |
| testkit | core 16, access 13, persistence 8, collaboration 4, events 4, iris 4, schema 4, files 3, provenance 3, api 2, messaging 1 |
| persistence | core 51, schema 13, provenance 6, iris 5, files 2 |
| access | core 22, iris 4, persistence 2, schema 1 |
| events | core 11, provenance 7, access 3, persistence 3, tenancy 1 |
| messaging | collaboration 3, core 3, persistence 3, provenance 2, schema 1 |
| migrations | core 8, schema 2, persistence 1 |
| files | core 5, provenance 1 |
| provenance | core 4, schema 1 |
| iris | core 4 |
| schema | core 6 |
| `__init__` (root) | 12 themes: access 9, api 8, collaboration 8, persistence 7, core 6, tenancy 4, events 3, files 3, iris 2, messaging 1, provenance 1, schema 1 |

Fan-in (library themes, the root module and generator packages importing it): core 20, schema 15,
persistence 11, access 8, provenance 8, iris 8.
No pair of themes imports each other, and the graph is a DAG; one topological order is
core, schema, provenance, iris, files, persistence, access, collaboration, messaging, migrations,
tenancy, events, api, testkit.

Generator → library: the generator imports `schema` (51 statements), `core` (25), `collaboration`
(6), `access` (3), `migrations` (3), `persistence` (3), `api` (2), `iris` (1), `testkit` (1). No
library module imports `rdf_persistence_generation` (zero edges).

Cross-theme imports by layer (source layer → target layer): services → services 217,
services → domain 175, entrypoints → services 114, entrypoints → domain 46, domain → domain 21,
adapters → services 11, adapters → domain 10, adapters → adapters 3.

Adapters importing services (any theme), ast-grep `from $M import $$$` over `rdf_persistence`,
filtered to `/adapters/` files and `.services` modules: 20 statements in 7 modules
(`access/adapters/jwks.py:23-29`, `access/adapters/zitadel.py:32-37`, `core/adapters/_http.py:16`,
`events/adapters/redis_events.py:23-27`, `files/adapters/s3.py:26-27`,
`persistence/adapters/fuseki.py:11`, `persistence/adapters/sparql_protocol.py:28-29`); most import
generated settings and `core.services.telemetry`.

## 5. Modules over 300 lines

Source: `temp/M3/lines.txt` (hand-written Python only). 39 modules.

| Lines | Module |
|---|---|
| 2,235 | `rdf_persistence/persistence/services/session.py` |
| 1,172 | `rdf_persistence/api/entrypoints/router.py` |
| 1,047 | `rdf_persistence/tenancy/services/tenancy.py` |
| 1,002 | `rdf_persistence/api/entrypoints/kit.py` |
| 980 | `rdf_persistence/api/entrypoints/openapi.py` |
| 949 | `rdf_persistence/api/services/documents.py` |
| 901 | `rdf_persistence/schema/services/schema_structure.py` |
| 785 | `rdf_persistence/iris/services/iris.py` |
| 737 | `rdf_persistence/testkit/fakes.py` |
| 733 | `rdf_persistence_generation/extensions/pydantic_split.py` |
| 694 | `rdf_persistence/collaboration/services/aggregate_validators.py` |
| 666 | `rdf_persistence_generation/checks/hard.py` |
| 663 | `rdf_persistence/persistence/services/mapper.py` |
| 639 | `rdf_persistence/persistence/services/listing.py` |
| 576 | `rdf_persistence_generation/extensions/typescript.py` |
| 570 | `rdf_persistence/collaboration/services/reference_collections.py` |
| 543 | `rdf_persistence/migrations/services/migrations.py` |
| 527 | `rdf_persistence/__init__.py` |
| 470 | `rdf_persistence/api/services/aggregates.py` |
| 467 | `rdf_persistence/tenancy/services/tenant_dump.py` |
| 462 | `rdf_persistence/collaboration/services/write_guards.py` |
| 454 | `rdf_persistence/core/domain/sparql.py` |
| 454 | `rdf_persistence/collaboration/services/workflows.py` |
| 425 | `rdf_persistence/testkit/run_queue.py` |
| 424 | `rdf_persistence/access/services/access.py` |
| 409 | `rdf_persistence/testkit/selection_data.py` |
| 409 | `rdf_persistence_generation/extensions/asciidoc.py` |
| 402 | `rdf_persistence/testkit/changed_tests.py` |
| 387 | `rdf_persistence_generation/checks/boundary.py` |
| 385 | `rdf_persistence/api/entrypoints/problems.py` |
| 338 | `rdf_persistence/tenancy/services/migration_runner.py` |
| 337 | `rdf_persistence/collaboration/services/collaboration.py` |
| 327 | `rdf_persistence/messaging/services/messagebus.py` |
| 324 | `rdf_persistence/collaboration/services/assignments.py` |
| 321 | `rdf_persistence_generation/lock.py` |
| 317 | `rdf_persistence_generation/steps.py` |
| 315 | `rdf_persistence/api/entrypoints/service.py` |
| 314 | `rdf_persistence/collaboration/services/discussion.py` |
| 305 | `rdf_persistence/schema/services/vocabulary.py` |

Generated modules over 300 lines (not in the list): `rdf_persistence_generation/generated/rp_generation.py`
(1,143), `rdf_persistence/api/entrypoints/generated/rp_api_entrypoints.py` (411),
`rdf_persistence/iris/services/generated/rp_iris_services.py` (338).

## 6. Churn per module

History at `1431881bb`: 3,124 commits (2,572 non-merge), first commit `349adc627` on 2026-11-03,
last 2026-12-03; 2,688 commits dated November, 436 December (`git rev-list --count`,
`git log --format=%ad --date=format:%Y-%m`). `git log --diff-filter=R -M --name-status` lists
1,789 rename entries, so counting by current path alone undercounts: both are given.

Command: for each `.py` file in `git ls-tree -r --name-only 1431881bb -- rdf_persistence rdf_persistence_generation`,
`git log --follow --no-merges --format=%h 1431881bb -- <file> | wc -l` and the same without
`--follow` (`temp/M3/churn_follow.txt`). Sorted by `--follow`; ties keep file order.

| # | Commits (follow) | Commits (path) | Lines | Module |
|---|---|---|---|---|
| 1 | 104 | 41 | 2,235 | `rdf_persistence/persistence/services/session.py` |
| 2 | 89 | 32 | 1,002 | `rdf_persistence/api/entrypoints/kit.py` |
| 3 | 84 | 84 | 527 | `rdf_persistence/__init__.py` |
| 4 | 70 | 44 | 1,172 | `rdf_persistence/api/entrypoints/router.py` |
| 5 | 67 | 40 | 1,143 | `rdf_persistence_generation/generated/rp_generation.py` (generated) |
| 6 | 61 | 13 | 1,047 | `rdf_persistence/tenancy/services/tenancy.py` |
| 7 | 56 | 20 | 411 | `rdf_persistence/api/entrypoints/generated/rp_api_entrypoints.py` (generated) |
| 8 | 54 | 35 | 980 | `rdf_persistence/api/entrypoints/openapi.py` |
| 9 | 52 | 27 | 901 | `rdf_persistence/schema/services/schema_structure.py` |
| 10 | 49 | 49 | 737 | `rdf_persistence/testkit/fakes.py` |
| 11 | 49 | 24 | 949 | `rdf_persistence/api/services/documents.py` |
| 12 | 48 | 17 | 666 | `rdf_persistence_generation/checks/hard.py` |
| 13 | 42 | 6 | 785 | `rdf_persistence/iris/services/iris.py` |
| 14 | 41 | 24 | 639 | `rdf_persistence/persistence/services/listing.py` |
| 15 | 40 | 13 | 305 | `rdf_persistence/schema/services/vocabulary.py` |
| 16 | 39 | 16 | 315 | `rdf_persistence/api/entrypoints/service.py` |
| 17 | 38 | 17 | 385 | `rdf_persistence/api/entrypoints/problems.py` |
| 18 | 36 | 16 | 337 | `rdf_persistence/collaboration/services/collaboration.py` |
| 19 | 35 | 20 | 733 | `rdf_persistence_generation/extensions/pydantic_split.py` |
| 20 | 35 | 11 | 663 | `rdf_persistence/persistence/services/mapper.py` |
| 21 | 33 | 26 | 462 | `rdf_persistence/collaboration/services/write_guards.py` |
| 22 | 33 | 19 | 470 | `rdf_persistence/api/services/aggregates.py` |
| 23 | 31 | 8 | 270 | `rdf_persistence/core/domain/exceptions.py` |
| 24 | 30 | 19 | 570 | `rdf_persistence/collaboration/services/reference_collections.py` |
| 25 | 29 | 7 | 424 | `rdf_persistence/access/services/access.py` |
| 26 | 28 | 22 | 576 | `rdf_persistence_generation/extensions/typescript.py` |
| 27 | 27 | 16 | 317 | `rdf_persistence_generation/steps.py` |
| 28 | 27 | 10 | 454 | `rdf_persistence/core/domain/sparql.py` |
| 29 | 25 | 25 | 107 | `rdf_persistence/testkit/__init__.py` |
| 30 | 24 | 1 | 61 | `rdf_persistence_generation/uml/services/slots.py` |

`--follow` uses git's similarity heuristic and can attach an unrelated small file's history (row 30:
24 against 1 is suspect); the path column is the lower bound.

## 7. Test files and tests per tier

Commands: test functions counted statically with ast-grep
`ast-grep scan --inline-rules '{id: t, language: python, rule: {kind: function_definition, has: {field: name, regex: "^test"}}}' tests/<tier> --json=stream | wc -l`,
cross-checked with a Python `ast` walk (same totals). Test files are `test_*.py`. Scenarios:
`^\s*Scenario:` and `^\s*Scenario Outline:` in `*.feature`. No pytest was run.

| Tier | Test files | Test functions | Parametrized functions | Python lines | BDD scenarios / outlines |
|---|---|---|---|---|---|
| `tests/unit` | 363 | 5,180 | 1,085 | 95,792 | |
| `tests/feature` | 40 step modules | 3 | 1 | 11,230 | 215 / 48 (40 feature files) |
| `tests/integration` | 36 | 233 | 21 | 6,516 | |
| `tests/e2e` | 2 | 13 | 0 | 455 | |
| `tests/perf` | 6 | 11 | 4 | 742 | |
| `tests/generator/unit` | 95 | 1,117 | | | |
| `tests/generator/feature` | 8 | 3 | | | 68 / 18 (8 feature files) |
| `tests/generator/integration` | 10 | 36 | | | |
| `tests/generator/e2e` | 2 | 6 | | | |
| `tests/generator` (all) | 115 | 1,162 | 241 | 34,799 | |
| `tests/` root helpers, `tests/audit`, `tests/fixtures` | 0 | 0 | 0 | 4,049 | |
| **Total** | **562** | **6,602** | **1,352** | **153,583** | **283 / 66** |

Feature tests are pytest-bdd: the step modules hold almost no `test_` functions; the scenarios are
the tests.

`tests/audit/scenario-map.csv` (last changed in `d2e5247d6`, 2026-12-03): 7,034 rows, columns
`test, level, capability, requirement, scenario, confidence, evidence`; 562 distinct test files,
26 distinct capabilities. Rows per tier: unit 5,238; feature 266; integration 234; e2e 13; perf 11;
generator/unit 1,138; generator/feature 92; generator/integration 36; generator/e2e 6. By level:
requirement 4,441, scenario 1,805, capability 731, none 57. By confidence: high 4,781,
medium 2,168, low 28, none 57.

## 8. Test times

### `.test_durations` (worktree root, identical to `1431881bb`; last committed in `6ae9c6432`, 2026-11-22)

Command: `json.load('.test_durations')`, sum per tier and per `tests/unit/<theme>`, sort.

It holds **7,601 test ids, all under `tests/unit`** (parametrized cases expanded), 2,828.7 s in
all (47 min serial). Per testing.adoc (`develop/testing.adoc:104-108`) it only balances the
8 nightly unit shards; no other tier has recorded durations. Median 0.007 s; 90th percentile
0.93 s; 729 ids of 1 s or more account for 2,101.9 s (74 %).

| `tests/unit/<theme>` | Ids | Seconds |
|---|---|---|
| api | 1,379 | 1,571.7 |
| collaboration | 930 | 503.2 |
| tenancy | 790 | 309.6 |
| persistence | 830 | 136.7 |
| testkit | 623 | 80.5 |
| events | 82 | 48.5 |
| package | 465 | 41.2 |
| migrations | 483 | 30.3 |
| messaging | 106 | 25.7 |
| tooling | 290 | 22.0 |
| schema | 155 | 19.9 |
| iris | 507 | 13.7 |
| access | 465 | 9.9 |
| provenance | 39 | 7.5 |
| files | 63 | 5.7 |
| core | 394 | 2.5 |

Slowest files: `tests/unit/api/test_router.py` 380.7 s; `tests/unit/api/test_allowed_actions_adversarial.py`
293.5 s; `tests/unit/api/test_service_kit.py` 124.2 s;
`tests/unit/collaboration/test_collaboration_collections_adversarial.py` 113.4 s.

Top 20 slowest ids (seconds):

| s | Test id |
|---|---|
| 14.47 | `tests/unit/events/test_relay_adversarial.py::test_a_long_backlog_goes_out_in_one_round_in_store_order_each_once` |
| 12.21 | `tests/unit/api/test_router.py::test_a_book_is_served_in_each_representation_asked_for[application/ld+json]` |
| 12.05 | `tests/unit/api/test_router.py::test_a_grant_set_the_check_could_not_honour_is_a_422_and_changes_nothing[foreign-target]` |
| 10.86 | `tests/unit/api/test_router.py::test_a_tenant_root_with_another_label_is_a_422_and_creates_nothing` |
| 10.43 | `tests/unit/api/test_router.py::test_a_prohibition_takes_its_action_off_the_list` |
| 9.99 | `tests/unit/api/test_router.py::test_a_replace_as_rdf_xml_that_cannot_be_written_as_it_is_a_406_and_changes_nothing` |
| 9.96 | `tests/unit/api/test_router.py::test_deleting_a_tenant_needs_if_match_and_the_current_version` |
| 9.83 | `tests/unit/api/test_router.py::test_a_book_that_fails_its_shape_is_a_422_and_writes_nothing[unknown-slot]` |
| 9.18 | `tests/unit/api/test_router.py::test_a_second_book_with_a_taken_isbn_is_a_key_conflict_without_detail` |
| 9.05 | `tests/unit/api/test_router.py::test_the_json_ld_of_a_book_is_accepted_back_as_a_replace` |
| 8.99 | `tests/unit/api/test_router.py::test_the_record_etag_of_the_root_equals_the_etag_of_the_grants` |
| 8.98 | `tests/unit/api/test_router.py::test_a_validator_bug_is_a_500_and_a_pydantic_error_a_422_and_nothing_is_written` |
| 8.87 | `tests/unit/api/test_iri_policy_wiring.py::test_start_up_refuses_a_changed_policy_over_the_same_store` |
| 8.70 | `tests/unit/collaboration/test_collaboration_referrers_adversarial.py::test_a_collaboration_acts_as_the_authorised_principal_only` |
| 8.59 | `tests/unit/api/test_events_route.py::test_a_stream_ends_after_its_lifetime_and_a_resume_gets_what_came_after` |
| 8.52 | `tests/unit/api/test_router_hardening.py::test_an_aggregate_id_that_is_no_uuid_is_a_404_before_any_store_call[00000000]` |
| 8.35 | `tests/unit/api/test_allowed_actions_adversarial.py::test_a_listed_action_is_allowed_and_an_unlisted_one_is_refused[mia-book-modify]` |
| 8.17 | `tests/unit/api/test_allowed_actions_adversarial.py::test_a_listed_action_is_allowed_and_an_unlisted_one_is_refused[mia-tenant-read]` |
| 8.15 | `tests/unit/tooling/test_library_tests_stay_apart.py::test_the_repository_tests_keep_the_two_pyramids_apart` |
| 8.00 | `tests/unit/api/test_route_class.py::test_a_book_is_still_read_replaced_and_deleted_through_its_own_route[flat]` |

### CI runs (read 2026-12-03)

`gh run list --branch develop --limit 8`: pushes to `develop` run only the `Docs` (about 1.3 min)
and `release` (about 0.6 min) workflows; tests run in `CI` (`ci.yaml`, on pull requests) and
`Nightly` (`nightly.yaml`). Job durations from
`gh run view <id> --json headSha,createdAt,conclusion,jobs` (completedAt − startedAt):

PR gate, run `47197226926` (CI, PR #748 branch `docs/toolkit-critical-review`, head `f944e3c24`,
code equal to the pin, 2026-12-03T20:33Z, success; wall 16 min 50 s):

| Job | Minutes |
|---|---|
| Feature tests (BDD) | 16.8 |
| Spec, docs and generated code | 2.1 |
| Types (mypy, generated code, TypeScript) | 1.1 |
| Example (the toy-library tutorial) | 0.8 |
| Architecture (import-linter) | 0.2 |
| Style (format, lint, complexity) | 0.2 |

Nightly, last green run `46870852396` (workflow_dispatch on `develop`, head `dbf64088e`,
2026-12-02T11:24Z, wall 27 min 19 s): Generator tests 27.2; unit shards 1 to 8: 11.0, 10.4, 10.4,
8.7, 6.9, 9.5, 6.7, 7.4 (sum 71.0 shard-minutes, spread 6.7 to 11.0); coverage floor 0.3;
SonarCloud skipped.

Nightly, latest `develop` run `46978161565` (head `5b76e1ffc`, 2026-12-02T21:47Z, failure): Generator
tests failed after 28.7; unit shards 7.2 to 12.3 (sum 78.2). The scheduled run on `main`
(`47017650365`, 2026-12-03T02:11Z) also failed. Neither nightly head is the pin; they are the
closest runs with unit and generator timings.

## Findings

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-P0-001 | `Session` is the hotspot on size, complexity and churn at once | `rdf_persistence/persistence/services/session.py`: 2,235 lines (1.9 × the next module, metric 5); summed CC 334 over 119 functions, 16 rank-B blocks (`make complexity`, metric 3); 104 commits following renames, the most of any module (metric 6) | high | P1A and P7 weigh splitting it by concern | medium: `Session` is the consumer's main entry into persistence (unverified for MWBv2 call sites) | open |
| F-P0-002 | The API theme is the largest and most coupled theme, and its four biggest modules are each about 1,000 lines and heavily churned | `api` 7,227 hand lines (metric 1); imports 12 of the 13 other themes, all but `testkit` (metric 4); `api/entrypoints/router.py` 1,172 lines / 70 commits, `kit.py` 1,002 / 89, `openapi.py` 980 / 54, `api/services/documents.py` 949 / 49, summed CC 265 (metrics 3, 5, 6) | high | P1B weighs the split of router, kit and openapi | medium: the service kit is what a consumer composes | open |
| F-P0-003 | The complexity gates cap every block at CC 10, so per-function CC cannot rank hotspots; 46 blocks sit at the cap | `ruff.toml:37-38` `max-complexity = 10`; `Makefile:428-429` xenon `--max-absolute B`; `make complexity`: 0 blocks rank C+, 46 at 10, 107 at 9-10 (metric 3) | medium | later passes rank by module size, summed CC and function count, not by radon rank | none | open |
| F-P0-004 | The root `__init__.py` is a 527-line facade importing from 12 themes and the third most churned module | `rdf_persistence/__init__.py`: 527 lines (metric 5), 84 commits (metric 6), 53 import statements into 12 themes (metric 4); radon lists only `__getattr__` at `:337` | medium | P1A checks whether the public surface it re-exports is deliberate and stable | medium: the consumer imports from it (unverified) | open |
| F-P0-005 | `tenancy.py` and `iris.py` are large modules whose churn is hidden by renames | `tenancy/services/tenancy.py` 1,047 lines, 61 commits following renames against 13 by path; `iris/services/iris.py` 785 lines, summed CC 205, 42 against 6 (metrics 3, 5, 6) | medium | P1A weighs both; P2 uses `--follow` churn, not path churn | low | open |
| F-P0-006 | `schema_structure.py` is large, complex, churned and a generator input: each edit stops pytest until `make generate` runs | `schema/services/schema_structure.py` 901 lines, summed CC 270, 52 commits (metrics 3, 5, 6); listed under `inputs` in 28 `rp-manifest.json` files (`json.load` over the manifests); AGENTS.md "Guards for builders" | medium | P7 weighs moving generation-relevant structure out of a hand-edited hot module | low | open |
| F-P0-007 | Generated artefacts outweigh hand-written Python in the packages | 49,748 generated lines (5,024 Python, 44,724 TTL/JSON-LD/JSON/Mermaid) from 6,527 LinkML lines, against 47,349 hand-written Python lines (metrics 1, 2) | info | none | none | open |
| F-P0-008 | Tests are 3.2 × the hand-written code and 78 % of test functions are unit tests | 153,583 test lines, 6,602 test functions, unit 5,180; feature tier is 283 scenarios and 66 outlines (metric 7) | info | none | none | open |
| F-P0-009 | Recorded unit time is concentrated in the API tests and in a few slow files | `.test_durations`: `tests/unit/api` 1,571.7 s of 2,828.7 s (56 %); `test_router.py` 380.7 s plus `test_allowed_actions_adversarial.py` 293.5 s (24 %); 729 ids ≥ 1 s make 74 % of the time (metric 8) | medium | P7 looks first at the API unit tests for duplicated app start-up | none | open |
| F-P0-010 | The testing page says the PR gate takes "a few minutes in all", but the PR gate's feature job takes 16.8 min | `docs/modules/ROOT/pages/develop/testing.adoc:101-102`; `gh run view 47197226926` (2026-12-03, head `f944e3c24`): Feature tests (BDD) 16.8 min (metric 8) | medium | DOC and P7 reconcile the page with measured CI times | none | open |
| F-P0-011 | The generator test lane is the slowest CI job, is not in `.test_durations`, and failed in 2 of the last 3 nightly runs | `gh run view 46870852396`: Generator tests 27.2 min; `46978161565`: failed at 28.7 min; `gh run list --workflow nightly.yaml --limit 3`: 2 failures (metric 8) | medium | P7 measures the generator lane and P2 or the lead checks why the nightly fails | none | open |
| F-P0-012 | Only the unit tier has recorded durations; feature, integration, e2e and generator times exist only as CI job totals | `.test_durations`: 7,601 ids, all `tests/unit/...` (metric 8) | low | P7 records per-test durations for the other tiers before proposing cuts | none | open |
| F-P0-013 | The shipped `testkit` holds 5,270 lines, including 1,236 lines of this repository's test-selection tooling | `rdf_persistence/testkit/`: 31 files, 5,270 lines (metric 1); `run_queue.py` 425, `selection_data.py` 409, `changed_tests.py` 402 (`wc -l`); purpose inferred from the file names | medium | P1A checks whether the selection tooling belongs in the wheel consumers install | low: consumers would only lose tooling they may not use (unverified) | refuted (V1, stage A: "this repository's" is wrong, it is a documented consumer feature, `user-manual/test.adoc:376,465`; size stands) |
| F-P0-014 | Adapter modules import services in 20 statements across 7 modules, which the current `themes-layered` contract allows and the AGENTS.md target direction forbids | ast-grep `from $M import $$$` filtered to adapters → `.services` (metric 4), e.g. `rdf_persistence/access/adapters/jwks.py:23-29`, `events/adapters/redis_events.py:23-27`; AGENTS.md principle 1 (#630) | low | P1A records it under the #630 alignment; most targets are generated settings and `core.services.telemetry` | none | open |
| F-P0-015 | The theme import graph is acyclic, `core` and `schema` carry most fan-in, and the library never imports the generator | `ast` import walk (`temp/M3/imports.txt`, metric 4): no mutual pairs, a topological order exists; fan-in core 20, schema 15; zero library → generator edges | info | none | none | open |
| F-P0-016 | Path-based churn undercounts because files moved often; the whole history is one month | 3,124 commits 2026-11-03 to 2026-12-03; 1,789 rename entries (`git log --diff-filter=R -M`); session.py 41 by path against 104 with `--follow` (metric 6) | info | P2 counts churn with `--follow` and treats single-file rename noise with care | none | open |
| F-P0-017 | The nightly unit shards are unbalanced by up to 1.7 × | `gh run view 46978161565`: shards 7.2 to 12.3 min; `46870852396`: 6.7 to 11.0 min (metric 8); `.test_durations` last committed 2026-11-22 (`6ae9c6432`) | low | refresh `.test_durations` (`make test-durations`) before P7 measures shard time | none | open |
