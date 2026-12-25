run 1, 2026-12-24, 7/10, fail
run 2, 2026-12-24, 9/10, pass
run 3, 2026-12-24, 8/10, fail
run 4, 2026-12-24, 8.5/10, fail
run 5, 2026-12-24, 8.8/10, pass

Run 1: independent reader (`gate-runner`), 14 gaps; the plan attack (`plan-attacker`) ran beside it,
12 findings, fixed in the same revision. Run 2: inline by the planner, reading only the 14 gaps. It
is not an independent score. The owner has since answered the start question (DEC-4).

Run 3: independent reader (`gate-runner`), full gate, asked for by the lead. It overrides run 2.
Its five gaps, addressed before run 4:
1. Task 3.6 drops `check-types` from `check-all`, so `typecheck-generated`, `typecheck-ts`,
   `typecheck-openapi-ts` and `typecheck-client` would stop running.
2. Task 1.4's `git grep` matches `README.md`, `CONTRIBUTING.md` and `CHANGELOG.md`, none listed; it
   misses the rule P-0056 file.
3. Tasks 1.5 to 1.9 leave `confirmation_strength`, `confirmation`, decision `level`, the risk ids and
   the nine table names to the builder.
4. Tasks 2.8 and 3.10 and the pointers to the guide lack a citation or a deep link.
5. The owner-reading demo and the failing present row have no task test or `@manual` feature.

Run 4: a fresh independent reader, full gate. Open gaps (B: blocks a builder of stage 1 or 2):
1. B, task 1.3: the cited guide section also asks for a scaffold re-run, dropped status tables,
   relinking and a replaced ADR-0001, all against the design.
2. B, task 1.6: no source says which stakeholder owns each need N-1 to N-11.
3. B (one file), task 1.5: the name to write in `architecture/readers.txt` is not given.
4. Tasks 1.3, 1.5, 1.9: new nav entries need `llms.txt` regenerated; the template pages lack the
   required page headers.
5. Task 1.1 has no include test for the new module; 1.6 to 1.8 do not run `make check-docs`.
6. Task 1.7: a draft row's `file` is not checked, so its done-when proves nothing about it.
7. The stage 3 hold is written both in D-13 and in `tasks.md`.
Stage 2 has no gap.

Run 5: a fresh independent reader, full gate. It passes against the owner's line for this PLAN, 8.7
(DEC-7, "Yes: mark as assumed, merge at 8.7 or more"), and is below the skill's usual 9. Open gaps,
none blocking; the builder of the named task settles each:
1. Task 2.7: one silenced warning sits in `templates/pydantic/attribute.py.jinja`, so its reason
   changes generated code; the task names no `make generate` or fixture step.
2. Task 1.8: whether `model/` is a component, and how `depends_on` is filled.
3. Task 1.4: links between two moved pages (`adr-002`, `adr-007`).
4. The move takes the moved pages out of `test_no_old_module_paths.py` and `test_old_paths_gone.py`,
   which scan `docs/` only.
5. The ADR pages keep "Status: Accepted" while their rows are `draft`.
6. Task 1.6: driver `title` form and `priority`; task 1.7: whether `title` keeps `ADR-nnn:`.
7. Headers cite DEC-1 to DEC-6 although DEC-7 exists; "sweep" is used on file moves too; which
   `artefacts.csv` rows to copy.
8. Three internal references lack an anchor.
