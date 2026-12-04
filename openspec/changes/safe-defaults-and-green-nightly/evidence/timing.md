# Timing run for task 1.1 (D-3, DEC-6)

- Date: 2026-12-04
- Commit: `77001d3f2`
- Test: `tests/generator/unit/test_lock_step.py::test_a_reset_is_accepted_recorded_kept_by_a_plain_run_and_dropped_at_a_new_version`
- Load averages (1, 5, 15 min): before 18.10, 11.59, 13.34; after 27.74, 18.18, 15.54.
- Other sessions may share the machine (the load average shows it), so absolute times are inflated and only the shares mean anything.

## Commands

1. `uptime`
2. `uv run --all-extras pytest "<node id>" -p no:randomly --durations=0 -n 0 --timeout=0 > temp/timing-run.log`
3. `uv run --all-extras python -m cProfile -o temp/lock_step.prof -m pytest "<node id>" -p no:randomly -n 0 --timeout=0 > temp/timing-profile.log`
4. `uptime`
5. `pstats` read of `temp/lock_step.prof`, sorted by cumulative time (`temp/pstats.txt`).

## Wall time

| Run | Exit | Wall time | Detail |
|---|---|---|---|
| 2 (plain, `--durations=0`) | 0 | 55 s | pytest 45.53 s: call 29.29 s, setup 14.58 s, teardown 1.61 s |
| 3 (under cProfile) | 0 | 115 s | profile total 112.6 s; test 103.9 s: call 76.35 s, setup 26.06 s |

## Top 10 cumulative calls (profile run, excluding pytest, pluggy and the test function)

Share is of the test's time under the profile, 103.9 s (setup plus call). "Per call" is the cost of one invocation.

| Function | Calls | Cumtime | Per call | Share of the test |
|---|---|---|---|---|
| `rdf_persistence_generation/cli.py:main` | 5 | 102.4 s | 20.5 s | 98.5 % |
| `rdf_persistence_generation/cli.py:_run` | 5 | 101.1 s | 20.2 s | 97.3 % |
| `rdf_persistence_generation/pipeline.py:generate` | 5 | 96.7 s | 19.3 s | 93.1 % |
| `rdf_persistence_generation/pipeline.py:_run_targets` | 5 | 89.2 s | 17.8 s | 85.8 % |
| `rdf_persistence_generation/pipeline.py:_run_target` | 15 | 89.2 s | 5.9 s | 85.8 % |
| `tests/generator/unit/test_lock_step.py:run` (test helper) | 4 | 76.4 s | 19.1 s | 73.5 % |
| `tests/generator/unit/test_lock_step.py:passes` (test helper) | 3 | 65.2 s | 21.7 s | 62.8 % |
| `rdf_persistence_generation/pipeline.py:write` | 84 | 40.7 s | 0.49 s | 39.2 % |
| `rdf_persistence/schema/services/schema.py:load_schema` | 445 | 33.9 s | 0.08 s | 32.6 % |
| `rdf_persistence_generation/pipeline.py:check` | 75 | 30.1 s | 0.40 s | 28.9 % |

Next in the list: `copy.deepcopy` and `_reconstruct` (about 27 s cumulative over 13 million calls, 15.0 s of own time), the fixture `bootstrapped_template` (1 call, 26.05 s, 25.1 %), `lint_problems` (24.6 s over 15 calls, linkml `lint`), `prefer_application_slots` (22.0 s over 542 calls), `SchemaView.induced_slot` (19.5 s over 54 340 calls). `SchemaView.__hash__` does not appear in the top 60 by cumulative time, so the F-P7-010 suggestion is not borne out.

## Largest single call

The largest single call that is not framework, not the test function and not a repeated wrapper is the fixture `bootstrapped_template` (one invocation): 26.05 s, **25.1 %** of the test (34.1 % of the call phase alone, but it runs in setup). The largest per-invocation cost among the repeated wrappers is `passes` at 21.7 s, 20.9 %. All are below 30 %. The time is spread over many calls (schema loads, deep copies, lint), not held by one.

## Verdict

1.2b not needed (largest single call: `test_lock_step.py:bootstrapped_template`, 25.1 %, below the 30 % threshold)

## The nightly after the merge (task 2.1)

Both runs triggered by hand on `develop` (`gh workflow run nightly.yaml --ref develop`), 2026-12-04.

| Run | `develop` at | Generator job | Tests | Lane time | Result |
|---|---|---|---|---|---|
| 47408569406 | `68e7b6940` (PR #789) | 36 min 33 s | 2 failed, 2744 passed, 1 xfailed | 2150.28 s | red: two BDD scenarios of `test_generation_across_targets.py` past the 120 s cap (design.md D-16) |
| 47422160553 | `e9d227672` (PR #793, D-16) | 25 min 59 s | 2746 passed, 1 xfailed; coverage 97.37 % | 1524.83 s | **green** |

The job's limit is 45 minutes (task 1.2). In both runs the job `example-release` failed, as D-8
expects, until a release moves the first-api example's pin past `v0.28.0`. The unit shards and
their coverage floor were green in both.
