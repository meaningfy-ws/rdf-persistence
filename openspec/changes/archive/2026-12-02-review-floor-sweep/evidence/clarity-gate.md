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

- run 0 (amendment self-check), 2026-12-01, 8.9/10 (planner; #643, #644, #645 added to stage 2;
  `openspec validate review-floor-sweep --strict`: valid; `design.md` 7 880 bytes, under 8 192)

  | Criterion | Weight | Score | Note |
  |---|---|---|---|
  | Actionability | 0.25 | 9.5 | 2.5-2.7 name files, first test, red reason and acceptance; helper signatures in design-details D-13 |
  | Specificity | 0.20 | 8.5 | D-13 table gives five exact outcomes; whether `SpecialShelf` inherits `rp_path` is left to the builder's report (A-13, outcome unchanged) |
  | Consistency | 0.15 | 8.5 | DEC-7 narrows DEC-2 and a No-go for #644 only, said in both places; the decided content stands; DEC-7/8 provisional until Q-11/Q-12 |
  | Structure | 0.15 | 9.0 | triage rows, a D-13 table, error rows, attack rows A-12 to A-19 |
  | Disambiguation | 0.15 | 9.0 | 2 new error rows, 5-row worked table, the order of 2.5-2.7 fixed |
  | Reference clarity | 0.10 | 9.0 | `file:line` on `develop` b57109fbb; every task anchored to `design.md#d-n` |

  Weighted: 2.375 + 1.70 + 1.275 + 1.35 + 1.35 + 0.90 = 8.95, rounded down 8.9.

  Gaps for the fresh reviewer: whether #644 should be in this SMALL change at all (Q-11); the
  feature file is specification only unless Q-12 b (no step definitions planned).

- run 3, 2026-12-01, 8.8/10, pass (independent reviewer; whole PLAN, attack on the amendment
  2.5-2.7; `openspec validate review-floor-sweep --strict`: valid; `design.md` 7 880 bytes, under
  8 192; builder gate `make lint check-quality` (P-0049) as in `AGENTS.md`)

  | Criterion | Weight | Score | Note |
  |---|---|---|---|
  | Actionability | 0.25 | 9.0 | 2.5-2.7 name files, first test, red reason, acceptance; code anchors verified |
  | Specificity | 0.20 | 8.5 | "descends from" not pinned (is_a only, or mixins too); `served_at`'s order can differ from `Documents.served_class` |
  | Consistency | 0.15 | 8.5 | D-13 table row 5 is not the feature's second scenario; Q-11 to Q-14 (design) vs Q-11 to Q-17 (tasks, qa) |
  | Structure | 0.15 | 9.0 | D-13 table, two error rows, waves and order stated |
  | Disambiguation | 0.15 | 9.0 | class-and-parent, subclass-without-path and unrelated cases each decided |
  | Reference clarity | 0.10 | 9.0 | `router.py:129-136`, `referrer_naming.py:30-37`, `fakes.py:533`, map rows 6638-6649 checked |

  Weighted: 2.25 + 1.70 + 1.275 + 1.35 + 1.35 + 0.90 = 8.825, rounded down 8.8.

  Verified: `collection_items` takes `sorted(...)[0]` and `located(…, names[0], …)`
  (`router.py:129-136`); `located` gives a path only for a served root (`referrer_naming.py:30-39`);
  `rp_path` is read from the class's own annotations (`schema_structure.py:75-83`), so a
  `SpecialShelf` without one is not a served root, and `GET shelves/{id}` reads it
  (`Documents.stored_class` over `family`, `documents.py:187-205`): the new address is served.
  For a class that is itself a served root `served_at` returns it first, so no existing address
  changes except where the named class changes (Shelf+SpecialShelf). 2.7: each dropped test's
  spec scenario is still named by a feature row (6638-6643), including both 404 cases (`nobody`,
  `s1`); the claims left unproven (default `limit`/`offset`, Ada's page) are named in D-14.
  Order 2.2 → 2.5 → 2.6 → 2.7 is sound (2.6 and 2.2 share `router.py`; 2.5-2.7 share the test file).

  Gaps:
  - A. `inputs/design-details.md` D-13, `specs/rp-service-api/spec.md`: "none of the others
    descends from" does not say whether mixins count. `Documents._most_specific`
    (`api/services/documents.py:222-232`) already implements this rule over `family` (is_a and
    mixins, `schema_structure.py:676`); a new `most_specific` on `class_ancestors` or is_a only is
    a third rule. Fix: define "descends" as `family(view, name)` (is_a and mixins), and say why
    `Documents._most_specific` is not reused (or reuse it).
  - B. `inputs/design-details.md` D-13: `served_at` takes the first served root "in
    `view.class_ancestors` order", while `Documents.served_class` (`documents.py:167-185`) picks
    the most specific served class, ties by name. With a served root reached through a mixin and
    another through is_a, the two disagree (the address and the route class differ). Fix: state
    `served_at` as the most specific served root among the class and its ancestors, ties by name
    (the `served_class` rule), with a row for it, or record the edge case as out of scope.
  - C. `inputs/design-details.md` D-13 table row 5 (head `SpecialShelf` only, "same") is not the
    feature's second scenario (head `SpecialShelf` and `Shelf`, own path: `Shelf`/`shelves` today,
    `SpecialShelf`/`special-shelves` after, a change), yet T13 maps one test id per example. Also
    the inline schema has no `SpecialShelf` with its own `rp_path`. Fix: make row 5 the feature's
    case (Today `Shelf`, `shelves`; After `SpecialShelf`, its path) and name the second schema.
  - D. `design.md` Open Questions says "Q-11 to Q-14 open"; `tasks.md` and `inputs/qa.md` have
    Q-11 to Q-17. Fix: "Q-11 to Q-17".
  - E. `tasks.md` 2.7 and `inputs/design-details.md` D-14 cite map rows 6646-6649 and 6638-6643 by
    line; stage 1's 1.6 adds rows before stage 2 runs, so the lines will move. Fix: cite the rows
    by test id.
  - F. `inputs/design-details.md` D-13: "a new `test_collection_holder_class.py` if the file would
    pass 300 lines" — `test_collections_route.py` is already 321 lines, and 2.6 runs before 2.7's
    trim, so the new file is forced. Fix: say so (new file), or run 2.7 before 2.6.

  Accepted gaps: none (owner decides).

  Gaps A–F folded in by the planner, 2026-12-01 (R-0005).

