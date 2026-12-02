# Clarity gate of generator-consumer-schemas

PLAN = `design.md` + `tasks.md`, with `specs/rp-generation/spec.md`. Attack and gate by one
independent reviewer (SMALL); `openspec validate --strict` valid.

- run 1, 2026-12-02, 8.6/10, fail
  Rubric: actionability 9.0, specificity 8.5, consistency 8.0, structure 9.5, disambiguation 8.0,
  reference clarity 8.5. Attack findings, all folded into the PLAN:
  - U1 `is_dotted_name` in `technical_checks.py` would put linkml under `uml`, breaking
    `works-without-the-generate-extra` (`.importlinter` l.130-153): moved to `schema_structure.py`.
  - U2 the stock generator already aliases `class`; `pydantic_split.py` l.475 drops it: D-1 is now
    the one-line fix; the seed is corrected.
  - U3 a slot with a Python alias other than its name breaks the mapper (pre-existing): RISK-4,
    accepted, follow-up issue in task 1.5.
  - U4 a dict with both `class` and `class_` is refused: matrix row, T1.
  - Gaps 5-10: `field_name(name)` signature; T3 both model-shape lines; D-4 title and description;
    one line budget; a `_dotted_package` test; `design.md#d-n` links.
- run 2, 2026-12-02, 9.4/10, pass
  Rubric: actionability 9.5, specificity 9.5, consistency 9.0, structure 9.5, disambiguation 9.5,
  reference clarity 9.5. One remaining gap (proposal Solution outline still placed
  `is_dotted_name` beside `is_python_name`): fixed by the planner.

Accepted gaps (`DEC-` ids): none. Scenarios signed off by the owner on 2026-12-02 (inputs/qa.md Q-3).
