# Attack on the PLAN of write-rule-hidden-matches (planner, inline: SMALL appetite), 2026-12-01

Each counterexample: the input, state or order of events under which the PLAN fails, or the
assumption which, if false, sinks it; and where it went.

| Id | Attack | Outcome |
|---|---|---|
| A-1 | The caller probes hidden values through the new call | Not possible: the call takes no value; the root is bound in `reader(root=)` (D-2, DEC-1). T7 pins the signature. |
| A-2 | The caller probes through `find` as before | Unchanged: `find` stays blind (No-gos); rp-access scenario "a value probe stays blind", T4. The schema's unique key already tells a duplicate exists ("a hidden duplicate is still a duplicate", `Session.find`), so this is no new leak either way. |
| A-3 | A create where the client names a free IRI that a hidden aggregate already refers to | One bit about a dangling reference → RISK-6, accepted. |
| A-4 | The rule names a parent class; the hidden referrer is of a derived class | Corrected after gate run 1: `Session.find` matches the family (`listing.py` l.536), so it counts (fails closed); the fake matched the exact class only, fixed by DEC-9 with a red conformance case. |
| A-16 | A referrer changed earlier in the same unit of work and standing on the root, moved there or edited there (gate runs 1 E, 2 C) | Missed by both calls → RISK-7, accepted: only that writer can do it and it may read what it wrote. |
| A-17 | A write transformer in a batch with a planned delete of the referrer (gate run 1, D) | Its context is empty: judged as stored, counted (D-4, T7). |
| A-5 | The reference is held by a part of the referrer | Not matched, as `find` → error-matrix row; documented. |
| A-6 | catalogue-port makes `Session.find` filter by access | The call answers `False` always → RISK-2; T4 and T1 go red through the real reader. |
| A-7 | The unit of work removed the hidden referrer, then writes the root | Left out (DEC-4) → T1. |
| A-8 | The unit of work re-pointed a hidden referrer earlier | Judged as stored, refuses (fail closed) → RISK-3, accepted. |
| A-9 | A referrer is created or moved into the refusing state after the check | Missed → RISK-4, DEC-6; the rule is one-sided anyway. |
| A-10 | A transaction of several writes: does each guard get its own root? | Yes: `write_guards.py` builds a reader per `prepare` / `prepare_remove` with that call's `iri` (l.180, 211); T7 covers each registry. |
| A-11 | A reader built by hand (a test, a consumer) without `root` | `RuntimeError`, never a silent `False` (D-2) → T3, T5. |
| A-12 | A write with no caller | `False` without a query: every referrer is readable, so `find` lists them all (D-4) → T1/T2. |
| A-13 | A root with thousands of readable referrers | One paged `Session.find`, the cost of `find` with the same filter; no new bound (Q-9). |
| A-14 | Assumption: `modify` implies `read`, so a writer rarely changes a hidden root | Holds (access-control.adoc l.165, "every action other than read" implies read); a read Prohibition with a modify grant is the exception, covered by RISK-3's fail-closed choice. |
| A-15 | Assumption: the toy schema has a reference slot to test with | Holds: `Book.shelf` → `Shelf` (`tests/fixtures/library/domain/generated/books.py` l.69); conformance `iri_slot="shelf"`. |