- run 4, 2026-12-01, 8.8/10, pass (independent reviewer, fresh; whole PLAN as re-planned
  MEDIUM, attack on stage 3; `openspec validate review-floor-sweep --strict`: valid; `design.md`
  11 240 bytes, under MEDIUM's 12 288; minimums met: 7 anti-pattern rows, 20 error rows, 3 worked
  examples; builder gate `make lint check-quality` (P-0049) as in `AGENTS.md`)

  | Criterion | Weight | Score | Note |
  |---|---|---|---|
  | Actionability | 0.25 | 9.0 | 3.1-3.7 name files, first test, red reason, acceptance; lead-only 3.1 with `make generate` committed before builders |
  | Specificity | 0.20 | 8.8 | D-16's effect on the C-1 and cycle checks (two-type data) not stated; names-vs-IRIs comparison not pinned |
  | Consistency | 0.15 | 8.5 | spec scenario "read as the class" names a cascade that no test proves; "identical to `Documents`" holds only for distinct class IRIs; 3.1's extra `make check-all` |
  | Structure | 0.15 | 9.2 | D-13 six-row table, D-15 enumeration table, waves and order |
  | Disambiguation | 0.15 | 8.5 | class + parent, pathless subclass, unrelated, mixins decided; shared class IRI and route vs `served_class` tie-break not |
  | Reference clarity | 0.10 | 9.0 | anchors verified; lock evidence cites the wrong rule; 0.1, 2.4, 3.7 carry no `design.md#d-n` |

  Weighted: 2.25 + 1.76 + 1.275 + 1.38 + 1.275 + 0.90 = 8.84.

  Verified against the code: `documents.py:167-185, 222-232`, `referrer_naming.py:23-39, 56-70`,
  `reference_collections.py:57-78, 520, 548`, `write_guards.py:135, 310`, `router.py:116-142`,
  `mapper.py:249`, `documents.py:600-603`, `schema_structure.py:75-83, 412-424, 676-693`,
  `fakes.py:533-579`, and every D-15 table row (`test_documents.py:128-146`, `test_openapi.py:85-108`,
  `test_allowed_actions_adversarial.py:360-375`, `read_bodies.py:58-72`,
  `test_ext_jsonld_context.py:74-100`). `family` is is_a plus mixins, as `_most_specific` uses it.
  In the current toy, only `SpecialIssue` is a non-root under a served root, and no `SpecialIssue`
  refers to anything, so no existing referrer address moves (D-17 holds; E10, E11, E13 and
  `test_a_referrer_of_an_unserved_class_has_no_address` stay `None`). `schema/services` imports
  neither `api` nor `collaboration`; the toolkit manifests list only `schema.py` and
  `schema_structure.py` from `rdf_persistence/`. An added class is `SAFE` in the lock
  (`rdf_persistence_generation/lock.py:265-266`), and adding a subclass leaves `Shelf`'s locked
  entry unchanged (`lock.py:88-99`): additive. No toy enumeration was found beyond the D-15 table
  (searched: `served_roots`, `all_classes`, path lists, `Pamphlet`/`SpecialIssue` lists); 3.1's
  "any red outside the table" clause covers the rest.

  Gaps:
  - A. `inputs/design-details.md` D-16, `design.md` RISK-8: "the four call sites keep their logic"
    understates the effect. For a collection stored with two types, the class also decides which
    holders `_holders` (C-1, `write_guards.py:285-295`) and the cycle walk
    (`_decoded_if_nesting`, `write_guards.py:317-320, 428`) see, not only the decoding. The spec
    scenario "a collection stored as a class and its parent is read as the class" also says
    "deleted with cascade", but T15b proves only acceptance and `members` decoding. Fix: name the
    C-1 and cycle effect in D-16 and RISK-8, and add a T15b case for a cascade delete of the
    nesting study shelf (or drop "deleted with cascade" from the scenario).
  - B. `inputs/design-details.md` D-13: `most_specific` compares class names through `family`,
    while `Documents._most_specific` compares class IRIs (`documents.py:224-231`,
    `self._iri_of(other) in self._family[cls.name]`). The two differ when two classes share a
    `class_uri`, which the toolkit supports (`lock.py:113-118`,
    `tests/generator/unit/test_ext_shacl.py:101`). There, today's rule finds no leaf and the new
    one finds the subclass. `test_documents.py` has no such case, so "unchanged and green" does not
    prove the delegation identical. Fix: state names or IRIs in D-13 and add the T17 case that
    pins it.
  - C. `inputs/design-details.md` D-13, D-17: the route takes the most specific collection class,
    then `served_root` of that one class. `Documents.served_class` takes the most specific of the
    served roots met by all the types. With two unrelated types where a pathless subclass sorts
    before the unrelated class and its root sorts after it, the route names a different class than
    `served_class` (both addresses stay readable). Fix: one sentence in D-13 saying the address is
    `served_root` of the chosen class, not `served_class` of all types, or a seventh table row.
  - D. `tasks.md` 3.1: "`make check-all` green on the stage branch" adds a third full gate to the
    stage (3.7 runs it again before the PR). `AGENTS.md` allows the lead one before the PR and one
    after the fix pass. Fix: accept 3.1 by `make check-generated check-freshness` and the D-15
    table's test files run narrowly, and leave `make check-all` to 3.7.
  - E. `inputs/design-details.md` D-15: "additive for the schema lock" cites rp-schema-migrations
    "an added optional slot", which is not the rule for an added class. Fix: cite
    `rdf_persistence_generation/lock.py:265-266` ("class added", `SAFE`). Also say whether the two
    classes go between `Shelf` and `BookCollection`, because `schema_without_collection_classes`
    (`test_collections_route.py:253-264`) cuts the text from `BookCollection:` to `Display:`.
  - F. `tasks.md` 0.1, 2.4, 3.7: no `design.md#d-n` anchor (checklist item 12). Fix: anchor 3.7
    to D-11 to D-17 for its rows and CHANGELOG lines, and 2.4 to D-6 and D-7.

  Accepted gaps: none (owner decides).

  Open before stage 3 (not scored as gaps): Q-18 to Q-20 (DEC-9's module, DEC-10) and the
  scenario sign-off of the two feature files and six new scenarios.

  Gaps A–F folded in by the planner, 2026-12-01 (R-0005).
