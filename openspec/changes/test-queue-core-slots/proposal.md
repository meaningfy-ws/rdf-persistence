<!-- Parents: openspec/specs/rp-developer-checks (Heavy test runs queue on the machine; The unit
     and feature tests run in parallel; The whole seed cycle runs inside one queued run);
     openspec/specs/rp-testkit (A project queues and selects its tests with the testkit);
     the archived changes agent-test-control (DEC-2, DEC-3; PD-1 to PD-3, PD-7),
     test-control-testkit and test-time-cuts, whose decisions this extends.
     Serves: every epic session here and in MWBv2, which share the machine and the queue (D-12).
     Seeds: inputs/seed.md. Q&A and the code's corrections to the brief: inputs/qa.md. -->

# EPIC: Heavy test runs share the machine's cores instead of taking turns

## Appetite

**MEDIUM.** One capability reshaped (the queue: from one lock to core slots) and one added (the
reaper of orphaned container stacks), with their tests, the Makefile knobs and the two docs
sections; the lanes, CI and `make test-changed` stay as they are. One stage, one PR.

## Why

On 2026-11-29, on a 20-core, 62 GB machine, `make test-containers` held the machine's only test
lock for 15 to 20 minutes while using about 15 % of one core, and 3 or 4 runs from other worktrees
and MWBv2 waited behind it with 19 cores idle (load about 4). A killed container run left its
stack of five services up for 15 hours, and the 2 to 3 GB a stack takes is not counted when a
run sizes its workers, on a machine where `earlyoom` prefers to kill pytest
(`inputs/seed.md`). The lock gives one run the whole machine, whatever that run needs.

## Solution outline

The machine's cores become slots that runs hold, not one lock that one run holds. A parallel lane
takes the free slots up to its want and sizes its workers by them; a serial run takes two slots
and reserves memory for its container stack; a run waits only while too few slots or too little
memory are free. The kernel still frees what a dead run held. A container run first removes the
stacks whose creator is dead. Success: while `make test-containers` runs, a parallel lane from
another worktree starts within seconds instead of waiting 15 to 20 minutes; no `rp-test-*` stack
outlives its creator past the next container run. Restated by D-7: the container lane runs on
`CONTAINERS_N` workers and holds that many slots; its default, 2 (D-11), keeps the measure at
`S − 4` workers (13 on 20 cores). TC-10 measures it, run after merge.

## Key decisions

- **DEC-1 Core slots replace the single lock.** One file per slot under the queue's folder
  (`cores/<n>`, `n` from 0), as many slots as today's core rule gives workers (cores minus 3 above
  6 cores: 17 on 20). A run holds its slots by `flock` until its command ends, as the lock is held
  today (agent-test-control PD-1). Per user and machine, across repositories; no priorities.
  Rejected: a counting semaphore in a state file (a dead holder's count would need a reaper of its
  own); `flock(1)`-style shell (not testable, not on macOS); priorities (YAGNI until gate
  discipline is shown to fail).
- **DEC-2 One run collects at a time; a waiting run holds nothing.** A gate lock (`cores/gate`)
  is held for one attempt to collect slots, so two runs never split the free slots between them.
  A run that is not admitted lets go of the gate and every slot it tried, and tries again a second
  later, so it never blocks a run that fits. Re-worded 2026-11-29 after the fresh gate (it read
  "a wide run that waits is not overtaken", which kept a fitting container run waiting;
  `inputs/qa.md#re-wordings`): a wide run is no longer protected against later narrow runs, and
  starts as soon as one attempt finds its floor plus the two reserved slots free (design.md RISK-2).
  No FIFO, as today. Rejected: a ticket file for strict FIFO (state a dead waiter leaves behind);
  holding the gate while waiting (the container run of the Why would wait behind a wide run).
