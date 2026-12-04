# Clarity gate: class-hierarchy-parts PLAN

Scored pair: design.md + tasks.md (context: proposal.md, specs/, inputs/qa.md). The reviewer was a
fresh agent that had not seen the attack (step 7, folded in as inputs/qa.md "Amendment 1").

- run 1, 2026-12-02, 8.6/10, fail
- run 2, 2026-12-02, 9.2/10, pass

## Run 1 gaps (all closed in run 2)

- A: the union read literally covered references (`Loan.lends`). Fix: D-1 "Which slots", the spec
  requirement, the scenario "a reference stays an IRI".
- B: D-8 did not state the validators' mapping. Fix: an explicit `family_iris`.
- C: task 1.2 left a conditional open. Fix: D-3 states that both generators read the whole root.
- D: D-12 did not name the frame's view. Fix: the whole root's view.
- E: list `@type`, the order of messages, `_keeps_type`, no fallback column. Fix: D-5's three
  ordered checks, matrix rows and a Fallback column, D-13.
- F: no deep links. Fix: anchors and task links.
- G: RISK-3 had no follow-up. Fix: task 4.4.

## Run 2

One new gap, H: D-8's snippet built plain `str` IRIs where `most_specific` compares `URIRef`s.
Checked by the lead (`aggregate_validators._iri` returns `str`) and fixed with `URIRef(...)`, a
one-word edit, so there was no re-gate.

`openspec validate class-hierarchy-parts --strict`: valid.

Assumptions A-1, A-2 and A-3 were confirmed by the developer on 2026-12-02. The developer signed
off the scenarios on 2026-12-02 (inputs/qa.md Q-9b).
