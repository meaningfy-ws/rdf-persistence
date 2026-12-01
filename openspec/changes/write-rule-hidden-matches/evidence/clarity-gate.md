# Clarity gate of write-rule-hidden-matches

PLAN = `design.md` + `tasks.md`, with the spec deltas (`rp-service-api`, `rp-testkit`,
`rp-access`) and `features/write_rule_hidden_referrers.feature`. Attack before the gate:
[attack.md](attack.md) (A-1 to A-15).

- run 0 (planner self-check), 2026-12-01, 8.9/10
  Rubric: actionability 9.0, specificity 9.0, consistency 9.0, structure 9.0, disambiguation 8.5,
  reference clarity 9.0. Minimums for SMALL met: 5 anti-pattern rows (3), 13 error rows (3),
  1 worked example (1). `design.md` 7 782 bytes (budget 8 192).
  Gaps seen, left for the fresh reviewer:
  - G1 The write transformer's binding (DEC-5) has a test (T7) but no spec scenario of its own.
  - G2 (fixed after the self-check) The feature's "Bob" is the scene's `ada`, whom `ban_reading`
    bans; task 1.3 now says so.
  - G3 T7 proves the root is not an argument by the method's signature; the property "about the
    guarded root only" rests on D-2's construction, which T7's per-registry cases cover.
  - G4 Every decision is provisional until the owner's review (tasks.md TODO).

Accepted gaps (`DEC-` ids): none yet; the lead runs the real gate with a fresh reviewer.

