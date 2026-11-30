# Attack on the PLAN: uml-converter-restructure

The planner, 2026-11-30 (step 7 of `epic-planning`, before the gate). Each counterexample: the
input, state or order under which the PLAN fails, and where it went.

| # | Attack | Holds? | Where it went |
|---|---|---|---|
| A-1 | `mark_abstract_roots` mutates the `UmlElement`s `Context` holds (`is_abstract_root`), a write S7 as first drafted (only `ctx.<attr>`) does not see | Failed as drafted | PD-9 returns the decided values (`False` kept, `None` untouched); S7 also forbids assigning `is_root`, `is_abstract_root` outside `convert.py` |
| A-2 | The unified association-class predicate changes `aggregates.py` for a hand-built link with `sub_type="Class"` and no `association_class` | Plausible, hand-built only | S2's `association_class` drawing; error-matrix row with a fallback; RISK-2 |
| A-3 | The reader and the converter exclude by different texts (full path vs full and below); one `is_excluded` for both would change which packages are excluded | Fails if merged | PD-5 keeps `is_converted` and `is_excluded` apart, both on one `is_within`; anti-pattern row; no-go |
| A-4 | `modules.py` holding the import graph imports the shared-slot code, which imports `ModulePath` from `modules.py`: a cycle | Fails | DEC-6: `layout.py`; PD-3's import order |
| A-5 | A builder edits a generator module in the shared worktree; every pytest session there stops on a stale manifest | Fails as a process | `tasks.md` preamble: own worktree, `make generate` there; RISK-3 |
| A-6 | `check-all` does not run `check-generated`, so "byte-identical generated output" is never checked | Failed as drafted | Stage closes run `make check-generated` beside `make check-all` |
| A-7 | `stdlib` modules are not in import-linter's graph, so a contract forbidding `sqlite3` passes with it imported | Plausible | PD-8 splits the check: the contract for the internal I/O modules, an AST test for the stdlib ones; S5 also asserts the contract lists every pass module |
| A-8 | `chain` over the reader's rows and over `UmlPackage`s stops differently (`Parent_ID` 0 vs `None`) | Holds | both stop on a parent not in the map; S1 and S2 pin it |
| A-9 | A characterisation golden depends on set order (`descendants`, a `set` of kinds) and flips between runs | Plausible | PD-1 runs each golden twice, once under `PYTHONHASHSEED=1`; error-matrix row |
| A-10 | 1.3 and 1.4 both edit `convert.py`'s imports | Holds (trivial conflict) | `tasks.md` 1.4: the lead merges 1.3 first |
| A-11 | An index built in PD-7 changes an order (`_descendants` sorted once by name, then filtered) | Plausible | PD-7 "every result keeps today's order"; S2 and `test_uml_aggregates*.py` before and after |
