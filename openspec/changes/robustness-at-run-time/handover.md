# Hand-over: robustness-at-run-time, after stage 3

## Done

- Stage 1 "measured, and the loop keeps serving" (tasks 0.3, 1.1 to 1.7), PR #831.
- Stage 3 "the test-control distribution" (tasks 3.0 to 3.4), one PR from
  `feat/robustness-at-run-time-3`, merged after this note:
  - `rdf-persistence-test-control`, a uv workspace member in `test-control/`, takes `run_queue`,
    `selection_data`, `changed_tests` and `wide_run`; public names unchanged.
  - The old `rdf_persistence.testkit.<m>` paths are `FutureWarning` shims for one release.
  - release-please bumps both in lockstep; the release workflow builds, checks and uploads both
    wheels.
  - Docs: `howto/test.adoc`, `develop/testing.adoc`, `reference/upgrade-notes.adoc`,
    `questions.adoc`.

## Decided since the PLAN

DD-1 to DD-11; stage 1 findings R-1 to R-10; stage 3 findings R-11 to R-17 (design.md, Delivery
decisions and the two review-findings sections).

## Open

- **Stage 2** ("fewer round trips per write") still waits for B5 stage 2 and B6 stage 3. Its task
  2.0 re-reads `aggregates.py` and `transaction_routes.py` as delivered (RISK-4).
- **`tasks.md` Open issues** carries the todos, among them:
  - stage 1's and stage 3's findings under the floor
  - the `tenancy.py` split after B4
  - the 1,000-chapter cost, measured against Fuseki first
  - telling B6's lead that the dump half of its RISK-11 is closed
  - deleting the shims in the next minor release
  - telling the consumer to add `rdf-persistence-test-control` when it upgrades (RISK-8)
- **For split-the-themes stage 1 (the testkit):** the four tool modules now live in
  `test-control/rdf_persistence_test_control/`. Their names are unchanged.
  `rdf_persistence/testkit/` keeps four shims and their helper `_moved.py` until the next minor
  release. Those shims, `TOOL_MODULES["rdf_persistence"]` in `public_imports.py` and the four
  `ignore_imports` of `.importlinter`'s `library-never-imports-the-test-control` go together.
  The module-size guard and the model guard scan the new package (DD-8).
- **The full review** (L1, L2, L3 apart; L4 and L5 together) runs once, at the end of the EPIC
  (P-0005).

## Next

Stage 2, task 2.0, once B5 stage 2 and B6 stage 3 have merged. Read first: `tasks.md` § 2,
`design.md` D-4, D-5, RISK-4 and RISK-6.

Notes for that session:

- **Re-indexing:** `make reindex` takes about 11 min. Ask the coordinator session for the slot
  first.
- **Workspace:** the root is now a uv workspace. `make install` (`uv sync --all-extras`) installs
  the member. A bare `uv sync` drops the extras. `examples/toy-library/uv.lock` must be relocked
  when the root's dependency groups change, or `check-example` fails.
- **A rebase that conflicts on generated files:** take develop's `rp-manifest.json`, then run
  `make generate` and `make docs-reference` (P-0003).
- **Running tests:** `uv run pytest` on more than about 300 tests is stopped by the wide-run guard.
  Run files one at a time.

## Prompt

Act as the team lead. Deliver stage 2 "fewer round trips per write" of
openspec/changes/robustness-at-run-time from handover.md, once B5 stage 2 and B6 stage 3 have
merged; start with task 2.0.
