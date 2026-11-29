EPIC: test-queue-core-slots (proposal.md). Decisions: proposal DEC-1 to DEC-9; design.md PD-1 to PD-8.

> Derives from: EPIC `test-queue-core-slots`. PD-n are in `design.md#decisions`, TC-n in
> `design.md#test-cases`, RISK-n in `design.md#risks--trade-offs`.

Every code task: the failing test named first, in its tier; task gate `make test-changed
check-quality`, run in the background and waited for through its notice; commit body
`Refs: test-queue-core-slots <task> <PD>`. Builders never commit; the lead does. One stage, one PR
(MEDIUM). 1.1 first; then 1.2 and 1.4 in parallel (separate files); 1.3 after 1.2; 1.5 after all.
No task edits an `rp-manifest.json` input, so no `make generate`. A builder testing the queue sets
`TEST_QUEUE` to a temporary path, never the machine's queue.

## 1. Stage 1: core slots and the reaper

- [ ] 1.1 Characterise (TC-0), unit, `tests/unit/testkit/test_run_queue.py`: add the TC-0 cases
  that do not exist yet (alone, `@workers` equals `workers(cpus, MemAvailable, per_worker_mb)`);
  they pass on today's code; after 1.2 only the alone count changes, 17 → 15 on 20 cores (DEC-3,
  rewritten in 1.2), the rest unchanged. Accept: TC-0 green on `develop`'s `run_queue.py`.
- [ ] 1.2 Slots, gate, folder lock, old lock, demand (PD-1 to PD-6; DEC-1 to DEC-5, DEC-7, DEC-9),
  unit, `rdf_persistence/testkit/run_queue.py`: TC-1 to TC-6 first, failing, TC-2 and TC-2a
  included (a wide run leaves two slots free; a narrow run starts beside a wide one); rewrite the
  four tests `design.md#test-cases` names. Add `slot_count`, `RESERVED_SLOTS`, `Demand`, `admit` (pure), the PD-2 steps in
  `_take_the_queue`, an injected `sleep` seam in `main`; keep `workers`, `mem_available_mb`,
  `lock_path`, `--workers` and `TEST_QUEUE=off` as they are. The module stays stdlib-only
  (`test_test_control_imports.py`). Accept: TC-0 to TC-6 green; `__all__` unchanged.
- [ ] 1.3 Makefile knobs (PD-8, DEC-3), unit, `tests/unit/tooling/test_lanes.py`: TC-9 first,
  failing; then the three exports. Accept: TC-9 and the existing `QUEUED_LANES` tests green.
- [ ] 1.4 Stack name and reaper (PD-7, DEC-6), unit,
  `rdf_persistence/testkit/containers/reaper.py` and `fixtures.py:92-96`: TC-7, TC-8 first,
  failing; then `stack_name`, `parse`, `dead`, `reap`, and the call in `_compose_project`.
  Accept: TC-7, TC-8 green; the lead's `make test-containers` (full gates) passes and leaves no
  `rp-test-*` stack behind.
- [ ] 1.5 Docs (DEC-1 to DEC-9), `docs/modules/ROOT/pages/develop/testing.adoc#test-control`
  (the first two bullets: slots, gate, folder lock, the knobs, old versions, the reaper),
  `docs/modules/ROOT/pages/user-manual/test.adoc#test-control` (the `run_queue` bullet and
  `TEST_QUEUE_SLOTS`/`TEST_QUEUE_MB` for a consumer's serial lane), and `AGENTS.md` ("the heavy
  lanes queue behind one lock" → "share the machine's core slots"). Gate: `make check-docs`.
- [ ] 1.6 Acceptance (TC-10, `@manual`, the lead, after merge): on this machine, start
  `make test-containers` in one worktree, then `make test-fast` in another; record in
  `evidence/acceptance.md` that the second starts within 10 s with `S − 4` workers (13 on 20
  cores), that a `make test-containers` started beside a lone `make test-fast` starts at once, and that
  `docker ps` shows no `rp-test-*` stack of a dead PID after the next container run.

## 2. Follow-up outside this repository (named, not planned)

- [ ] 2.1 MWBv2 change `mwb2-test-queue-slots` (DEC-8): after the release carrying this change,
  the lead opens an issue on MWBv2 naming this change id; MWBv2 pins it, replaces `tests.queue`
  by `rdf_persistence.testkit.run_queue` (`Makefile:106-117`) and deletes `tests/queue.py`.
