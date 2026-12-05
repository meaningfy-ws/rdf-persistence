# Hand-over: robustness-at-run-time, after stage 1

## Done

Stage 1 "measured, and the loop keeps serving" (tasks 0.3, 1.1 to 1.7), one PR from
`feat/robustness-at-run-time-1`, on develop `74252a6f7`:

- **1.1:** the write-cost measurement.
- **1.2:** connection retries in every HTTP client.
- **1.3:** the NDJSON escape.
- **1.4 and 1.5:** dump and restore off the event loop. BREAKING: `Tenancy.restore` takes async
  blobs.
- **1.6:** the docs.
- **The review fixes** R-3 to R-5.
- **The module split** DD-7: `tenancy/services/tenant_archive.py`.

Every figure in `evidence/measurements.md` is within its DEC-4 rule, so no follow-up change is
due.

## Decided since the PLAN

DD-1 to DD-7 and the stage-1 review findings R-1 to R-10 (design.md, Delivery decisions):

- **DD-1:** built before module-size-and-layers stage 3, then rebased; the schema is now
  `rp_core_adapters.yaml`.
- **DD-2:** `ALL_PROXY` is read through `getproxies`.
- **DD-3:** the cancellation shield holds for anyio scope cancellation only.
- **DD-4:** the 1,000-chapter measurement runs once.
- **DD-5:** the relay plumbing is still dropped after the migration.
- **DD-6:** the stage review was one L2+L3 pass (P-0005).
- **DD-7:** the split of `tenant_dump.py`, and `tenancy.py`'s ceiling +23 (developer).
- **R-3, R-4, R-5:** raised to Critical and fixed.

## Open

- **Stage 2** ("fewer round trips per write") waits for B5 stage 2 and B6 stage 3. Its task 2.0
  re-reads `aggregates.py` and `transaction_routes.py` as delivered (RISK-4).
- **Stage 3** ("the test-control distribution") has no dependency and can start now, in its own
  worktree `feat/robustness-at-run-time-3`.
  - The release side (`release-please-config.json`, `test-control/pyproject.toml`) needs the
    developer's yes before merging.
  - RISK-10: it conflicts with any open change to `Makefile` or `tests/unit/tooling/test_lanes.py`.
- **`tasks.md` Open issues** carries:
  - the review findings under the floor (R-1, R-2, R-6 to R-10)
  - the `tenancy.py` split, after B4
  - the 1,000-chapter cost, to be measured against Fuseki first
  - telling B6's lead that the dump half of its RISK-11 is closed
  - telling the consumer about the test-control distribution once stage 3 ships
- **The full review** (L1, L2, L3 apart; L4 and L5 together) runs once, at the end of the EPIC
  (P-0005).

## Notes for the next session

- **Re-indexing:** `make reindex` took 11 min. Ask the coordinator session (`rdf-persistence-6c`)
  for the slot first; it also handles merges and worktree removal.
- **`.worktrees/robustness-1-retry`** is spent: its commit is in the stage branch. It can be
  removed after this PR merges (ask 6c, with the developer's yes).
- **A rebase that conflicts on generated files:** delete the conflicted `rp-manifest.json`,
  run `make generate`, then `make docs-reference` for the reference partials (P-0003). The
  settings table is a partial now; edit the LinkML description, not the page.
- **Two containers tests can fail under machine load** and pass when run alone:
  `test_activity_cost` (its 120 s timeout) and `test_zitadel.py::…all_known_states` (the shared
  live Zitadel's data).
- **Running tests:** `uv run pytest` on more than about 300 tests is stopped by the wide-run
  guard. Run files one at a time.
