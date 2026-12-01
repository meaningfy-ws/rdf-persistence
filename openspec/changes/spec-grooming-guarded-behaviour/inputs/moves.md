# Moved sentences of spec-grooming-guarded-behaviour (DEC-8)

<a id="moves"></a>Each SHALL sentence of `rp-developer-checks` that stage 2 moves or splits, its new
home and what DEC-8 rewrote. Task 2.6 checks the archived specs against this table. Moved here
from `design.md` to keep it within its byte budget.

Old: a SHALL sentence of `rp-developer-checks`, by its opening words. Home: **tk** `rp-testkit`,
**dc** `rp-developer-checks`, with the requirement's key letter. Change: what DEC-8 rewrote.

| Key | Old sentence | Home | Change |
|---|---|---|---|
| H1 | "Every make target that runs a parallel test lane, … through the test queue, which shares …" | dc heavy lanes (targets); tk queue (sharing, formula) | split; "the test queue" named by its module |
| H2–H4 | "A run with `-n @workers` SHALL take …", "Any other run …", "… `TEST_QUEUE_SLOTS=<min>-<max>` …" | tk queue | none |
| H5 | "`make test-containers` SHALL be such a run, 2 to 6 slots …" | dc heavy lanes | none |
| H6–H9 | "One run SHALL collect …", "Two queued runs …", "A run that waits …", "Everything a run holds …" | tk queue | H9 adds "exit with its command's status" (`test_a_free_lock_execs_the_command_and_keeps_its_exit_code`) |
| H10 | "A named-file run … SHALL NOT queue" | dc heavy lanes | none |
| P1 | "`make test` SHALL run … on several worker processes …" | dc lanes worker count | the count by reference to tk |
| P2 | "The worker count SHALL be … `PYTEST_WORKER_MB` …; `PYTEST_N` SHALL override …" | tk queue | subject "a run with `-n @workers`" |
| L1 | "`make test-seed` SHALL run every unit and feature test …, slow …, without coverage" | dc lead seeds | adds "through the test queue, its own data file" (`test_lanes.py` rows) |
| L2–L3 | "… and record which code each test executed …", "… unless a green seed … is reused" | tk seed swaps; dc lead seeds (reference) | subject "the testkit's seed" |
| L4 | "The recorded data SHALL replace the previous data only when the run completed …" | tk seed swaps | adds 128+n, 130, 127 and the swap with no run (`test_selection_data.py` names) |
| C1–C2 | "`make test-seed` SHALL delete the seed files …", "When the deletion fails …" | tk seed cycle | `make test-seed` → "the seed" |
| R1–R6 | "`make test-seed` SHALL first look for a seed …" and the five after it | tk reuse | `make test-seed` → "the seed" |
| M1–M2 | "After every test, a test process SHALL clear …", "`TEST_RELEASE=off` …" | tk memory | "with the testkit's memory plugin enabled" |
| B1 | "A `PYTEST_CHANGED_N` that is not an integer … SHALL end `make test-changed` …" | tk bad count | → "the planner"; adds "before any git call" (test name) |
| S1 | "`make test-changed` SHALL NOT synchronise …" | dc does not synchronise | none |
| S2 | "When it falls back …, it SHALL print its hints … before the fallback reasons" | tk hints | "it" → the planner |
| T1 | "… the selection SHALL NOT change the recorded data, so the same changes select the same tests" | tk planner | "the same changes and the same selection data SHALL give the same plan" |
| T2 | "… selection data SHALL count as absent when the installed packages differ …" | tk planner | adds "missing or damaged" (`test_check_*` names) |
| T3 | "Selected folders and the selection by recorded execution SHALL run in parallel; … files alone … one process" | tk planner | none |
| T4 | "Parallel runs of `make test-changed` SHALL use at most `PYTEST_CHANGED_N` workers (default 4)" | dc tests of changed (default 4); tk planner (default: the layout's `default_workers`) | split by owner of the value |

The `rp-testkit` planner's listing, exit statuses, fallback exit 75 and stderr hints are new
sentences, from `changed_tests.py`'s docstring and the names of `test_changed_tests.py`. The moved
scenarios rename `make test-seed`, `make test-changed` and `make test-fast` the same way; "nothing
changed" stays in dc, the planner's own is "no changed path" (`design.md#d-3`).