- **DEC-3 Demand comes from the command and two knobs.** A command with `@workers` is elastic:
  it takes the free slots except the last two, which it always leaves free (OPEN-1, answered
  2026-11-29: "reserved for the system, and eventually for test-changed"), so a narrow run or the
  system can always start beside it. It starts once it has 4 (or `max(1, S − 2)` on a machine of
  fewer slots); `@workers` becomes the number of slots taken, capped by memory. The two reserved
  slots overlap the 3 cores `CORE_RESERVE` already keeps outside the slots: both hold cores back,
  so a wide run gets at most `S − 2` slots, `S = cores − 3` (15 on 20 cores, `S` = 17 today). They are kept apart
  because they guard different things: `CORE_RESERVE` sizes the slots and `--workers` (CI, queue
  off) for what never queues; the two slots stay takable by queued narrow runs only. The
  developer may fold them into one (for example `CORE_RESERVE` 1, so wide runs keep 17); the PLAN
  keeps both as instructed. A command
  without it takes a fixed number: `TEST_QUEUE_SLOTS` (the Makefile passes `PYTEST_N` there),
  else 1. `TEST_QUEUE_MB` reserves memory for what the run starts besides its workers;
  `make test-containers` sets 2 slots and 3072 MB. Rejected: parsing `-n <int>` out of the
  command (pytest-specific); a per-target table in the testkit (the consumer owns its lanes).
- **DEC-4 Memory is checked when a run collects.** The memory a run may count is `MemAvailable`
  minus the `TEST_QUEUE_MB` reservations of the other live holders; an elastic run's workers are
  capped by it divided by `PYTEST_WORKER_MB`, a fixed run waits until its reservation fits. With
  no other holder, a run starts at once: an elastic one with `S − 2` slots capped by memory
  (DEC-3), a fixed one with its slots. A container stack's reservation is still subtracted once
  the stack is up, so its memory counts twice: deliberate headroom of at most 3072 MB per live
  container run (design.md PD-9). Rejected: reserving every worker's memory (`S − 2` workers
  counted twice, about 23 GB on 20 cores, so the second run would starve).
- **DEC-5 One heavy run per folder.** A run also holds an exclusive lock keyed by its working
  folder, so two heavy runs of one worktree still never overlap, as today: the seed cycle
  (agent-test-control PD-7) and the lanes' fixed report files rely on it. Several worktrees run
  side by side.
- **DEC-6 A container run reaps dead stacks first.** The testkit names a stack
  `rp-test-<boot>-<ns>-<pid>-<id>`: `boot` from the kernel's boot id, `ns` the PID namespace's
  inode, `pid` the creating process. Before starting its own, a session removes every `rp-test-`
  stack whose `boot` and `ns` both equal its own and whose `pid` is not alive, with its volumes and
  networks. Re-worded 2026-11-29 after the fresh gate: it read "a digest of the host name", which a
  `--network host` container shares while its PIDs live in another namespace, so it would have
  reaped live stacks; the boot id also stops a PID from a previous boot passing as alive. A stack named the old way
  (`rp-test-<8 hex>`) is removed when it is older than 6 hours (OPEN-3). Rejected: reaping from
  the queue (the queue knows no Docker); labels in `compose.yaml` (every service, and the
  consumer's compose files, would need them). (Changed by D-1: old-style stacks are not reaped by
  code. Changed by D-4: the reaper is `rdf_persistence/testkit/reaper.py`.)
- **DEC-7 Old and new versions coexist safely.** (Changed by D-1: superseded; the new queue never
  opens the old lock.) The new queue also holds the old lock file
  (`pytest.lock`) in shared mode for the run's life. An old-version run (exclusive) therefore
  still waits for every new run and excludes them all while it runs; new runs share among
  themselves. The shared hold stays permanently (OPEN-2). `TEST_QUEUE=<path>` keeps naming that
  file; the slots sit beside it.
