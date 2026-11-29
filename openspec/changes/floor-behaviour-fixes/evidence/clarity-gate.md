# Clarity gate of floor-behaviour-fixes

PLAN = `design.md` + `tasks.md`, with the spec deltas and `features/floor_behaviour_fixes.feature`.

- run 0 (planner self-check), 2026-11-28, 8.9/10. Not a gate run; a fresh reviewer gates next.
  Per criterion: actionability 9 (every task names its files, failing test and acceptance);
  specificity 9 (messages, signatures and the SPARQL fragment are written out); consistency 9
  (DEC-n in the proposal, PD-n in the design, cited by tasks); structure 9; disambiguation 8.5
  (#271's fix is open by design: an investigation with hypotheses and a stop rule, RISK-7);
  reference clarity 9 (file:line for every site, read at `8d3a0b1a`).
  Gaps known and left (R-0005): the exact test home of the veiled-text test (task 1.2 names the
  likely file; the builder confirms); S-6's author body helper is named by role, not by function.

Accepted gaps (`DEC-` ids): none.
