run 1, 2026-12-24, 7/10, fail
run 2, 2026-12-24, 9/10, pass
run 3, 2026-12-24, 8/10, fail

Run 1: independent reader (`gate-runner`), 14 gaps; the plan attack (`plan-attacker`) ran beside it,
12 findings, fixed in the same revision. Run 2: inline by the planner, reading only the 14 gaps. It
is not an independent score. The owner has since answered the start question (DEC-4).

Run 3: independent reader (`gate-runner`), full gate, asked for by the lead. It overrides run 2.
Open gaps, not yet fixed:
1. Task 3.6 drops `check-types` from `check-all`, so `typecheck-generated`, `typecheck-ts`,
   `typecheck-openapi-ts` and `typecheck-client` would stop running.
2. Task 1.4's `git grep` matches `README.md`, `CONTRIBUTING.md` and `CHANGELOG.md`, none listed; it
   misses the rule P-0056 file.
3. Tasks 1.5 to 1.9 leave `confirmation_strength`, `confirmation`, decision `level`, the risk ids and
   the nine table names to the builder.
4. Tasks 2.8 and 3.10 and the pointers to the guide lack a citation or a deep link.
5. The owner-reading demo and the failing present row have no task test or `@manual` feature.
