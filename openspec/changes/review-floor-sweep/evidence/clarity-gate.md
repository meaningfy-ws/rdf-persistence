# Clarity gate: review-floor-sweep

run 0 (planner self-check), 2026-12-01, 9.0/10

The lead runs the real gate with a fresh reviewer.

| Criterion | Weight | Score | Note |
|---|---|---|---|
| Actionability | 0.25 | 9.5 | every D-n names the file, the change and its proof; every task its files, first test and acceptance |
| Specificity | 0.20 | 8.5 | D-8's exact error per case is expected by reading and pinned by the first run (a characterisation cannot know it sooner); D-5 allows a tenant `read` grant "if the gate needs it" (A-5) |
| Consistency | 0.15 | 9 | item ids come from `inputs/triage.md`, decisions from `proposal.md`; the design cites, does not restate |
| Structure | 0.15 | 9 | tables for triage, error matrix, tests, risks, attack |
| Disambiguation | 0.15 | 9 | 5 anti-pattern rows, 13 error-matrix rows, 2 worked examples (SMALL minimums: 3, 3, 1); A-1 fixed a real ambiguity in check order |
| Reference clarity | 0.10 | 8.5 | deep links to `design.md#d-n`; code anchors are `file:line` in the triage, which drift: task 0.1 re-reads them |

Weighted: 0.25×9.5 + 0.20×8.5 + 0.15×9 + 0.15×9 + 0.15×9 + 0.10×8.5 = 9.0.

Gaps left for the reviewer to weigh: the two conditional points under Specificity; both are
resolved by the first test run, not by a decision.

