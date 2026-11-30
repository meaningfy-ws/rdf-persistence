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

Accepted gaps (`DEC-` ids): none. Scenario sign-off: pending, by the owner.
