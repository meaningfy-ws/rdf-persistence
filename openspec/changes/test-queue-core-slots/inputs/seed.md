# Seed: test-queue-core-slots (secondary; never groomed)

The lead's brief, 2026-11-29, observed on a 20-core, 62 GB machine.

`rdf_persistence/testkit/run_queue.py` queues heavy test runs behind one exclusive `flock` per
user at `~/.cache/meaningfy/pytest.lock`, shared by every repository (MWBv2 has its own copy,
`tests/queue.py`, waiting on the same file). The holder gets the whole machine.

Waste observed:

1. `make test-containers` (integration and e2e against a compose stack: Fuseki, Zitadel,
   Postgres, Redis, Garage) runs serially at about 15 % of one core, I/O-bound, for 15 to 20
   minutes, holding the lock while 3 or 4 other runs (several worktrees and MWBv2) wait with 19
   idle cores. Load drops to about 4 on 20 cores.
2. Orphaned container stacks: a killed run leaves its stack up (one ran 15 h); nothing reaps it.
3. Container memory (about 2 to 3 GB per stack) is not counted when sizing workers; `earlyoom`
   runs and prefers killing python and pytest.
4. Process waste, not a lock problem: a session ran full gates on a branch it then had to
   rebase, and redid them. Out of scope (gate discipline: `docs/rules`, `develop/agents.adoc`,
   skillery#360).

Proposed direction (the lead's, to be challenged against the code): core slots, one flock'd
file per core, a short gate lock while collecting slots; a parallel lane takes min(free, want)
with a floor of about 4, a serial lane 1 or 2 slots plus a memory reservation; memory stays a
cap at acquisition; reap `rp-test-*` stacks whose creator PID is dead; per machine per user;
no priorities; keep or restate `TEST_QUEUE`, CI bypass, `PYTEST_N`, the messages and the seed's
single queued run; say how old and new versions coexist; MWBv2 moves to the testkit's queue
(named, not planned here, D-12).
