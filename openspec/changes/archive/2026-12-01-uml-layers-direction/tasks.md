> Derives from: EPIC `uml-layers-direction` ([proposal.md](proposal.md)). Decisions: DEC-1, DEC-2, PD-1, PD-2.

## 1. Fix

- [x] 1.1 The order test (S1) first: red on the merged order (exit 1), green after. Files:
  `tests/generator/unit/test_uml_passes_pure.py`, `tests/audit/scenario-map.csv`.
- [x] 1.2 `.importlinter` `uml-layers` reordered (PD-1); `make check-architecture` green (S2).
- [x] 1.3 `AGENTS.md` principle 1: the owner's rule and the library's gap (DEC-2, #630).

## 2. Close

- [x] 2.1 Comment on #630 (the library's contract, spec and architecture page); correct and close
  skillery#413.
