# Clarity gate of scenario-map-from-markers

The PLAN pair (`design.md` + `tasks.md`), attacked and then scored by fresh reviewers (subagents
with no part in writing it) using the full `clarity-gate` checklist and rubric.

run 1, 2026-12-05, 8.4/10, fail, fresh reviewer
run 2, 2026-12-05, 9.2/10, pass, the same fresh reviewer on run 1's gaps and the attack's fixes
(actionability 9.5, specificity 9, consistency 9, structure 9, disambiguation 9, reference clarity
9.5); its three minor gaps folded in after the run: the `marker` token defined as
`(^|; )marker(;|$)` with a TC-9a case; D-6 states that the delta spec is the stage 2 state; Example
2's count made N. Counts it found different: 110 rows flagged by the `part` rule (40 unflagged,
not 28 as C4 says), 68 files without `import pytest` by its rough search (66 in D-7); the script
lists both at run time.

## The attack (2026-12-05), folded in before run 2

Each finding was checked against the PLAN or the repository before it was fixed.

| # | Finding | Fix |
|---|---|---|
| C1 | After marking, every test has a module default, so stage 1 would drop an open branch's hand row and emit the default; nothing catches it | D-6 order: own marker, then hand row (evidence without `marker`), then module default; every generated row's evidence holds `marker`; *Hand rows replaced*; TC-9a; error-matrix row; anti-pattern |
| C2 | Marking rewrites every evidence cell and re-sorts: every branch that touched the map conflicts once | RISK-1 and D-8 restated; proposal DEC-5 wording revised (logged there) |
| C3 | The 20 % guard's key was unstated; whole-row comparison would refuse the first run | D-9: counts vanished test ids; TC-12 |
| C4 | 28 of 150 `part` words are not partial-coverage flags; M-1 did not see `part` | token rule in D-7; flagged and unflagged lists for the lead; `part` in the M-1 projection; RISK-7 |
| C5 | 22 exact duplicate rows; a set comparison hides them | duplicates dropped (D-4, D-7) and reported; M-1 compares multisets |
| C6 | Six files have no one-row function, so no default | D-7: no `pytestmark`; TC-10 |
| other | duplicate Gherkin titles in a module; a `"` in evidence; 66 files without `import pytest`; `test_timeouts.py` parses `pytestmark` | D-5 "duplicate title"; `repr()` in D-7; import placement in D-7; `test_timeouts.py` stays green (test plan) |

## Run 1 gaps (8.4) and the fixes

| # | Gap | Fix |
|---|---|---|
| 1 | Feature module counts wrong (41/11/43) | Context: 50 modules, 48 `scenarios()`, 23 `@scenario` in 6; proposal corrected |
| 2 | `scenario-map` with a malformed marker undefined | error matrix: listed, not written, exit 5 |
| 3 | Who reports an unknown title | D-5: the plugin, from the collected titles |
| 4 | M-1 blind to `part` | M-1 projection holds `part` (C4) |
| 5 | No default when no one-row function | D-7 step 1 (C6) |
| 6 | Fate of `--collect` and stdin | D-1: `--records FILE`; stdin dropped |
| 7 | `scenario-map` recipe and `--base` | 1.3 names the recipe; 2.2 drops `--base` |
| 8 | Tasks not deep-linked; "a copy" vague | tasks link each D-n; 1.4 runs on `tmp_path` copies only |
| 9 | One worked example | Example 2 (feature table and a kept hand row) |

Scenarios signed off by the owner, 2026-12-05 (delta spec and design.md TC-1 to TC-12).
