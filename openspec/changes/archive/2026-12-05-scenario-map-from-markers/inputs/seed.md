# Seeds of scenario-map-from-markers

**Secondary, never deleted or groomed.** The EPIC (`../proposal.md`) is the shaped truth.

## The seed (owner, 2026-12-05)

> Shape and plan scenario-map-from-markers (named in
> openspec/changes/archive/2026-12-04-record-rules-and-decisions, DEC-7; it waited for B3, now
> delivered as archive/2026-12-05-faster-tests-and-ci-lanes). The idea: derive
> tests/audit/scenario-map.csv from test markers instead of keeping it by hand (today it conflicts
> on almost every parallel merge).

## What was read

- `openspec/changes/archive/2026-12-04-record-rules-and-decisions/`: `proposal.md` DEC-7 and its
  no-go "no change to `make check-map` or `refresh-map`"; `inputs/qa.md` Q-16 (option (a): its own
  EPIC, MEDIUM, after B3); `inputs/recheck.md` F-P7-013 (7,062 rows, 63 % at requirement level).
- `openspec/changes/archive/2026-12-05-faster-tests-and-ci-lanes/`: `proposal.md` (DEC-2: R-3 and
  R-4 wait for a map exact enough to name survivors; DEC-7: `make check-map` is the guarantee no
  test vanished), `design.md` (M4).
- `tests/audit/refresh_map.py` (425 lines: refresh mode with rename re-keying, `--check` mode with
  four headings, exits 0 to 5) and `tests/unit/tooling/test_refresh_map.py`.
- `openspec/specs/rp-developer-checks/spec.md`, requirements "The scenario map is in step with the
  suite and the specs" and "Every test is mapped to what it serves".
- `Makefile` (`refresh-map`, `check-map`, `check-all`), `pytest.ini` (`--strict-markers`, markers
  stamped by path, "do NOT add per-file pytestmark"), `tests/conftest.py`
  (`pytest_collection_modifyitems`).
- `docs/modules/ROOT/pages/develop/index.adoc` (the make target rows), `develop/agents.adoc` (line
  80: every test a task adds gets its row).
- skillery `test-suite-care` 3.25.0, `references/scenario-map.md` (the seven columns, confidence,
  `part`, `open change`).

## Measured on `develop` at `e4e97e5d3` (2026-12-05)

| Fact | Value |
|---|---|
| Rows / test files | 7,230 / 580 |
| Levels | requirement 4,492, scenario 1,945, capability 732, none 61 |
| Confidence | high 4,945, medium 2,196, none 61, low 28 |
| Tiers | unit 5,393, generator 1,298, feature 281, integration 234, e2e 13, perf 11 |
| Tests with more than one row | 102 |
| Files whose rows are all the same | 152 |
| Rows that differ from their file's most common row | 4,125 |
| Rows that differ from their file's most common capability and requirement | 2,775 |
| Feature files mapped / with more than one requirement | 43 / 26 |
| Feature rows whose Gherkin title equals the spec scenario | 32 of 281 |
| Evidence holding the word `part` / `open change` | 150 / 14 |
| Rows in test-id order | no |
| Commits touching the map since 2026-11-20 | 254 (two of them "restore … map rows after the rebase") |
| Files with a `pytestmark` today | 2 |
| Open changes whose `tasks.md` mention the map | 44 lines across the 17 open changes |
| `libcst` | installed (transitively), not a declared dependency |
