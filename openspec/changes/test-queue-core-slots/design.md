> Derives from: the EPIC `test-queue-core-slots` (proposal.md, DEC-1 to DEC-9; OPEN-1 to OPEN-5
> answered 2026-11-29). Worked examples: `evidence/worked-examples.md`.

# Design: test-queue-core-slots

## Context

Verified on `develop` d2becc4f. `run_queue.main` (`run_queue.py:115-144`) takes one exclusive
`flock` in `_acquire` (`:65-78`) on `lock_path` (`:55-57`) or `TEST_QUEUE`, writes the holder line
(`_holder_line` `:60-62`, `_announce` `:81-84`), marks it inheritable and execs (`_hand_over`
`:157-163`); `_with_workers` (`:147-154`) replaces `@workers` by `workers(...)` (`:30-37`).
`PARALLEL` (`Makefile:68`) passes `-n $(PYTEST_N)` or `-n @workers`; `test-containers` (`:229`) has
neither. `_compose_project` (`fixtures.py:92-96`) names the stack `rp-test-<uuid8>`.
`selection_data.seed` runs its command with `close_fds=False` (`selection_data.py:271`).

Figures use `S` = slots = `cores − CORE_RESERVE` above 6 cores (`CORE_RESERVE` 3, DEC-3, kept by
the developer): 20 cores give `S` 17, a lone wide run `S − 2` = 15, a wide run beside a container
run `S − 4` = 13.

## Decisions

- **PD-1 Layout** (DEC-1, DEC-3, DEC-7). `Q` = the lock file's folder. Files opened
  `O_RDWR|O_CREAT|O_CLOEXEC`, never truncated by open, never unlinked: `Q/pytest.lock`,
  `Q/cores/gate`, `Q/cores/<n>` for `n` in `0..S-1`, `Q/folders/<sha256(realpath(cwd))[:16]>`.
  `S = slot_count(cpus) = workers(cpus, None, 1)`; files of `n >= S` ignored.
  `RESERVED_SLOTS = 2`; `wide_max = max(1, S − 2)`.
- **PD-2 Collecting** (DEC-2, DEC-5, DEC-7). (1) folder `LOCK_EX`, write its record; (2) old lock
  `LOCK_SH`; (3) one attempt, PD-4; on admission (4) write each kept slot's record, close the gate,
  `os.set_inheritable(fd, True)` on folder, old-lock and slot descriptors only, exec. Steps 1, 2
  and the gate try `LOCK_NB` first; the first time anything blocks or an attempt is refused, print
  once `waiting for the test queue: <holders>`. Fixed lock order: no cycle.