- **DEC-8 MWBv2 moves to the testkit's queue.** MWBv2's change `mwb2-test-queue-slots` (named
  here, planned there, D-12) pins the release that carries this change, runs
  `python -m rdf_persistence.testkit.run_queue` in place of `tests.queue` and deletes its copy.
  Until it lands, its copy takes the old lock exclusively and DEC-7 keeps both safe. (Changed by
  D-2 and D-10: MWBv2 migrates in the same push and pins this change's merge commit.)
- **DEC-9 Unchanged:** `TEST_QUEUE=off`, the CI bypass (`CI` set: plain pytest, workers counted
  by `--workers`), `--workers`, `PYTEST_WORKER_MB`, `TEST_QUEUE_LABEL`, the lines
  `waiting for the test queue: …` (printed once) and `test queue: waited <N>s`, the seed's single
  queued run, and `make test-changed` and named-file runs staying out of the queue. One new knob
  touches them: `TEST_QUEUE_CORES`, when set, replaces the machine's core count for the queue,
  `--workers` and `TEST_QUEUE=off` alike (one seam, for tests); unset, they behave as before.

## Open questions

All five answered by the developer on 2026-11-29 (`inputs/qa.md#answers`).

- **OPEN-1** Does an elastic lane take every free slot? Default was: yes, up to all (17).
  **Answered 2026-11-29: yes, except two slots it always leaves free** (DEC-3). Consequence: a
  container run never waits for a lane, whether the lane runs or waits (DEC-2); a lane alone runs
  `S − 2` workers instead of `S` (15, not 17, on 20 cores).
- **OPEN-2** Does the shared hold on the old lock stay for good? **Answered 2026-11-29: yes**
  (superseded by D-1: no hold).
  Default: yes; it costs one file
  descriptor and protects any checkout still on an older release. Consequence: an old-version run
  that waits can starve while new runs overlap (RISK-1 of the PLAN) until that checkout is updated.
- **OPEN-3** Are old-style stacks (`rp-test-<8 hex>`, no PID) reaped by age? **Answered
  2026-11-29: yes** (superseded by D-1: not reaped by code). Default: yes, older
  than 6 hours. Consequence: an old-version container run of more than 6 hours would lose its
  stack; none takes more than 20 minutes.
- **OPEN-4** Does a container run take 2 slots and reserve 3072 MB? **Answered 2026-11-29:
  yes.** Default: yes (the stack's JVMs start on more than one core; 2 to 3 GB observed).
  Consequence: `S − 4` workers (13 on 20 cores) left for a lane while a container run holds (DEC-3's two
  reserved slots stay free). D-7 runs the container lane on `CONTAINERS_N` workers, one slot
  each; D-11 sets its default to 2, so this consequence stands.
- **OPEN-5** Does `make test-changed` stay out of the queue? **Answered 2026-11-29: yes.**
  Default: yes (agent-test-control
  DEC-2: a builder's narrow run starts at once). Consequence: builders' 4-worker runs are not
  counted against the slots, as today.

## Rabbit-holes

- Strict FIFO among waiting runs (DEC-2): no ticket file.
- Guessing a run's real CPU or memory use while it runs: demand is declared once, at collection.
- Growing or shrinking a running lane's workers: xdist fixes its count at start.
- Reaping by Docker labels or `docker compose ls`: the project name carries what the reaper needs.
- Tuning `earlyoom` or cgroup limits: the machine's configuration, not the toolkit's.

## No-gos

- No priorities, per-project or per-caller queues (DEC-1).
- No change to CI, to what the lanes run, or to `make check-all`'s composition. (Changed by D-7
  for the container lane only: it runs on workers.)
- No queue for `make test-changed` or named-file runs (OPEN-5).
- No gate discipline: running full gates before a rebase, then again after, is a process issue for
  `docs/rules`, `develop/agents.adoc` and skillery#360, not this change.
- No change in MWBv2 here (DEC-8). (Changed by D-2: MWBv2 migrates in the same push.)

---

## What Changes

As delivered:

- `rdf_persistence/testkit/run_queue.py`: core slots, the gate, the folder lock, demand and memory
  reservation; new knobs `TEST_QUEUE_SLOTS`, `TEST_QUEUE_MB`, `TEST_QUEUE_CORES` (DEC-9). No hold
  on the old lock (D-1).
- `rdf_persistence/testkit/reaper.py` (D-4, not `containers/`): the reaper; the stack name in
  `containers/fixtures.py` carries boot id, PID namespace and PID, and the reaper runs before a
  session's first stack.
- `Makefile`: `TEST_QUEUE_SLOTS` from `PYTEST_N` (0 maps to 1, D-9 F-1); `test-containers` runs on
  `CONTAINERS_N` workers (default 2, D-11), with slots and MB from it (D-7, task 1.7).
- Testkit guards: `assert_public_imports` accepts `run_queue`, `selection_data`, `changed_tests`
  (D-5); the queue's and the reaper's records join the model guard's allow-list (D-6).
- Docs: `develop/testing.adoc#test-control`, `user-manual/test.adoc#test-control`, the guards line
  of `AGENTS.md` ("share the machine's core slots").
- MWBv2: migrated in the same push, pinned to this change's merge commit (D-2, D-10).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: *Heavy test runs queue on the machine*, *The unit and feature tests run in
  parallel* (workers bounded by the slots taken).
- `rp-testkit`: added *A container session removes the stacks of dead runs*; *A project queues
  and selects its tests with the testkit* keeps its text. As delivered: both as planned; the
  specs carry no old-version coexistence text (D-1).

## Impact

The testkit's `run_queue` and container fixtures; this repository's Makefile and docs; every
consumer of the testkit's queue (MWBv2, migrated in the same push, D-2). No library or generator
code. The PLAN: `design.md`, `tasks.md`; gate record: `evidence/clarity-gate.md`.

## Reconciliation

Planned → delivered, before the merge (rule P-0004). Commits are in `git log` of this branch.

| Item | Planned | Delivered |
|---|---|---|
| DEC-1 slots | one file per slot, `flock` | as planned (`e4883b92`) |
| DEC-2 gate | one collector at a time, a waiter holds nothing | as planned (`e4883b92`) |
| DEC-3 demand | elastic with two slots left free; two knobs | as planned; `PYTEST_N=0` maps to 1 slot (D-9 F-1, task 1.7, PR pending) |
| DEC-4 memory | checked at collection | as planned (`e4883b92`) |
| DEC-5 folder lock | one heavy run per folder | as planned (`e4883b92`) |
| DEC-6 reaper | boot and namespace match, dead pid | delivered at `testkit/reaper.py` (D-4, `4a1d12b3`, `25c286ce`); old-style stacks not reaped (D-1) |
| DEC-7 old lock | shared hold | dropped (D-1); the lead cleared old stacks by hand on 2026-11-29 |
| DEC-8 MWBv2 | later release | same push (D-2), pinned to the merge commit (D-10) |
| DEC-9 unchanged | bypass, knobs, lines | as planned; `TEST_QUEUE_CORES` added |
| OPEN-1, OPEN-4, OPEN-5 | answered | as answered; OPEN-4's figure changed by D-7 |
| OPEN-2, OPEN-3 | hold stays; old stacks reaped by age | superseded by D-1 |
| No-go: lanes unchanged | none | container lane on `CONTAINERS_N` workers (D-7, task 1.7, PR pending) |
| Added, not planned | none | public-imports guard (D-5, `0e9259c9`); model-guard allow-list (D-6, `5bfd234e`) |
| Docs | three places | as planned (`6839eabf`, corrected in `9e6c240a`) |
| Makefile | two knobs | as planned (`ce18132a`) |

**Success measure.** Planned: a parallel lane starts within seconds with `S − 4` workers (13 on 20
cores) beside a container run. With D-7 the container run holds `CONTAINERS_N` slots, 2 by default
(D-11), so the measure stands. Not yet measured: TC-10 runs after the merge (task 1.6). The
second measure (no stack outlives its creator past the next container run) is TC-7 and TC-8 plus
TC-10.

**Promised, not delivered.**

- Reaping of old-style stacks (OPEN-3): dropped by D-1; removed by hand at rollout.
- Safe coexistence with an old-version checkout (DEC-7, RISK-1): dropped by D-1; the rollout resets
  every lock.
- Acceptance on this machine (TC-10): after merge, by the lead.
- Task 1.7 (D-7): PR pending; its timings are not stated here.
- Under-the-floor findings (`design.md`, "Under the floor"): accepted, not fixed.
