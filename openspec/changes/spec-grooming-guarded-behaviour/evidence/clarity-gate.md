# Clarity gate of spec-grooming-guarded-behaviour

PLAN = `design.md` + `tasks.md`, with the spec deltas. No feature file: no behaviour is new or
changed (proposal, Impact). Attack: `evidence/attack.md` (A-1 to A-10), before run 0.

- run 0 (planner self-check), 2026-12-01, 8.9/10
  Rubric: actionability 9.0 (each task names its file, rule and acceptance), specificity 9.0
  (26 rows each with a target; 99 overlap rows by nine rules with counts), consistency 8.5 (the
  stage-2 deltas depend on Q-4 and Q-5, still provisional; DEC-6 leaves one row deliberately
  vague), structure 9.5 (row and rule tables), disambiguation 8.5 (outcome kinds mutually
  exclusive; the scenario-or-requirement level rule D-1 needs a judgement for row 19), reference
  clarity 8.5 (paths and requirement names, few line anchors).
  Minimums for MEDIUM met: 5 anti-pattern rows (4), 7 error rows (4), 2 worked examples (2).
  `design.md` within the MEDIUM budget of 12 288 bytes.
  Open for the lead's gate: the scenarios of the stage-1 deltas have not been read against their
  tests by anyone but the planner (task 1.4 does it); RISK-4's parallel worktrees.

Accepted gaps (`DEC-` ids): none yet. The lead runs the real gate with a fresh reviewer.

- run 1, 2026-12-01, 8.6/10, fail
  Independent reviewer. `openspec validate spec-grooming-guarded-behaviour --strict`: valid.
  Every scenario of the eight REMOVED requirements and of the MODIFIED "The tests of the changed
  files run on their own" survives under its name (scripted comparison against
  `openspec/specs/rp-developer-checks/spec.md`); row counts of R-1 to R-9 match the map (82 + 17,
  33 stay); 752 `capability` rows as stated. Ten of the 26 rows read against their tests (1, 3,
  6, 8, 14, 17, 19, 21, 25, 26): all hold, with the two reservations in D and E.
  Rubric: actionability 8.5 (task 2.6's "appears in exactly one requirement" cannot pass on
  reworded texts), specificity 8.5 (a wrong default moved into `rp-testkit`), consistency 8.0
  (DEC-5, the anti-pattern and RISK-1 say "moved unchanged / verbatim"; the deltas reword),
  structure 9.5, disambiguation 8.5 (two scenario texts wider than the code or the test),
  reference clarity 9.0 (tasks cite `D-n` without `design.md#d-n` links).
  Gaps:
  A. `specs/rp-testkit/spec.md`, `specs/rp-developer-checks/spec.md`, `proposal.md` DEC-5,
     `design.md` anti-patterns and RISK-1: the "unchanged" moves are reworded (every
     `make test-seed`/`make test-changed`/`make test-fast` becomes "a seed"/"the planner"/"a run
     with `-n @workers`"; 15 scenario bodies changed; "before any git call" added to "A bad worker
     count is a usage error", "unchanged but for naming the plugin" in the memory one). Fix: say
     "moved, generalised from the make target to the module", and add a table old sentence → new
     sentence for each moved requirement; drop "verbatim" from RISK-1 and the anti-pattern.
  B. `tasks.md` 2.6: the acceptance "every SHALL sentence … appears in exactly one requirement" is
     false by construction (about 20 sentences are reworded or split). Fix: accept against the
     table of gap A, each old sentence mapped to its new home with the same rule.
  C. `specs/rp-testkit/spec.md` "The planner runs what a project's classifier selects…": "at most
     `PYTEST_CHANGED_N` workers (default 4)" is this repository's value (`tests/changed.py:62`
     `default_workers=4`); the testkit takes it from the layout
     (`rdf_persistence/testkit/changed_tests.py:341`, `ChangedTestsLayout.default_workers`, a
     required field). The MODIFIED developer-checks text dropped its "(default 4)". Fix: testkit
     says "default: the layout's `default_workers`"; developer-checks states 4.
  D. `specs/rp-aggregate-store/spec.md`: "A multivalued slot … in the code-point order of their
     text, then of their language tag, so the same triples read in the same order on every read"
     holds for literals and IRIs (`mapper.py:334`, `_by_text_and_tag` at :432), not for nested
     values: on the value path they are sorted by their JSON (`mapper.py:359-361`), and blank
     nodes order by their generated id. Fix: limit the sentence to literal and IRI values, or
     state the nested-value order.
  E. `specs/rp-service-api/spec.md` "the default page": the scenario lists books over the API;
     row 21's test asserts only `ListRequest()` defaults (`tests/unit/api/test_referrer_page.py`).
     Fix: map row 21 at requirement level (D-1), or word the scenario at the request model.
  F. `specs/rp-testkit` and `specs/rp-developer-checks`: the scenario "nothing changed" is in both
     capabilities, against the Goal "no requirement states the test queue, seed or planner in both
     capabilities" (A-4 chose it). Fix: state the exception in `design.md` Goals and D-3, or give
     the testkit's scenario its own name.
  G. `tasks.md`: names none of the repository's gates (`AGENTS.md`: task gate `make lint
     check-quality`, P-0049; full gate `make check-all` once per stage). Fix: say which apply to a
     specs-only change and waive the rest with the reason; `check-quality` includes
     `check-spec-docs`, which reads the specs after the archive (task 2.4).
  H. `tasks.md`: tasks cite `D-3, D-4` and `design.md#rows` but not `design.md#d-n` anchors;
     the memory scenarios still say "measured by the lead in task 1.3", a task of another change
     (RISK-5 accepts the move, not the dangling reference). Fix: deep links; name the archived
     change in the scenario title or accept it as a DEC.
  Accepted gaps: none (owner decides).

