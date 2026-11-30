# Attack on the PLAN of guard-hardening

Run by the planner, 2026-11-29 (SMALL appetite: no separate attacker). Each counterexample and
where it went.

- **A-1 The issue's own test is already green.** #517's two-transaction scenario commits the
  member-class change after the save's walk read S, and the walk relies on S. So a test written
  as the issue says cannot be red, and a fix "proven" by it proves nothing. → T1 is a pin; T2
  plants the change between `_unlike_nested`'s read and the walk (`FakeStore.after_read` fires on
  `Session.get_graph` only, which is exactly `_unlike_nested`'s read). DEC-2, D-1.
- **A-2 The named function is not where the race is.** `_require_nested_alike` reads heads that the
  cascade removes at their versions. → T3 pins it; a red T3 stops the builder. (The owner then
  chose to make it rely on its reads too, belt and braces: D-2.)
- **A-3 Two version forms.** If `get_graph`'s version differed from the walk's for an unchanged
  graph, D-1 would make every nesting save conflict. Checked: both read the graph's
  `v.VERSION` triple (`session.py` l.810, `write_guards.py` l.410); `heads` reads the same triple,
  found through the registry.
  → RISK-3; the existing nesting suite and T4 on Fuseki catch it.
- **A-4 T2's hook fires on the setup's read.** `after_read` counts reads after it is armed; a test
  that arms it before its own `get_graph(S)` fires too early. → T2 arms it after the setup, just
  before the save (a note for the builder, in tasks 1.1 via design.md#tests).
- **A-5 The move reads heads before `max_roots`.** Placing the check before `_require_room` would
  regress TC-36c. → D-3 places it after `_require_room` and `_require_deletable`; T6's new 413 case
  fails today (the router answers 400 first) and passes after.
- **A-6 Naming the class leaks.** Before `_require_deletable`, a member the caller may not read
  could be named. → After it, every member is deletable, so readable (`access.py` l.8).
- **A-7 Type sets.** A head with two types, one service-written, is refused where the router
  picked the most specific served class. → error-matrix row; stricter, no current case.
- **A-8 A consumer's Python cascade breaks.** → RISK-2, CHANGELOG **Changed**.
- **A-9 Fail closed breaks a hidden construction.** Searched `rdf_persistence/` and `tests/`: five
  constructions, none in the testkit; none of the four test ones reaches `rely_on_absent`. A
  consumer's own is unknown. → RISK-1; option 1 changes no constructor.
- **A-10 The owner never answers DEC-4.** → stage 2 is separable; RISK-5.
