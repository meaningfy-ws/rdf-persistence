> Derives from: EPIC `typed-ts-client` (proposal.md), backlog B7 of the toolkit critical review. Decisions: DEC-1 to DEC-10 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-9 ([design.md#decisions](design.md#decisions)), DD-1 to DD-4 of the 2026-12-06 re-check DD-5 to DD-9 of stage 1 and DD-10, stage 2's split ([design.md#delivery-decisions](design.md#delivery-decisions)). Q-B7-1 to Q-B7-5 answered by the developer, (a) each, 2026-12-04 ([inputs/qa.md](inputs/qa.md)). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Commit body
`Refs: typed-ts-client <task> <D-n>`. Builders never commit, never run by hand
`make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest
--testmon`; wait for a long command through its completion notice, never `tail --pid`, `tail -f …
| grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv sync` in a
shared worktree. Two stages, one PR each (MEDIUM); review set for MEDIUM per `epic-delivery`.

**`rp-manifest.json` inputs.** Tasks 1.1 and 1.2 edit the generator package (an input of every
manifest): a task that edits a file listed under `inputs` of an `rp-manifest.json` stops every
pytest session until `make generate` runs; its builder works in its own worktree and runs `make
generate` there after each edit; the regenerated files go into its commit. 1.1 and 1.2 run one after
the other, never at once. Task 2.1 adds `uvicorn` to the development group: the lead runs `uv lock`
and `uv sync` for it, not the builder.

**Node.** Task 1.4 and stage 2 need Node 20 or later and `make client-deps` (which runs `npm ci
--prefix tests/client` only when the lock changed). A builder runs `make typecheck-client` and its
own pytest file (`uv run pytest tests/integration/client/test_typescript_client.py`), which is the
whole of `make test-client`'s folder; that is its narrow check, not a full lane.

**Scenario map** (DD-4). The map is generated from `@pytest.mark.spec` markers and never edited by
hand (`develop/testing.adoc:159-185`): each builder marks its new pytest tests with the scenario
they prove; the lead runs `make scenario-map` and `make check-map CHANGE=typed-ts-client` at each
stage's close, which fails while an ADDED scenario of `specs/` has no test. The Node tests are named
through the pytest test that runs them (D-7).

**Tests moved or rewritten** (each still runs in CI in the lane named):

| Test | Change | Lane | Still proves |
|---|---|---|---|
| `make typecheck-ts` | `rp_client.ts` filtered out of `TOY_TS` (1.4) | CI "types" | every other toy TypeScript file compiles strictly |
| `tests/generator/integration/test_generated_artefacts.py::test_the_fresh_typescript_compiles_strictly` (`:176-180`, bare `npx tsc` over the fresh toy's `domain/generated/*.ts`) | its file list leaves out `rp_client.ts` (1.4); reason: bare `tsc` cannot resolve openapi-fetch; `rp_client.ts` is compiled by `make typecheck-client` | generator (nightly), CI "generator" | every other freshly generated toy file compiles strictly |
| `tests/generator/unit/test_typescript_toolkit_owner.py::test_without_a_toolkit_the_domain_render_is_the_committed_domain_tree` (`:200-207`, `render()` against the committed `*.ts`) | `committed` leaves out `rp_client.ts` (1.4); reason: the step, not `render()`, adds it (D-2) | generator | `render()` equals every committed domain file it writes |
| `make typecheck-openapi-ts` | unchanged; `typecheck-client` runs beside it | CI "types" | the live document renders and compiles |
| `tests/generator/unit/test_ext_typescript.py::test_the_output_equals_the_committed_tree` (`:40`) | unchanged, and still passes: it runs the TypeScript step on the toy's target (`run_toy(TYPESCRIPT_STEP, …)`, `:28`), so once the toy sets the key the step writes `rp_client.ts` and the committed tree holds it too (1.4 commits it); `assert_matches_toy` compares the two file sets (`golden.py:143-154`) | generator | the step's whole output equals the committed toy tree, `rp_client.ts` included |

No test is removed; the two edits above narrow a file list by one named file and keep every
assertion.

## 0. Before the stages

- [x] 0.1 EPIC and PLAN written, the PLAN attacked and gated, logged in
  [evidence/clarity-gate.md](evidence/clarity-gate.md) (planner, 2026-12-04). Accept: gate at or
  above 8.8 (R-0005, the developer's standing rule that accepts 8.8 in place of 9).
- [x] 0.2 The developer answers Q-B7-1 to Q-B7-5 (lead). Done 2026-12-04: (a) each, in
  `inputs/qa.md`; no DEC or D-n changed. The scenarios of `specs/` signed off by the developer on
  2026-12-06 (`evidence/clarity-gate.md`, § Scenario sign-off).
- [x] 0.3 Stage 1 start (lead; [D-2](design.md#d-2), [DD-1](design.md#delivery-decisions)), steps in
  [handover.md](handover.md): no merge to wait for (DD-1);
  list what merged since `0c742fcb0` (B6, search) and re-read only what it touched; re-read
  `config.py` (`_refuse_toolkit_owner`, `_toml_entries`), `steps.py` (`_write_typescript`),
  `extensions/typescript.py` (`SERVICE_MODULE`, `_clashes`) by symbol and fold line drift into D-2;
  ask the coordinator for the reindex slot, `make reindex`; GitNexus impact on `_write_typescript`
  and `_toml_entries`. Accept: facts hold or are folded in; a HIGH or CRITICAL impact goes to the
  developer.

## 1. Stage 1: the module, the dump and the type lane

Wave A: 1.1, then 1.2 (both generator inputs). Wave B: 1.3 (no shared file with wave A; may run
beside it). Wave C: 1.4. Wave D: 1.5.

- [x] 1.1 The key and its refusals ([D-2](design.md#d-2), DEC-2). Layer: generator (config).
  Files: `rdf_persistence_generation/model/rp_generation.yaml` (slot `typescript_client`),
  `config.py` (`_refuse_client_owner`), the generated config; tests in
  `tests/generator/unit/test_generate_config.py` (unit). Own worktree, `make generate`. Test first:
  TC-1.1-2 red (no key). Accept: table green; the toy's config unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1-1 | one entry, `typescript` set, `typescript-client = true` | accepted; `target.typescript_client` is `True` |
  | TC-1.1-2 | one entry, `typescript-client = true`, no `typescript` | `ConfigError` "…typescript-client needs typescript on the same [[tool.rp-generate]] entry…" |
  | TC-1.1-3 | two TypeScript entries, owner A, key on B | `ConfigError` naming B and "toolkit-typescript = true" |
  | TC-1.1-4 | two TypeScript entries, owner A, key on A | accepted |
  | TC-1.1-5 | three TypeScript entries, key on two | `ConfigError` "typescript-client is set on <a>, <b>…: set it on one" |
  | TC-1.1-6 | key absent everywhere | accepted; every target's `typescript_client` is `False` |
  | TC-1.1-7 | `read_targets` on the toy's and the example's `pyproject.toml` ([DD-5](design.md#delivery-decisions)) | the same targets as before the edit; `_refuse_client_owner` returns at its first statement when no target sets the key |

- [x] 1.2 The module ([D-2](design.md#d-2), [D-3](design.md#d-3), DEC-5). Layer: generator
  (TypeScript step). Files: new `templates/typescript/rp_client.ts.jinja`;
  `extensions/typescript.py` (`CLIENT_MODULE`, `OPENAPI_FETCH_PIN`, the reserved name, the file);
  `steps.py` (`_write_typescript` adds the file for a target with the key); tests in
  `tests/generator/unit/test_typescript_client_module.py` (new, unit). Own worktree, `make generate`
  (the toy is not switched on yet: no toy output changes). Test first: TC-1.2-1 red. Accept: table
  green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2-1 | render a target with the key | files include `rp_client.ts`; it imports `createClient` from `"openapi-fetch"` and `Problem` from `"./rp_service"`; it exports exactly `JsonMedia`, `RpClientOptions`, `createRpClient`, `ApiError`, `orThrow`, `versionOf`, `memberIdOf`, `pages`, `upload`, `bytesBody` (D-3) |
  | TC-1.2-2 | render the same target without the key | no `rp_client.ts`; every other file byte-identical to TC-1.2-1's |
  | TC-1.2-3 | `index.ts` of TC-1.2-1 | does not name `rp_client` |
  | TC-1.2-4 | render twice | `rp_client.ts` byte-identical (PD-19) |
  | TC-1.2-5 | a consumer schema module named `rp_client` | fails with the "reserved by the served types" message naming `module rp_client` |
  | TC-1.2-6 | the header line | holds `OPENAPI_FETCH_PIN` and no toolkit version |

- [x] 1.3 `rp-openapi` ([D-4](design.md#d-4), DEC-4). Layer: library entrypoint. Files: new
  `rdf_persistence/api/entrypoints/openapi_dump.py`; `pyproject.toml` `[project.scripts]`; tests in
  `tests/unit/api/test_openapi_dump.py` (new, unit) with a tiny FastAPI app module in `tmp_path`.
  Test first: TC-1.3-1 red. Accept: table green; `make check-architecture` green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3-1 | `main(["mod:app", "--out", f])`, `mod.app` a FastAPI app with one route | exit 0; `f` holds `json.dumps(app.openapi(), indent=2)` and a newline |
  | TC-1.3-2 | `main(["mod:app"])` | exit 0; the same text on stdout |
  | TC-1.3-3 | `main(["nomodule:app"])` | exit 1; stderr `rp-openapi: cannot import nomodule: …` |
  | TC-1.3-4 | `main(["mod:missing"])` | exit 1; stderr names `missing` |
  | TC-1.3-5 | `main(["mod:value"])`, `value = 3` | exit 1; stderr says it has no `openapi()` |
  | TC-1.3-6 | `main(["mod"])` (no colon); `main([])` | exit 2 (usage) |

- [x] 1.4 The toy's client and the type lane ([D-7](design.md#d-7), [D-5](design.md#d-5), DEC-3,
  DEC-7). Layer: tooling and tests. Needs 1.2. Files: `tests/fixtures/library/pyproject.toml` (the
  domain entry gains `typescript-client = true`) and its regenerated `rp_client.ts` (the lead runs
  `make generate`); new `tests/client/{package.json, package-lock.json, tsconfig.json}` (D-7's
  one config); `.gitignore` (`tests/client/{node_modules,out,gen,paths.ts}`,
  `tests/client/types/conformance.gen.ts`); new `tests/client/types/misuse.ts` (the three
  `@ts-expect-error` cases of design § Worked examples, plus a correct create-read-replace);
  `Makefile` (`client-deps`, `typecheck-client` in `check-types`, `test-client` in `check-all`
  with D-7's recipe, `test-containers` adds `and not client`, `TOY_TS` filters `rp_client.ts`);
  `tests/unit/tooling/test_lanes.py` (`test-client` in `LANES` and in the `QUEUED_LANES` literal,
  not in `PARALLEL_LANES`, D-7); `tests/conftest.py`
  (the `integration/client/` row and the `client` marker, D-7); the two tests of "Tests moved or
  rewritten"; new `tests/integration/client/test_typescript_client.py` with
  `test_each_component_is_the_linkml_type_of_its_name` and the Node guard; new
  `tests/unit/tooling/test_client_pin.py` (`OPENAPI_FETCH_PIN` equals the lock's `openapi-fetch`);
  `develop/testing.adoc:19-21` (the lane; move its `:page-checked:`). Test first: TC-1.4-1, the first red check, because it
  proves D-7's module layout on the real toy folder; if it fails on module resolution rather than
  on the missing target, apply D-7's fallback (copy into `tests/client/gen/`) and tell the lead.
  Accept: table green; `make check-types` and `make test-client` green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4-1 | `make typecheck-client` | `paths.ts` written from the golden; `tsc` passes over `rp_client.ts`, `paths.ts`, `misuse.ts` |
  | TC-1.4-2 | `misuse.ts` with one `@ts-expect-error` line's error fixed (the `bookz` path made valid) | `tsc` fails ("Unused '@ts-expect-error' directive") (edit undone) |
  | TC-1.4-3 | the conformance test on the toy | every shared name of the re-exported files but `Page` checked equal (the count recorded in the PR); `Page` reported as known; `conformance.gen.ts` byte-identical on a second run (sorted lines). Superseded by TC-1.4d-4 (DD-9): no known difference, `Grant` and `GrantSet` one way |
  | TC-1.4-4 | the conformance test with `KNOWN_DIFFERENCES` emptied | fails naming `Page` (edit undone). Superseded by TC-1.4d-5 (DD-9): the stale check is proved on `ONE_WAY` |
  | TC-1.4-5 | `PATH` without `node`/`npx` | fails "install Node 20 or later" |
  | TC-1.4-6 | `OPENAPI_FETCH_PIN` set to `0.0.0` | `test_client_pin.py` fails naming both versions (edit undone) |
  | TC-1.4-7 | `make typecheck-ts` | passes; `rp_client.ts` not in its file list |
  | TC-1.4-8 | `make test-containers` selection (`pytest --collect-only -m "(integration or e2e) and not client"`) | collects nothing under `tests/integration/client/` |
  | TC-1.4-9 | `make client-deps` twice, lock unchanged | the second run does not call `npm ci` |
  | TC-1.4-10 | `test_lanes.py` with `test-client` in `LANES` and `QUEUED_LANES` | `test_lane_selection_excludes_quarantine[test-client]` and `test_every_queued_recipe_line_runs_pytest_through_the_queue[test-client]` pass; each fails if the recipe drops `$(NOT_QUARANTINE)` or the queue prefix (edit undone) |
  | TC-1.4-11 | `misuse.ts`: `pages` given a call whose page has `items` and `next_offset` (`SearchPage` from `paths` once the golden holds it, else a page type written in the file) | `@ts-expect-error` holds (DD-2) |
  | TC-1.4-12 | `misuse.ts`'s correct half: `pages` over `api.GET` of the books listing (`anyOf` a full page and `BookSummaryPage`) | compiles; the yielded type is assignable to `Book[] \| BookSummary[]` (an assignment to a declared variable); amended by [DD-8](design.md#delivery-decisions), green after 1.4c |
  | TC-1.4-13 | `misuse.ts`: `pages` given a call whose page has no `items` (a collection-members listing, `CollectionPage`) | `@ts-expect-error` holds |

- [x] 1.4c Listing pages on `PagePosition` ([DD-8](design.md#delivery-decisions)). Layer: library
  model and API entrypoints, generator template. Needs 1.4a and 1.4b. Files:
  `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml` (`PagePosition`,
  `Page is_a: PagePosition`) and its regenerated code; `rdf_persistence/api/entrypoints/openapi.py`
  `_page_of`; `catalogue_openapi.py` `summary_page_schema`; the template's `pages`; the golden
  (`make refresh-served-golden`, the diff reviewed) and the toy's regenerated TypeScript;
  `tests/client/types/misuse.ts` (TC-1.4-12's assignment). Own worktree, `make generate`. Test
  first: TC-1.4c-1 red. Accept: table green; TC-1.4-1, -11, -12, -13 green; the conformance test
  green with `Page` its one known difference.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4c-1 | the served document of the toy | no listing page (the `allOf` of `_page_of` and of every `*SummaryPage`) refers to `Page`; each refers to `PagePosition` and declares its own `items` |
  | TC-1.4c-2 | the generated Python `Page` | the same fields, required and optional, as before the change |
  | TC-1.4c-3 | `make typecheck-client` | green: `pages` over the books listing yields `Book[] \| BookSummary[]` (TC-1.4-12); TC-1.4-11 and -13 still refused |
  | TC-1.4c-4 | the golden's diff | only `PagePosition` added and the listing pages' `allOf` targets changed |

- [x] 1.4d The components agree with the LinkML types ([DD-9](design.md#delivery-decisions)).
  Layer: generator (components, TypeScript step), golden. Needs 1.4c. Files:
  `rdf_persistence_generation/components.py` (`Any`; `version` where the model requires it),
  `extensions/typescript.py` (a one-value constraint as its literal), their tests, the regenerated
  files and the golden (`make refresh-served-golden`, the diff reviewed);
  `tests/integration/client/test_typescript_client.py` (`KNOWN_DIFFERENCES` emptied, `ONE_WAY`
  for `Grant` and `GrantSet`). Own worktree, `make generate`. Test first: TC-1.4d-3 red. Accept:
  table green; the conformance test green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4d-1 | the toy's served document | `Any` is an unconstrained schema; `paths.ts` renders it `unknown` |
  | TC-1.4d-2 | a slot with a one-value constraint (`BookCollection.member_class`) | the generated interface types it as its literal |
  | TC-1.4d-3 | the prefix route: create an entry, read the body | the body carries `version`; the document's `PrefixEntry` declares it |
  | TC-1.4d-4 | the conformance test | every shared name equal both ways but `Grant` and `GrantSet`, which hold one way; `KNOWN_DIFFERENCES` empty |
  | TC-1.4d-5 | `ONE_WAY` with an entry made equal both ways (edit undone) | fails naming the stale entry |

- [x] 1.5 The CI wiring ([D-7](design.md#d-7)). Needs 1.4 (it defines `client-deps`). Layer:
  tooling. Files: `.github/workflows/ci.yaml` (job "types", `:47-57`, gains nothing but the
  target's prerequisite, which `check-types` pulls; a new job `client`: checkout, the repository's
  setup action, Node 20 with npm cache on `tests/client/package-lock.json`, `make test-client`); its
  test in `tests/unit/tooling/test_lanes.py`, reading the file through `_workflow("ci.yaml")` (the
  `_ci_job` helper reads `nightly.yaml`, `:968-972`). Test first: TC-1.5-1 red. Accept: green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.5-1 | `ci.yaml` job `client` | sets up Node 20 before it runs `make test-client` |
  | TC-1.5-2 | `ci.yaml` job `types` | still sets up Node 20 before `make check-types` |

- [x] 1.6 Stage close (lead; [D-7](design.md#d-7), [DD-1](design.md#delivery-decisions)): rebase
  on `develop`; if B6 or search merged during the stage, `make generate` and `make
  typecheck-client` once (RISK-10); `make check-all`; `make scenario-map` and `make check-map
  CHANGE=typed-ts-client` (stage 1's scenarios); `openspec validate typed-ts-client --strict`;
  CHANGELOG `[Unreleased]` (the key, `rp-openapi`); the conformance count at the merge base in the
  PR body; PR.

## 2. Stage 2: proved against the served toy, and the docs

Split in two stages, one PR each ([DD-10](design.md#stage-2-split-2026-12-06), owner,
2026-12-06): 2a now, against the routes `develop` holds; 2b after B6 stage 5 merges. Task ids kept;
2.4 splits into 2.4a and 2.4b; 2a has its own start (2.0a) and close (2.5a).

### Stage 2a: the server, problems and paging, the docs

Wave A: 2.0a. Wave B: 2.1. Wave C: 2.2 and 2.4a in parallel (separate files). Wave D: 2.5a.

- [x] 2.0a Stage 2a start (lead; [D-7](design.md#d-7), DD-2, DD-10): worktree
  `.worktrees/typed-ts-client-2a` off `develop`, `make install`; the reindex slot from the
  coordinator, `make reindex`; GitNexus impact on what 2a touches; refresh the golden-driven
  `paths.ts` (`make typecheck-client`); DD-2: search not on `develop` (no `SearchPage` in the
  golden), so `search.test.ts` stays a 2b condition. Accept: D-6's 2a rows and D-7 match
  `develop`; a HIGH or CRITICAL impact goes to the developer.

- [x] 2.1 The server and the run ([D-7](design.md#d-7), DEC-7). Layer: tests. Files:
  `pyproject.toml` (`uvicorn` in the dev group; the lead locks and syncs);
  `tests/integration/client/conftest.py` (the loopback server fixture of D-7 and the callers'
  tokens: `owner` and `other` in 2a; DD-3's test-only `rules=`, `workflows=`,
  `tenant_restorer_roles` and the `restorer` caller join in 2b, task 2.3, DD-10);
  `tests/integration/client/test_typescript_client.py` gains
  `test_the_client_runs_against_the_toy` (compiles with `tsc -p tests/client/tsconfig.json` to
  `tests/client/out/`, runs `node --test tests/client/out/client/run/` with `RP_BASE_URL` and
  `RP_TOKENS`, prints the output on failure); `tests/client/run/aggregates.test.ts`. Test first:
  TC-2.1-1 red. Accept: table green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1-1 | `aggregates.test.ts`: as `owner`, create a tenant, then create, read, replace with `versionOf` and delete a book | passes; the read after replace has the new label; the read after delete is `ApiError` 404 |
  | TC-2.1-2 | a request with no token (`token` returns `undefined`) | `ApiError` 401 |
  | TC-2.1-3 | the fixture with a server that never starts (patched) | fails within 10 s naming the port |

- [x] 2.2 Problems and paging ([D-6](design.md#d-6), DEC-9). Layer: tests. Files:
  `tests/client/run/problems.test.ts`, `listing.test.ts`. Test first: each red before the server
  answers it (run against the fixture). Accept: table green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2-1 | replace with a stale `If-Match` (worked example) | `ApiError` 409, `problem.type` the conflict IRI; a fresh read has the first writer's label |
  | TC-2.2-2 | replace without `If-Match` (`as never`) | `ApiError` 428 |
  | TC-2.2-3 | read an id never created | `ApiError` 404 with `problem` |
  | TC-2.2-4 | `owner` grants `other` `reader`; `other` replaces | `ApiError` 403 |
  | TC-2.2-5 | create a book without `label` | `ApiError` 422 |
  | TC-2.2-6 | five books, `pages` with `limit=2` over the summary listing (`fields`, DD-11) | yields 2, 2, 1 items; the five ids once each |
  | TC-2.2-7 | `pages` over the summary listing filtered `genre=fiction` (two of five) | one page of 2 |

- [x] 2.4a Docs, but for B6's families ([D-8](design.md#d-8); stage 1's review W-4 and S-6;
  DD-10). From stage 1: `architecture/generation.adoc` (`:312` the TypeScript step row: the
  one-value literal and `rp_client.ts`; `:319` `components.py`: `Any` unconstrained, a required
  bookkeeping slot shown, abstract components open; the three refusals of D-2 in the list of
  configuration refusals; move `:page-checked:`), and the description of the `version` slot in
  `rdf_persistence/model/rp_core.yaml:182-183` ("no domain class carries it" is no longer true of
  the served `PrefixEntry`; the lead runs `make generate`). Why: stage 1 changed what both
  describe (DD-9). Layer: docs. Files: new `docs/modules/ROOT/pages/howto/typescript-client.adoc`
  (D-1's pipeline, a create-read-replace, a refusal, a page loop, the CI freshness line; the upload
  waits for 2.4b), `reference/typescript.adoc` (the types, `rp_service.ts`, `rp_client.ts` export
  by export as D-3, the key); `questions.adoc`; `howto/generate.adoc`; `architecture/api.adoc`;
  `develop/testing.adoc` (the run of D-7, where 1.4b's text does not cover it); the nav;
  CHANGELOG. New pages carry `:page-quadrant:` and `:page-checked:`; edited pages move
  `:page-checked:`. Accept: `make check-docs` green; every snippet's calls exist in the toy's
  `paths.ts` (the how-to's code is a tagged region of `tests/client/types/misuse.ts`'s correct
  half, included, not copied).

- [x] 2.5a Stage 2a close (lead; [D-7](design.md#d-7), DD-10): rebase on `develop` (P-0050), `make
  typecheck-client` after B6 stage 3 if it merged; `make check-all`; `openspec validate
  typed-ts-client --strict`; `make scenario-map` and `make check-map CHANGE=typed-ts-client`, whose
  only untested ADDED scenarios are the four of B6's families (DD-10); handover.md for 2b; PR.

### Stage 2b: B6's families, after B6 stage 5

Wave A: 2.0. Wave B: 2.3 and 2.6 (separate files). Wave C: 2.4b. Wave D: 2.5.

- [x] 2.6 Full listings paged by cursor ([DD-11](design.md#stage-2-split-2026-12-06), owner,
  2026-12-06; design: [Task 2.6](design.md#task-26-full-listings-paged-by-cursor)). Why: `pages`
  yields only the first page of a full listing, without an error, since only a summary listing
  sends `next_cursor`. Layer: services (`sparql_catalogue.py`, `list_parameters.py`; docstrings of
  `cursor.py`, `catalogue.py`), entrypoints (`document_api.py`, `catalogue_openapi.py`), tests,
  docs. **Manifest input:** `list_parameters.py` (`READING`): the builder works in its own
  worktree and runs `make generate` there; the brief says so. Files:
  - `rdf_persistence/persistence/services/sparql_catalogue.py`: the `BODY` page is a keyset page
    (keyed roots, `total`, `before`, then `_graphs`; `next_after`), sharing private helpers with
    `_summaries`/`_summary_query`.
  - `rdf_persistence/api/entrypoints/document_api.py`: the full branch of `listing` reads
    `session.catalogue.page` on the `BODY` plan, with `position_after` and `next_cursor` as
    `summary_listing` does.
  - `rdf_persistence/persistence/services/list_parameters.py`: `_cursor` drops the `fields` rule.
  - `rdf_persistence/api/entrypoints/catalogue_openapi.py`: the `cursor` description.
  - Tests: `tests/unit/persistence/test_catalogue.py` (TC-2.6-6),
    `tests/unit/persistence/test_list_parameters.py` (TC-2.6-5, and
    `test_a_cursor_is_read_with_the_listing_that_takes_it_and_refused_on_a_full_body_one` becomes
    "a cursor is read on any listing"), `tests/unit/api/test_listing_cursor.py` (TC-2.6-0 to -4:
    `test_a_full_body_listing_carries_no_cursor` becomes TC-2.6-0, TC-2.6-1 is new; the `full-body-listing`
    row of `test_a_cursor_the_listing_cannot_take_is_a_bad_query` becomes TC-2.6-3, re-marked to
    "a cursor of the other kind of listing"), `tests/unit/api/test_openapi.py` (TC-2.6-7;
    `test_a_listing_answers_a_page_of_the_type`'s message "which the full-body page does not"
    is wrong after the task and goes), `tests/client/run/listing.test.ts` (TC-2.6-8; edited only
    on top of 2.3a's change to it, commit `b7cf74885`, never at the same time; lead's D2 (a),
    [design](design.md#task-26-full-listings-paged-by-cursor)).
  - Golden: `make refresh-served-golden` after the description changes, its diff that description
    only.
  - Docs (`:page-checked:` moves): `architecture/api.adoc` (the cursor, `:285`),
    `howto/summaries-lookup-and-streams.adoc` (`:92-93`), `reference/http-api.adoc` (`:248`),
    `architecture/access-control.adoc` (`:344`, the summary row: a full listing's cursor page
    too); CHANGELOG `Unreleased` › Changed.
  - Hand-off to 2.4b, not this task: `tests/client/types/misuse.ts` region `pages`
    (`bookLabels` drops `fields`), `howto/typescript-client.adoc` (`:260-263`, the paragraph on
    `pages` and summary listings) and `reference/typescript.adoc` (`:78`, the `pages` row) say
    `pages` walks any aggregate listing.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.6-0 | toy books b1 to b5; `GET …/books?limit=5` | b1 to b5 as full bodies, no `next_cursor` ("a full-body listing has no cursor", now the last page: the existing test moves from `limit=3` to `limit=5`) |
  | TC-2.6-1 | toy books b1 to b5; `GET …/books?limit=3`, then `limit=3&cursor=<its next_cursor>` | page 1: b1 to b3 as full bodies, a `next_cursor`; page 2: b4 and b5 as full bodies, no `next_cursor`, `total` 5, `offset` 3 ("a cursor on a full-body listing") |
  | TC-2.6-1b | after TC-2.6-1's first page (JSON), `GET …/books?limit=3&cursor=<its next_cursor>` with `Accept: application/ld+json` | 200, b4 and b5 (one cursor serves both media types: one plan) |
  | TC-2.6-2 | the same five books; walk `limit=2&sort=-label` by cursor | every book once, in the order of the one page `limit=5&sort=-label` (full bodies) (`rp-catalogue` "a full-body walk sorted by a slot") |
  | TC-2.6-3 | a `next_cursor` of `fields=&limit=2`; `GET …/books?limit=2&cursor=<it>` | 400 `bad-query` ("a cursor of the other kind of listing") |
  | TC-2.6-4 | a `next_cursor` of `limit=2`; `GET …/books?fields=&limit=2&cursor=<it>` | 400 `bad-query` (same scenario) |
  | TC-2.6-5 | `http_list_request`: `[cursor=abc]`; `[cursor=abc, offset=2]`; `[cursor=x, cursor=y]`, each without `fields` | `cursor == "abc"`; `BadQuery` naming `offset`; `BadQuery` "given once" (the rows with `fields` stay as they are) |
  | TC-2.6-6 | `SparqlCatalogue.page`, `BODY`, the `books` fixture of `test_catalogue.py` (books 1 to 5; by `label` ascending 5, 4, 1, 2, 3), `limit=2`, each next page asked with `after=` the page before's `next_after`: (a) by IRI; (b) `sort_by` `label`, `descending`; (c) by IRI with book 2's graph hidden | (a) pages [1, 2], [3, 4], [5]; (b) pages [3, 2], [1, 4], [5]; each item its whole graph, `total` 5, `offset` 0, 2, 4, a `next_after` on the first two pages only; (c) pages [1, 3], [4, 5], `total` 4 |
  | TC-2.6-7 | the served OpenAPI document | the `cursor` parameter's description no longer limits it to a summary listing; the full page is `allOf: [PagePosition]` plus `items` (unchanged) and `PagePosition` has `next_cursor`; the golden equals the served document |
  | TC-2.6-8 | `listing.test.ts` without `fields`: five books through `pages` with `limit` 2; the fiction filter with `limit` 10; a forged cursor | pages of 2, 2 and 1, each book once ("five books in pages of two", now on the full listing); one page of 2; `ApiError` 400 with a problem |

  Not repeated here, proved below: a cursor from another filter, sort or `fields`, a made-up one
  and one after a schema change go through the same `position_after` (`test_cursor.py`,
  `test_listing_cursor.py`'s other rows); a sort by a protected slot is refused before any page
  (`protected_slots_read.feature`); a stream refuses `cursor` (`test_catalogue_stream.py`).
  The spec delta keeps the scenario names "a full-body listing has no cursor" and "a cursor on a
  full-body listing" with new bodies: `openspec validate` refuses a MODIFIED block that drops a
  scenario name. Accept: TC-2.6-0 to -8 and -1b green; `make lint check-quality`; `openspec
  validate typed-ts-client --strict`; `make check-map CHANGE=typed-ts-client` lists no scenario of
  the `rp-service-api` or `rp-catalogue` delta without a test; TC-2.6-2 is marked to
  `rp-catalogue` "a full-body walk sorted by a slot".

- [x] 2.0 Stage 2b start (lead, 2026-12-07; done ahead of B6 stage 5 on its branch's golden, read
  again at the rebase; results in design.md "Stage 2b start", DD-14, DD-15) (lead; [D-3](design.md#d-3), [D-6](design.md#d-6), [D-7](design.md#d-7),
  DD-2, DD-3): confirm B6 stage 5 is on `develop`; read the merged golden
  document's upload (`POST` on a file class), content read, content replace (`PUT {member}/content`:
  which parts its body names; B6's design routes it through the create's upload, so `document` is
  expected, D-3, DD-4), dump and restore operations and the comment and assignee bodies; amend D-3's
  `upload`/`bytesBody` and D-6 where they differ (RISK-4); for DD-3, confirm B6 mounts `PUT
  …/assignees` for a book once the review workflow is loaded assignable
  (`assignees_world.assignable_review()`), and whether B6 stage 5 gave `ToyService` a
  `tenant_restorer_roles` keyword; for DD-2, whether search is on `develop` (then
  `search.test.ts` joins 2.3); refresh the golden-driven `paths.ts` (`make typecheck-client`).
  Accept: D-3, D-6, D-7 match `develop`.

- [x] 2.3 B6's families ([D-6](design.md#d-6), DEC-9; split-the-api-kit D-7). Layer: tests.
  Files: `tests/client/run/{discussion, assignees, files, tenant-dump}.test.ts`, and
  `search.test.ts` when search is on `develop` (DD-2); `tests/integration/client/conftest.py`
  gains DD-3's test-only `rules=` (`commenter`), `workflows=` (the assignable review),
  `tenant_restorer_roles=["restorer"]` and the `restorer` caller in `RP_TOKENS` (DD-10);
  `tests/toy_service.py` only if B6 stage 5 gave it no `tenant_restorer_roles` keyword. Accept:
  table green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.3-1 | `owner` grants `other` the fixture's `commenter` (`annotate`, DD-3); `other` posts a comment on a book; `owner` reads the thread | 201 with the comment in the body; the thread holds it |
  | TC-2.3-2 | on a book, under the fixture's assignable review workflow (DD-3), set assignees with `If-Match`, read the assignments | a new `ETag`; the principal listed |
  | TC-2.3-3 | `upload` 256 bytes as `scan.pdf` with `{label, scan_of}` (`Scan` requires `label`, read at 2.3b), read the content as blob | 201; the bytes equal; `Content-Type` `application/pdf` |
  | TC-2.3-4 | delete the scan with its `ETag` | 204; a content read is `ApiError` 404 |
  | TC-2.3-5 | dump a tenant with two books as blob; restore it through `bytesBody` as `restorer` (`tenant_restorer_roles=["restorer"]`, DD-3) | 201; the new tenant lists the two books |
  | TC-2.3-6 | replace a scan's content through `upload` (with `document`, unless task 2.0 reads otherwise) with `If-Match` from the last read; then once more with the old `ETag` | 200 and a new `ETag`, the content read gives the new bytes; the stale replace is `ApiError` 409 |
  | ~~TC-2.3-7~~ | struck at task 2.0: search is not on `develop` (DD-2); it goes to the `search` change | |

  Built in two parts: 2.3a (TC-2.3-1, -2, the `restorer` caller, the three under-the-floor
  refactors: `loopback.py`, `run/toy.ts`, one subprocess helper), now; 2.3b (TC-2.3-3 to -6, the
  `tenant_restorer_roles` setting) after B6 stage 5 merges, since `ServiceSettings` has no such
  field before it. 2.3a is committed as `b7cf74885` (it changed `tests/client/run/listing.test.ts`,
  which task 2.6 then edits on top of it).

- [x] 2.4b Docs of B6's families ([D-8](design.md#d-8), DD-10). Layer: docs. Files:
  `howto/typescript-client.adoc` gains the upload (D-8) as task 2.0 read the bodies;
  `reference/typescript.adoc`'s `upload` and `bytesBody` rows follow any amendment of D-3 at task
  2.0; CHANGELOG if either changed. Edited pages move `:page-checked:`. Accept: `make check-docs`
  green; the upload snippet's calls exist in the toy's `paths.ts`.

- [x] 2.5 Stage 2b close (lead; [D-7](design.md#d-7), [D-8](design.md#d-8)): `make check-all`;
  `openspec validate typed-ts-client --strict`; `make scenario-map` and `make check-map
  CHANGE=typed-ts-client` (every ADDED scenario); the consumer trace (D-12): one
  line in the PR body for the first consumer's change to name `typed-ts-client`; PR.
  Done 2026-12-07 on `39742f786`, rebased on `develop` `3582178be`: `make check-all` green (unit
  12379, feature 460, generator 2910, client 6); `make test-containers` 448 passed. The first
  two runs failed on the module ceiling (`sparql_catalogue.py` 360 lines after 2.6), fixed by
  moving the keyset query to `keyset_query.py` with its layout row.

## Open issues (R-0012)

- [x] Q-B7-1 to Q-B7-5: answered (a) each by the developer, 2026-12-04 (`inputs/qa.md`).
- [x] The scenario sign-off (task 0.2): signed off by the developer, 2026-12-06.
- [x] Task 1.4 is large (about 14 file groups, 13 TCs). Why: one builder may stall; the stage-1
  lead may split it into the Node project and `typecheck-client` (TC-1.4-1, -2, -9, -11 to -13) and
  the lanes and conformance (the rest), one after the other (handover.md). Split as 1.4a and 1.4b
  (DD-7), stage 1.
- [x] `Page` differs between its component and `rp_service.ts` (D-5): align the generator so the
  known-difference list is empty. Why: the list is the one place the two renderings disagree.
  Taken into stage 1 as task 1.4d (DD-9, group A); tick with 1.4d.
- [ ] Readable call names (operation ids set by the router): only if a consumer asks. Why:
  path-based calls need none (DEC-1).
- [ ] React hooks over this client (openapi-react-query): B11's decision (DEC-6).
- [ ] A `rp-openapi` mode that also runs openapi-typescript: only if the two-command pipeline proves
  a burden. Why: it would put Node inside a Python command.
- [x] Task 2.6: an `rp-catalogue` delta (MODIFIED "A cursor walks a listing without repeating or
  skipping": a full listing pages by cursor too). Why: its text said a full-body listing keeps
  `limit` and `offset` paging only (RISK-13). Carried by this change (lead, D1 (a), 2026-12-07).
- [x] 2.3b: once B6 stage 5 is on the branch, the fixture sets
  `toy.kit.settings.tenant_restorer_roles = ["restorer"]` (B6's own tests do so) before
  `files.test.ts` and `tenant-dump.test.ts`. Why: `ServiceSettings` forbids the unknown field
  until stage 5 adds it. Done in `loopback.py` `client_toy` (task 2.3b).
- [ ] The generated TypeScript imports its sibling modules without a suffix (`./rp_service`), so a
  consumer on `moduleResolution` `NodeNext` cannot compile it (TS2835); the how-to names
  `Bundler`. Why: a NodeNext project is common; writing `./rp_service.js` in the generator is a
  follow-up outside B7.
- [ ] `sparql_catalogue._counted_roots` still reads its count with a bare `next(...)`. Why: the
  fix pass of R2b-2 named the two failures in its scope (`StoreUnavailable`); this third one
  raises an opaque `RuntimeError` inside a coroutine if a store answers no count row. Follow-up.
- [ ] After task 2.6: `Catalogue.construct`, `listing_query`, `items_of`, `total_of` and
  `Session.page` have no library caller. Why: dead paths to remove or keep as public API; a
  follow-up outside B7, not this change.

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 0.3 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.4c · [x] 1.4d · [x] 1.5 · [x] 1.6 · 2a: [x] 2.0a · [x] 2.1 · [x] 2.2 · [x] 2.4a · [x] 2.5a · 2b: [x] 2.0 · [x] 2.3 · [x] 2.6 · [x] 2.4b · [x] 2.5

## Verification

Each stage: its TC tables green, `make check-all` (with `typecheck-client` in stage 1 and
`test-client` in stage 2) green once before the PR; `openspec validate typed-ts-client --strict`;
the clarity gate in evidence/clarity-gate.md.
