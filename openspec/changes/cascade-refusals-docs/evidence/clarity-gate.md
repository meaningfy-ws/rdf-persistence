# Clarity gate of cascade-refusals-docs

PLAN = `design.md` + `tasks.md`, with the spec delta and `features/cascade_refusals_docs.feature`.
Gated by the planner (SMALL, inline), full 13-item checklist. Owner rule R-0005: from 8.8
accepted, no re-run to reach 9; below 8.8, fix and re-run once.

Attack (planner, inline: SMALL appetite), before run 1. Each counterexample went into the PLAN:

- Is the cascade's `_rely_on` loop observable? No: each head is removed at `head_version`, whose
  guard fails for any newer version, so deleting the loop changes no outcome (→ design Context,
  DEC-3: T1 records `_rely_on`'s calls; task 1.2's mutation proves it bites).
- T1's hook could fire at another read of L2's graph (→ error-matrix row: the record then holds the
  head's version and T1 fails).
- A member removed after its version was read: skipped or refused? Refused, `Conflict` "was
  removed" (`session.py` l.2089-2092) (→ DEC-1, T2, spec scenario).
- The collection itself removed between its read and its remove (→ D-1 step 15, `NotFound`).
- A stale `if_version` with a refused member from Python: `Forbidden`, since the version is checked
  only at the commit (→ D-1 note, error row, cold-read Q1).
- A stale version and an outside referrer together: `Conflict` wins (→ error row).
- `DatabaseGone` at any store read (→ D-1 step 5).
- Named members that are not stored count toward `max_roots` (TC-36c) (→ D-3).
- The 403 without names: pinned already (`test_cascade_delete_route.py` l.88-98) (→ no T4).
- Shared files with `toy-service-without-workarounds` (→ No-gos, RISK-1).

- run 1 (planner), 2026-11-30, 8.60/10, fail (below 8.8). Rubric: actionability 9, specificity
  8.5 (the stored-file definition left to the builder; T1's wrapper unstated), consistency 9,
  structure 8 (`design.md` above the SMALL budget of 8 192 bytes), disambiguation 9, reference
  clarity 7.5. Gaps: item 10 (the cold read is a manual check with no `@manual` feature); item 12
  (tasks cite D-n without `design.md#d-n` links); D-4's stored file undefined; T1's wrapper
  unstated.
- run 2 (planner, the four gaps of run 1 only), 2026-11-30, 8.98/10, pass (R-0005: from 8.8
  accepted). Rubric: actionability 9.5 (each task names its files, test, success and failure
  check); specificity 9 (every status, line and count explicit; T1's wrapper by
  `monkeypatch.setattr`); consistency 9 (DEC once in the EPIC, D once in the PLAN); structure 8
  (`design.md` about 13.4 KB, above the SMALL budget: the D-1 answer key is the table the brief
  asks for; cutting it would leave "to be found out"); disambiguation 9 (17 steps in run order,
  9 error rows, 5 anti-patterns, 1 worked example; the moments of a gone member exclusive);
  reference clarity 9 (`design.md#d-n` on every task; code lines anchored at `b69e6a22`).
  Known gap, not re-gated (R-0005): the byte budget.
