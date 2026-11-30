# Seed: uml-converter-restructure

Secondary record (never groomed or deleted). The EPIC (`../proposal.md`) is the shaped truth.

## Sources read, 2026-11-30, at `develop` 6d5187e5

- Issue #343 (the deferred restructure of #229) and its three comments: `aggregate-composition`
  took three items (DEC-13 there, PR #448); `session-and-converter-structure` folded two more
  (DEC-8 there, PR #545) and listed what stays open.
- `openspec/changes/archive/2026-11-24-converter-hardening/proposal.md` DEC-1 (the deferral) and
  its no-gos.
- `openspec/changes/archive/2026-11-25-generator-module-cycles/proposal.md` DEC-4 (one module per
  package, no merge) and its Rabbit-holes (the import-graph code; `choose_homes` and
  `shared_edges` stay).
- `openspec/changes/archive/2026-11-28-aggregate-composition/` (boundary geometry no longer read).
- `openspec/changes/archive/2026-11-30-session-and-converter-structure/` (proposal, design D-14 to
  D-17, tasks, evidence): the format of this PLAN and the floor its end-of-epic review left.
- The code under `rdf_persistence_generation/uml/` (20 modules, 6145 lines), the tests under
  `tests/generator/unit/test_uml_*.py`, `.importlinter`, `tests/unit/testkit/test_model_guard.py`,
  the `Makefile` (`generate`, `check-generated`, `check-freshness`, `refresh-golden`), one
  `rp-manifest.json` (69 inputs, 20 of them converter modules).
- The owner's brief for this planning session (rules R-0002, R-0003, R-0005, R-0012, R-0014; the
  success check: generated output byte-identical plus the existing generator tests).

## The seed, as the issue states it

1. One owner for package paths, exclusion, admission and the association-class test: the reader
   (`qea.py`) emits each package's path and exclusion once, instead of `qea.py` and `modules.py`,
   `classes.py`, `links.py` each owning them (D-22 W-2).
2. Converter passes return values the next pass takes as arguments, instead of filling `Context`
   in an order nothing enforces.
3. `Usage` (`slots.py`) and `Composed` (`mixins.py`): generate them, or record why not (D-24).
4. Split `slots.py` (multiplicity, shapes, XSD typing, shared-slot homes, toolkit-slot reuse);
   move the import-graph code out of `convert.py`; the boundary geometry out of `qea.py`.
5. Shared helpers (`annotation`, `description_of`) imported across peer passes; the "no note" rule
   written three times; an import contract stating the converter passes are pure.
6. Indexes for the repeated scans on a large model (S-3).

Plus, from `session-and-converter-structure` D-17's floor: the association direction rule written
in both `aggregates.py` and `links.py` (belongs to item 1).
