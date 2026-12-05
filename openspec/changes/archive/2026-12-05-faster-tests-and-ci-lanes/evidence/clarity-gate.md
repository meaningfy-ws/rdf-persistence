# Clarity gate of faster-tests-and-ci-lanes

The PLAN pair (`design.md` + `tasks.md`), scored by the planner with the full 13-item checklist and
the 6-criterion rubric of `clarity-gate`, after an attack on the PLAN (below). Acceptance at 8.8 or
above (R-0005): small gaps folded in, no second run.

run 1, 2026-12-04, 8.93/10, pass (R-0005, 8.8 or above), planner's own run
run 2, 2026-12-04, 8.55/10, fail, fresh reviewer; every item folded in (below)
run 3, 2026-12-04, 9.23/10, pass, the same fresh reviewer re-scored after the fixes, each checked
against the repository (actionability 9.5, specificity 9.5, consistency 9, structure 9,
disambiguation 9, reference clarity 9); one minor gap left as a todo in `tasks.md` § Open issues

## Fresh reviewer (2026-12-04), 8.55, and the fixes

Each item was verified in this worktree before it was fixed.

| # | Finding | Verified | Fix |
|---|---|---|---|
| B1 | A failed shard lost its durations: make stops on pytest's failure before the copy; the upload had no `if: always()`; `jq -s add temp/durations/*.json` replaced the file, so a red nightly cached a partial one | true | 1.2: `<pytest>; rc=$$?; mkdir -p temp/durations; cp …; exit $$rc`; 1.4: uploads `if: always()`, the `durations` job restores the cache first; `durations-combine` merges onto `.test_durations` (`jq -s add .test_durations temp/durations/*.json`); TCs 1.2-c to 1.2-e; D-2; spec scenario "a failed shard" rewritten |
| B2 | M1 escalated only above 9.0 in D-1 but on any 7.0 miss in 1.9; M2 "on the two nightlies" ambiguous, the first splits on local durations | true | one miss rule (D-1, 1.9); 7.0 derived in D-1 (11.85 ÷ 3 × 1.3 + 0.5 + 1.0 = 6.6); M2 read on the second nightly; manual feature updated |
| G1 | No check that the feature shards lose no test | true | 1.3 accept: summed JUnit `tests` of the 3 shards = `--collect-only` count with the lane's selection; error row |
| G2 | `COVERAGE_FILE` scope in `coverage-combine-feature` unstated | true | 1.3: set on `combine`, `xml` and `report` |
| G3 | `test-durations` could read stale files | true | 1.2: `rm -rf temp/durations` first |
| G4 | `design.md` 17.5 KB, above LARGE's 16 KB | true | commands and make/workflow details moved into tasks 1.1 to 1.9 and 2.1 to 2.3; `design.md` now 11,248 bytes, under MEDIUM's 12,288 |
| G5 | Baseline 12.35 and 12.55 unnamed | true | proposal and D-1 name the feature job (12.35) and the workflow wall time (12.55) |
| G6 | tasks.md line 1 gate reference not a link; Wave D said after 1.2, task 1.7 after 1.2 and 1.3 | true | linked; both say after 1.2 (which follows 1.3) |
| F | The `pytestmark` rationale was false: `pytest.ini:46-48` is about tier markers; `test_listing_routes_read.py:30` puts a loop mark on a class | true | D-6 keeps the hook, reason: it edits no test file; anti-pattern row removed |

After the fixes: 6 anti-pattern rows, 15 error-matrix rows, 4 worked examples (MEDIUM minimums met).

## Scores

| Criterion | Weight | Run 1 | Why not 10 |
|---|---|---|---|
| Actionability | 0.25 | 9 | The Redis digest and the loop mechanism are chosen in delivery, each by a stated rule (D-8, D-6) |
| Specificity | 0.20 | 9 | Every threshold is a number (go rule 10 %, M1 7.0 min, M2 1.3, M3 ± 30 %); per-test costs are unmeasured by design and say so |
| Consistency | 0.15 | 8.5 | The EPIC's success line repeats D-1's targets (R-0003 asks the EPIC to state them); the MODIFIED requirement copies B1's unarchived text (stated in design.md Context) |
| Structure | 0.15 | 9 | Tables for the rule examples, TCs, errors, risks; D-2 and D-5 are lists |
| Disambiguation | 0.15 | 9 | D-5's four-point rule is exhaustive for the fresh fixture, everything else shared; a test matching two rules moves once |
| Reference clarity | 0.10 | 9 | Every task links its `design.md#d-n`; file:line throughout |
| **Weighted** | | **8.93** | |

Minimums for MEDIUM met: 8 anti-pattern rows (4 needed), 23 error-matrix rows (4), 4 worked examples
(2: the go rule, the fixture rule, a spine-only PR, the moved tests). Checklist: items 1 to 12 pass;
item 13 passes with the consistency note above.

**Budget:** `design.md` was about 30 KB at run 1, 17.5 KB after the answers, and 11,248 bytes after
the fresh reviewer's G4, within the MEDIUM budget of 12,288 (`clarity-gate/assets/design-budgets.json`).

## Attack on the PLAN (planner, before the gate)

| # | Counterexample | Where it went |
|---|---|---|
| A1 | `_probe` performs the action (PUT, DELETE, empty grants), so R-2's "set up once, probe every action" changes what the test proves | DEC-2 drops R-2; R-1 covers its builds |
| A2 | A module fixture is rebuilt on every worker its tests land on (`--dist loadgroup`, 17 local workers), so `S / T` overstates the saving | Go rule on `E = S × (1 − B_after / B_before)`, D-1 |
| A3 | The scheduled nightly runs `main`'s workflow file; the durations job would not run until a release | D-2 last bullet; task 1.9 runs it by hand on `develop` |
| A4 | A test on the module loop that takes another function-loop async fixture gets objects of another loop | D-6 bullet; TC 2.1-d; error row |
| A5 | The shared service's teardown sees only settings and routes; a change to `kit` attributes passes it | D-5 rule 1 covers it by reading; the two seeded runs; RISK-2 residual |
| A6 | Every shard fails: `jq` on an empty folder | `durations-combine` fails "no durations"; error row |
| A7 | A planning PR that also edits code would skip CI if the filter were per directory | `paths-ignore` skips only when every file is ignored; RISK-7, spec scenario |
| A8 | `test-durations` is in `test_lanes.py`'s lists and checked to ignore `tests/generator`; recording the generator lane through it breaks that check | D-2: it calls the three CI targets and leaves `LANES` |
| A9 | Builders cannot run 100 files after the conftest change | 2.2's accept: narrow checks on edited files; the lead's 2.3 runs the lane |
| A10 | The 0.53 s build and `.test_durations` predate the shared schema parse (`e048b27d0`) | DEC-1, RISK-1: measure first |

## Gaps folded in (no re-run, R-0005)

| # | Gap | Fold-in |
|---|---|---|
| G1 | Empty durations folder unhandled | D-2 combine fails first; error row |
| G2 | 2.2 asked a builder to run the whole folder | narrow checks only; the lead's 2.3 |

No gap accepted as a `DEC-`; none open. The developer signs off the scenarios of
`specs/rp-developer-checks/spec.md` and the manual feature in design.md when answering the open
questions (task 0.1).
