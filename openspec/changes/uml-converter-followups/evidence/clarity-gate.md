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

- run 2 (planner, full 13-item checklist, after the owner changed DEC-2 and the scope grew to
  LARGE), 2026-12-01, 8.83/10, pass (R-0005: from 8.8 accepted; no further run)
  Rubric: actionability 9 (each split names its target layer, its submodules and the functions
  each takes; each task its files, its red-first test and its acceptance); specificity 8.5 (lines
  and statements per module, the 300-line threshold, the contract names and layers; a few rows of
  PD-7 name a range of helpers, `_admit` to `_collect_outside`, `_placed_once` to `_assigned`,
  rather than each one); consistency 9 (each DEC once in the proposal, the module map once in the
  design, the triage once in `inputs/qa.md`); structure 9 (module map, split table, anti-patterns,
  error matrix and tests as tables; `design.md` 15 766 bytes, under the LARGE budget of 16 384);
  disambiguation 8.5 (edges per split, the transition rule for modules not yet split, the cycle
  remedy; the split sizes are estimates the size guard checks, not measured); reference clarity 9
  (every task links `design.md#pd-n`; the risks link `tasks.md#parallel-work`).
  Minimums for LARGE met: 7 anti-pattern rows (5), 8 error rows (5), 3 worked examples (3).
  Checklist: all 13 ticked; item 6 holds with the delivery decisions left to fill.
  Attack (planner, inline):
  - the AST guards glob `uml/*.py`, so a module moved into a sub-package would pass unseen
    (→ stage 1's recursive guards, S6, anti-pattern 1);
  - the documented `uml.qea.read_qea` and the console script's target break on a move
    (→ DEC-10, the how-to and changelog in 3.1, `pyproject.toml` in 2.1, RISK-3);
  - two new siblings importing each other: `toolkit_slots` and `member_roles` share
    `_toolkit_names`; `entries` and `statechart` share `Drawn` (→ PD-7's Edges column: each shared
    piece sits in the module the other imports);
  - the `layers` contract while the split modules still sit at `uml/` top level (→ PD-6: they
    stay outside the layers and both contracts name them until their stage; no moved service
    imports one);
  - the reader's records out of order after the split (→ Example 2: one orchestrator, same calls,
    the sort of problems kept in `read`);
  - a split that still leaves a module over 300 lines (→ S5, error row 4);
  - GitNexus CRITICAL by moved-symbol count at every move stage (→ PD-8: the owner decides first).
