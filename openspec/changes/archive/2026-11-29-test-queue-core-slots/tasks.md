EPIC: test-queue-core-slots (proposal.md). Decisions: proposal DEC-1 to DEC-9; design.md PD-1 to PD-9.

> Derives from: EPIC `test-queue-core-slots`. PD-n are in `design.md#decisions`, TC-n in
> `design.md#test-cases`, RISK-n in `design.md#risks--trade-offs`.

Every code task: the failing test named first, in its tier; task gate `make test-changed
check-quality`, run in the background and waited for through its notice; commit body
`Refs: test-queue-core-slots <task> <PD>`. Builders never commit; the lead does. One stage, one PR
(MEDIUM). 1.1 first; then 1.2 and 1.4 in parallel (separate files); 1.3 after 1.2; 1.5 after all.
No task edits an `rp-manifest.json` input, so no `make generate`. A builder testing the queue sets
`TEST_QUEUE` to a temporary path, never the machine's queue.

## 1. Stage 1: core slots and the reaper

- [x] 1.1 Characterise (TC-0), unit, `tests/unit/testkit/test_run_queue.py`: add the TC-0 cases
  that do not exist yet (alone, `@workers` equals `workers(cpus, MemAvailable, per_worker_mb)`);
  they pass on today's code; after 1.2 only the alone count changes, `S` → `S − 2` (DEC-3,
  rewritten in 1.2), the rest unchanged. Accept: TC-0 green on `develop`'s `run_queue.py`.
- [x] 1.2 Slots, gate, folder lock, old lock, demand (PD-1 to PD-6, PD-9; DEC-1 to DEC-5, DEC-7,
  DEC-9), unit, `rdf_persistence/testkit/run_queue.py`: TC-1 to TC-6 first, failing, TC-2, TC-2a
  and TC-2b included (a wide run leaves two slots free; a narrow run starts beside a running or a
  waiting wide run; `max(1, …)` when admitted alone; no grandchild holds a slot); every
  child-process case sets `TEST_QUEUE_CORES=20` and states its figures in `S`; rewrite the four
  tests `design.md#test-cases` names. Add `slot_count`, `RESERVED_SLOTS`, `Demand`, `admit`
  (pure), the `TEST_QUEUE_CORES` seam read in `main`, PD-2 and PD-4 in `_take_the_queue`
  (refused: release the gate and every slot, then `sleep`), `O_CLOEXEC` on every queue file, an
  injected `sleep` seam; keep `workers`, `mem_available_mb`, `lock_path`, `--workers` and
  `TEST_QUEUE=off`. Stdlib only (`test_test_control_imports.py`). Accept: TC-0 to TC-6 green;
  `__all__` unchanged.
- [x] 1.3 Makefile knobs (PD-8, DEC-3), unit, `tests/unit/tooling/test_lanes.py`: TC-9 first,
  failing; then the three exports. Accept: TC-9 and the existing `QUEUED_LANES` tests green.
- [x] 1.4 Stack name and reaper (PD-7, DEC-6), unit,
  `rdf_persistence/testkit/reaper.py` (D-4; planned under `containers/`) and `fixtures.py:92-96`: TC-7, TC-8 first,
  failing; then `stack_name` (boot id and PID-namespace inode, PD-7), `parse`, `dead`, `reap`
  (`timeout=30` on every call; docker absent, a timeout or a failure warns and skips), and the
  call in `_compose_project`. Assumption to verify here, by hand on a throwaway project, recorded
  in `evidence/acceptance.md`: whether `docker compose -p <name> down -v` without the compose file
  removes named volumes; PD-7's removal by label covers either answer. Accept: TC-7, TC-8 green;
  the lead's `make test-containers` (full gates) passes and leaves no `rp-test-*` stack behind.
- [x] 1.5 Docs (DEC-1 to DEC-9), `docs/modules/ROOT/pages/develop/testing.adoc#test-control`
  (the first two bullets: slots, gate, folder lock, the knobs, old versions, the reaper),
  `docs/modules/ROOT/pages/user-manual/test.adoc#test-control` (the `run_queue` bullet and
  `TEST_QUEUE_SLOTS`/`TEST_QUEUE_MB` for a consumer's serial lane), and `AGENTS.md` ("the heavy
  lanes queue behind one lock" → "share the machine's core slots"). Gate: `make check-docs`.
- [x] 1.7 Container lane on workers (D-7), `Makefile`, `tests/unit/tooling/test_lanes.py`, the
  container tests that fail under workers: the lane test first, failing; then `-n
  $(CONTAINERS_N)` (default 4; then 2 by D-11, a 2-to-6 range by D-12), `--dist loadgroup`, slots and MB from `CONTAINERS_N`; run the
  lane until green, grouping (never skipping) what needs a stack to itself; docs line in
  `develop/testing.adoc` and the durations table. Accept: `make test-containers` green with 4
  workers, wall time recorded, no `rp-test-*` stack left.
- [x] 1.6 Acceptance (TC-10, the lead, after merge): run the three scenarios of
  `features/test_queue_core_slots.feature` (`@manual`) on this machine and record each outcome
  in `evidence/acceptance.md`. First D-1's reset: once no old-version run is live, remove
  `~/.cache/meaningfy/pytest.lock` and every old-style `rp-test-<8 hex>` stack by hand.

## 2. Follow-up outside this repository (named, not planned)

- [x] 2.1 MWBv2 change `mwb2-test-queue-slots` (DEC-8): after the release carrying this change,
  the lead opens an issue on MWBv2 naming this change id; MWBv2 pins it, replaces `tests.queue`
  by `rdf_persistence.testkit.run_queue` (`Makefile:106-117`) and deletes `tests/queue.py`.
