# Clarity gate: test-time-cuts

- EPIC readiness check (lightweight), 2026-11-28, planner: pass (appetite, no-gos, DEC-1 to
  DEC-7 present).
- run 1, 2026-11-28, 8.1/10, fail (fresh reviewer, after the attack). Gaps: (1) a schema edit
  still falls back, so the claimed gain of DEC-1 was overstated; (2) PD-1 and task 1.1 placed
  the rule differently; (3) the store copied the data after the lock, open to a WAL write;
  (4) restore did not clean seed files, checked the entry not the copy, and could raise on
  eviction; (5) TC-2 could prune the real cache; (6) PD-5's list hashed inputs, missed the
  linkml version, wrote non-atomically; (7) the guard's `numprocesses` default, `-n 1`, the
  per-file limit check, an untestable "edited file". All revised.
- run 2, 2026-11-28, 8.9/10, fail by 0.1 (same reviewer, gaps of run 1 only). All seven closed;
  four stale lines left: the demo's "model change", two error-matrix rows checking the entry,
  "task 4.1", restore re-storing its entry. Each folded in as a one-line edit; no third run.

Accepted under rulebook rule R-0005 (`clarity-gate-accept=8.8`): a score of 8.8 or more is good
enough, the small gaps folded in, the gate not re-run. Code claims the reviewer checked true are
in the run 1 report (selection reaches `classify` on both data paths; `MAKELEVEL` reaches `uv
run`; `pytest_collection_finish` sees deselected items; exit 75 is free; no import contract
breaks).

Scenario sign-off: the developer signed off the scenarios and accepted the PLAN, 2026-11-28,
DEC-7 (freshness shortcut) kept.
