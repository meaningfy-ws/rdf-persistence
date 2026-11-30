# Clarity gate of uml-converter-followups

PLAN = `design.md` + `tasks.md`; no spec delta (`skip_specs`: the output is byte-identical).

- run 1 (planner, full 13-item checklist), 2026-12-01, 8.93/10, pass (R-0005: from 8.8 accepted)
  Rubric: actionability 9 (every PD names the files, signatures and lines it edits; every task its
  files, first test and acceptance); specificity 9 (line numbers at `f3f2819b3`, parameter lists,
  the scan count `2k + kS + 2` against two, the map row text); consistency 9 (each DEC once in the
  proposal, the triage once in `inputs/qa.md`, the PDs cite both); structure 9 (tables for the
  triage, PD-2, anti-patterns, errors and tests; `design.md` under the SMALL budget of 8 192
  bytes); disambiguation 8.5 (last-wins label index and usage order explicit; I-21 gives one
  worked citation and leaves the builder to check the other four ids against the archived
  designs; I-12's type change, `list` to `tuple[int, ...]`, is implied, not written); reference
  clarity 9 (every task links `design.md#pd-n`; the risks link `tasks.md#parallel-work`).
  Minimums for SMALL met: 5 anti-pattern rows (3), 6 error rows (3), 1 worked example (1).
  Checklist: all 13 ticked; item 6 holds with the delivery decisions left to fill.
  Attack (planner, inline: SMALL appetite):
  - a shared `by_label` built with `setdefault` would flip a duplicate label from last to first
    (→ anti-pattern row 1; lineage derived from the same index keeps last-wins);
  - `used_in` regrouped or sorted would change `homes`' order and `min` ties (→ anti-pattern 2);
  - `ctx.classified.elements[...]` writes outside `convert.py` might slip past S7 (→ S7's chain
    walk stops at `ctx.classified`; PD-3 adds the case);
  - S9's helper reads only `ast.Name` targets, so `qea`'s tuple of marks escaped it
    (→ S4, anti-pattern 4);
  - `_check_slots` with more than five parameters would need a new `noqa` (→ five named in PD-2);
  - a changed function at Xenon rank B (→ error row 5, restructure D-5's remedy);
  - the API change's `make generate` conflicting in the 28 manifests (→ tasks.md rebase rule,
    RISK-1).