- run 1, 2026-12-01, 8.6/10, fail
  Independent reviewer. Rubric: actionability 8.5, specificity 8.5, consistency 8.0, structure 9.5,
  disambiguation 8.0, reference clarity 9.5. Minimums for SMALL met; `design.md` 7 782 bytes
  (budget 8 192); `openspec validate --strict` valid; task gate `make lint check-quality` (P-0049)
  as AGENTS.md. Code anchors of leak-analysis §1 checked and right.
  Gaps:
  - A `specs/rp-service-api/spec.md`, `specs/rp-testkit/spec.md`, `design.md` error matrix:
    `Session.find` lists the class *and its descendants* (`listing.py` l.536 `targets=self._family(cls)`,
    `schema_structure.py` l.676 `family`), while the fake matches `type(model) is cls`
    (`fakes.py` l.632); "exactly the root class" and the row "exact-class match, as find" are false
    for the real reader, and the toy library has no root derived from a root
    (`test_aggregate_validators.py` l.73), so conformance cannot catch it. Fix: state the family
    match (real reader counts descendants: fail closed), make the fake's new call match the family
    or record the divergence as a fake limit; correct the matrix row.
  - B `tasks.md` 1.2, `design.md` T6: a conformance `Case` gets one pre-built reader, bound to
    `referred`; "hidden referrer True" and "readable only False" cannot both hold for that one
    root, and the "another slot" case names no slot. Fix: say how (a second root in `Seeded`, e.g.
    `iri_value` held by the readable book only, and a reader factory taking `root=`, or a case
    over another class), and name the other slot (one taking `str`, e.g. `text_slot`).
  - C `design.md` D-1, D-3: `hidden_referrers.py` needs `find_items` and
    `refuse_values_not_of_the_slot` from `aggregate_validators.py`, which imports it to delegate:
    an import cycle. Fix: D-1 says `_Reader` runs the checks and passes the result, or the helpers
    move, or the import is local.
  - D `specs/rp-service-api/spec.md`, `design.md` D-4: the transformer's reader has an empty
    `GuardContext` (`aggregate_validators.py` l.591) and runs at plan time in a batch, before any
    step is applied (`aggregates.py` l.371-393), so "leave out a root the transaction removed
    earlier" does not hold for it. Fix: say transformers judge every referrer as stored (fail
    closed), and scope the spec sentence to validators and delete validators.
  - E `design.md` error matrix, `proposal.md` DEC-4: a referrer added or re-pointed *to* the root
    earlier in the same unit of work is missed by both calls (`Session.find` reads the store;
    `find` drops `collected`), a fail-open of the two-call rule; the row "A referrer added before
    the commit" mixes it with a concurrent writer. Fix: a separate row (same unit of work, missed,
    documented in task 1.4's subsection), and "fail closed" in DEC-4 limited to re-points away.
  - F `tasks.md` 1.4, `design.md` RISK-1: access-control.adoc l.214 says a count that followed
    the narrowing "would tell the class and slot of a hidden referrer"; the new row must say why
    this call may narrow (the consumer's code fixes class and slot, the caller cannot vary them).
    Fix: put that sentence in task 1.4's accept line.
  - G `design.md` error matrix row "Reader built with no root": the runner's 500 is tested by
    neither T3 nor T6 (T6 is conformance). Fix: name the runner test (T3 through
    `run_aggregate_validators`).
  Accepted gaps: none (owner decides).

- run 2, 2026-12-01, 8.8/10, pass
  Fresh independent reviewer. Rubric: actionability 9.0, specificity 8.5, consistency 8.5,
  structure 9.5, disambiguation 8.5, reference clarity 9.0 (weighted 8.825). `design.md` 7 475
  bytes (budget 8 192); `openspec validate --strict` valid; task gate `make lint check-quality`
  (P-0049) and the builder guards as AGENTS.md. Verified: `listing.py` l.536, `fakes.py` l.632,
  `aggregate_validators.py` l.45-124 and l.591, `GuardContext` (`session.py` l.561-584), the three
  `reader(` call sites (`write_guards.py` l.180, l.211; `aggregates.py` l.149) are the only ones,
  `books.yaml` l.96-103, `access-control.adoc` l.214 and l.221-223, `scene.py` `ban_reading`; the
  moved helpers are not in `tests/fixtures/public-surface.json` (no public path changes); the
  route gates `modify` before a transformer runs (`router.py` l.948). Leak: none found beyond
  RISK-1/RISK-6; fail closed in every order a hidden referrer can take.
  Gaps:
  - A `design.md` algorithm and D-4, error matrix row "No caller": `may_read is None` answers
    `False` before `Session.find`, so with no caller an unknown slot or a `cls` that is no root
    answers `False` instead of `BadQuery`/`ValueError`, against `specs/rp-service-api/spec.md`
    ("as `find` does", unconditional); the fake always refuses, so fake and real diverge and a
    rule's typo passes in caller-less writes. Fix: drop the no-query short-cut (with no caller
    nothing is hidden, so the loop answers `False` anyway), or check the slot against
    `cls.model_fields` first; add a T2 case "no caller, unknown slot: `BadQuery`".
  - B `specs/rp-service-api/spec.md` scenario "a slot that cannot hold the root",
    `inputs/test-design.md` T2: the toy `Book` has no `pages` slot and no integer slot
    (`tests/fixtures/library/domain/generated/books.py` l.61-81); `pages` takes the unknown-slot
    path, so T2 would pass for the wrong reason. Fix: use `published` (a date) or `genre` (an enum).
  - C `design.md` RISK-7 and error matrix, task 1.4: a *readable* referrer changed earlier in the
    unit of work but kept on the root (e.g. `b1` renamed) is missed by both calls too (`find`
    drops `collected`, the new call skips readable ones): broader than "pointed to the root".
    Fix: RISK-7, its spec scenario and the 1.4 sentence say "any referrer changed earlier in the
    same unit of work".
  - D `design.md` D-1: the names kept importable from `aggregate_validators.py` (`_adapter`,
    `checked_find_values`, `find_items`, `refuse_values_not_of_the_slot`) are unused there, so
    ruff `F401` fails `make lint`; "~70 lines net" is closer to ~50. Fix: name the mechanism
    (`import x as x` or `__all__`) and the estimate.
  - E `tasks.md` 0.1, `proposal.md` DEC-7: if `module-size-and-layers` merges first, `fakes.py`
    (714 lines, over 300) grows past its ceiling. Fix: 0.1 checks that too; if merged, raise the
    ceiling in this diff as its DEC-2 requires.
  - F `design.md` RISK-6: HTTP creates mint the IRI (`aggregates.py` l.219, l.375), so a
    client-named free IRI is only a library caller's `add_graph`. Fix: say where it applies.
  Accepted gaps: none (owner decides).
  Gaps A–F folded in by the planner, 2026-12-01 (R-0005).
