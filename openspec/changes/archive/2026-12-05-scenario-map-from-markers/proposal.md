<!-- Parents: record-rules-and-decisions DEC-7 (Q-16 (a)), archived 2026-12-04; F-P7-013 of the
     toolkit critical review; waited for B3 (faster-tests-and-ci-lanes, archived 2026-12-05);
     capability rp-developer-checks. Seeds: inputs/seed.md; answers: inputs/qa.md. -->

# EPIC: Scenario map from test markers

**Golden-thread parents:** `record-rules-and-decisions` DEC-7
(`openspec/changes/archive/2026-12-04-record-rules-and-decisions/proposal.md`, Q-16 (a) of its
`inputs/qa.md`): "the scenario map will be generated from a per-test marker, built in its own later
EPIC, MEDIUM, after B3". Finding F-P7-013 of the toolkit critical review. B3 is delivered
(`archive/2026-12-05-faster-tests-and-ci-lanes`), whose DEC-2 leaves the reductions R-3 and R-4
waiting for a map exact enough to name survivors. Capability `rp-developer-checks`.

**Need served (D-12):** every change that adds or renames a test, here and in MWBv2's work on the
toolkit. No MWBv2 code changes.

**The answers:** one round, [inputs/qa.md](inputs/qa.md), answered by the owner on 2026-12-05.

## Appetite

**MEDIUM.** One capability, the scenario map tooling, with its tests and docs. The marking of 580
test files is mechanical, done by a one-shot script and checked by one equivalence comparison; no
test changes behaviour.

## Why

`tests/audit/scenario-map.csv` holds 7,230 rows written by hand, one or more per test function,
apart from the tests themselves. Every change that adds tests appends rows to the same file, so
parallel branches conflict in it on almost every merge (254 commits touched it since 2026-11-20, two
of them only to restore rows a rebase lost). A rename leaves a stale row and an unmapped id until
someone runs `make refresh-map`. With the mapping on the test, it moves, renames and merges with the
test, and the file becomes an output.

## Solution outline

1. **A `spec` marker** says what a test serves: a capability, optionally a requirement, optionally
   a scenario, or level none with its reason (DEC-2). A test file states its default once
   (`pytestmark`); a test whose mapping differs carries its own marker, which replaces the default
   (DEC-3). A feature module, whose tests pytest-bdd generates, states its scenarios in one table.
2. **`make scenario-map` writes the CSV** from the markers, in the seven columns `test-suite-care`
   reads, in a fixed order. The file stays committed; it is never edited by hand, and a merge conflict
   in it is resolved by running the target (DEC-4).
3. **`make check-map` checks the markers and the file**: every check it makes today, plus a committed
   file that differs from what the markers generate.
4. **Two stages** (DEC-5). Stage 1 adds the marker and the generator, accepts the committed row of a
   test that has no marker yet, and marks every mapped test with a one-shot script in a slot the
   coordinator clears; open branches keep merging with hand rows. Stage 2 marks what late merges left
   unmarked, then removes the hand-row path, `make refresh-map` and the script.

**Success:** after stage 1's marking, the generated map holds the same rows as the hand map before
it (test, level, capability, requirement, scenario, confidence; evidence aside), checked by
comparison. After stage 2, a branch that adds or renames tests changes the map only through
`make scenario-map`, and no hand row remains.

## Key decisions

- **DEC-1** (record-rules-and-decisions DEC-7): the map is generated from a marker on each test.
  Not re-opened here.
- **DEC-2** (Q-1): the marker is `pytest.mark.spec(capability, requirement="", scenario="", *,
  confidence="high", part=False)`, or `pytest.mark.spec(none="<reason>")` for level none. The level
  follows from the arguments given. `confidence` is written only when it is not `high`. The evidence
  text of the hand map is not carried into code: the generated row's evidence is `marker`, with
  `; part` when `part=True`, or the reason then `; marker` for level none; the last hand map is kept in this change's
  `evidence/`. Rejected: evidence as a marker argument (7,230 strings in test code); per-test
  markers only (7,230 decorators where 4,125 suffice).
