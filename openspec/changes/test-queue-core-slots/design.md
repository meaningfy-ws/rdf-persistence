> Derives from: the EPIC `test-queue-core-slots` (proposal.md, DEC-1 to DEC-9; OPEN-1 to OPEN-5
> answered by the developer 2026-11-29, OPEN-1 as two reserved slots).

# Design: test-queue-core-slots

## Context

Verified on `develop` d2becc4f. `run_queue.main` (`run_queue.py:115-144`) takes one exclusive
`flock` in `_acquire` (`:65-78`) on `lock_path` (`:55-57`) or `TEST_QUEUE`, writes the holder line
(`_holder_line` `:60-62`, `_announce` `:81-84`), marks the descriptor inheritable and execs
(`_hand_over` `:157-163`); `_with_workers` (`:147-154`) replaces `@workers` by
`workers(cpus, available, per_worker_mb)` (`:30-37`). Makefile: `PARALLEL` (`:68`) passes
`-n $(PYTEST_N)` or `-n @workers`; `test-containers` (`:229`) has neither, so it runs serially;
`check-all` (`:353`) does not include it. `fixtures._compose_project` (`fixtures.py:92-96`) names
the stack `rp-test-<uuid8>`. `selection_data.py:175` repeats the queue's folder for `seeds/`;
unchanged. Tests: `tests/unit/testkit/test_run_queue.py` (307 lines), `tests/unit/tooling/test_lanes.py:235-260`.

## Decisions

- **PD-1 Layout** (DEC-1, DEC-7). `Q` = the parent folder of the lock file (`lock_path` or
  `TEST_QUEUE`). Files, all opened `O_RDWR|O_CREAT`, never truncated by open, never unlinked:
  `Q/pytest.lock` (old lock), `Q/cores/gate`, `Q/cores/<n>` for `n` in `0..S-1`,
  `Q/folders/<sha256(realpath(cwd))[:16]>`. `S = slot_count(cpus) = workers(cpus, None, 1)` (17 on
  20 cores, 1 when `cpus` is `None`). Slot files of `n >= S` are ignored. `RESERVED_SLOTS = 2`
  (DEC-3): `wide_max = max(1, S − RESERVED_SLOTS)` (15 on 20 cores, 2 on 4, 1 on 1 or 2) is the
  most an elastic run holds. `CORE_RESERVE` (`:23`) is unchanged; the overlap is DEC-3's.
- **PD-2 Collection order** (DEC-2, DEC-5, DEC-7). In `_take_the_queue`: (1) folder lock `LOCK_EX`, then
  write its record; (2) old lock `LOCK_SH`; (3) gate `LOCK_EX`, then write its record; (4) slots,
  PD-4; (5) write the record into each slot kept; (6) close the gate; (7) mark folder, old-lock and slot
  descriptors inheritable; exec. Each blocking step first tries `LOCK_NB`; the first time any step
  would block, print once `waiting for the test queue: <holders>` (PD-6). Lock order is fixed, so
  no cycle: a slot holder never asks for the gate, folder or old lock again.
- **PD-3 Demand** (DEC-3). `Demand(fixed: int | None, floor: int, reserve_mb: int)`. With
  `@workers` in the command: elastic, `floor = min(4, wide_max)`. Without: `fixed = TEST_QUEUE_SLOTS`
  (capped at `S`) or 1. `TEST_QUEUE_SLOTS` and `TEST_QUEUE_MB`: empty or unset is the default
  (`None`, `0`); otherwise an ASCII integer, ≥ 1 for `_SLOTS` and ≥ 0 for `_MB`, else exit 2
  with `TEST_QUEUE_SLOTS must be a positive integer, got '<v>'` or `TEST_QUEUE_MB must be a
  non-negative integer, got '<v>'`, before any lock, as `_worker_mb` does (`:105-112`).
- **PD-4 Taking slots** (DEC-3, DEC-4). Holding the gate, loop: try `LOCK_EX|LOCK_NB` on every slot
  not yet held (an elastic run then keeps at most `min(wide_max, held − RESERVED_SLOTS)`, at least
  0, when another run holds a slot, and `wide_max` when none does, and lets the rest go; so it
  never holds the last two free slots); read the records of the slots others hold; `budget = MemAvailable − Σ reserve_mb of
  distinct other holders` (`None` without meminfo). Elastic: `count = min(held, budget //
  per_worker_mb)`, at least 1 when `budget` is `None`; done when `count >= floor` or no slot is held
  by another run; then release the held slots above `max(count, 1)`. Fixed: may take any free slot, the
  two reserved included; done when `held >= fixed` and (`budget` is `None` or `budget >= reserve_mb`), or no slot is held by another
  run. Otherwise keep what it holds, `sleep(1)` and loop. The pure decision is
  `admit(free_held, others, budget_mb, demand, per_worker_mb) -> int | None` (count or wait), unit
  tested apart from the locks.
