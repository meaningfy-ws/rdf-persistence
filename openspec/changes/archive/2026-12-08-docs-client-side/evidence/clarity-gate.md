# Clarity gate of docs-client-side

PLAN = `design.md` + `tasks.md`, with `page-list.md`, the spec delta and
`features/docs_client_side_manual.feature`. Appetite SMALL: 3 anti-pattern rows, 3 error rows,
1 worked example, `design.md` within 8192 bytes. Threshold 9/10; the owner accepts 8.8 (R-0005).

- run 1, 2026-12-05, 8.6/10, fail (an independent read-only reviewer given the files, not the
  planner's conclusion; it also attacked the PLAN, step 7)
  Rubric: actionability 9, specificity 8, consistency 8.5, structure 9.5, disambiguation 8,
  reference clarity 8.5. Minimums met (4 anti-patterns, 8 error rows, 1 example; 7320 bytes).
  Gaps and counterexamples, each with its fix:
  - A `gen` script undefined; run from `web/` it breaks `app.py`'s relative paths → D-4 writes it,
    starting `cd ..`.
  - B task 1.2 asked green and a red row kept → 1.2: decide per error row 1, no row left red.
  - C owning plans do not know their row's nav section → two error rows; an *Open issues* hand-off.
  - D page-list heading named task 1.3 → 1.2, links updated.
  - E lead tasks without a `design.md` anchor; this file missing → anchors added; file written.
  - F spec said "served" document → "dumped from the example's app".
  - G `tsc` reports on stdout, the runner shows stderr only → D-4, TC-2.1-4.
  - H an id both active and archived → active wins (D-2 rule 2, TC-1.1-9).
  - I a page not in the nav failed twice → rule 3 leaves it to `check_nav` (TC-1.1-10).
  - J anchored xrefs and a page listed twice → `check_nav`'s regex, every line read (TC-1.1-11).
  - K `node_modules` copied, `npm` found late → ignored in the copy, looked up first (TC-2.1-3, -5).
- run 2, 2026-12-05, 9.0/10, pass (the planner, reading only the gaps of run 1, as the method
  allows): each of A to K closed where named above; specificity 9, consistency 9, disambiguation 9,
  reference clarity 9; `design.md` 8145 bytes. `make check-spec`: 39 passed, 0 failed.

- run 3, 2026-12-05, 8.9/10, accepted under R-0005 (a fresh reviewer for the coordinator after the
  developer's answers; no blocker). Six items, each verified against the code, then folded in,
  no re-gate:
  1. Tasks 2.3, 2.4 name `:page-quadrant:` (tutorial, explanation), `:page-checked:` (B15 task 4.6)
     and `:description:` (B16's `llms.txt`, its tasks.md l.194-202).
  2. `code_files()` skips only `.venv` and `__pycache__` (`check_docs.py:56-62`): D-4 adds
     `node_modules`; task 2.1, TC-2.1-6.
  3. G2 outline step 0: the fakes start empty; `sign_token.py` issues only `founder`; create the
     library as in `first-api` part 2 step 6; `librarian` (roles file) lists and adds books;
     `VITE_RP_LIBRARY`.
  4. D-2 rule 3: title regex `^\.(\S.*)$`; an xref before any title is section `(top)`; TC-1.1-15.
  5. Rule 0 checks `gap` against `^(G\d+|-)$`; TC-1.1-12 to -14.
  6. Appetite: why SMALL against P8's MEDIUM.
  To stay within 8192 bytes (8182 after): Context cut to one line, RISK-5 shortened, the
  anti-pattern row on B7's pins dropped (D-4 already copies them; 3 rows, the SMALL minimum).
  `make check-spec`: 39 passed, 0 failed.

Accepted DEC ids below the gate: none (8.9 accepted by R-0005, the developer's standing rule). DEC-1 to DEC-5 are the developer's answers to B17-Q1 to
B17-Q5 (2026-12-05, each as recommended), so the scored PLAN stands unchanged.