- run 2, 2026-12-01, 9.0/10, pass (the gaps of run 1 only)
  Independent reviewer. `openspec validate spec-grooming-guarded-behaviour --strict`: valid.
  `design.md` 12 272 bytes (MEDIUM 12 288).
  Rubric: actionability 9.0, specificity 9.0, consistency 8.5 (I: `design.md` *Open Questions*
  still says Q-1 to Q-7), structure 9.5, disambiguation 9.0, reference clarity 9.0 (weighted 9.0).
  Run-1 gaps:
  A. closed: DEC-8 (Q-8) states the generalisation; `inputs/moves.md#moves` maps H1 to T4, old
     sentence → home → change; RISK-1 and the anti-pattern no longer say "verbatim".
  B. closed: task 2.6 accepts against `inputs/moves.md#moves`, any difference a finding.
  C. closed: `specs/rp-testkit/spec.md` l.76-77 "default: the layout's `default_workers`"
     (`rdf_persistence/testkit/changed_tests.py:341`); `rp-developer-checks` l.138 "(default 4)".
  D. closed: `specs/rp-aggregate-store/spec.md` l.9-12 limits the order to literal or IRI values
     and says it does not state the order of nested values.
  E. closed: "the default page" is worded at the request model; it matches
     `tests/unit/api/test_referrer_page.py:25` (`limit` 50, `offset` 0); row 21 says so.
  F. closed: D-3 states the exception; the testkit's scenario is "no changed path"
     (`specs/rp-testkit/spec.md` l.88), "nothing changed" only in `rp-developer-checks` (l.217).
  G. closed: `tasks.md` *Gates* names the task gate, the full gate and the waived ones, matching
     this worktree's `AGENTS.md`.
  H. closed: tasks cite `design.md#d-n`; the `@manual` scenarios name
     `agent-test-control task 1.3` (archived as `2026-11-25-agent-test-control`).
  New gaps:
  I. `design.md` *Open Questions* "Q-1 to Q-7" while `inputs/qa.md` and task 0.5 have Q-8. Fix:
     "Q-1 to Q-8".
  J. `tasks.md` l.4 "The lead does every task" while 1.4 and 2.6 are the checker's. Fix: "every
     task but the two stage checks".
  Accepted gaps: none; score accepted by the owner on 2026-12-01 (8.8 passes, R-0005).