- **DEC-3** (Q-1): a module's `pytestmark` is its default; the `spec` markers on a test (or its class)
  replace it, never add to it; several markers on one test give one row each.
- **DEC-4** (Q-2, the owner chose against the recommendation): the generated CSV is committed. It is
  written only by `make scenario-map`; `make check-map` fails when it differs from the generated
  text. Rejected: an untracked file written on demand (recommended for having no conflict at all; the
  owner keeps the map readable in the repository and in each PR's diff).
- **DEC-5** (Q-3): two stages with a hybrid map in between, so an open change's hand rows keep
  their meaning until stage 2; a branch whose map conflicts with the marking marks its own new tests
  instead (wording revised after the PLAN's attack, 2026-12-05: the marking re-sorts the file, so
  "no rework" held only for branches that did not touch it). Rejected: one stage that switches at
  once.
- **DEC-6** (Q-4): the tooling stays in `tests/audit/` and `tests/conftest.py`; none of it enters the
  wheel (B14 owns test tooling in the wheel, faster-tests-and-ci-lanes DEC-11).

## Rabbit-holes

- **Re-mapping while migrating.** The script copies each row as it is, `low` confidence and level
  choices included. Improving rows (the 63 % at requirement level) is later work, now possible
  one test at a time.
- **Gherkin tags as markers.** pytest-bdd turns tags into markers, but requirement and scenario names
  hold spaces. The feature module's table is used instead.
- **A merge driver for the CSV.** GitHub's merge ignores local drivers; the rule "regenerate, never
  hand-merge" plus `check-map` is enough.
- **Requirement ids.** Markers carry requirement names, as the rows do; ids for requirements are a
  spec-format change, not this one (RISK-2).

## No-gos

- No test's behaviour, name, tier or selection changes; the only test edits are marker lines.
- No change to the map's seven columns or their meaning for `test-suite-care`.
- No row re-graded or re-mapped during the migration.
- No code in `rdf_persistence/` or `rdf_persistence_generation/`, and nothing in the wheel (DEC-6).
- No hand edit of the generated CSV after stage 1's marking.
- No consumer terms in tests, tooling or pages.

## Reconciliation (final, 2026-12-05)

Stage 1 delivered in #842 (tasks 1.1 to 1.6, released in 0.32.0); stage 2 delivered in #850
(tasks 2.1 and 2.2, and 2.3's gates, review and demo); archived in the close PR.

| Shape item | State | PR | Delivered as / differs because |
|---|---|---|---|
| Outline 1: the `spec` marker, default and override (DEC-2, DEC-3) | delivered | #842 | `tests/audit/spec_markers.py`, closest node wins (D-2), TC-1 to TC-4 |
| Outline 1: a feature module's scenario table | delivered | #842 | `SPEC_SCENARIOS` applied from `tests/conftest.py` through `apply_scenario_table`; title checks in the plugin; TC-5 (red run not seen, DD-4) |
| Outline 2: `make scenario-map` writes the CSV (DEC-4) | delivered | #842 | split over three modules (DD-2); fixed form D-4; guard D-9; TC-6 to TC-9a, TC-11, TC-12 |
| Outline 3: `make check-map` checks markers and the file | delivered, narrowed | #842 | *Malformed markers*, *Not generated*; no row counts in `--check`, *Stale rows* left empty until stage 2 (DD-3) |
| Outline 4: stage 1 marking script | delivered | #842 | `tests/audit/mark_from_map.py`, TC-10; re-run limits S3 (2.1 marks late tests by hand); a file with no default got no `import pytest` (S4) |
| Outline 4: the marking of about 580 files, in a slot the coordinator clears | delivered | #842 | 593 files, 3,789 functions, 291 table entries, after B10 stage 1 merged (DD-1); the generation started from a header-only map (DD-5); B14 stage 3's ten tests marked by hand after it merged first (D-8) |
| Success: generated map equals the hand map (M-1) | delivered, as sets | #842 | `evidence/equivalence.md`: equal as sets of projections; one pair of identical mappings became one row (DD-6); the eight `(part: …)` rows got `part=True` in #850 (S5, DD-7) |
| Docs: `develop/index.adoc`, `agents.adoc`, `testing.adoc` | delivered | #842 | as task 1.5; pages name the change where stage 1 and 2 differ |
| What Changes: `tests/conftest.py` registers `spec` | delivered, moved | #842 | `spec` is registered in `pytest.ini` only; `tests/conftest.py` gains one import and one call |
| What Changes, not listed but changed | delivered | #842 | `tests/audit/map_generation.py`, `tests/audit/map_form.py` (DD-2); `tests/unit/tooling/test_mark_from_map.py`; `tests/unit/tooling/test_lanes.py` (its `refresh-map` test now checks `scenario-map` and the alias) |
| What Changes: `tests/audit/scenario-map.csv` regenerated, `CHANGELOG.md` | delivered | #842 | 7,310 rows, all from markers; entry under *Changed* |
| Stage 2, 2.1: late hand rows marked by hand | delivered, nothing to mark | #850 | develop held no hand row (`rows kept from the map: 0`); S5 taken instead (`evidence/equivalence.md`) |
| Stage 2, 2.2: no hand rows; rule 2, re-keying, `--moved`, `--base`, `refresh-map`, the script removed | delivered | #850 | as planned, plus L2-1, L3-1, L3-2 (DD-7, DD-8): the model in `tests/audit/map_model.py`; TC-9b replaces TC-9a; *Stale rows* dropped (DD-3); `refresh-map` left only in history and the living spec this archive replaces (DD-8) |
| Stage 2, 2.3: gates, review, demo, archive | delivered | #850, close PR | `make check-all` green once; full end-of-epic review, nothing Critical, so no fix pass; demo run live and accepted (`evidence/acceptance.md`, DD-9); the Test plan's `@manual` feature file not written (DD-9) |
| Success: no hand row after stage 2 | delivered | #850 | `make check-map` in step on the rebased head (7,335 rows, 7,218 tests) |
| Under the floor | open | - | S1 to S4 and both reviews' findings below Critical (design.md); four follow-up boxes in tasks.md *Open issues*, for a follow-up change |
| Impact: skillery `test-suite-care` issue (RISK-3) | offered | - | offered to the owner at the close |

---

## What Changes

- `tests/audit/spec_markers.py` (new): reads the `spec` markers of the collected items.
- `tests/audit/refresh_map.py`: generates the map from markers (stage 1: plus the committed rows of
  unmarked tests); `--check` adds the freshness comparison and the marker errors. Stage 2 removes
  the hand-row path, the rename re-keying, `--moved` and `--base`.
- `tests/audit/mark_from_map.py` (stage 1, removed in stage 2): the one-shot marking script.
- `tests/audit/map_model.py` (stage 2, new): the map model and the records JSON's writer and reader,
  moved out of the plugin (L3-1, L3-2).
- `tests/conftest.py`: registers `spec`; applies a feature module's scenario table.
- `pytest.ini`: the `spec` marker registered; the `pytestmark` comment names `spec` as the
  exception.
- About 580 test files: a `pytestmark` line and per-test `spec` decorators; of the 50 pytest-bdd
  modules, those whose scenarios differ from their default: a table.
- `Makefile`: `scenario-map` (new); `refresh-map` kept in stage 1 as an alias, removed in stage 2.
- `tests/audit/scenario-map.csv`: regenerated (evidence column becomes `marker…`, row order fixed).
- Docs: `develop/index.adoc`, `develop/agents.adoc`, `develop/testing.adoc`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: the scenario map is generated from `spec` markers and checked against
  them; a test is mapped by its marker.

## Impact

- Tests: the marker lines in about 580 files; `tests/unit/tooling/test_refresh_map.py` and a new
  `tests/unit/tooling/test_spec_markers.py`.
- Open changes: a task that says "add the map rows" adds markers after stage 2; until then either
  works (DEC-5).
- skillery: `test-suite-care` describes a hand-built map; an issue is offered to the owner (RISK-3).
- **MWBv2:** none.
