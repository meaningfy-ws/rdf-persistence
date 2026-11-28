# Clarity gate of `model-reference-docs`

run 1, 2026-11-28, 8.8/10, pass (R-0005: 8.8 is good enough). Scored by the planner on
`design.md` + `tasks.md`; not re-read by an independent scorer.

Readiness check of the EPIC (lightweight), 2026-11-28: problem, appetite, no-gos and decisions
present.

Revision, 2026-11-28: the developer answered round 1 (`inputs/qa.md`); Q-3 chose the roles table
against the recommendation. DEC-6, design D-9, T14 to T16, S5 and S6, RISK-8 and RISK-9 added; the
revised part was attacked once (two targets sharing a folder, folded into RISK-9). The gate is
re-run on the revised PLAN by the coordinator's choice; until then run 1 stands for the unrevised
part only.

## Gaps known

- D-1 leaves the view-models' slot names to the implementer (only the template reads them).
- The exact wording of the role details is fixed by the worked example and the golden file.
- The consumer's render check (Antora build) is outside this change.

## Scenario sign-off

- 2026-11-28: the developer signed off the scenarios of round 1.
- Pending, with the gate result: the roles scenarios (spec requirement "The reference shows the
  roles of the roles file beside the schema"; features S5 and S6).

## Run 2

run 2, 2026-11-28, 9.1/10, pass (fresh reviewer). Scored 8.4 on the PLAN as handed over; the gaps
below were fixed in `design.md`, `tasks.md` and `proposal.md`, then the fixed parts re-scored once.

- D-4 called `WORKFLOWS_FOLDER` new with the value `"workflows"`; it exists in `uml/workflows.py`
  as `"workflows/"` and builds workflow IRIs. Fixed: moved unchanged, slash kept.
- D-2 read `schema_path` inside `__post_init__`, which has none. Fixed: the folder of
  `self.schema.source_file`, as `mermaid.py`; noted that linkml 1.12.1's `DocGenerator` already
  forwards the import map. Verified: `DocGenerator(str(path), directory="", importmap=...,
  mergeimports=False)` opens the toy; its `cardinality` is the one the Mermaid generator calls.
- D-3 "not stored" re-read the annotation; DEC-4 asks for one derivation. Fixed: reuse
  `checks.boundary.technical_classes`. Added how a link's expanded IRIs map to class names and the
  pointer's CURIE (`curie_for`). DEC-4 listed "not stored" after "part", against D-3 and the spec;
  fixed in `proposal.md`. Verified on the toy: every role agrees with the diagram's stereotype.
- RISK-7 named tasks 1.3 to 1.5, but only 1.5 carried the freshness escape; 1.3 (config, manifest,
  `uml/`) and 1.4 (`schema_structure.py`, a `schema*.py` input) also make every manifest stale.
  Fixed in both tasks and in RISK-7.
- Task 1.3 named the roles-file readers by a grep only. Fixed: the six readers listed
  (`tests/toy.py`, `assignees_world.py`, four docs pages); none in the Makefile or pyproject.
- D-9 did not say what happens to a role named at two levels. Fixed: two rows, same transitions.

Left to the developer: `design.md` is 26.5 KB against the clarity-gate skill's MEDIUM budget of
12 KB (`assets/design-budgets.json`); the repository's pinned schema sets no limit and every
archived design is 35 KB or more. Not trimmed: halving it would drop the worked examples, the test
list or the error rows the tasks cite.
