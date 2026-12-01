# Clarity gate of collections-of-route

PLAN = `design.md` + `tasks.md`, with the spec deltas and `features/collections_of_route.feature`.
Gate runs by an independent reviewer (a subagent given the files, not the planner's conclusion).

Attack (planner, inline: SMALL appetite), before run 1: the route condition "imports
`rp_collections`" against D-3's class check (→ aligned on the class condition); a ruled collection
of another member class (→ worked example s9, T4's + 0); a holder deleted between the call and the
heads (→ error row); a bad stored rule (→ RISK-3, T2's 500); a consumer route at the same path
(→ RISK-4); `MemberList` compared with `==` (→ RISK-6).

- run 1, 2026-12-01, 8.4/10, fail
  Rubric: actionability 9.0, specificity 8.5, consistency 8.0, structure 8.0, disambiguation 8.0,
  reference clarity 8.5. Gaps: A `collection_classes` holds the mixin itself (reflexive
  ancestors), so "no collection class → no route" did not hold; B the session's lifetime around
  the collaboration undecided; C `design.md` 15 406 bytes against the SMALL budget of 8 192; D
  error rows with no test; E "six slots and one field" ambiguous; F tasks 0.1 and 1.4 without a
  D-n anchor; G how a mid-read deletion is tested; H s4 named twice for two shelves.
  Fixed: A (D-3 registers when a served class is a collection; spec, DEC-1, Q-1, T3 aligned), B
  (one session, as `members`), C (code facts moved to `inputs/code-facts.md`), D (a Test column;
  T2's 500, T6), E (two classes, seven slots, listed), F, G (the pure `collection_items`, T6), H.
- run 2, 2026-12-01, 9.3/10, pass (the gaps of run 1 only)
  Rubric: actionability 9.5, specificity 9.5, consistency 9.5, structure 8.5, disambiguation 9.5,
  reference clarity 9.0. Open: C, `design.md` 12 999 bytes, over the SMALL budget (cutting more
  would drop the error matrix, the risks or the tests the gate scores). Two nits (a test path, the
  503 row's test) fixed after the run, not re-gated (R-0005).
  Minimums for SMALL met: 6 anti-pattern rows (3), 13 error rows (3), 1 worked example (1).

Accepted gaps (`DEC-` ids): none; the byte overrun of `design.md` was accepted by the owner on
2026-12-01 (not re-gated). DEC-1 to DEC-7 and RISK-1 to RISK-6 accepted the same day.
Scenario sign-off: done by the owner on 2026-12-01 (the scenarios and the spec deltas).
