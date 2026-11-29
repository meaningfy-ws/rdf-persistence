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

run 1 (fresh reviewer), 2026-11-29, 8.4/10, fail
  Per criterion: actionability 8 (2.6 has no bound); specificity 9; consistency 8.5; structure 9;
  disambiguation 7.5 (#271 stop and acceptance); reference clarity 8.5. Checked and holding: every
  item is still open in its issue after `review-floors` and none is missing (#459 W-1..W-5,
  S-1..S-6 less S-4); DEC-7's two orders (T2 relies on S's version through `_rely_on_walked`, S
  being a new nested member; T1's guard fails on P stored at request start); a failed absence
  guard falls through `_diagnose` to the generic text; T-4/T-5/T-6 are a few lines each; E-2 sits
  in `rdf_persistence_generation/checks/python_package.py` and `steps.py`, not the library;
  `openspec validate --strict` passes.
  1. (blocking) #271 has no stop rule for "not reproduced" and an empty acceptance. The issue says
     it failed once in `make check-all` and passed twelve reruns, so 50 runs of step 1 may show 0
     failures; step 2 "re-run until a failure names the stream" and the error-matrix row "next
     hypothesis" are then unbounded, and "50 consecutive runs pass" holds before any fix. "One
     other unit lane" is not a command and need not last the loop. No builder acceptance is given
     (`make test-changed` runs `-p no:randomly`). Fix: name the load (`make test-unit` in the
     background, restarted until the loop ends) and a cap (e.g. 200 runs or 2 h); if no failure,
     stop: for each hypothesis write a deterministic test that forces its state (H1: a second
     follower still subscribed when `bob` opens; H4: the listener's queue filled), fix what one
     shows, record "not reproduced" in `evidence/tc36-debugging.md`, and keep the issue open only
     if none does; accept with the deterministic tests plus a run count tied to the measured rate
     (>= 3/rate, at least 50); builder acceptance: `uv run pytest
     tests/unit/api/test_events_route.py` and `make test-changed check-quality`.
  2. (fold-in) PD-12: `GuardContext` is a frozen dataclass whose `removed` and `read_cache` have
     defaults, so a new `rely_on_absent` with no default after them fails at import, and placed
     after `rely_on` it breaks the four direct constructions
     (`tests/unit/collaboration/test_aggregate_validators.py:483`,
     `tests/unit/testkit/test_reader_conformance.py:92`, `tests/unit/collaboration/test_write_guards.py:190`,
     `tests/unit/collaboration/test_find_adversarial.py:103`). Say which, and list those files in
     task 2.3; add `architecture/data-flows.adoc:565,682` (they describe `GuardContext`) to the docs.
  3. (fold-in) PD-6 / task 1.4: the new `generated_by` parameter breaks the call at
     `tests/generator/unit/test_ext_pydantic_split.py:992`; name it. And the red: rp_access has its
     own target, so its run already reports a `PYTHON_PACKAGE_MISMATCH` naming rp_access today;
     the new test must assert the spec's text ("rp_access names python_package <pkg>, whose target
     rp_files.yaml does not generate it"), not only a line naming rp_access, or it passes today.
  4. (fold-in) PD-15: a breadth-first walk per start, with the shared `reached` set, still returns
     the first start's way, not the shortest over all starts. Seed one deque with every `new`
     member at depth 0 (multi-source), so "the first time `root` is met is on a shortest way" holds.
  5. (fold-in) PD-16 and the test design say the helpers have "six callers"; `listening(` has
     about twenty (`tests/unit/api/test_events_route.py`, `tests/unit/api/test_service_view_guard.py:70`,
     the feature steps). Say "every caller of `listening`/`drained` (grep)".

  gaps 1-5 folded in by the planner, 2026-11-29.

run 2 (fresh reviewer, gaps of run 1 only), 2026-11-29, 9.0/10, pass
  1. (fold-in, non-blocking) design.md 3b: H4's test "asserts the outcome the test then relies
     on" names no assertion, and H2/H3 get no test and no "not testable" mark. Fix: H4's test
     fills the listener's size-2 queue before it reads and asserts its stream ends on the full
     queue and a resume from `a1` returns every missed activity once; H3's test asserts
     `relayed_since(a1, ...)` returns the missed activities after their commit; H2 is marked
     "not deterministic (scheduler starvation): evidence only".

  gap folded in by the planner, 2026-11-29.