- **PD-3 Demand** (DEC-3). `@workers` in the command: elastic, `floor = min(4, wide_max)`.
  Else fixed: `TEST_QUEUE_SLOTS` capped at `S`, or 1. `TEST_QUEUE_SLOTS` ≥ 1, `TEST_QUEUE_MB` ≥ 0,
  `TEST_QUEUE_CORES` ≥ 1 (replaces `os.cpu_count()` everywhere in `main`, `--workers` and
  `TEST_QUEUE=off` included; the tests' seam): unset or empty is the
  default; else exit 2 with `<NAME> must be a positive integer, got '<v>'` (`a non-negative`
  for `_MB`), before any lock, as `_worker_mb` (`:105-112`).
- **PD-4 One attempt** (DEC-2, DEC-4). Take the gate (blocking, held for this attempt only); try
  `LOCK_EX|LOCK_NB` on every slot; read the others' records; `budget = MemAvailable − Σ
  reserve_mb of distinct other holders` (`None` without meminfo); `others` = whether any slot is
  held by another run. Then `admit(free, others, budget, demand, per_worker_mb, S)`, pure:
  elastic `keep = wide_max if not others else min(wide_max, free − 2)`,
  `count = keep if budget is None else min(keep, budget // per_worker_mb)`; admitted when
  `count >= floor` or not `others`, with `count = max(1, count)`. Fixed: admitted when
  `free >= fixed` and (`budget is None` or `budget >= reserve_mb`), or not `others`; keeps
  `min(fixed, free)`, any slot. Admitted: release unkept slots, go to PD-2 (4). Refused: release
  every slot taken and the gate, `sleep(1)` outside the gate, retry. No gate and no slot is
  held while waiting (the folder lock and the shared hold on the old lock stay), so a waiting run
  never blocks another that fits.
- **PD-5 Workers.** `@workers` becomes `count`; the line `test queue: <N> workers (<cpus> cores,
  <free> free, <MB> MB available)`, or `memory unknown)`. `TEST_QUEUE=off` and `--workers`:
  `workers(cpus, MemAvailable, per_worker_mb)` as today.
- **PD-6 Records** (DEC-9). Line 1 `_holder_line` (format unchanged); line 2 `reserve_mb=<n>` in a
  run's first slot, `0` elsewhere. The old lock gets the constant `core slots: <Q>/cores`.
  `<holders>`: the distinct record lines of what refused it, joined by `; `, or `holder unknown`.
  `test queue: waited <N>s` once admitted after a wait.
- **PD-7 Stack name and reaper** (DEC-6). `stack_name() = rp-test-<boot>-<ns>-<pid>-<hex4>`:
  `boot` the first 8 hex of `/proc/sys/kernel/random/boot_id`, `ns` = `os.stat("/proc/self/ns/pid").st_ino`,
  `pid` = `os.getpid()`; lowercase, digits and dashes, under 45 characters, valid as a compose
  project name. Without `/proc` (macOS too), `boot` and `ns` are `0`; `dead()` then returns no
  new-style project, since `0` would match every other `0` stack.
  `rdf_persistence/testkit/containers/reaper.py`: `parse(name)`; `dead(projects, boot, ns, alive,
  now)`, pure: a new-style project whose `boot` and `ns` equal ours exactly and whose `pid` fails
  `alive`; an old-style one (`rp-test-<8 hex>`) whose oldest container was created more than 6 h
  before `now`. `reap(run)`: `docker ps -a --filter label=com.docker.compose.project --format
  '{{.Label "com.docker.compose.project"}}\t{{.CreatedAt}}'`; `CreatedAt` parsed from its first
  three fields with `%Y-%m-%d %H:%M:%S %z`; a project's age is its oldest container's. Per dead
  project: `docker compose -p <name> down -v --remove-orphans`, then `docker volume rm` and
  `docker network rm` of what `ls -q --filter label=com.docker.compose.project=<name>` still lists.
  Each call: `timeout=30`. `alive(pid)`: `os.kill(pid, 0)` succeeds or raises `PermissionError`.
  `_compose_project` calls `reap()` first. Docker absent, a timeout or a non-zero exit: print
  `could not reap <name or "stacks">: <reason>`, skip, never fail the session.
- **PD-8 Makefile** (DEC-3). Non-CI branch: `export TEST_QUEUE_SLOTS = $(PYTEST_N)`;
  `test-containers: export TEST_QUEUE_SLOTS = 2`, `test-containers: export TEST_QUEUE_MB = 3072`
  (as `test-seed`'s export, `:295`); recipe lines unchanged. Changed by D-9 (F-1: `PYTEST_N=0`
  holds 1 slot), D-7 and D-12 (the container lane: `-n @workers`, `TEST_QUEUE_SLOTS` a range).
- **PD-9 Container memory counted twice, on purpose** (DEC-4). Once a stack is up, `MemAvailable`
  has lost it and its `TEST_QUEUE_MB` is still subtracted: at most 3072 MB per live container run,
  2 workers at 1536 MB. Kept as headroom: the stack grows during the run (Fuseki's heap), and
  `earlyoom` kills pytest first. DEC-4's rejected option would count `S − 2` workers twice
  (23 GB on 20 cores). With D-12 the container lane's workers are also capped by
  `PYTEST_WORKER_MB = 3072` each (a worker and its stack), and its record still reserves 3072 MB.

## Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Keep the gate or partial slots while waiting | release all, sleep outside (PD-4) | a container run that fits would wait behind a wide run |
| Block on the folder or old lock holding the gate | take them first (PD-2) | one worktree's wait would stall all |
| Reserve every worker's memory | reserve `TEST_QUEUE_MB` only (PD-9) | counted twice once allocated |
| Unlink or truncate queue files | `O_CREAT`, `pwrite` + `ftruncate` | holders split onto two inodes |
| Reap on hostname or a PID alone | match `boot` and `ns` exactly (PD-7) | a `--network host` container shares the hostname, not the PID namespace |
| Pass the gate to the command | `O_CLOEXEC`, closed before exec | the next run would wait for the whole command |

## Error matrix

| Failure | Detected by | Response | Fallback |
|---|---|---|---|
| `Q` or a file cannot be opened | `OSError` | `cannot open the test queue lock <path>: <error>`, exit 2 | `TEST_QUEUE=off` |
| bad `TEST_QUEUE_SLOTS`, `_MB`, `_CORES`, `PYTEST_WORKER_MB` | PD-3 | usage line, exit 2, no lock | fix the value |
| `budget // per_worker_mb` is 0 or negative | `admit` | not admitted while others hold; alone, `count = max(1, …)` | none |
| no `/proc/meminfo` | `None` | no memory cap | none |
| reservation never fits | PD-4 | retries until the others end | admitted alone |
| killed while waiting or running | kernel | every lock freed | none |
| command cannot exec | `OSError` | `cannot run …`, exit 127, locks freed | none |
| record empty | `pread` → `""` | `reserve_mb=0`, `holder unknown` | none |
| grandchild started with `close_fds=False` outlives the run | the record names the run's pid, the slot stays held | the lead kills the grandchild | none |
| docker absent, timeout, `down` fails | `OSError`, `TimeoutExpired`, exit code | `could not reap …`, skip | `docker compose -p <name> down -v` by hand |

## Risks / Trade-offs

- **RISK-1** (likely during rollout, medium): an old-version exclusive waiter starves while new
  runs overlap. Accepted: DEC-8; leads rebase old worktrees.
- **RISK-2** (possible, low): no FIFO; since a waiting run holds no gate and no slot (PD-4), a
  wide run is no longer protected against narrow runs arriving after it. What remains: it starts
  as soon as 4 + 2 slots are free at one attempt; starving it needs fixed runs holding more than
  `S − 6` slots without pause, `⌈(S − 5) / 2⌉` container runs at once (6 on 20 cores). Accepted.
  With D-12 a container run takes up to 6 slots, reserved ones included: two at once (12 of 17)
  already starve a wide run, and a later narrow run can find no slot, each for one lane run.
  Accepted (D-14).
- **RISK-3** (possible, low): a run admitted before the previous run's workers allocate
  overestimates memory; PD-9's headroom and `earlyoom` remain.
- **RISK-4** (unlikely, low): a PID reused within one boot keeps an orphan until the next run.
- **RISK-5** (certain, low): a lone wide lane runs `S − 2` workers, not `S`; up to about 13 %
  longer on 20 cores. Accepted (OPEN-1); the developer kept `CORE_RESERVE` at 3 (DEC-3).

## Test cases

`TEST_QUEUE_CORES=20` in every child-process case; expectations in `S`.

| TC | Tier, file | Proves |
|---|---|---|
| TC-0 | unit, `test_run_queue.py` | characterisation before 1.2: alone `@workers` = `workers(...)`; `off` opens nothing; exits 0/2/127 |
| TC-1 | unit, same | `admit` table: floor, `wide_max` at 20, 8, 4, 2, 1 cores, the two reserved slots, fixed takes a reserved slot, budget 0 and negative → `max(1, …)` alone, `None` meminfo |
| TC-2 | unit, same, child processes | a 2-slot 3072 MB holder; a `@workers` run starts with `S − 4` and two slots stay lockable |
| TC-2a | same | a lone wide run; a fixed 2-slot run starts at once; a second `@workers` run waits |
| TC-2b | same | a wide run waiting (short of its floor); a fixed 2-slot run starts at once |
| TC-3 | same | all slots held: the waiting line once, start when the holder dies, `waited` |
| TC-4 | same | the same folder waits; another folder does not |
| TC-5 | same | an old-style exclusive holder blocks a new run and the reverse |
| TC-6 | same | the command holds folder, old-lock and slot locks, not the gate; a grandchild started by `subprocess.Popen` (default `close_fds`) holds none; SIGTERM frees all |
| TC-7 | unit, `test_reaper.py` | `parse`, `dead`: dead and live pid, other `boot`, other `ns`, our `boot` `0` (no `/proc`) reaps no new-style project, old name under and over 6 h by its oldest container, foreign project, `CreatedAt` parsing |
| TC-8 | unit, same | `reap` with a fake `run`: the PD-7 calls per dead project with `timeout=30`; docker missing, timeout, failure: warn and go on |
| TC-9 | unit, `test_lanes.py` | PD-8 exports; recipe prefixes unchanged |
| TC-10 | `@manual`, `features/test_queue_core_slots.feature` | the lead, on this machine |

Rewritten: `test_the_holder_line_carries_the_label`, `test_a_shorter_holder_line_leaves_no_residue`
(record read from slot 0), `test_the_workers_token_is_replaced_and_announced`,
`test_the_count_line_says_memory_unknown_without_meminfo` (PD-5's line, `wide_max`). All stay in
the unit lane (`make test-unit`, `test-fast`).

## Delivery decisions

- **D-1 No coexistence with the old lock; reset at rollout** (developer, 2026-11-29: "ignore and
  clear all the existent locks, we can reset everything"). Supersedes DEC-7, OPEN-2 and OPEN-3:
  the new queue never opens `pytest.lock` (no shared hold, no `core slots:` record in it); `Q`
  stays the folder of `lock_path()` / `TEST_QUEUE=<path>`. The reaper handles new-style names
  only; old-style `rp-test-<8 hex>` stacks are not touched by code. TC-5 and the old-style rows of
  TC-7 are dropped; RISK-1 no longer applies. At rollout (1.6) the lead removes the old lock file
  and every `rp-test-*` stack by hand, once no old-version run is live.
- **D-2 MWBv2 migrates in the same push** (developer, 2026-11-29: "migrate the same solution to
  mwb2 as well"). Task 2.1 is delivered now, not after a later release: MWBv2's change
  `mwb2-test-queue-slots` pins this change's commit while it is open, then the release tag
  that carries it, before its PR merges. Without D-1's old-lock hold, MWBv2's own copy and the
  new queue would not exclude each other, so both land together.
- **D-3 Builders.** 1.1 and 1.2 go to one builder (same files, in order); 1.3 runs beside it
  (disjoint files; the exports are inert until 1.2 reads them); 1.4 beside both. One shared
  worktree, so builders run narrow and non-test checks only; the lead's full gates run the
  stage's tests once (`stage-loop.md` step 2). Serena is not used by builders: absolute worktree
  paths with Read, Grep and Edit.
- **D-4 The reaper sits at `rdf_persistence/testkit/reaper.py`**, not under `containers/`
  (builder finding, task 1.4): `containers/__init__.py` raises without `testcontainers`, which
  the unit lane does not install (PD-16), so a stdlib helper there cannot be unit-tested.
  `fixtures.py` imports it from its new place; PD-7's path changes accordingly.
- **D-5 The public-imports guard accepts the test-control tools** (MWBv2 full gates): the user
  manual says `run_queue`, `selection_data` and `changed_tests` are called from a consumer's own
  file, but `assert_public_imports` refused them, so MWBv2's `test_lanes.py` failed. Fixed in the
  toolkit, not worked around in MWBv2.
- **D-6 The queue's and the reaper's small records stay hand-written** (full gates, model
  guard): `Demand`, `_Admission`, `_Plan`, `_Settings` and `Stack` sit in stdlib-only modules
  (`test_test_control_imports.py`), which cannot import a generated model; they join the guard's
  allow-list with that reason.
- **D-7 The container lane runs on workers** (developer, 2026-11-29: "include also that
  parallelisation of containers test"; lifts the no-go "no change to what the lanes run" for this
  lane only). Measured on `develop`: 391 tests, 591 s, all of it serial test time, about half a
  core used. `make test-containers` runs `-n $(CONTAINERS_N)` (default 4; 2 by D-11; a range by
  D-12) with `--dist
  loadgroup`; each worker is a pytest session and brings up its own stack (session fixtures; the
  PD-7 name carries the worker's pid, so stacks never collide and the reaper cleans a dead
  worker's). The lane holds `CONTAINERS_N` slots and reserves `CONTAINERS_N × 3072` MB (PD-8
  changes accordingly). A test that needs a stack to itself, or a group that shares state across
  tests, is grouped with `xdist_group`, never serialised for the whole lane. Task 1.7.
- **D-8 Review set.** A one-stage MEDIUM epic: the full review ran once (L1, L2, L3 apart; L4
  with L5), which also serves as the stage's L2+L3 pass (P-0005); task 1.7 gets its own L2+L3
  pass. MWBv2's TINY change got one L2+L3 pass.
- **D-9 Accepted findings** (re-labelled Critical: a regression, or operating text that is
  wrong). F-1 (L1-W1) `make test PYTEST_N=0` exits 2 on `TEST_QUEUE_SLOTS`: the Makefile maps 0
  to 1 (fixer: the 1.7 builder, who owns the Makefile). F-2 (L2-W2) `testing.adoc` named a slot
  reaper that does not exist; F-3 (L2-W3) its worker line lacked `<free> free`: both
  lead-fixed. In MWBv2, three stale lines (the "machine-wide test lock", "17 workers", the
  xfail docstring): lead-fixed there.
- **D-10 MWBv2 pins the merge commit** (developer, 2026-11-29: "Pin merge commit"): MWBv2's
  `rdf-persistence` pin is this change's merge commit on `develop` (`rev`), not a release tag,
  against its `develop/rdf-persistence.adoc` rule; it is re-pinned at the next release.

- **D-11 The container lane defaults to 2 workers** (the lead, from task 1.7's run). On 4
  workers the lane ran 389 tests in 4 min 53 s against 10 min 29 s serial, but first waited
  647 s: a wide lane leaves only the two reserved slots free, and a fixed 4-slot run fits only
  in the gap between two lanes. `CONTAINERS_N ?= 2` fits the reserved slots, so a container run
  never waits behind a lane (the original OPEN-4 sizing, and the success measure's `S − 4`
  stands); `CONTAINERS_N=4` remains for a quiet machine. D-7's "default 4" changes to 2.

- **D-13 The checker's five findings are fixed now** (all text drift, no code defect): F1 the
  spec delta's container slots, F4 "gate" for the folder lock and the stack name's parts, F5 the
  durations row (D-12's builder, who owns those files); F2 and F3 in this PLAN (the lead): the
  "default 4" and reaper-path notes, and task 1.6 gains D-1's reset step. The 2-to-6 lane gets
  its own run in D-12's task.
- **D-12 A ranged demand sizes the container lane at start** (developer, 2026-11-29: "can we
  make this more dynamic?", on D-11's fixed 2). `TEST_QUEUE_SLOTS` also takes `<min>-<max>`
  (`1 <= min <= max`); with `@workers` in the command such a run is *ranged*: at one attempt it
  keeps `count = min(max, free, budget // per_worker_mb)` slots (`budget None`: no memory cap),
  the reserved slots included, as a fixed run may take them; it is admitted when `count >= min`,
  or alone with `max(1, count)` capped by `max`; `@workers` becomes `count`; its record reserves
  `TEST_QUEUE_MB` as a fixed run's does. A plain integer keeps today's fixed meaning; an elastic
  run (no `TEST_QUEUE_SLOTS`) is unchanged. The container lane passes `-n @workers` with
  `TEST_QUEUE_SLOTS = $(CONTAINERS_MIN)-$(CONTAINERS_MAX)` (2-6), `PYTEST_WORKER_MB = 3072`
  (a worker and its stack) and `TEST_QUEUE_MB = 3072`; `CONTAINERS_N=<n>` still fixes the count
  (`<n>-<n>`). Beside a wide lane it starts at once on the two reserved slots; on a quiet machine
  it takes up to 6. Supersedes D-11's fixed default.

- **D-14 D-12's review** (one L1+L2 pass, no Critical): RISK-2 restated above and the durations
  row updated (lead); the rest is under the floor.

### Under the floor

- D-12 L1-W1: a ranged run records one `TEST_QUEUE_MB` (3072), not `count × 3072`: while its
  stacks start, a run admitted beside it overestimates memory (RISK-3's window, wider).
- D-12 L1-W2: `TEST_QUEUE_SLOTS=<min>-<max>` without `@workers` is a fixed run of `max`.
- D-12 L2: no `admit` row for a ranged run with unknown memory; one duplicate row; PD-3's and the
  error matrix's usage line, and the spec delta, do not name the `<min>-<max>` form.

- L1-W2: a fixed run with `PYTEST_N` above `S − 2` waits until nearly every slot is free; same
  nature as RISK-2, accepted.
- L1-S3: the reaper's pid pattern should be ASCII and bounded (`OverflowError` only on a forged
  label of our own boot and namespace).
- L1-S4: the folder descriptor leaks on an error path in `_collect`; the process exits next.
- L2-W1: the full-gates re-run after D-6 was pending at review; it is the T3 run.
- L2-W4: TC-2's child runs read the host's real `MemAvailable`; they bind only below ~3 GB.
- L2-S5: no unit test that `_compose_project` calls `reap()` first; the container lane runs it.
- L3-W1, W2: split `_attempt` into probe and commit; a `_queue_path` helper.
- L3-W3: `selection_data.py` repeats the queue folder; a test or an import would tie them.
- L3-S6: `reaper` is not in `test_test_control_imports.py`'s stdlib-only table.
- L4-W1: `cannot open the test queue lock` names `pytest.lock`, not the file that failed.
- L4-W2: a millisecond gate contention prints `holder unknown` and `waited 0s`.
- L4-W3: a wait on memory alone says `holder unknown`, not what is missing.
- L4-W4: every container session (each worker under D-7) reaps; concurrent reaps of one dead
  stack print a spurious `could not reap`; `down` may need more than 30 s.
- L4-W5: without `/proc` nothing is reaped, silently.
- L5-S: polling cost on a networked cache folder; a periodic waiting reminder; one `Slots`
  value for `slot_count` and `wide_max`.
- MWBv2 L2-S: `test_lanes.py`'s export test reads the Makefile text rather than `make`'s output;
  the per-worktree rule has no MWBv2 scenario; the docs' "at least 4" lacks "fewer on a small
  machine".
