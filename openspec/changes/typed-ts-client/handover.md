# Hand-over: typed-ts-client, ready for stage 1

## State (2026-12-06, `develop` at `0c742fcb0`)

- **Ready.** EPIC and PLAN gated (run 3, 8.83, accepted under R-0005); the developer signed off
  the 15 scenarios of `specs/` (task 0.2); the re-check against everything merged since
  2026-12-04 is folded in as [DD-1 to DD-4](design.md#delivery-decisions).
- **No merge to wait for** (DD-1, owner 2026-12-06): B10 and B3 are merged; stage 1 no longer
  waits for B6 stage 3. Stage 2 waits for B6 stage 5.
- **In flight beside it:** B6 (`split-the-api-kit`, stage 1 on `refactor/split-the-api-kit-1`) and
  search (B13, stage 1 on `feat/search-1`). Either may merge while stage 1 is open (RISK-10).

## Start of stage 1 (task 0.3), in order

1. Worktree off `develop`: `.worktrees/typed-ts-client-1`, branch `feat/typed-ts-client-1`.
2. `git log --oneline 0c742fcb0..develop`: for each merge of B6 or search, read only what it
   touched among the files below, and the golden's diff
   (`git diff 0c742fcb0..develop -- tests/fixtures/library/golden/openapi/openapi.json`).
3. Re-read by symbol (Serena, the worktree activated as its own project) and fold line drift into
   D-2 and the TC tables:
   - `rdf_persistence_generation/config.py`: `_refuse_toolkit_owner` (def `:145`, call `:207`),
     `_toml_entries` (`:189`);
   - `rdf_persistence_generation/steps.py`: `_write_typescript` (`:267`);
   - `rdf_persistence_generation/extensions/typescript.py`: `SERVICE_MODULE` (`:63`),
     `reserved_modules` (`:337`), `_clashes` and the reserved-name message (`:372`);
   - `rdf_persistence_generation/model/rp_generation.yaml`: `toolkit_typescript` (`:1162-1171`),
     the target class's slots (`:32`).
4. Ask the coordinator ("Session coordinator for parallel epics") for the reindex slot; `make
   reindex`; GitNexus `impact` on `_write_typescript` and `_toml_entries` (repo `rdf-persistence`).
   HIGH or CRITICAL goes to the developer before any brief.
5. Read `docs/modules/ROOT/pages/develop/agents.adoc` (the brief checklist, the guards, the review
   set for MEDIUM); load the rules (`rulebook load --activity coding`) and paste `load --brief`
   into each brief.
6. Tick 0.3, brief wave A (1.1) and wave B (1.3) together.

## Files to re-read before briefing

`proposal.md` (DEC-1 to DEC-10, Dependencies), `design.md` (D-2, D-3, D-4, D-5, D-7, DD-1 to
DD-4, the error matrix), `tasks.md` (preamble, "Tests moved or rewritten", 1.1 to 1.6),
`specs/rp-generation/spec.md`, `specs/rp-typescript-client/spec.md` (the scenarios stage 1 marks:
"the toy's client compiles", "misuse does not compile", "an offset-paged listing does not compile
in `pages`", "the toy's types agree", the two `rp-openapi` scenarios, the three generator
scenarios), `inputs/recheck.md` (the spikes behind D-3 and D-7).

## When B6 stage 3 (or search) merges on `develop`

Stage 1 does not wait for it, but the day it merges, whether stage 1 is open or not:

- **The golden** (`tests/fixtures/library/golden/openapi/openapi.json`): count paths, operations
  and schemas (74 / 123 / 117 at `0c742fcb0`); B6 stage 3 should change two descriptions only (its
  task 3.5). Search, if it merged first (B6 DD-1), adds the search route and `SearchPage`.
- **`SearchPage`** in the golden: then TC-1.4-11 types its misuse line from `paths` instead of a
  hand-written page type (DD-2).
- **The conformance count** (TC-1.4-3): new shared names move the 85-of-86 figure; `Page` must
  still be the only known difference. A new difference is a decision for the developer, never a new
  `KNOWN_DIFFERENCES` entry (design § Anti-patterns).
- **The route and OpenAPI modules** (`tenant_openapi.py`, `aggregate_openapi.py`,
  `route_assembly.py`): stage 1 edits none; if the stage's branch touches one, stop and ask.
- **If stage 1 is open:** rebase, `make generate`, `make typecheck-client` once (RISK-10); the PR
  states the count at its merge base (task 1.6).

## Stage 1 briefs, in outline

Every brief pastes the guards of AGENTS.md word for word, names its TC table as "done", and
reports in the fixed shape. Builders never commit.

| Task | Wave | Builder works in | Brief outline |
|---|---|---|---|
| 1.1 The key and its refusals ([D-2](design.md#d-2)) | A | its own worktree (generator input: `make generate` there after each edit) | slot `typescript_client` after `toolkit_typescript`, no `cli_flag`; `_refuse_client_owner` called right after `_refuse_toolkit_owner`, three `ConfigError` messages verbatim from D-2's table; tests in `tests/generator/unit/test_generate_config.py`; TC-1.1-2 red first; the toy's config unchanged |
| 1.2 The module ([D-2](design.md#d-2), [D-3](design.md#d-3)) | A, after 1.1 | its own worktree (generator input) | template `rp_client.ts.jinja`, static but for the header; exactly the ten exports of D-3, `pages` with `next_offset?: never` (DD-2); `CLIENT_MODULE` reserved, `OPENAPI_FETCH_PIN`; `_write_typescript` adds the file only for a target with the key; `index.ts` untouched; new `tests/generator/unit/test_typescript_client_module.py`; the toy not switched on yet |
| 1.3 `rp-openapi` ([D-4](design.md#d-4)) | B, beside A | the stage worktree (no generator input) | `rdf_persistence/api/entrypoints/openapi_dump.py` `main(argv)`, the script in `pyproject.toml` (the lead runs `uv sync` after), exit codes 0 / 1 / 2 and the stderr lines of D-4; a tiny FastAPI module in `tmp_path`; `make check-architecture` green |
| 1.4 The toy's client and the type lane ([D-5](design.md#d-5), [D-7](design.md#d-7)) | C, after 1.2 | the stage worktree; the lead runs `make generate` for the toy's key | the open issue in tasks.md lets the lead split it: **1.4a** the Node project (`tests/client/` `package.json`, lock, `tsconfig.json` as D-7), `.gitignore`, `client-deps` and `typecheck-client` in the Makefile, `misuse.ts` (TC-1.4-1, -2, -9, -11 to -13; TC-1.4-1 first, the module layout's proof, D-7's fallback if it fails on resolution); **1.4b** the lanes and conformance: `test-client` recipe, `LANES` and the `QUEUED_LANES` literal (`test_lanes.py:558`), the `integration/client/` marker row, `test-containers` deselect, `TOY_TS` filter, the two narrowed tests, `test_each_component_is_the_linkml_type_of_its_name`, `test_client_pin.py`, `testing.adoc` (move `:page-checked:`) (TC-1.4-3 to -8, -10); `@pytest.mark.spec` on each new pytest test |
| 1.5 CI ([D-7](design.md#d-7)) | D, after 1.4 | the stage worktree | job `client` in `ci.yaml` (Node 20, npm cache on the lock, `make test-client`); its test reads `_workflow("ci.yaml")`, not `_ci_job` (which reads `nightly.yaml`); TC-1.5-1 red first |
| 1.6 Stage close | lead | | rebase; `make generate` and `make typecheck-client` if B6 or search merged; `make check-all` once; `make scenario-map`, `make check-map CHANGE=typed-ts-client`; `openspec validate typed-ts-client --strict`; CHANGELOG; review set for MEDIUM; PR |

## Open

- Task 1.4's size (tasks.md, Open issues): split as above unless the lead sees a reason not to.
- `Page`'s known difference (D-5) and the other open issues in tasks.md stand.
