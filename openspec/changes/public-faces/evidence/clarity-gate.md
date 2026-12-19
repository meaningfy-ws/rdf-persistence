# Clarity gate of public-faces

The PLAN pair (`design.md` + `tasks.md`), scored with the full checklist and the 6-criterion rubric
of `clarity-gate`, appetite SMALL. Run 1 by a fresh read-only reader who did not write the PLAN;
run 2 inline by the lead, on run 1's gaps only.

## Runs

run 1, 2026-12-19, 8.5/10, fail (fresh reader; items 2, 3, 10, 12, 13)
run 2, 2026-12-19, 9.0/10, pass (lead, run 1's gaps only; the invariants still await the owner)

## Run 1 gaps and their fold-in

| # | Gap | Fold-in |
|---|---|---|
| 1 | invariants: reasons in cells, not all six write paths | one column per path, a test or bare `none`; reasons below the table |
| 2 | the `_EAGER` recipe swept the subpackages into `__all__` | it skips module values; 98 eager names, counted two ways (D-1); task 1.6 asserts no subpackage |
| 3 | task 1.3 stales the generated files while 1.5 and 1.6 run | 1.3 is merged when 1.4 to 1.6 have returned; one `make generate` before 1.7 |
| 4 | the importer scan missed string uses | a grep added; three hits named (D-6, tasks 1.3 and 1.7); 37 importers by rewrite, 2 fixtures by `make generate` |
| 5 | task 1.9 cited no decision | cited; header links added |
| 6 | the EPIC's grep contradicted D-4; copies of D-3 and of the file lists | "no module of `testkit/` imports `rdf_persistence.api`"; pointers |
| 7 | byte budget | measured: 54,755 bytes against SMALL's 14 KB; not reduced |

## Open at the gate

- **Appetite.** The reader judges the work MEDIUM, not SMALL: three capabilities modified, a
  generator change, 37 importers, about 14 docs pages, and a break for consumers. The label is the
  owner's.
- DEC-9 (generated consumer code imports a toolkit class from the face that exports it; consumers
  regenerate once) is a breaking change and the planner's choice; the owner decides it.
- The invariants INV-1 to INV-3 are the planner's proposals; the owner has not confirmed them.
- Tasks 1.7 and 1.8 exceed the three-file limit on purpose (one import line in each of 37 files).
- The scenario sign-off is skipped (rule R-0033).
