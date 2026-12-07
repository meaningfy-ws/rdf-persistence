# Hand-over: react-layer, stage 1 (to finish), then stage 2

## Resume stage 1 first (delete this section in the stage's last commit)

Stage 1 is built, reviewed, fixed and checked on `feat/react-layer-1`
(`.worktrees/react-layer-1`), rebased onto `develop` `031cae35b` (B6 stage 4, #936) and
regenerated (`95f2a6c4d`). Nothing is pushed. The helper worktrees and branches are removed.
Rebase notes: `declined_routes` (B6) and `publish_behaviour` (ours) now sit side by side in
`build_router`, `install_service`, `ToyService` and the API faces; `service.py` (298 lines) lost
its ceiling; the changelog lines are under `[Unreleased]` (0.38.0). The second session closed with
the second gate red. Still to do, in order:

1. **The gate is red: fixer brief first.** The second `make check-all` passed quality, types,
   architecture, docs, examples, unit (12230 passed, the strict xfail) and feature (452 passed);
   `test-generator` then failed (58 failed, 1135 errors) and `test-client` did not run (logs:
   `temp/check-all-2.log`, `temp/check-all-2b.log`). Cause: `/tmp` full (ENOSPC). Stage 1 put
   `make typecheck-web` in `check-types`, which installs the toy's `web/node_modules` (150 MB),
   and the generator fixtures copy the whole toy for every test: `toy_copy` and `generated_toy`
   in `tests/generator/unit/conftest.py` and the "bootstrapped" fixture. Fix: ignore
   `node_modules` in every copy of the toy (find each `copytree(TOY` and the bootstrapped one),
   one fixer, its test file red then green. This is a stage-1 regression: every local
   `check-all` hits it.
2. **Finish the second gate:** after the fix, `make test-generator test-client` once, in the
   background, with a two-hour timeout (a full `make check-all` outlasts the one-hour default; the
   lanes before passed on `95f2a6c4d` and the fix touches only test fixtures). No
   `make test-containers`: no adapter changed.
3. **GitNexus:** ask the coordinator for the reindex slot, then `make reindex-graph`, then
   `detect_changes`. Query with the worktree's path as the repo. A HIGH or CRITICAL result goes to
   the owner with the PR text.
4. **Tick 1.5** in tasks.md (task list and roadmap). Replace this section with the gate,
   GitNexus and checker lines under "Done".
5. **PR text to the owner:** Why, What, how tested (the local `check-all` result, P-0021),
   `Results`, Trace `Refs: react-layer stage 1`. The result lines are:
   - `result: lens=L1 critical=0 warning=1 suggestion=2`
   - `result: lens=L2 critical=0 warning=2 suggestion=4`
   - `result: lens=L3 critical=0 warning=0 suggestion=2`
   - `result: lens=L4 critical=0 warning=2 suggestion=8`
   - `result: lens=L5 critical=0 warning=2 suggestion=4`
   - `accepted=3` (F1 to F3, DD-4)
   - `result: check stage=1 met=2 unmet=1 partly=2`, all closed since (DD-4)

   The owner's standing consent covers the merge of a finished, gated stage (P-0061, P-0058):
   push, open, `gh pr merge <n> --merge --admin --delete-branch`. Send the PR number to the
   coordinator.

## Done in stage 1

Tasks 0.2 and 1.0 to 1.4. 1.5 is the gate above.

- **Review:** five single lenses (risk recorded). None rated a finding Critical. The lead raised
  three (F1 to F3, DD-4), and a fixer fixed them. The first full gate then failed five repository
  checks, cleared in `d699e8bd9`. The checker's gaps (scenario markers, TC-1.1-2, a page date)
  were fixed with the developer's consent. Every other finding is under the floor in DD-4.
- **Tester:** after 1.2, for the HIGH `_toml_entries` (DD-3):
  `tests/generator/unit/test_react_layer_config_adversarial.py`, with one strict xfail for the
  `--check` stray-file gap (an open issue in tasks.md).
- **Decisions:**
  - DD-1: stage 3 no longer waits for B8; S7 is owed to B8.
  - DD-2: the drift at stage start.
  - DD-3: the tester.
  - DD-4: the review, the gate and check fixes, and the floor.

## Open, for stage 2

- **Starts when B7 stage 2b and B6 stage 5 are on `develop`.** Task 2.0 also names B5. Branch
  `feat/react-layer-2` from `develop`.
- **Task 2.0:** read the toy's listing item `id`, the `workflow_status` key and value form, the
  comment and transition bodies, and `Held-Roles` for an assignee. Fold the drift into D-4 to D-9.
- **Owed to stage 2 (DD-4):**
  - Split `shapes.ts` `readField` when a task touches the reader.
  - Compile `sh:pattern` inside a `try`, and wrap an n3 parse error in `ShapeError`.
  - Pin TC-1.4-1's order to a concrete key sequence, and test the `rp:references` fallback.
- **Owed to task 3.7 (docs):** `react-layer` and the reserved `rp_react` in `generation.adoc`,
  `howto/generate.adoc` and `reference/typescript.adoc`.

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
- **Templates:** `rdf_persistence_generation/templates/typescript/rp_react/` holds hand-written
  sources, and `test_model_guard.py` exempts that folder only.
- **Module ceilings:** `test_module_size.py` carries stage 1's raises, commented "react-layer
  stage 1". `typescript.py` grew by 30 lines.
- **What the narrow runs miss:** builders' narrow runs miss the repository-wide checks (module
  size, shape snapshot, model guard, packaging, pyramids). Name them in a builder's brief when it
  adds a module, a model class, a `.ts` file or a test that imports the generator.
