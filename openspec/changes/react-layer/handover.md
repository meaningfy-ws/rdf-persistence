# Hand-over: react-layer, stage 2

Stage 1 is done (below). Stage 2 waits for nothing: B7 stage 2b and B6 stage 5 are on `develop`.
Branch `feat/react-layer-2` from `develop` once stage 1's PR is merged, in
`.worktrees/react-layer-2`.

## Start stage 2

1. Ask the coordinator for the reindex slot; `make reindex-graph`; GitNexus `impact` with the
   worktree's path as the repo; release the slot.
2. **Task 2.0:** read the toy's listing item `id` (B7 2b's cursor paging), the `workflow_status`
   key and value form, the comment and transition bodies, and `Held-Roles` for an assignee. Fold
   the drift into D-4 to D-9. Task 2.0 also names B5: check what it needs from it.
3. Then 2.1 to 2.7, one task at a time (each edits a template, RISK-3), as `tasks.md` says.

## Owed to stage 2 (DD-4)

- Split `shapes.ts` `readField` when a task touches the reader.
- Compile `sh:pattern` inside a `try`, and wrap an n3 parse error in `ShapeError`.
- Pin TC-1.4-1's order to a concrete key sequence, and test the `rp:references` fallback.

## Owed to task 3.7 (docs)

`react-layer` and the reserved `rp_react` in `generation.adoc`, `howto/generate.adoc` and
`reference/typescript.adoc`.

## Done in stage 1

Tasks 0.2 and 1.0 to 1.5.

- **Review:** five single lenses (risk recorded). None rated a finding Critical. The lead raised
  three (F1 to F3, DD-4), and a fixer fixed them. The first full gate then failed five repository
  checks, cleared in `d699e8bd9`. The checker's gaps (scenario markers, TC-1.1-2, a page date)
  were fixed with the developer's consent. Every other finding is under the floor in DD-4.
- **Tester:** after 1.2, for the HIGH `_toml_entries` (DD-3):
  `tests/generator/unit/test_react_layer_config_adversarial.py`, with one strict xfail for the
  `--check` stray-file gap (an open issue in tasks.md).
- **Rebase:** onto `develop` 2c28efdee (0.39.0 and the B7 archive). The conflicting manifests and
  shapes files were removed and regenerated (P-0003). `_toml_entries` keeps #942's
  `_refuse_shared_package` beside `_refuse_react_owner`. The changelog lines are under
  `[Unreleased]`.
- **Gate:** `make check-all` on the rebased tip ran green for quality, the scenario map and the
  examples; four fixes cleared what the rebase and the stage had broken:
  - `45132a9ac`: the toy's `node_modules` kept out of every test copy (the `/tmp` ENOSPC).
  - `8e897185c`, `d14856e4b`: three develop tests that rewrite the toy's generator entries follow
    the `react-layer` key, as `ef458b01b` did for the client key.
  - `25022deca`: Vitest runs from the web project, so it no longer collects B7 2b's
    `tests/client/run/` tests; `shapes.test.ts` runs under the `node` environment.
  The failed lanes were rerun on `d14856e4b`: typed client 8 passed; quality passed; generator
  2949 passed, 2 xfailed; feature 460 passed; unit 12416 passed, 1 skipped, 1 xfailed, coverage
  96.57%. No `make test-containers`: no adapter changed.
- **GitNexus:** `detect_changes` against `develop`: risk CRITICAL, 199 symbols, 26 processes, all
  on the stage's planned surface (`_toml_entries`, `build_router`, `install_openapi`,
  `add_form_hints`, `code_files`). Sent to the owner with the PR text.
- **Decisions:**
  - DD-1: stage 3 no longer waits for B8; S7 is owed to B8.
  - DD-2: the drift at stage start.
  - DD-3: the tester.
  - DD-4: the review, the gate and check fixes, and the floor.

## How things work here now

- **GitNexus:** query a fresh index with the worktree's path as the repo
  (`/home/lps/work/workspace-charm/rdf-persistence/.worktrees/react-layer-N`). The name
  `rdf-persistence` still points at the old index.
- **Generator bootstrap:** a builder that adds a key to `rp_generation.yaml` meets a stale
  generated model until `make generate` runs in its worktree. Run that first.
- **Pins:**
  - `typescript.py` `REACT_LAYER_PINS` heads every `rp_react/` file.
  - `tests/generator/unit/test_react_pins.py` ties the pins to the web project's lock.
  - The shared tools stay equal across the two locks: openapi-fetch 0.17.0,
    openapi-typescript 7.13.0, typescript 5.9.3.
  - The web project uses react-dom 19.3.1, react-router 8.5.3, vite 8.4.1, vitest 5.1.2,
    jsdom 31.0.1, @testing-library/react 16.3.3, axe-core 4.14.1.
- **Make targets:** `make web-deps`, `make typecheck-web` (in `check-types`) and
  `make react-copy` (templates to the toy's `rp_react/` without a full generate).
- **Component tests:** `tests/integration/client/test_react_layer.py` runs Vitest from the web
  project, whose `vite.config.ts` collects `src/layer-tests/**` under `jsdom`. A test that reads
  files with `new URL(..., import.meta.url)` needs `// @vitest-environment node`.
- **Templates:** `rdf_persistence_generation/templates/typescript/rp_react/` holds hand-written
  sources, and `test_model_guard.py` exempts that folder only.
- **Module ceilings:** `test_module_size.py` carries stage 1's raises, commented "react-layer
  stage 1". `typescript.py` grew by 30 lines.
- **What the narrow runs miss:** builders' narrow runs miss the repository-wide checks (module
  size, shape snapshot, model guard, packaging, pyramids) and develop's tests that rewrite the
  toy's generator entries. Name them in a builder's brief when it adds a module, a model class, a
  `.ts` file, a toy key or a test that imports the generator.
- **Running lanes by hand:** never export `MAXFAIL`; only `check-all` sets it, and
  `test_lanes.py` fails when a lane run alone inherits it.
