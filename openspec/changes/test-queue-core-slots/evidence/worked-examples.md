# Worked examples: test-queue-core-slots

Moved out of `design.md` to keep it within its budget; the rules are `design.md#decisions`.
`S` = slots (17 on 20 cores while `CORE_RESERVE` is 3), `wide_max = S − 2`.

1. **A container run, then a lane** (20 cores, 40 GB available). `make test-containers` (fixed 2,
   3072 MB) holds slots 0 and 1. `make test-fast` arrives: `free = S − 2 = 15`, others hold, so
   `keep = min(wide_max, free − 2) = S − 4 = 13`; `budget = 40960 − 3072 = 37888`,
   `37888 // 1536 = 24`; `count = 13 ≥ 4`: admitted, `-n 13`, line
   `test queue: 13 workers (20 cores, 15 free, 40960 MB available)`. Two slots stay free.
   Alone, `make test-fast` keeps `wide_max` = 15 (17 before this change).
2. **A wide run waiting, a container run arriving** (PD-4). Others hold `S − 5` slots; 5 are free.
   `make test-fast` tries: `keep = 5 − 2 = 3 < floor 4`: refused; it lets the gate and the 5 slots
   go and sleeps 1 s. `make test-containers` takes the gate, finds 5 free, keeps 2: admitted. The
   wide run's next attempt finds 3 free, `keep = 1`: refused again, until 6 are free at once.
3. **Mixed versions** (PD-2, DEC-7). An old-version MWBv2 run holds `pytest.lock` exclusive. A new
   run blocks at step 2, prints `waiting for the test queue: mwb2 test 4242 10:11:12` once, and
   starts when it ends. Reverse: new runs hold it shared; the old run prints
   `waiting for the test queue: core slots: …/cores` and waits for every new holder to end.
4. **Two runs of one worktree** (DEC-5). `make test-seed` holds the folder lock; a second
   `make test-seed` in that folder waits at step 1 naming it; one in another worktree collects
   slots.
5. **The reaper** (PD-7). Boot id `3f2a9c10-…`, PID namespace inode `4026531836`. Projects:
   `rp-test-3f2a9c10-4026531836-81234-a1b2` (pid 81234 dead): removed;
   `rp-test-3f2a9c10-4026532301-81234-c3d4` (another namespace): kept, whatever its pid;
   `rp-test-77e0b1aa-4026531836-500-e5f6` (earlier boot): kept; `rp-test-1a2b3c4d`, oldest
   container `2026-11-28 19:02:11 +0100 CET`, now `2026-11-29 10:00 +0100`: older than 6 h,
   removed.
