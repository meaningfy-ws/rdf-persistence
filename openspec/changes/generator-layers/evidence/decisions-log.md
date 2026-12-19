# Decisions log: generator-layers

## 2026-12-19, owner ("as you recommend")

- DEC-13 to DEC-17 accepted, the cut of the shared namespace constant (DEC-17) among them.
- Still open: Q-2, the spec scenario with no test (RISK-6), and the invariants INV-1 to INV-4.

## 2026-12-19, PLAN session (planner)

- DEC-13 to DEC-17 added as the planner's choices, each open to the owner's overrule.
- DEC-9 re-shaped by DEC-17: the shared LinkML namespace constant is cut from this EPIC and goes
  back to #695. Why: both ways to share it break something already decided. `checks` importing
  `uml.services.schemas.LINKML_PREFIX` adds the first dependency of the rest of the generator on
  the converter; `uml/` importing from `checks` changes `uml/`, a no-go. The other DEC-9 items
  stay.
- DEC-16 records that #695's kind enum for `Entry` is not taken: DEC-9 did not list it.
- Found while planning: DEC-12 and Q-2 said stage 1 touches no file the client work edits and
  that the EPIC rebases once. `client-for-servers`' `tasks.md` edits `steps.py` (`_client_folder`,
  `_write_typescript`), which stage 1 splits.

## 2026-12-19, gate run 1 revision (planner)

- DEC-12 and Q-2 corrected to the facts above: a rebase is possible in both stages. Q-2's
  options and its recommendation (a) are unchanged; only its reason changed. Q-2 stays open for
  the owner.
- The header's "Not planned" line, "Neither exists yet" and the Appetite's "every task edits a
  manifest input" corrected to the PLAN (tasks 1.1, 1.2 and the docs tasks edit no input).
