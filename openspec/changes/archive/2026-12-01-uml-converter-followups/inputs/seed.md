# Seeds of uml-converter-followups (secondary; never deleted or groomed)

Captured 2026-12-01 by the planner (a subagent; the owner was not reachable). Code read on
`origin/develop` at `f3f2819b3`.

## The owner's brief

Plan one change, `uml-converter-followups`, for issue #590: the review findings that
`uml-converter-restructure` (#580, #585, #589) left under the floor. Go item by item against the
code on `origin/develop`: still open, plan it or drop it with a reason. Behaviour must not change:
the success check is byte-identical generated output (the characterisation goldens the restructure
recorded, the existing goldens, `make check-generated`) plus the generator tests. For the
efficiency items, say how a gain is shown, or recommend skipping the measurement with a reason.
Decisions with options and one recommendation, at least: split `aggregates.py` (845 lines) and
`qea.py` (946 lines) now or not, and along which seams; whether the efficiency items need a
measurement; the order of the stages. Appetite SMALL or MEDIUM; cut the rest to no-gos.

Every file of `rdf_persistence_generation/` is an `rp-manifest.json` input, so each building task
runs in its own worktree and runs `make generate` there. The scenario map is strict. No other
running session edits the UML converter: `toy-service-without-workarounds` edits the API schema and
runs `make generate`; `batch-class-reads` edits the library's `aggregates.py`, a different file.

## Sources read

- Issue #590 (`gh issue view 590`), every item.
- `openspec/changes/archive/2026-11-30-uml-converter-restructure/`: `proposal.md` (with its
  reconciliation table and retrospective), `design.md` (PD-1 to PD-9, D-1 to D-11), `tasks.md`,
  `handover.md`.
- `rdf_persistence_generation/uml/`: `layout.py`, `shared_slots.py`, `toolkit_slots.py`,
  `context.py`, `convert.py`, `shapes.py`, `multiplicity.py`, `ea_terms.py`, `packages.py`,
  `modules.py`, the outlines of `aggregates.py` and `qea.py`, `classes.py` (`_check_clashes`).
- `tests/generator/unit/`: `test_uml_context_writes.py`, `test_uml_ea_terms.py`,
  `test_uml_pass_signatures.py`, `test_uml_characterisation.py` (drawing list).
- `tests/audit/scenario-map.csv` and `tests/audit/refresh_map.py` (`_inconsistency`).
- `.importlinter` (`uml-passes-are-pure`), `ruff.toml` (PLR0913, five arguments), the 28
  `rp-manifest.json` files (each lists every generator module as an input).
- `openspec/changes/batch-class-reads/` and `toy-service-without-workarounds/tasks.md` (overlap).
