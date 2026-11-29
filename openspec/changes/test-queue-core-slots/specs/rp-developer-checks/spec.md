## MODIFIED Requirements

### Requirement: Heavy test runs queue on the machine

Every make target that runs a parallel test lane, `make test-containers` and `make test-seed` SHALL
run its pytest command through the test queue, which shares the machine's core slots (the cores
minus 3 on a machine of more than 6 cores, else the cores) among the runs of one user across every
repository on the machine. A run with `-n @workers` SHALL take the free slots except two, which it
SHALL always leave free, and SHALL start once it holds 4 slots (the slots less two, at least 1, on
a machine of fewer) and memory for as many workers, or as soon as no other run holds a slot. Any other run SHALL hold `TEST_QUEUE_SLOTS` slots (default 1) and, when
`TEST_QUEUE_MB` is set, start only once that much memory is available beyond the reservations of
the other runs, unless no other run holds a slot. `make test-containers` SHALL hold 2 slots and
reserve 3072 MB. One run SHALL collect slots at a time, and a run that cannot start
SHALL hold no slot while it waits. Two queued runs in the same working
folder SHALL NOT run at the same time. A queued run SHALL also hold the earlier version's lock
file shared, so that a run of the earlier version and a run of this one never overlap. A run that
waits SHALL say once whose runs hold what it waits for (folder, command, process, start time), and,
when it starts, how long it waited. Everything a run holds SHALL be released when it ends, however
it ends. A named-file run (`uv run pytest <file>`) and `make test-changed`'s own runs SHALL NOT
queue.

#### Scenario: a container run and a lane side by side
- **GIVEN** 20 cores, 40 GB available, and `make test-containers` running in one worktree
- **WHEN** `make test-fast` starts in another worktree
- **THEN** it starts without waiting, pytest starts 13 workers, and two slots stay free

#### Scenario: a narrow run beside a wide one
- **GIVEN** 20 cores, 40 GB available, and `make test-fast` running alone in one worktree
- **WHEN** `make test-containers` starts in another worktree
- **THEN** it starts without waiting

#### Scenario: a narrow run beside a waiting wide one
- **GIVEN** 20 cores and queued runs holding all but 5 slots, and `make test-fast` waiting for
  its 4 slots and the 2 it leaves free
- **WHEN** `make test-containers` starts in another worktree
- **THEN** it starts without waiting

#### Scenario: a wide run holds all it may
- **GIVEN** a session running `make test-fast` that holds every slot but the two it leaves free
- **WHEN** another session of the same user starts `make check-all` in another repository on the
  same machine
- **THEN** the second prints `waiting for the test queue:` with the first run's folder and its
  target `test-fast`, once, and its first lane starts only after the first run ends

#### Scenario: the same folder
- **GIVEN** `make test-seed` running in a worktree
- **WHEN** `make test-fast` starts in the same worktree
- **THEN** it waits for the seed, naming it, although slots are free

#### Scenario: an earlier version's run
- **GIVEN** a run of the earlier queue holding its lock
- **WHEN** a queued run of this version starts
- **THEN** it waits until that run ends, and a run of the earlier queue started while this one
  runs waits for it

#### Scenario: a run is killed
- **GIVEN** a queued run that holds slots
- **WHEN** its process is killed
- **THEN** the next waiting run starts without any manual clean-up

#### Scenario: a narrow run
- **GIVEN** queued runs that hold every slot
- **WHEN** a builder runs `make test-changed` or `uv run pytest <file>`
- **THEN** it runs at once

### Requirement: The unit and feature tests run in parallel

`make test` SHALL run the unit and feature tests on several worker processes (`pytest-xdist`) with
the same coverage floor as before. The worker count SHALL be the number of core slots the run
holds (at most the slots less the two it leaves free), and no more than the available memory, less the reservations of the other runs, divided by
`PYTEST_WORKER_MB` (default 1536), at least 1, counted when the run leaves the queue; `PYTEST_N`
SHALL override it and SHALL be the number of slots the run holds.

#### Scenario: make test
- **WHEN** `make test` runs
- **THEN** pytest reports several workers, every test passes and coverage is measured over all of them

#### Scenario: the worker count
- **GIVEN** a machine with 20 cores, 40 GB available, no `PYTEST_N` and no other queued run
- **WHEN** `make test-fast` runs
- **THEN** pytest starts 15 workers (the 17 slots less the two a wide run leaves free)

#### Scenario: little memory available
- **GIVEN** a machine with 20 cores, 12 GB available, no `PYTEST_N` and no other queued run
- **WHEN** `make test-fast` leaves the queue
- **THEN** pytest starts 8 workers, and the run says so