- run 1, 2026-12-01, 8.7/10, fail (independent reviewer; `openspec validate review-floor-sweep --strict`: valid)

  | Criterion | Weight | Score | Note |
  |---|---|---|---|
  | Actionability | 0.25 | 9.0 | every D-n names file, change and proof |
  | Specificity | 0.20 | 8.5 | D-8 misses two `""` paths; D-5's "tenant grant if the gate needs it" |
  | Consistency | 0.15 | 8.5 | T10/1.5 rely on mypy over `tests/`, which `make typecheck` does not check; waves vs Roadmap disagree |
  | Structure | 0.15 | 9.0 | tables throughout |
  | Disambiguation | 0.15 | 8.5 | D-8's cases not exhaustive over `aggregates.py:373,388,408`; 516-2's doc evidence overstated |
  | Reference clarity | 0.10 | 8.5 | 1.3 has no `design.md#d-n`; triage anchor drift (608-5) |

  Weighted: 2.25 + 1.70 + 1.275 + 1.35 + 1.275 + 0.85 = 8.7.

  Gaps:
  - A. `design.md#d-9`, `tasks.md` 1.5, error-matrix row "returns the base type", T10: `make typecheck`
    runs `mypy rdf_persistence rdf_persistence_generation` only (`Makefile:205`, `mypy.ini:30-31`),
    so `make check-quality` cannot see what `assert_problem` returns. Fix: prove T10 by a runtime
    `isinstance(result, InUseProblem)` assert, or drop the mypy claim; if tests are ever typed, a
    `type[P] = Problem` default needs two `@overload`s.
  - B. `design.md#d-8`: cases miss a `DELETE` without `planned_version` (`aggregates.py:408`, then
    `t.remove(iri, "")` at l.414) and a `POST` without `planned_body` (l.388 applies to creates).
    Fix: add both cases to T8 (six, not four).
  - C. `tasks.md` Roadmap says `1.1 ∥ 1.2 ∥ 1.3 ∥ 1.4 · 1.5`; the stage header says Wave A 1.1, 1.2,
    1.4, 1.5 and Wave B 1.3, 1.6. Fix: one order, in one place.
  - D. `inputs/triage.md` 516-2: the evidence says the header is documented "only when one is" at
    fault; `user-manual/serve.adoc:385-388` says it is absent "when no single operation is at
    fault", yet a two-write `KeyConflict` gets it (`aggregates.py:356-358`). Fix: D-10 adds one
    sentence to `serve.adoc` ("a conflict between two operations names the first"), or the
    triage's evidence is reworded.
  - E. `inputs/triage.md` 607-5: "already ticked as record" is false, the issue box is unticked
    (`temp/issues/607.md:27`). Fix: action "tick as record" (and 607-8 likewise).
  - F. `tasks.md` 1.3: no `design.md#d-n` anchor. Fix: cite `design.md#d-11` or add a D-n for the
    spec delta.
  - G. `design.md` worked example: "PUT shelves/a (no id)" names an id. Fix: "a PUT of `shelves`
    with no id".
  - H. `inputs/triage.md` anchor drift: 608-5 cites how-to l.414 for step 5 (it is l.411; l.414 is
    step 8); 125-h6 omits `hub_queue_size` (the issue's `max_queue`, `rp_events_settings.yaml:31,79`).
    Fix: correct the anchors.

  Accepted gaps: none (owner decides).

- run 2, 2026-12-01, 8.9/10, pass (the gaps of run 1 only; independent reviewer;
  `openspec validate review-floor-sweep --strict`: valid). A pass against the brief's 8.8 floor;
  under the skill's 9, so the owner's word records it.

  | Criterion | Weight | Score | Note |
  |---|---|---|---|
  | Actionability | 0.25 | 9.5 | every D-n names file, change and proof |
  | Specificity | 0.20 | 9.0 | D-8 exhaustive; D-5's conditional tenant grant has its error-matrix row |
  | Consistency | 0.15 | 8.0 | 516-2 both "won't do" and fixed (I); triage task numbers (J) |
  | Structure | 0.15 | 8.5 | tables throughout; `design.md` 16 805 bytes, over SMALL's 8 192 (K) |
  | Disambiguation | 0.15 | 9.0 | 13 error rows, 5 anti-patterns, 2 worked examples |
  | Reference clarity | 0.10 | 9.0 | every task anchored; triage anchors corrected |

  Weighted: 2.375 + 1.80 + 1.20 + 1.275 + 1.35 + 0.90 = 8.9.

  Run-1 gaps:
  - A closed: D-9, T10, 1.5 and the error matrix prove the type by a runtime `isinstance`; the mypy
    claim is gone (`Makefile:205`, `mypy.ini:28-32` checked). D-6's mypy proof is of `router.py`,
    which mypy does check.
  - B closed: D-8 has six cases; `aggregates.py:373,388,408,414` checked (a `POST` mints its IRI at
    l.375, so no `POST`-without-IRI case is needed).
  - C closed: Roadmap and stage header both read wave A 1.1, 1.2, 1.4, 1.5; wave B 1.3, 1.6.
  - D closed: triage 516-2 reworded; D-10 and 1.5 add the `serve.adoc` sentence (l.384-388
    checked; `aggregates.py:356-359` picks the lowest index).
  - E closed: 607-5 and 607-8 read "tick as record (the box is unticked)".
  - F closed: 1.3 cites `design.md#d-11` (for its map rows; the delta itself rests on DEC-2).
  - G closed: "a PUT of `shelves` with no id".
  - H closed: 608-5 cites how-to l.411 (row 5, checked); 125-h6 names `hub_queue_size`.

  New gaps:
  - I. `proposal.md` DEC-4 (l.57) and No-gos (l.78) list 516-2 as not done, and the `tasks.md` #516
    todo closes it "as won't do", while D-10 and 1.5 now fix its doc gap. Fix: DEC-4, the No-go and
    the todo read "516-2: no code change (won't do); its doc sentence is D-10".
  - J. `inputs/triage.md` "b (task n.n)" cites tasks up to 4.3 that `tasks.md` does not have (it
    has 0.1, 1.1-1.6, 2.1-2.4); 608-5 says task 2.2, yet D-4 puts it in 1.2. Not a run-1 gap,
    missed by it. Fix: renumber the triage's task column to `tasks.md`.
  - K. `design.md` is 16 805 bytes, over the SMALL budget of 8 192
    (`clarity-gate/assets/design-budgets.json`). Not a run-1 gap, missed by it. Fix: move D-4's
    and D-10's sentence lists into `inputs/` and cite them, or the owner re-appetites.

  Accepted gaps: none; score accepted by the owner on 2026-12-01 (8.8 passes, R-0005).
