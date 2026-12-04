# Clarity gate of docs-first-hour

PLAN = `design.md` + `tasks.md`, with `page-map.md`, the spec delta and
`features/docs_first_hour_manual.feature`. Each run by an independent reviewer given the files, not
the planner's conclusion. Owner's answers (Q-09, B15-Q1 to B15-Q5) folded in before run 1.
Threshold: 9/10; the owner accepts 8.8 (R-0005).

- run 1, 2026-12-04, 8.0/10, fail
  Rubric: actionability 8.5, specificity 8.0, consistency 7.5, structure 8.5, disambiguation 7.5,
  reference clarity 7.5. Minimums for MEDIUM: anti-patterns 5 rows but bullets without "instead"
  and "why"; error matrix 11 rows without a fallback; 1 worked example of 2. `design.md` 20 273 of
  12 288 bytes. `openspec validate --strict`: valid.
  Gaps:
  - A 1.3 removed the getting-started example while the old page still includes it (until 1.5).
  - B 2.1 moves `change-model.adoc`, which `test_old_paths_gone.py:32` exempts; the constant was
    only fixed in 3.1, so stage 2's `make check-all` goes red.
  - C D-2's tree mode copied and rewrote every example, breaking `toy-library`'s path source and
    its lock.
  - D the runner's key file is fixed to `toy-key.pem` (`check_example.py:18`).
  - E `test_check_example.py` l.88-99 assert in-place runs; not named as rewritten.
  - F 35 archive pages in stage 2; only 34 until `open-decisions` moves in 4.4.
  - G spec scenario "the page teaches what the release lacks" had no test.
  - H lead tasks without a `design.md#d-n` anchor; tasks cite D-n without links.
  - I proposal's "7 moves" against D-8's 14; `requirements/index.adoc` alias not carried.
  - J minimums (anti-pattern table, fallback column, second worked example).
  - K `design.md` over its byte budget.
  - L task 0.2 ticked before the gate was logged.
  - M the release-please marker comment shows on the page.
  - Item 1 vague places: D-9 row 14, "the page that describes the catalogue's lookup", "a module
    flag".
- fold-in after run 1 (planner, 2026-12-04): A 1.5 removes the old example with its page. B 2.1 sets
  the constant to `howto/change-model.adoc`, 3.1 to `reference/upgrade-notes.adoc` (D-10). C D-2 is
  a table: a path source runs in place as today; only a git-tag source is copied. D
  `[tool.check-example] key_file`. E T3 names l.88-99 rewritten. F 34 in stage 2, 35 after 4.4. G T3
  adds a release-mode failing step. H every task links its `design.md#d-n` or `page-map.md` anchor.
  I counts aligned; the alias carried in `page-map.md#moves`; "What Changes" points to the page map
  instead of copying it. J anti-pattern table (do not / instead / why), fallback column, Example 2
  (a release). K page tables moved to `page-map.md`; `design.md` 12 208 bytes. L 0.2 ticked with
  this log; owner sign-off is 0.3. M the page says in one sentence what the comment marks. Item 1:
  row 14 names `== Rules and checks` → `reference/rules-and-checks.adoc`; the catalogue page is
  `howto/summaries-lookup-and-streams.adoc`; the flag is `ENFORCE_PAGE_TAGS`. Also found: 3.1 and
  3.3 both edit `howto/settings.adoc`, so 3.3 now follows 3.1.

- run 2, 2026-12-04, 9.1/10, pass (the gaps of run 1 only; same independent reviewer)
  Rubric: actionability 9.0, specificity 9.0, consistency 9.0, structure 9.5, disambiguation 9.0,
  reference clarity 9.0 (weighted 9.08). Minimums for MEDIUM met: 5 anti-pattern rows (4), 11
  error rows (4), 2 worked examples (2). `design.md` 12 208 of 12 288 bytes.
  Run-1 gaps A to M and the item-1 vague places: all closed, each checked against the files.
  New nits, folded in without a re-run: the example's `.gitignore` named in task 1.3; D-2's
  `token_check` says it is a `POST`.

Accepted gaps (`DEC-` ids): none. Scenario sign-off: pending the owner (tasks.md 0.3).
