# Q&A: test-queue-core-slots (secondary; never groomed)

The planner ran as a subagent and could not ask the developer. Every question it would have asked
is an OPEN item in `../proposal.md#open-questions`, with the default the PLAN uses and its
consequence. No answer has been given yet.

## What the code said against the brief (2026-11-29, `develop` d2becc4f)

| Brief | The code | Where it went |
|---|---|---|
| `make check-all` queues lane by lane, including containers | `check-all` = `check-quality test`; `test-containers` is not in it (`Makefile:353`) | Why; no change |
| a serial lane "declares" 1 or 2 slots | `test-containers` has no `$(PARALLEL)` and no `@workers` (`Makefile:229`), so the queue can tell a serial run from a parallel one by the token | DEC-3 |
| the gate lock keeps first-come order | Linux `flock` wakes waiters in no promised order; today's single lock has the same property | DEC-2, RISK-2 |
| slots alone are enough | today the single lock also keeps two heavy runs of one worktree apart: `selection_data seed` deletes the earlier seed files first (`spec rp-developer-checks`, *The whole seed cycle runs inside one queued run*), and lanes write fixed `coverage*.xml`, `test-results*.xml` in the repository root; with slots two runs of one worktree would overlap | DEC-5 |
| label the stack with the creator PID | the project name is `rp-test-<uuid8>` (`fixtures.py:95`); a compose project name may carry the PID without touching `compose.yaml`; a PID from another PID namespace (a dev container sharing the Docker socket) would read as dead | DEC-6 |
| MWBv2 keeps its copy until later | MWBv2 already pins `rdf-persistence[testkit]` at v0.18.0, which ships `run_queue` (`git log v0.18.0 -- rdf_persistence/testkit/run_queue.py`) | DEC-8 |
