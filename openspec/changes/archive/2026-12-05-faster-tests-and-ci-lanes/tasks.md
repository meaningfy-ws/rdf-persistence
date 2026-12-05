> Derives from: EPIC `faster-tests-and-ci-lanes` (proposal.md), backlog B3 of the toolkit critical review. Decisions: DEC-1 to DEC-11 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-8 ([design.md#decisions](design.md#decisions)). Q-10, Q-11, Q-12, Q-13, Q-15 and Q-B3-1 to Q-B3-3 taken as recommended by the lead on the developer's "go ahead, finish", 2026-12-04, overrulable ([inputs/qa.md](inputs/qa.md)). Builds on B1 `safe-defaults-and-green-nightly` (DEC-8). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every builder task: the failing test first, in the tier named, seen red for the reason the test
names; narrow checks `uv run pytest <file>` (the edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Commit body
`Refs: faster-tests-and-ci-lanes <task> <D-n>`. Builders never commit, never run by hand
`make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest
--testmon`; wait for a long command through its completion notice, never `tail --pid`, `tail -f …
| grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv sync` in a
shared worktree. Tasks marked **(lead)** run lanes and are the lead's, alone on the machine
(`uptime` load before and after each run). Two stages, one PR each (MEDIUM); review set for MEDIUM
per `develop/agents.adoc`.

**`rp-manifest.json` inputs.** No task edits an input of generation (the generator package,
`schema.py`, `schema_structure.py`); no `make generate` is needed.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row; each ADDED or MODIFIED scenario of `specs/` is named by at least one row. Builders list
their new test ids; the lead adds the rows (1.8, 2.4).

**Tests moved or rewritten.** None removed, none renamed ([design.md#algorithm--approach](design.md#algorithm--approach)).
Stage 2 renames a fixture parameter in the tests D-5's rule moves; they run in `make test-unit`,
`make check-all` and the nightly unit shards as before. The feature tests run in 3 CI jobs and
nightly; locally in `make test-feature` as before.

## 0. Before the stages

- [x] 0.1 The answers of [inputs/qa.md](inputs/qa.md) folded into proposal.md, design.md and this
  file; the gates logged in [evidence/clarity-gate.md](evidence/clarity-gate.md) (planner,
  2026-12-04). Accept: no assumed answer left; gate at or above 8.8 (R-0005). If the developer
  overrules an answer, the decision it feeds is re-opened before stage 1.
- [x] 0.2 (lead, 2026-12-05: branch `feat/faster-tests-and-ci-lanes-1`, drift in [D-10](design.md#d-10); scenarios signed off, Q-B3-4) Branch `feat/faster-tests-and-ci-lanes` from `develop`; re-read
  [inputs/recheck.md](inputs/recheck.md) on it; `make reindex` (lead). Check that B1 has merged
  (`generator.yaml` on `develop`); if not, 1.4's generator part waits (DEC-8). Accept: facts still
  hold, a drifted one folded in first.

## 1. Stage 1: measure, durations and lanes

Wave A: 1.1 (lead, on `develop`'s head before any change) ∥ 1.3 ∥ 1.6. Wave B: 1.2 (after 1.3:
both edit `Makefile` and `test_lanes.py`) ∥ 1.5 (after 1.3: both edit `ci.yaml` and
`test_ci_workflows.py`). Wave C: 1.4 (after 1.2 and 1.5). Wave D: 1.7 (lead, after 1.2). Wave E:
1.8. After merge: 1.9.

- [x] 1.1 (2026-12-05: `E / T` 0.047, stage 2 struck; run A once per lane, run B not run, `T` from JUnit, all as [evidence/baseline.md](evidence/baseline.md) says) **(lead)** The baseline ([D-1](design.md#d-1), DEC-1). Files: `evidence/baseline.md`
  (new), `tests/audit/report-<yyyy-mm-dd>.md` (new, test-suite-care's template). Runs, into folders
  under `temp/b3/`, `<n>` 1 and 2:
  - run A: `PYTHONPATH=<test-suite-care>/scripts PYTEST_ADDOPTS="-p phase_times --phase-times-out=temp/b3/before-<lane>-<n>/phases.jsonl --no-cov -p no:randomly" make test-unit`,
    and the same with `make test-feature` (`<test-suite-care>` is the installed skill's folder);
  - run B, once: `COVERAGE_CORE=ctrace COVERAGE_FILE=temp/b3/before-B/.coverage PYTEST_ADDOPTS="--cov-context=test" make test-unit`;
    the `coverage.xml` it writes is deleted, never committed.
  Accept: the file holds the load, wall times, `S`, `T`, `B_before`, `B_after`, `E`, `E / T` and the
  go rule's verdict; the 15 costliest fixtures of each lane; the feature lane's set-up share; the
  report lists class 1 proposals only, with this change's decisions as the owner's.

  | TC | Input | Expected |
  |---|---|---|
  | 1.1-a | `S` 410 s, `B` 1,050 → 600, `T` 1,500 s (`E / T` 0.117) | stage 2 runs; `E` written |
  | 1.1-b | `S` 190 s, same `B`, `T` 1,500 s (`E / T` 0.054) | stage 2 struck through, numbers cited |
  | 1.1-c | a test fails or flakes in run A | listed under *Not measured*, in no proposal |

- [x] 1.2 Durations recorded ([D-2](design.md#d-2), DEC-4), after 1.3. Files: `Makefile`,
  `tests/unit/tooling/test_lanes.py`. Make:
  - `STORE_DURATIONS` (empty by default). When set, `test-unit-ci`, `test-feature-ci` and
    `test-generator` add `--store-durations --clean-durations`, and their pytest line keeps the exit
    code and copies whatever pytest wrote, pass or fail:
    `<pytest …>; rc=$$?; mkdir -p temp/durations; cp .test_durations temp/durations/$(STORE_DURATIONS).json; exit $$rc`.
    Unset: the line is as today. [D-9](design.md#d-9): the line first touches
    `temp/durations/.$(STORE_DURATIONS).start`, and the `cp` runs only when `.test_durations` is
    newer than it (`[ .test_durations -nt <marker> ] && cp …`), so a shard whose pytest died copies
    nothing.
  - `durations-combine`: fails "no durations" when `temp/durations/` holds no `.json`; else
    `jq -s add .test_durations temp/durations/*.json > temp/durations.merged && mv temp/durations.merged .test_durations`
    (later files win, so fresh values replace old ones and tests no shard reported keep theirs),
    then prints the id count.
  - `test-durations`: `rm -rf temp/durations`, then `test-unit-ci STORE_DURATIONS=unit`,
    `test-feature-ci STORE_DURATIONS=feature`, `test-generator STORE_DURATIONS=generator`, then
    `durations-combine`. Each run's `--clean-durations` leaves `.test_durations` holding only its own
    tests, so the combine drops ids of vanished tests. `test-durations` runs no pytest itself: it
    leaves `LANES`, `PARALLEL_LANES` and the loop at `test_lanes.py:129`.
  Test first: a test of `test-durations`' recipe (the clean-up, the three calls, the combine, no
  pytest); a test that `test-unit-ci` with `STORE_DURATIONS=x` expands to the two flags, `rc=$$?`, the
  copy to `temp/durations/x.json` and `exit $$rc`, and without it to none of them. Red: no variable.
  Accept: green; the TCs below run by the builder on hand-made files in `temp/durations/` (counts in
  the report).

  | TC | Input | Expected |
  |---|---|---|
  | 1.2-a | `make -n test-unit-ci STORE_DURATIONS=unit-1 GROUP=1` | flags, `rc=$$?`, copy to `temp/durations/unit-1.json`, `exit $$rc` |
  | 1.2-b | `make -n test-unit-ci` | no recording flag, no copy |
  | 1.2-c | base `{"a": 1, "c": 5}`; files `{"a": 2}`, `{"b": 3}` | `{"a": 2, "b": 3, "c": 5}` |
  | 1.2-d | a shard whose pytest fails (a planted failing test, `STORE_DURATIONS=x`) | `temp/durations/x.json` written, make exits non-zero |
  | 1.2-e | empty `temp/durations/` | `durations-combine` fails "no durations", `.test_durations` unchanged |
  | 1.2-f | `STORE_DURATIONS=x`, pytest exits without writing `.test_durations` (D-9) | no `temp/durations/x.json`, make exits non-zero |

- [x] 1.3 Feature shards ([D-3](design.md#d-3), DEC-3). Files: `Makefile`, `.github/workflows/ci.yaml`,
  `tests/unit/tooling/test_lanes.py`, `tests/unit/tooling/test_ci_workflows.py` (new). Make:
  - `FEATURE_SPLITS = 3`; `test-feature-ci` = `test-feature`'s selection and 50 % floor, with
    `COVERAGE_FILE=.coverage.feature$(if $(GROUP),.$(GROUP))`,
    `--junitxml=$(REPO_ROOT)/test-results-feature$(if $(GROUP),-$(GROUP)).xml`, and with `GROUP`
    `--splits $(FEATURE_SPLITS) --group $(GROUP) --splitting-algorithm least_duration --cov-fail-under=0`.
  - `coverage-combine-feature`: three commands, each with `COVERAGE_FILE=.coverage.feature` set:
    `uv run coverage combine`, `uv run coverage xml --include='rdf_persistence/*' -o $(REPO_ROOT)/coverage-feature.xml`,
    `uv run coverage report --include='rdf_persistence/*' --fail-under=50`.
  Workflow `ci.yaml`: job `feature-shard` (`Feature tests ${{ matrix.group }}/3`, `group: [1, 2, 3]`,
  `fail-fast: false`, timeout 30, `make test-feature-ci GROUP=<g>`, upload with `if: always()` of
  `.coverage.feature.<g>` and `test-results-feature-<g>.xml` as `feature-shard-<g>`,
  `include-hidden-files: true`); job `feature` (`Feature tests (coverage floor)`, `needs:
  [feature-shard]`, timeout 15, download `pattern: feature-shard-*`, `merge-multiple: true`,
  `make coverage-combine-feature`). `test_lanes.py`: `test-feature-ci` joins `LANES`,
  `PARALLEL_LANES`, `LANES_WITHOUT_CONTAINERS` and the check at `:129`, not the `not slow` check at
  `:226`. Test first: `test_ci_workflows.py` loads `ci.yaml` with `yaml.safe_load` and fails: no
  `feature-shard` matrix of `FEATURE_SPLITS` groups, no combine job that needs it, a `run:` that is
  not `make <target>`. Accept: green; `make -n` shows the split and `--cov-fail-under=0` with
  `GROUP`, the 50 % floor without; **no test lost**: on this stage's PR the summed `tests` of the
  three `test-results-feature-<g>.xml` equals the count of
  `uv run pytest --collect-only -q -m "feature and not quarantine" tests --ignore=tests/generator --ignore=tests/integration --ignore=tests/e2e --ignore=tests/perf`
  on the same commit (lead, in 1.8).

  | TC | Input | Expected |
  |---|---|---|
  | 1.3-a | `ci.yaml` today | red: no shard matrix |
  | 1.3-b | a matrix of 2 groups with `FEATURE_SPLITS = 3` | red, naming both numbers |
  | 1.3-c | a step `run: uv run pytest` | red, naming the step |

- [x] 1.4 Nightly durations and the cache ([D-2](design.md#d-2), [D-3](design.md#d-3), DEC-4,
  DEC-8), after 1.2 and 1.5. Files: `.github/workflows/nightly.yaml`, `ci.yaml`, B1's
  `generator.yaml` and `Makefile` `test-generator-ci`, `tests/unit/tooling/test_ci_workflows.py`.
  - Every sharded job (nightly unit and feature, PR feature, PR generator) runs
    `actions/cache/restore@v4` before `make`: path `.test_durations`, key
    `test-durations-${{ github.run_id }}`, `restore-keys: test-durations-`.
  - `nightly.yaml`: unit shards `STORE_DURATIONS=unit-<g>`; the `feature-shard` and `feature` jobs of
    1.3 with `STORE_DURATIONS=feature-<g>`; `test-generator` with `STORE_DURATIONS=generator`; each
    uploads `temp/durations/` as `durations-<lane>-<g>` with `if: always()`, `retention-days: 1`.
    Job `durations`: `needs` the three, `if: ${{ !cancelled() }}`, the restore step, download
    `pattern: durations-*`, `merge-multiple: true`, path `temp/durations/`, `make durations-combine`,
    `actions/cache/save@v4` of `.test_durations`, key `test-durations-${{ github.run_id }}`.
  - `test-generator-ci` gains `--splitting-algorithm least_duration`.
  Test first: every job with a `matrix.group` restores before its `make` step; every durations
  upload has `if: always()`; the `durations` job restores before `make durations-combine`, needs the
  three jobs, runs `!cancelled()` and saves with the run-id key. Red: no restore. Accept: green; if
  B1 is not on `develop`, the generator part is a follow-up commit once it is (report it).

  | TC | Input | Expected |
  |---|---|---|
  | 1.4-a | a sharded job without the restore step | red, naming the job |
  | 1.4-b | the restore after `make` | red: order |
  | 1.4-c | `durations` job without `!cancelled()`, or an upload without `if: always()` | red |

- [x] 1.5 Spine-only PRs ([D-4](design.md#d-4), DEC-5), after 1.3. Files: `.github/workflows/ci.yaml`
  (`paths-ignore` gains `openspec/**` and `**/*.md`), `.github/workflows/docs.yaml` (`openspec/**` in
  push and PR paths; a step `make check-spec`), `tests/unit/tooling/test_ci_workflows.py`. Test first:
  `ci.yaml`'s `paths-ignore` holds both globs and no code path (`rdf_persistence/**`, `tests/**`,
  `Makefile`, `pyproject.toml`, `uv.lock`, `.github/**`); `docs.yaml` runs on `openspec/**` with
  `make check-spec`. Red today. Accept: green.

  | TC | Input | Expected |
  |---|---|---|
  | 1.5-a | `ci.yaml` today | red: `openspec/**` missing |
  | 1.5-b | `paths-ignore` with `tests/**` | red, naming it |
  | 1.5-c | `docs.yaml` without `check-spec` | red |

- [x] 1.6 (`redis:8.12`; a service reusing a locally built image is exempt, like `fuseki-b`) The Redis pin ([D-8](design.md#d-8), DEC-9). Files:
  `rdf_persistence/testkit/containers/compose.yaml`, `tests/unit/testkit/test_compose_images.py`
  (new). The digest of the newest `redis:8.x` tag at 8.4 or later, read with
  `docker buildx imagetools inspect redis:<tag>`, the tag in a comment. Test first: every `image`
  (anchors resolved) matches `^[^@\s]+@sha256:[0-9a-f]{64}$`; red on `redis:8`. Accept: green;
  `make test-containers` at stage close passes the Redis adapter's tests.

  | TC | Input | Expected |
  |---|---|---|
  | 1.6-a | `image: redis:8` | red, naming `redis` |
  | 1.6-b | the Postgres anchor `*postgres_image` | resolved, passes |
  | 1.6-c | `image: x@sha256:abc` (short) | red |

- [x] 1.7 (14,182 ids: 11,052 unit, 381 feature, 2,749 generator) **(lead)** Refresh `.test_durations` ([D-2](design.md#d-2)), after 1.2:
  `make test-durations`. Accept: unit (not slow), feature and generator ids; the counts per lane in
  `evidence/baseline.md`; committed in this stage.
- [x] 1.8 (PR #803; the no-test-lost count is read on its CI run, [handover.md](handover.md)) Docs, manual feature, close the stage ([D-8](design.md#d-8)), after 1.1 to 1.7. Files:
  `docs/modules/ROOT/pages/develop/testing.adoc` (PR gate, shards, durations, spine-only PRs),
  `docs/modules/ROOT/pages/develop/index.adoc` (dated rows for the feature shards and
  `make test-durations`), `tests/manual/faster_tests_and_ci_lanes.feature` (the text in
  [design.md#algorithm--approach](design.md#algorithm--approach)). Lead: scenario-map rows; the
  no-test-lost count of 1.3; `make check-all`; `make test-containers`; the review set; the checker;
  PR into `develop`. Accept: `make check-docs` green (checker); `make check-map` green; no consumer
  term in the pages.
- [ ] 1.9 **(lead)** After merge ([D-1](design.md#d-1) M1, M2), into `evidence/ci-times.md`:
  - run the nightly by hand on `develop` twice (`gh workflow run nightly.yaml --ref develop`; the
    schedule reads `main`'s file until the next release); the first saves CI durations, the second
    splits on them; M2 is read on the second;
  - M1 for each of the first 10 green code-PR runs of `ci.yaml`:
    `gh run view <id> --json jobs -q '[.jobs[] | select(.conclusion=="success")] | ((map(.completedAt|fromdate)|max) - (map(.startedAt|fromdate)|min))/60'`;
  - the manual feature's two scenarios recorded (pass or fail, date, run ids).
  Accept: both measured. A miss of either target (M1 median above 7.0 min, M2 above 1.3) goes to the
  owner as an open issue with the per-shard times; nothing else is changed to meet it.

## 2. Stage 2: the shared service (only if 1.1's go rule holds)

If 1.1's verdict is "struck", every task below is struck through citing `evidence/baseline.md`, the
requirement "The router's unit tests share one service per module" is taken out of
`specs/rp-developer-checks/spec.md` in stage 1's PR, and the EPIC closes after 1.9. Wave A: 2.1.
Wave B: 2.2 (after 2.1). Wave C: 2.3 (lead). Wave D: 2.4.

- [x] ~~2.1~~ **Struck** (go rule failed, [evidence/baseline.md](evidence/baseline.md)). The loop test ([D-6](design.md#d-6)). Files: `tests/unit/tooling/test_shared_service_loop.py`
  (new). It runs, with `pytester`, a module of two async tests that take a module-scoped,
  module-loop fixture holding an `asyncio.Event` created in it. Test first: without the hook, red
  with a loop or scope error; then with D-6's hook (i) in its `conftest.py`. Accept: green with
  (i); if (i) cannot turn green, the report says why and the lead takes (ii) to the owner as a
  delivery decision, or strikes stage 2.

  | TC | Input | Expected |
  |---|---|---|
  | 2.1-a | two tests, module fixture, no hook | red: loop or scope error |
  | 2.1-b | the same with the hook | green; both see one object and await its event |
  | 2.1-c | a third test that takes no shared fixture | runs on its own function loop |
  | 2.1-d | a shared-fixture test that also takes a function-scoped async fixture with `loop_scope="module"` | green; without that loop scope, red with a loop error |

- [x] ~~2.2~~ **Struck** (go rule failed, [evidence/baseline.md](evidence/baseline.md)). The shared service ([D-5](design.md#d-5), [D-6](design.md#d-6), DEC-6), after 2.1.
  Files: `tests/unit/api/conftest.py`, `tests/conftest.py` (hook (i), or `pytest.ini` for (ii) once
  approved), the test files whose tests D-5's rule moves (parameter renamed only). Candidates:
  `grep -nE 'list_datasets|graph_stored|"/libraries"|\.store\.|\.files\.|\.kit\.|\.app\.|settings|lifespan_context|signer|event_bus|spans' tests/unit/api/test_*.py`,
  then every test that takes `service`, `client` or `scene` is read, the 9 files of
  [inputs/recheck.md](inputs/recheck.md) (F-P7-001's scan) first. Test first:
  `tests/unit/api/test_shared_service.py` (new): two tests of one module see the same `service` and
  different `scene.tenant`s, red while `service` is function-scoped; through `pytester`, a test that
  changes `service.settings` makes the teardown fail naming `fresh_service`. Accept: green; every
  move listed with its rule number (1 to 4); narrow checks on `test_shared_service.py` and each
  edited file; the whole folder runs in 2.3, not by the builder.

  | TC | Input | Expected |
  |---|---|---|
  | 2.2-a | two tests of one module on `scene` | one service, two tenants |
  | 2.2-b | a test that sets a setting on the shared service | teardown error naming `fresh_service` |
  | 2.2-c | a test that reads `GET /libraries` `total` on the shared service | moved to `fresh_client` (rule 3) |
  | 2.2-d | a test that arms a `FakeStore` fault | moved to `fresh_service` (rule 2) |

- [x] ~~2.3~~ **Struck** (go rule failed, [evidence/baseline.md](evidence/baseline.md)). **(lead)** Measure after ([D-1](design.md#d-1) M3, M4). Files: `evidence/after.md`
  (new), the report's after section. Runs: run A twice and run B once for `make test-unit` as in
  1.1 with `after` in the paths; `overlap.py temp/b3/after-B/.coverage --compare temp/b3/before-B/.coverage`;
  `make test-unit` with `PYTEST_ADDOPTS="--randomly-seed=1"`, then `"--randomly-seed=2"` (in place of
  test-suite-care's reversed file list, which no installed plugin gives; said in the PR). Accept: the
  unit test ids of run A equal before and after; no test that uses `service` listed by
  `overlap.py`; both seeded runs green; M3 against its target; a miss reported to the owner before
  the PR.
- [x] ~~2.4~~ **Struck** (go rule failed, [evidence/baseline.md](evidence/baseline.md)). Docs and close the stage ([D-7](design.md#d-7), [D-8](design.md#d-8)), after 2.3. Files:
  `develop/testing.adoc` (D-5's rule), `develop/index.adoc` (the `tests/unit/api` row, dated). Lead:
  scenario-map rows; `make check-all`; the review set; the checker; PR into `develop` stating
  test-suite-care's residual risk (RISK-2). Accept: `make check-docs` green; `make check-map` green.

## Open issues

Todos the owner sees (R-0012): each says what is to be done and why.

- [ ] R-5: fold the 21 same-file groups into parametrised tables (P7 § 3.4): class 2, about 5 to
  30 s; left for a grooming pass, since it saves seconds (DEC-2).
- [ ] R-7: turn the 46 generator structure guards into configured checks or name them in
  `rp-developer-checks` (F-P7-007): they map to no scenario; little time; may meet
  `module-size-and-layers`' size guard.
- [ ] R-3 and R-4 (F-P7-003, F-P7-004): revisit once B2's per-test scenario markers make the map
  exact enough to name a survivor at `high` (DEC-2, Q-11, Q-12).
- [x] Task 1.2, error row "A shard stops before writing": folded into task 1.2 as
  [D-9](design.md#d-9) (developer, 2026-12-05, Q-B3-4).
- [ ] F-P7-009: after stage 2, confirm alone the non-slow tests still at 2 s or more (test-suite-care
  W-2) before any `slow` mark; the 2026-11-22 data was taken under load.
- [ ] Feature-tier fixtures: if 1.1 shows the feature lane's set-up share above 15 %, shape the
  shared service for the 17 feature files that build `ToyService()` in their world objects.
- [ ] The 66 no-argument `ToyService()` calls in 32 unit files: move those that fit D-5's rule to
  the shared fixture in a later pass; each needs reading (they may control the lifespan).
- [ ] An M1 or M2 miss found by 1.9: a fourth feature shard, or the feature set-up, for the owner.
- [ ] M2 missed (1.9, 2026-12-05): the nightly unit shards spread 1.59 (425.79 s to 675.23 s) on
  the second hand-run nightly 47494756762, which split on the first one's durations; target 1.3,
  baseline 1.76. Per-shard times in [evidence/ci-times.md](evidence/ci-times.md). The cause is not
  measured: find why durations-balanced shards stay uneven (runner variance, set-up per worker
  outside the recorded durations, or tests whose time moves between runs) before choosing a fix;
  the owner schedules it.
- [ ] F-P2-010 and Q-18 (test-control tooling in the wheel): B14's (DEC-11).

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 1.1 ∥ [x] 1.3 ∥ [x] 1.6 · [x] 1.2 ∥ [x] 1.5 · [x] 1.4 · [x] 1.7 · [x] 1.8 · [ ] 1.9 · ~~2.1 · 2.2 · 2.3 · 2.4~~ (struck by 1.1's go rule)

## Verification

Every spec scenario of `specs/` maps to a test in `tests/audit/scenario-map.csv` or to the manual
feature; `make check-all` green at each stage; M1 and M2 measured (1.9); stage 2 run or struck by the
go rule; `openspec validate faster-tests-and-ci-lanes --strict` green.