- **PD-5 Workers** (DEC-3). `@workers` becomes the elastic `count`; the line becomes
  `test queue: <N> workers (<cpus> cores, <S−held_by_others> free, <MB> MB available)` or
  `…, memory unknown)`. `TEST_QUEUE=off`: no file opened, `count = workers(cpus, MemAvailable,
  per_worker_mb)` as today. `--workers` is unchanged (CI).
- **PD-6 Records and messages** (DEC-9). A slot's or folder's record: line 1 the holder line of
  `_holder_line` (unchanged format), line 2 `reserve_mb=<n>` (the run's `TEST_QUEUE_MB`, written in
  its first slot only, `0` in the others). The old lock gets the constant line
  `core slots: <Q>/cores` (writers race harmlessly; an old-version waiter prints it). `<holders>` =
  the distinct holder lines of the step that blocks (folder: its record; old lock: its line; gate
  and slots: the gate's record, else the held slots'), joined by `; `, or `holder unknown`.
  `test queue: waited <N>s` after the last step, when any waited.
- **PD-7 Stack name and reaper** (DEC-6). `_compose_project` sets
  `COMPOSE_PROJECT_NAME = stack_name()` = `rp-test-<host6>-<pid>-<hex6>`,
  `host6 = sha256(socket.gethostname())[:6]`. New module
  `rdf_persistence/testkit/containers/reaper.py`: `parse(name) -> (host6, pid) | "old" | None`;
  `dead(entries, host6, alive, now) -> list[str]` (pure: a new-style name of this `host6` whose
  `pid` fails `alive`; an old-style name created more than 6 h before `now`); `reap(run=subprocess.run)`
  lists `docker ps -a --filter label=com.docker.compose.project --format
  '{{.Label "com.docker.compose.project"}}\t{{.CreatedAt}}'`, keeps names starting `rp-test-`,
  and runs `docker compose -p <name> down -v --remove-orphans` per dead one. `alive(pid)`:
  `os.kill(pid, 0)` true, or `PermissionError`. `_compose_project` calls `reap()` before yielding;
  every failure prints `could not reap <name>: <reason>` to stderr and the session goes on.
- **PD-8 Makefile** (DEC-3). Non-CI branch: `export TEST_QUEUE_SLOTS = $(PYTEST_N)`.
  `test-containers: export TEST_QUEUE_SLOTS = 2` and `test-containers: export TEST_QUEUE_MB = 3072`,
  beside the recipe, as `test-seed`'s export (`:295`); recipe lines unchanged.

## Algorithm / approach

Worked example 1 (20 cores, 40 GB free, `S = 17`). A `test-containers` run (fixed 2, 3072 MB)
holds slots 0 and 1. `make test-fast` arrives: gate free, 15 free, keeps `15 − 2 = 13` (slots 2
to 14), budget `40960 − 3072 = 37888` → `37888 // 1536 = 24`, count 13 ≥ 4: starts with `-n 13`,
prints `test queue: 13 workers (20 cores, 15 free, 40960 MB available)`. Slots 15 and 16 stay
free: a second `test-containers` from another worktree starts at once. Alone, `make test-fast`
keeps `wide_max = 15` and starts with `-n 15` (17 before this change).

Worked example 2 (mixed versions). An old-version MWBv2 run holds `pytest.lock` exclusive. A new
run blocks at step 2, prints `waiting for the test queue: mwb2 test 4242 10:11:12` once, starts
when it ends. Reverse: a new run holds it shared; the old run prints `waiting for the test queue:
core slots: …/cores` and waits for every new holder to end.

Worked example 3 (two runs of one worktree). `make test-seed` holds the folder lock; a second
`make test-seed` in the same folder waits at step 1 naming the first; one in another worktree
passes step 1 and collects slots.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Hold the gate while blocking on the folder or old lock | take them before the gate (PD-2) | a run waiting for its own worktree would stall every other worktree |
| Block on one slot with `LOCK_EX` | poll all with `LOCK_NB`, `sleep(1)` | another slot may free first; one blocking slot hides it |
| Reserve every worker's memory (`count × PYTEST_WORKER_MB`) | reserve only `TEST_QUEUE_MB` | workers' memory is already in `MemAvailable` once allocated: counted twice |
| Unlink or truncate slot, gate or old lock files | open `O_CREAT`, overwrite with `pwrite` + `ftruncate` | an unlinked file splits holders onto two inodes |
| Reap a stack of another `host6` or with a live or unreadable `pid` | skip it | a dev container's PIDs live in another namespace |
| Pass the gate descriptor to the command | close it before exec (PD-2 step 6) | the next run would wait for the whole command |

## Error matrix

