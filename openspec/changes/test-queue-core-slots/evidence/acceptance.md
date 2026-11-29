# Acceptance: test-queue-core-slots

## Task 1.4 assumption (the lead, 2026-11-29)

Does `docker compose -p <name> down -v --remove-orphans`, run without the compose file, remove a
project's named volumes? **Yes.** A throwaway project (`rpdowncheck`: one busybox service, one
named volume `data`) was brought up from its compose file; `down -v --remove-orphans` from `/`
(no compose file) left no container, no volume (`rpdowncheck_data` was listed before) and no
network carrying the project's label. PD-7's removal by label stays as a safety net and finds
nothing in the normal case.

## D-1 reset (the lead, 2026-11-29, after #522 merged)

No process held `~/.cache/meaningfy/pytest.lock` and no pytest ran; the last old-style stack,
`rp-test-31810670` (left by an old-version container run of 15:02 in another worktree), was
removed with `down -v`, then the lock file. Eight older old-style stacks (18 to 24 November) had
been removed earlier the same day. The queue folder now holds only `cores/` and `folders/`.

## TC-10 (task 1.6, the lead, 2026-11-29, on 7a6045b3, 20 cores)

Two worktrees on the merge commit; MWBv2 was already on it (mapping-workbench-v2#179).

- **A container run starts beside a lone lane.** `make test-fast` alone: `test queue: 15
  workers (20 cores, 17 free, …)`. `make test-containers` started 25 s later in the other
  worktree with no waiting line: `test queue: 2 workers (20 cores, 2 free, 39189 MB available)`;
  389 passed. Met.
- **A lane starts beside a container run.** `make test-containers` alone: `6 workers (20 cores,
  17 free, …)`; `make test-fast` started 45 s later with no waiting line: `9 workers (20 cores,
  11 free, …)`; 12102 passed. The scenario's figure was `S − 4` (13), written before D-12; with
  D-12 the container run takes up to 6 slots, so `S − 6 − 2` = 9 is the expected count. Met as
  restated by D-12.
- **A killed container run leaves no stack behind.** `make test-containers` killed with SIGKILL
  (the run and its six workers) once its six stacks were up; the six `rp-test-c66c7870-…` stacks
  were still listed after the kill. The next `make test-containers` (identity tests: 6 workers,
  17 passed) reaped all six: no container and no volume of those projects remained. Met.

**Verdict: accepted by the developer, 2026-11-29.**
