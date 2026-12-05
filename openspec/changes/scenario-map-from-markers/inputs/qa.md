# Questions and answers of scenario-map-from-markers

**Secondary, never deleted or groomed.** One round, asked by the planner to the owner on
2026-12-05; each question gave the options and one recommendation.

## Round 1 (2026-12-05): answered

| Q | Answer | Becomes |
|---|---|---|
| Q-1 Marker shape | File default + per-test override (recommended) | DEC-2, DEC-3 |
| Q-2 Commit the generated CSV? | **Committed, regenerated** (not the recommendation) | DEC-4 |
| Q-3 How the migration lands | Two stages, hybrid (recommended) | DEC-5 |
| Q-4 Appetite; scenarios and risks | MEDIUM; the listed scenarios and RISK-1 to RISK-3 stand (recommended) | Appetite, spec scenarios, RISK-1..3 |

### Q-1. What shape should the per-test marker take?

- File default + override. **Recommended.** `pytestmark = pytest.mark.spec(cap, req)` per file;
  `@pytest.mark.spec(cap, req, scenario)` on a test overrides it; stacked markers for a test that
  serves several scenarios; `spec(none="tooling")` for level none; a `confidence` argument only when
  not `high`; the evidence text is not carried into code, the last hand map is kept frozen in this
  change's `evidence/`.
- Per-test marker only (7,230 decorators).
- As the first, with the evidence string as a marker argument.

Correction after the answer: the question said 2,775 tests would need their own marker; that counts
only tests whose capability and requirement differ from their file's. With the file default set to
the file's most common whole row, 4,125 tests carry their own marker. The choice does not change.

### Q-2. Should the generated `tests/audit/scenario-map.csv` be committed?

- Not committed. **Recommended:** removes the merge conflict; `make scenario-map` writes it on
  demand; needs a skillery issue, as `test-suite-care` expects the map in the PR.
- Committed, regenerated: kept in git and written by a make target; a conflict is resolved by
  regenerating. **Chosen.**

Consequence: the map is now an output, so `make check-map` fails when the committed file differs
from what the markers generate (as `check-generated` does for generated code), and a merge conflict
in it is resolved by `make scenario-map`, never by hand (DEC-4).

### Q-3. How should the migration land, with 17 open changes in flight?

- Two stages, hybrid. **Recommended.** Stage 1: the marker, the generator, a `check-map` that takes
  markers first and the committed row for an unmarked test; a one-shot script marks every mapped
  test, in a slot the coordinator clears. Stage 2: mark the tests late merges left unmarked, then
  drop the hand-row path and `refresh-map`.
- One big bang.

### Q-4. Appetite, and do the scenarios and risks stand?

- MEDIUM, as DEC-7 of `record-rules-and-decisions` sized it; tooling stays in `tests/audit`, not in
  the wheel. **Recommended.**
- LARGE.

Scenarios proposed and kept: the generated map equals today's map row for row (but the evidence
column); a renamed test keeps its mapping with no edit; an unmarked test fails `check-map`; a marker
naming an unknown requirement fails; a test's own marker overrides its file's default; stacked
markers give one row per scenario; level none keeps its four reasons; feature tests take their
scenario from the marker table of their module; two branches that add tests merge with no map edit
by hand.

Risks proposed and kept: RISK-1 the migration conflicts with in-flight branches (likely, medium);
RISK-2 a requirement rename now edits markers in several files (`check-map` names each); RISK-3
`test-suite-care` describes a hand-built map (a skillery issue).
