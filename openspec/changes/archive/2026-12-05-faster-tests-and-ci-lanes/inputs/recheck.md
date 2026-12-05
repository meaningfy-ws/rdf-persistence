<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check of the findings

The review read the code at `1431881bb`; this re-check reads `develop` at `78694b38b`
(2026-12-04), in this change's worktree, with Read, grep, `git log`, the installed packages and
`gh run` (read-only). No test was run.

Summary: 22 findings. **13 still open, 4 changed, 4 information only, 1 moved to another EPIC
(F-P2-010 to B14).** Two new facts change the scope: the schema parse has been shared between
service kits since after the durations were recorded, and the repository is public.

| Finding | Verdict | Evidence now |
|---|---|---|
| F-P7-001 per-test service builds, up to 40 % of unit time | **changed** (size unknown) | The fixture is still function-scoped: `tests/unit/api/conftest.py:21-25` (`service`), `:28-31` (`client`), `:34-36` (`scene`). But since `e048b27d0` (2026-11-26, "share one parse of a schema file between service kits") `ServiceKit` takes its view from `service_view` (`rdf_persistence/api/entrypoints/kit.py:236`, `rdf_persistence/schema/services/schema.py:122-157`). The 0.53 s per build dates from 2026-11-09 (`docs/modules/ROOT/pages/develop/index.adoc`, row `tests/unit/entrypoints`) and `.test_durations` from 2026-11-22: both measure the build before the shared parse. What a build costs today is **unmeasured**; the stage 2 go rule of this change depends on measuring it first. Users today: 224 test functions take `scene`, 76 `service`, 61 `client`, 350 of the 361 uses in `tests/unit/api/` (AST count). |
| F-P7-002 scenarios rarely proven many times | info, still true | `tests/audit/scenario-map.csv` (7,100 lines). No action: it is why this change cuts set-up, not tests. |
| F-P7-003 151 feature scenarios also proven by 204 unit tests | still open | Not re-derived (the map's shape is unchanged). Q-11: no drop in this change (assumed). |
| F-P7-004 89 container scenarios also proven at unit | still open | Not re-derived. Q-12: no drop in this change (assumed); F-P1A-026 below. |
| F-P7-006 one parametrised test costs 190 s | still true, **remedy changed** | `tests/unit/api/test_allowed_actions_adversarial.py:112-124`, 54 ids in `.test_durations`. New fact: `_probe` performs the action for real (`:50-66`): a PUT on the book, a DELETE of the book, a PUT of empty grants. Probing every action against one set-up per case (R-2) lets one probe change what the next one sees (a deleted book, emptied grants, a stale ETag), so R-2 as written changes what the test proves. The shared service of R-1 removes its 54 builds instead. |
| F-P7-007 57 tests map to nothing, 46 structure guards | still open | Not changed. Left as an open issue (R-7), little time saved. |
| F-P7-008 `.test_durations` stale | still true | Last commit `6ae9c6432` (2026-11-22); 7,601 ids, 2,828.7 s, all `tests/unit/...`; refreshed only by hand (`Makefile:280-281`). |
| F-P7-009 423 non-slow ids of 2 s or more | still true (unconfirmed) | Same stale data; recorded under parallel load. Re-read after stage 2, never marked from this data. |
| F-P7-011 CI 6 to 10 times slower per test | still true | Feature job: `368 passed ... in 990.25s` (run 47279352717) and `in 569.78s` (run 47283063558). CI runs `-n auto` (`Makefile:81`) on 4-vCPU runners. |
| F-P7-021 adversarial files are a role split | info, still true | No action. |
| F-P0-008 tests 3.2 × the hand code | info | No action. |
| F-P0-009 unit time concentrated in the API tests | still true (stale data) | `.test_durations`: `tests/unit/api` 56 % of the recorded time; re-measured in task 1.1. |
| F-P0-011 generator lane slowest, unrecorded, red | **changed** | Nightly 47249061271 (2026-12-04) green: generator job 19.6 min, `2720 passed, 1 xfailed in 1146.69s`. Still no per-test durations. B1 puts it on PRs in 3 shards split by count. |
| F-P0-012 only the unit tier has durations | still true | `.test_durations` holds no `tests/feature/` or `tests/generator/` id. |
| F-P0-017 nightly unit shards unbalanced | still true | Nightly 47249061271: shard pytest times 373.44 s to 655.60 s (1.76 ×); jobs 6.7 to 11.5 min, 69.5 job-minutes in all. |
| F-P2-003 PR gate 16.8 min, decided at about 3 | still true | Feature job of the last 20 green PR runs (2026-12-03 17:45 to 2026-12-04 06:39 UTC, `gh run view --json jobs`): median 12.35 min, range 9.6 to 17.1. Every other PR job took 4.3 min or less, so the feature job is the gate's wall time: the whole workflow (last job's end minus first job's start, the measure of `design.md#d-1`) took a median 12.55 min over the same 20 runs, 9.57 to 17.05. |
| F-P2-008 merges without the full gate were routine | still true (history) | No code to change. This change shortens the gates; the rule against skipping them is not a test change (B2 records rules). |
| F-P2-010 test-control tooling reversed, ships in the wheel | **moved** to B14 | The P8 backlog row B14 carries F-P7-018 and Q-18 (its packaging); B3 leaves it. |
| F-P2-017 Redis test image floats on a tag | still true | `rdf_persistence/testkit/containers/compose.yaml:58-61`: `image: redis:8` (comment: needs 8.4 or later); Garage and Postgres are pinned by digest (`:51`, `:65`). |
| F-P2-019 generator lane doubled in a week | **changed** | 19.6 min on 2026-12-04, from 27 to 29 min on 2026-12-02. Still no per-file or per-test times. |
| F-P1A-026 every port has a conformance suite | info, still true | `rdf_persistence/testkit/{store,file_store,identity,event_bus,reader}_conformance.py`. Grounds the Q-12 recommendation. |
| S7 one generation in the lock-step tests | already done | Session template `bootstrapped_template`, `tests/generator/unit/test_lock_step.py:90-98`, since `eb7519445` (B1 re-check). |

## New facts that change the scope

1. **The repository is public** (`gh repo view`: `PUBLIC`). GitHub-hosted standard runners cost no
   minutes for a public repository, so Q-13's cost is not minutes. What limits is the account's
   concurrent jobs (20 on the free plan): a PR that runs the CI workflow with 3 feature shards
   and the generator workflow holds about 13 jobs at once.
2. **Spine-only PRs run the whole CI.** `ci.yaml:22-27` ignores `docs/**` and `*.md`; a path glob
   `*` does not cross `/`, so `*.md` matches files at the root only. The three planning PRs of
   2026-12-04 (runs 47283063558, 47282825486, 47282785372; branches `docs/...`) ran the feature job
   for 10.0, 12.7 and 10.4 min on changes under `openspec/` alone.
3. **pytest-asyncio 1.3.0** (`uv.lock`) offers `loop_scope` on fixtures and the ini option
   `asyncio_default_test_loop_scope`; `pytest.ini:22-23` sets the fixture loop scope to `function`.
   A module-scoped async service needs a module loop for its tests too. The repository already
   shares a service per class this way (`tests/unit/api/test_listing_routes_read.py:29-54`, with
   a teardown check that no test wrote), the precedent for stage 2.
4. **pytest-split 0.11.0** writes durations at session end when `--store-durations` is given,
   also in a run that `--splits`/`--group` narrows; with `--clean-durations` the file holds only
   that run's tests (`pytest_split/plugin.py:103-113`, `:188-222`). Disjoint shard files merge by
   key.
5. An earlier audit exists (`tests/audit/report-2026-11-16.md`, `report-2026-11-17-after.md`,
   change `test-suite-grooming`): its P-2 (a cached schema view) and P-3 (the class-shared
   listing service) landed. This change continues that report, it does not restart it.

## Overlaps with changes in flight

- `safe-defaults-and-green-nightly` (B1, planned, not delivered): adds `generator.yaml`,
  `test-generator-ci`, `GENERATOR_SPLITS`, `coverage-combine-generator`, timeouts, and MODIFIES
  `rp-developer-checks` "CI runs the static checks ..." and "A test cannot hang the checks". This
  change builds on B1's text and must archive after it.
- `docs-first-hour` (B15): edits `develop/testing.adoc:101-103` (the PR-gate sentence, F-P0-010),
  `develop/index.adoc`, `nightly.yaml` (job `example-release`) and `tests/unit/tooling/test_lanes.py`.
  Same files as this change's stage 1: whichever merges second rebases.
- `module-size-and-layers`: runs some checks inside `make test-generator`; no file in common
  beyond the generator lane's selection.
- B4 and B5 (shaped in parallel): change many tests after this change; what they need from the
  fixtures is in `design.md#d-7`.
