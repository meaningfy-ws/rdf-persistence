# Clarity gate of `kit-api-gaps`

Readiness check of the EPIC (lightweight), 2026-11-28: pass (appetite, no-gos, every decision a
`DEC-`).

Attack of the PLAN (by the planner, 2026-11-28): the cases folded in are an application
`Authorised` (DEC-3, error matrix), a target equal to the tenant (worked cases), a grant revoked
mid-batch (RISK-2), a `Workflows` over another schema or with roles the service lacks (PD-4, error
matrix), `load_schema` versus `service_view` views (Rabbit-holes, anti-patterns), parallel changes
on the same files (RISK-1).

- run 1, 2026-11-28, 9/10, pass (planner's own score, before the answers; not the gate of record:
  a fresh reviewer gates the PLAN next)

Decisions: Q-1 to Q-5 answered by the developer on 2026-11-28, as recommended (`inputs/qa.md`);
no `DEC-` is provisional.

Gaps of run 1, folded in on 2026-11-28 with no re-score: the `IdentityNotWired` message is now
exact (design.md PD-1); the docs task names each page's section (tasks.md 4.2); the feature file
uses the fixture's review workflow states `draft` and `in_review`.

- run 2, 2026-11-28, 9.1/10, pass (fresh reviewer). Claims checked against the code: the toolkit
  never calls `kit.identity` (only `kit.py` stores it); `AccessRules.require` raises the
  `require_aggregate` refusals, Prohibitions included, and `Gate.authorised` is a static builder;
  `NoIdentity` in `access/services` and `IdentityNotWired` in `core/domain` meet the layer
  contracts; `Workflows` keeps its definitions in `_by_name`, so a re-check reads no file. Gaps
  found and fixed: PD-4 compared only the class-name map, while `keep_state` reads the class-IRI
  map (now both are compared, by `workflow_name`, with the labels kept for `_check`; error matrix
  and rp-workflow spec follow); tasks 2.2 and 3.3 named scenarios the feature file does not have,
  and the other-schema scenario had no task (now named, over `tests/fixtures/library/partial.yaml`);
  the kit's `Raises:` update added to 3.2; Goals trimmed to stay within the SMALL budget. Left:
  tasks cite `PD-n` ids, not `design.md#` anchors (the decisions are bullets, not headings).

## Scenario sign-off

The developer signed off the scenarios of `specs/` and `features/kit_api_gaps.feature` on
2026-11-28 (relayed by the coordinator). The feature's workflow step was reworded afterwards to the
fixture's state names, with no change of behaviour.
