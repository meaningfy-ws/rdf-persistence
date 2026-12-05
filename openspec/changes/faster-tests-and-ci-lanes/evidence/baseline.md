# Baseline of faster-tests-and-ci-lanes (task 1.1)

Measured on 2026-12-05 by the lead, on `develop` at `9e2de5aa6`, in a detached worktree with no
change of this EPIC. Each run used test-suite-care's `phase_times` plugin, `--no-cov` and
`-p no:randomly`. The machine was shared: other sessions held its load between 12 and 46 on 20 cores
during the morning. Both lanes ran through the test queue, so no other rdf-persistence lane ran at
the same time.

## Verdict: stage 2 is struck

| Quantity (D-1) | Value |
|---|---|
| `S`, summed set-up of `tests/unit/api/conftest.py::service` | 344.7 s |
| `B_before`, builds of `service` (one per test that takes it) | 678 |
| `B_after`, distinct (module, worker) pairs among them | 224 |
| `E = S × (1 − B_after / B_before)` | 230.8 s |
| `T`, the unit lane's summed time per test | 4,950.7 s |
| `E / T` | 0.047 |
| Go rule `E ≥ 0.10 × T` (495.1 s) | **fails** |

A second run would not change the verdict. Even if sharing removed all of `S` (344.7 s), it would
stay below the 495.1 s the rule needs. RISK-1 came true: the shared schema parse (`e048b27d0`)
had already taken most of what sharing the service would save. A build costs about 0.51 s today,
about what the old figure of 0.53 s measured.

Stage 2's tasks are struck in `tasks.md`. The requirement "The router's unit tests share one
service per module" is taken out of `specs/rp-developer-checks/spec.md` in stage 1's PR.

## The lanes

| Lane | Tests | Wall | Summed per test (`T`) | Summed fixture set-up | Set-up share |
|---|---|---|---|---|---|
| `make test-unit` | 11,319 (11,317 passed, 1 skipped, 1 xfailed) | 580.1 s | 4,950.7 s | 1,096.2 s | 22 % |
| `make test-feature` | 381 passed | 110.3 s | 708.7 s | 241.9 s | 34 % |

The feature lane's set-up share is above the 15 % that the open issue *Feature-tier fixtures*
names. Its `world` fixture alone takes 172.5 s over 194 builds. That open issue now applies; it
stays the owner's to schedule.

Costliest fixtures, unit lane (summed set-up, builds): `service` 350.4 s, 690; `scene` 171.3 s,
581; `toy` 107.4 s, 267; `world` 85.1 s, 480; `library` 59.3 s, 58; `toy_session` 32.9 s, 307;
`guarded` 27.0 s, 159; `collaboration` 26.5 s, 228; `shelf` 26.3 s, 115; `crowd` 23.2 s, 2;
`measures` 22.9 s, 5; `books` 20.9 s, 328; `reviewed` 16.0 s, 24; `shared` 12.3 s, 4; `authored`
10.8 s, 19.

Costliest fixtures, feature lane: `world` 172.5 s, 194; `run` 44.9 s, 167; `generated` 23.6 s, 7;
`lib` 0.8 s, 15. Every other fixture took under 0.1 s in all.

## How it was measured, and what departs from task 1.1

- **`T` comes from JUnit XML, not from the phase file.** A second process opened the phase file in
  write mode during the unit run, so its phase lines were lost: null bytes, then a tail. The
  per-worker fixture files were intact. `T` is the sum of each test case's `time` in the lane's
  JUnit report, which counts set-up, call and teardown. Teardown makes `T` slightly larger than
  D-1's set-up plus call, which lowers `E / T` a little. It cannot change a verdict that misses by
  half.
- **Run A ran once per lane, not twice.** As shown above, a second unit run cannot change the
  verdict.
- **Run B (coverage contexts) did not run.** It only feeds stage 2's comparison (`overlap.py
  --compare`), and stage 2 is struck.
- **Commands** (in `.worktrees/b3-baseline`, `<s>` being test-suite-care's `scripts` folder):

  ```
  PYTHONPATH=<s> PYTEST_ADDOPTS="-p phase_times --phase-times-out=temp/b3/before-unit-1/phases.jsonl --no-cov -p no:randomly" make test-unit
  PYTHONPATH=<s> PYTEST_ADDOPTS="-p phase_times --phase-times-out=temp/b3/before-feature-1/phases.jsonl --no-cov -p no:randomly --junitxml=temp/b3/before-feature-1/junit.xml" make test-feature
  ```

## Not measured

No test failed or flaked in either run. The generator lane was not measured here; task 1.7
records its durations.

## No test lost in the feature shards (task 1.3)

On PR #803's CI run 47489387560, the three feature shards ran 128, 127 and 126 tests (381), with no
failure, error or skip. The lane collects 381 on the same commit:
`uv run pytest --collect-only -q -o addopts="" -m "feature and not quarantine" tests --ignore=tests/generator --ignore=tests/integration --ignore=tests/e2e --ignore=tests/perf`.
The combined feature coverage of `rdf_persistence` was 77 %.

## Durations recorded (task 1.7)

`make test-durations` ran on the branch from 06:50 to 07:06 UTC on 2026-12-05, 969 s of wall time
at a load of 13 to 17. It wrote 14,182 ids, where the file before held 7,601 unit ids from
2026-11-22:

| Lane | Tests recorded | pytest time |
|---|---|---|
| unit, not slow (`test-unit-ci`) | 11,052 | 426.1 s |
| feature (`test-feature-ci`) | 381 | 99.9 s |
| generator (`test-generator`) | 2,749 | 201.0 s |

The first two attempts failed. They surfaced a test-isolation bug: GNU make exports its
command-line variables (`STORE_DURATIONS`, `GROUP`) to the recipe's environment, so the lane tests'
own `make -n` calls saw recording turned on. It is fixed in `test_lanes.py`, commits `3d1ba9329` and
`a31d1f7f0`. Both failed attempts restored the committed file, as D-12 W7 intended.