| Failure | Detected by | Response | Fallback |
|---|---|---|---|
| `Q` cannot be created or a file opened | `OSError` | `cannot open the test queue lock <path>: <error>`, exit 2 | `TEST_QUEUE=off` |
| bad `TEST_QUEUE_SLOTS`, `TEST_QUEUE_MB`, `PYTEST_WORKER_MB` | PD-3 parse | usage line, exit 2, no lock | fix the value |
| `TEST_QUEUE_SLOTS` > `S` | PD-3 | capped at `S` | none needed |
| no `/proc/meminfo` | `read_meminfo` → `None` | no memory cap, as today | none |
| reservation never fits (budget too low with others running) | PD-4 loop | waits until the others end | admitted when alone |
| run killed while collecting or running | kernel | every lock it held is freed | none needed |
| command cannot exec | `OSError` in `_hand_over` | `cannot run …`, exit 127; locks freed on exit | none |
| a record unreadable or empty | `pread` → `""` | counts `reserve_mb=0`, shown `holder unknown` | none |
| `docker` missing or `ps`/`down` fails | non-zero exit or `OSError` | `could not reap <name>: …`, session continues | manual `docker compose -p <name> down -v` |

## Risks / Trade-offs

- **RISK-1** (likely while rolling out, medium): an old-version run waiting exclusive starves while
  new runs overlap, since Linux grants new shared holds past it. Accepted: DEC-8 moves MWBv2; the
  docs tell leads to rebase old worktrees.
- **RISK-2** (possible, low): waiters for the gate are woken in no fixed order, as today. Accepted.
- **RISK-3** (possible, medium): a run admitted in the seconds before the previous run's workers
  allocate overestimates memory. Mitigation: `PYTEST_WORKER_MB` keeps its headroom; `earlyoom`
  remains the backstop. Accepted.
- **RISK-4** (unlikely, low): a reused PID keeps an orphan alive until the next container run.
- **RISK-5** (possible, low): head-of-line: a wide run waiting at the gate for 4 slots blocks a
  container run behind it that free slots would fit (DEC-2); the two reserved slots shorten it,
  since a wide run never holds them.
- **RISK-6** (certain, low): a wide lane alone runs 15 workers on 20 cores, not 17 (DEC-3's
  overlap with `CORE_RESERVE`); fast-lane wall time grows by up to about 13 %. Accepted by the
  developer's answer; folding the two reserves is the developer's call.

### Test cases

| TC | Tier, file | Proves |
|---|---|---|
| TC-0 | unit, `test_run_queue.py` | characterisation, before any change: alone, `@workers` gives `workers(...)` (17 on 20 cores; after 1.2 it is rewritten to `wide_max`, 15, on purpose); `off` opens nothing and keeps `workers(...)`; exit codes 0/2/127 |
| TC-1 | unit, `test_run_queue.py` | `admit` table: elastic floor, `wide_max` (20, 4, 2, 1 cores), the two reserved slots, fixed taking a reserved slot, memory budget, alone, `None` meminfo |
| TC-2 | unit, `test_run_queue.py` (child processes, no sleeps) | a holder of 2 slots and 3072 MB; a `@workers` run starts with `S − 4` workers (13 of 17) and two slots stay lockable |
| TC-2a | same | a wide run holding `wide_max`; a fixed 2-slot run starts at once beside it; a second `@workers` run waits |
| TC-3 | same | all slots held (fixed runs): a run prints the waiting line once, starts when the holder dies, prints `waited` |
| TC-4 | same | same folder waits; another folder does not |
| TC-5 | same | an old-style exclusive holder blocks a new run, and a new run blocks an old-style one |
| TC-6 | same | the command inherits folder, old-lock and slot locks but not the gate; SIGTERM frees all |
| TC-7 | unit, `test_reaper.py` | `parse` and `dead`: dead and live PID, other host, old name under and over 6 h, foreign project |
| TC-8 | unit, `test_reaper.py` | `reap` with a fake `run`: one `down -v` per dead stack; a failing `down` warns and goes on |
| TC-9 | unit, `test_lanes.py` | Makefile exports of PD-8; recipe prefixes unchanged |
| TC-10 | integration, `@manual`, the lead | `make test-containers` in one worktree and `make test-fast` in another start together on this machine |

Rewritten tests: `test_the_holder_line_carries_the_label` and
`test_a_shorter_holder_line_leaves_no_residue` read the record from slot 0 instead of the old lock
(same assertions); `test_the_workers_token_is_replaced_and_announced` and
`test_the_count_line_says_memory_unknown_without_meminfo` assert PD-5's line and `wide_max` (15
on 20 cores, 3 on 8, where `--workers` and `TEST_QUEUE=off` keep 17 and 5). Each stays in the
unit lane that runs it today (`make test-unit`, `test-fast`); none leaves a lane.

## Delivery decisions

None yet.
