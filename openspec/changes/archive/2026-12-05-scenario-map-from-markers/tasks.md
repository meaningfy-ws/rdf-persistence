> Derives from: EPIC `scenario-map-from-markers` (proposal.md), parent `record-rules-and-decisions` DEC-7. Decisions: DEC-1 to DEC-6 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-9 ([design.md#decisions](design.md#decisions)). Answers: [inputs/qa.md](inputs/qa.md), owner, 2026-12-05. Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every builder task: the failing test first, in the tier named, seen red for the reason the test
states; then green; then `make lint check-quality` once, in the background. Every builder brief
carries the guards of `AGENTS.md` § Working here word for word (`develop/agents.adoc#brief`). No
builder runs the marking script on `tests/`, `make scenario-map`, `make refresh-map` or
`make check-map`: the lead does (1.6, 2.1). Review set and checker as `epic-delivery` sets them for
MEDIUM. TC ids: [design.md#test-plan](design.md#test-plan).

## 1. Stage 1: markers, generation, marking (branch `feat/scenario-map-from-markers-1`)

- [x] 1.1 Builder: `tests/audit/spec_markers.py`, the collection plugin
  ([D-1](design.md#d-1-markers-are-read-by-a-collection-plugin)), the closest-node rule
  ([D-2](design.md#d-2-the-closest-node-with-a-spec-marker-wins)) and the marker-to-row function
  ([D-3](design.md#d-3-a-marker-becomes-a-row)); register `spec` in `pytest.ini` and name it in the
  `pytestmark` comment as the one per-file marker allowed besides `slow`. Tests TC-1 to TC-4 in
  `tests/unit/tooling/test_spec_markers.py`. Accept: TC-1 to TC-4 green; `--strict-markers` accepts
  `spec`.
- [x] 1.2 Builder (after 1.1): the feature scenario table in `tests/conftest.py`'s
  `pytest_collection_modifyitems`, and the plugin's title check
  ([D-5](design.md#d-5-a-feature-modules-scenario-table)). Test TC-5. Accept: TC-5 green;
  `tests/unit/tooling/test_markers.py` unchanged and green.
- [x] 1.3 Builder (after 1.1): `tests/audit/refresh_map.py` generates from the plugin's records with
  the hybrid order ([D-6](design.md#d-6-stage-1s-hybrid-map)), the fixed form
  ([D-4](design.md#d-4-the-files-form-is-fixed)) and the guard
  ([D-9](design.md#d-9-the-removal-guard)); `--collect` becomes `--records`; `--check` gains
  *Malformed markers* and *Not generated* and runs the existing checks on the generated rows;
  generation also lists *Hand rows replaced*; the run prints the two row counts; exit codes as the
  [error matrix](design.md#error-matrix). `Makefile`: new target `scenario-map` with the recipe
  `uv run python -m tests.audit.refresh_map --base $(BASE)`; `refresh-map` becomes a prerequisite-only
  alias of it; `check-map` unchanged. Tests TC-6 to TC-9a, TC-11, TC-12; `test_refresh_map.py` re-fed
  with records. Accept: those TCs green; each scenario of the delta spec has a TC, the DEC-3 scenario
  checked on a test with no hand row.
- [x] 1.4 Builder (after 1.1 and 1.2): `tests/audit/mark_from_map.py`
  ([D-7](design.md#d-7-the-marking-script)), run only on `tmp_path` copies in its tests. Test TC-10
  in `tests/unit/tooling/test_mark_from_map.py`. Accept: TC-10 green, every shape it lists included.
- [x] 1.5 Builder (docs, after 1.3): `develop/index.adoc` (rows of `scenario-map`, `check-map`,
  `refresh-map` as an alias), `develop/agents.adoc` (line 80: a new test gets a `spec` marker, then
  `make scenario-map`; the conflict rule of [D-8](design.md#d-8-merges-after-stage-1)),
  `develop/testing.adoc` (a short "Mapping a test" section: the marker forms of D-3, default and
  override of DEC-3, the feature table of D-5); move each page's `:page-checked:`. Accept:
  `make check-docs` green (checker).
- [x] 1.6 Lead: ask the coordinator for the marking slot; merge `develop`; copy the map to
  `evidence/scenario-map-before.csv`; run the script, read its `part` lists, then `make format`, then
  `make scenario-map`; write M-1 ([design.md#algorithm--approach](design.md#algorithm--approach)) to
  `evidence/equivalence.md`. Then `make check-all` once in the background, the review, fixes,
  `make check-all` again, PR into `develop`. Accept: M-1 holds; green CI; the PR body lists the
  unplaced tests and the D-8 rule for open branches.

## 2. Stage 2: no hand rows (branch `feat/scenario-map-from-markers-2`)

- [x] 2.1 Lead (on the coordinator's go, after stage 1 merges): merge `develop`; mark by hand the
  tests whose rows were kept from the map (late merges), not by re-running the script (S3, review
  L2-2: on a marked tree it recomputes the default and adds no table entry); M-1 for them,
  appended to `evidence/equivalence.md`. Accept: *rows kept from the map* is 0.
- [x] 2.2 Builder (after 2.1): remove rule 2 of D-6, `renames`, `git_renames`, `--moved`, `--base`,
  the `refresh-map` target, `mark_from_map.py` and its test; `scenario-map`'s recipe drops `--base`;
  TC-9b replaces TC-9a; `develop/index.adoc` and `develop/agents.adoc` drop `refresh-map` and the
  stage 1 note. Accept: TC-9b green; no `refresh-map` outside `openspec/changes/archive/` (Grep).
- [x] 2.3 Lead: `make check-all` once, the review, fixes, `make check-all` again, PR into `develop`;
  after it merges, the close PR: `openspec archive scenario-map-from-markers --yes`,
  `make fix-spec-links`, and the offer to the owner of a skillery issue for `test-suite-care`
  (RISK-3). Accept: green; the living spec holds the two modified requirements.

## Roadmap

- [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] 1.6 · [x] 2.1 · [x] 2.2 · [x] 2.3

(1.2 and 1.3 in parallel after 1.1, in separate worktrees; 1.4 after 1.2; 1.5 after 1.3.)

## Verification

Stage 1: M-1 in `evidence/equivalence.md` and `make check-all` green. Stage 2: no hand row,
`make check-all` green, `openspec validate scenario-map-from-markers --strict`.

## Open issues

From stage 1's review (design.md, *Under the floor*), for the owner to take into 2.2 or leave:

- [x] L2-1 (done in 2.2, DD-8): feed the `check-map` row tests (`ROW_CASES`, `_check`) from marked records, not hand
  rows; 2.2 must rewrite them anyway when rule 2 goes, and today the marker path through `--check`
  is unproven.
- [x] L3-1 (done in 2.2, DD-8): move the map model (`MapRow`, `SpecMarker`, `Record`, `Problem`, `marker_to_row`) out of
  the pytest plugin into its own module, so a model change does not reach every test session
  through `tests/conftest.py`.
- [x] L3-2 (done in 2.2, DD-8): one reader of the records JSON beside its writer (`to_document`, `read_document`).
- [x] S5: decide whether the eight `(part: …)` rows get `part=True`. Yes, done in 2.1 (DD-7).

From stage 2's full review (design.md, *Under the floor (stage 2)*), all below Critical, left for a
follow-up change of the map tool; the owner decides when:

- [ ] Robustness: type-check marker arguments and `part` (L1-1, L4-3); catch a missing `--records`
  or `--map` file (L1-2, L4-4); a per-run records file and temp map (L4-1, S1, L3-11); print
  pytest's output on a failed collection (L4-2); a timeout on the collection (L4-5). Why: a bad
  marker or a typo now ends in a traceback or a misleading exit code.
- [ ] Tests: a `--check` case for a map whose rows match but whose order or form differs (L2-9);
  drop the constants-only test (L2-11). Why: D-4's fixed form is unguarded in `--check`.
- [ ] Structure: move `apply_scenario_table` out of the plugin module (L3-7); a `map_check.py` for
  the check rules (L3-8, L3-5); fold `check` into `checked` (L3-9); one home for `LEVELS`,
  `CONFIDENCES` and the plugin option (L3-10); `Record.table` and the JSON round trip (L3-12);
  the mangled docstring line (L3-13). Why: `refresh_map.py` still has two reasons to change.
- [ ] Docs: `testing.adoc#mapping` example, the four `none` reasons, marking one parametrised case
  (L5-1, L5-5); the `check-map` and `scenario-map` help lines (L5-2, L5-3); a `questions.adoc`
  entry (L5-4). Why: a contributor learns the reasons only from a failing `check-map`.
