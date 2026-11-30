# Clarity gate of toy-service-without-workarounds

PLAN = `design.md` + `tasks.md`, with the spec deltas and
`features/toy_service_without_workarounds.feature`.

- run 1 (planner, full 13-item checklist), 2026-11-30, 8.98/10, pass (R-0005: from 8.8 accepted)
  Rubric: actionability 9.5 (D-2 gives the route's body and its registration; D-4 the two branches
  of `file_key`; every task names its files, its tests and its acceptance); specificity 9 (every
  refusal names its status and problem; the body's pattern, the file's format and mode are
  explicit); consistency 9 (DEC in the EPIC, D in the PLAN, each said once; the EPIC points to the
  error matrix, risks and tests); structure 8 (tables for anti-patterns, errors, tests; `design.md`
  is 17 825 bytes, above the SMALL budget of 8 192); disambiguation 9 (the refusals are mutually
  exclusive by status; the classes that get the route: under a workflow, served, service-written
  included; the tests' `reader` standing for the tutorial's `reviewer` stated); reference clarity 9
  (line-anchored code facts at `6d5187e5`, `design.md#d-n` on every task).
  Minimums for SMALL met: 6 anti-pattern rows (3), 20 error rows (3), 2 worked examples (1).
  Attack (planner, inline: SMALL appetite): the toy fixture's workflow gives every edge to
  `librarian` and defines no `reviewer` (→ design Context: the tests write the tutorial's workflow
  with `reader`); `ToyService` takes no signing key (→ task 1.4 adds `signing_key`); two processes
  racing the key file's creation (→ `os.link`, error row, T4); a service-written root under a
  workflow losing the route behind the early return (→ D-2, anti-pattern row, T2); a consumer's own
  transition route bypassed by the new generic one (→ RISK-2, CHANGELOG); stage 2's edits to the
  same files (→ task 0.1, RISK-1); no `@manual` convention under `tests/feature` (→ task 1.4 keeps
  the manual scenario in the change only, proven by task 1.6).
  Known gaps, folded in, not re-gated (R-0005): the byte budget (cutting further would drop the
  error matrix or the tests the gate needs); every DEC and RISK is `proposed`, owner to confirm
  (tasks.md, *Open issues*); line anchors move when stage 2 merges (task 0.1 re-reads them).

- run 2 (planner, full 13-item checklist, after the owner's answers: DEC-1 to DEC-8 accepted, DEC-9
  changed to add `GET …/transitions`, DEC-10 raised), 2026-11-30, 8.90/10, pass (R-0005: from
  8.8 accepted)
  Rubric: actionability 9.5 (D-6 gives the history route's body, its refusal text and its model;
  task 1.3 its files and tests); specificity 9 (paging, statuses and the empty history explicit);
  consistency 9 (DEC-9's change and DEC-10 in the EPIC once, D-1 and D-6 cite them; task numbers
  re-cut 1.1 to 1.7 and the design's one task reference follows); structure 7.5 (`design.md` is
  24 713 bytes, three times the SMALL budget of 8 192); disambiguation 9 (the history's refusals:
  400 query, 403 visible not readable, 404 not visible / not stored / other class / deleted; no
  `hidden_count`, since every move of a readable aggregate is readable); reference clarity 9
  (line-anchored facts for `Collaboration.transitions`, `page_request`, `ReferrerPage`).
  Minimums for SMALL met: 8 anti-pattern rows, 27 error rows, 3 worked examples.
  Attack (planner, inline): the API schema importing `rp_workflow` could make the generator copy
  `Transition` into the API package (→ D-1 stop rule, task 1.1 acceptance); the history exposes who
  moved and who was released (→ RISK-6, a no-go); a deleted aggregate's records (→ 404, spec
  scenario); a record that no longer maps (→ error row, 500 as in process).
  Known gaps, folded in, not re-gated (R-0005): the byte budget (the history added a decision, a
  route, a page model, an example, seven error rows and a test row; cutting them would drop what the
  gate scores); DEC-10 and RISK-1 to RISK-6 awaited the owner at the run; accepted on 2026-11-30
  (DEC-10 option a, the risks as written), not re-gated.

- re-scope (owner, 2026-11-30), not re-gated (R-0005: the cut only removes scope). Removed: the
  tutorial's rewrite, the replay of its story as a feature test and its `@manual` scenario, the
  manual acceptance run (task 1.7); DEC-8 superseded; RISK-4 moved to #597. Kept: every route and
  `file_key` test; the feature scenarios now run on the test toy. Added with it, at the owner's
  request: T8 (a stored subclass on its parent's route, the stored class deciding the workflow) and
  one spec scenario; one question, decided by the owner the same day (kept as planned, a No-go
  of the EPIC). Record:
  `inputs/qa.md`, *Re-scope*.

Accepted gaps (`DEC-` ids): none. Scenario sign-off: pending, by the owner.
