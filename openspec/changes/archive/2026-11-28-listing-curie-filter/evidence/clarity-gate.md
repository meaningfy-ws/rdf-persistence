# Clarity gate: listing-curie-filter

- planner self-assessment, 2026-11-28, 8.8/10 (not a gate run; a fresh reviewer gates next)
- run 1, 2026-11-28, 8.9/10, fail (fresh reviewer). Code claims checked and true: reads compact in
  `Documents.frame` (`jsonld.frame` with `self.context`), writes expand in `Documents._triples`
  (`triples_of`, pyld), `typed_value` takes `mwb:x` as a scheme (`_SCHEME` fullmatch), the
  router's one `plan` call is in `listing`. Gaps: (1) the scenario "an undeclared prefix
  round-trips" and TC-3b named no slot; the toy has `sequel_of` (a reference, its shape only
  `sh:nodeKind sh:IRI`, written with an outside IRI in `test_documents.py`); (2) RISK-1 and task
  1.1 listed the wrong files: missed `tests/unit/api/test_workflow_routes_adversarial.py`, listed
  three in-process files that do not change; (3) tasks had no `design.md#` anchors and D-55 no
  path. All fixed in the PLAN and the spec.
- run 2, 2026-11-28, 9.2/10, pass (fresh reviewer), reading only run 1's gaps.

## Scenario sign-off

- 2026-11-28: the developer signed off the scenarios of `specs/rp-service-api/spec.md`, with
  Q-1 to Q-4 answered as recommended (`inputs/qa.md`). The scenario "an undeclared prefix
  round-trips" was added on the developer's Q-3 remark, as part of that sign-off. No re-score.
