# Clarity gate of value-class-mapping

PLAN = `design.md` + `tasks.md`, with the spec deltas and `features/value_class_mapping.feature`.
EPIC readiness (lightweight), 2026-11-29: appetite, why, no-gos and DEC-1 to DEC-8 present; pass.

Attack (planner, before the gate): a class outside the mapper's view (`KeyError` at l.204 today),
a nested class missing from `GeneratedModels`, a triple pointing back at the root, a store that
relabels or skolemises blank nodes, equal literals in a list, a random blank-node order, and the
dumper writing enums otherwise. Each became an error-matrix row, D-2's structural root search,
DEC-5, RISK-1 or T8's stop rule.

- run 1 (planner, clarity-gate skill), 2026-11-29, 9.0/10, pass
  Rubric: actionability 9 (each D-n names the method, its steps and its messages); specificity 9
  (root search, empty list, order and refusals are exact); consistency 9 (DEC in the EPIC, D in the
  PLAN, each said once; the MODIFIED requirement copies the live text with one added clause);
  structure 9 (error matrix, risks, test table T1-T11 with tiers and files); disambiguation 9
  (aggregate path unchanged by a defaulted flag, pinned by T9); reference clarity 9 (line-anchored
  code facts at `9eed2ea1`, `design.md#d-n` per task).
  Gaps folded in before scoring: `value_mapper()` lives in `tests/toy.py` (was "the test file or
  `tests/toy.py`"); T10's serialisation and the meaning of `none` are stated in task 1.3.
  Known, accepted under R-0005 (no re-run): T8 depends on LinkML's dumper (RISK-1, a stop rule in
  1.2); every DEC is proposed, owner to confirm (tasks.md Open issues).

Accepted gaps (`DEC-` ids): none.

- 2026-11-29, after the owner's decisions (DEC-2 changed to a required named root; DEC-7's dumper
  test dropped): D-1, D-2, D-5, the error matrix, RISK-1, T1, T2, T5, T8, the spec delta, the
  feature and tasks 1.1 to 1.4 revised to match. Not re-gated, on the coordinator's instruction
  (R-0005); the changed parts are written to the same level of detail as run 1 scored.
- 2026-11-30, sign-off: the owner accepted every scenario (`features/value_class_mapping.feature`
  and the spec deltas) and RISK-1 to RISK-3. No gate re-run.
