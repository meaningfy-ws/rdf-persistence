# Seeds and Q&A: workflow-route-control

**Secondary.** Kept as shaped on 2026-12-02; never deleted or groomed. `proposal.md` is the truth.

## Seeds read

- Issue #662, *A consumer cannot decline the generic transition route, and it silently shadows the
  consumer's route on the same path* (its three asks and its acceptance).
- `openspec/changes/README.md` row 39 (SMALL, one stage, rebases on `catalogue-port` stage 1).
- `docs/modules/ROOT/pages/howto/workflow.adoc` (the route: lines 208–248; the stale limit
  "No route for a transition": line 610).
- `rdf_persistence/api/entrypoints/service.py` `install_service` (the router is included at line
  220, before any route the consumer adds afterwards).
- `rdf_persistence/api/entrypoints/router.py` `add_workflow_routes` (line 911), called by
  `add_aggregate_routes` (line 1062) for every served class with a workflow of its own.
- `openspec/specs/rp-service-api/spec.md`, *The router moves an aggregate along its workflow*.
- PR #707 (`catalogue-port` stage 1): open on 2026-12-02; touches `router.py` and `kit.py`.

## Round 1 (2026-12-02), answered by the developer

| # | Question | Answer |
|---|---|---|
| Q-1 | Shape of the per-class opt-out? | A set of class names on `install_service`, `declined_moves`; only `POST …/transitions` is left out, the history `GET` stays; matched by the exact name of the route's class; a name that is no served class under a workflow stops start-up (`ValueError`). |
| Q-2 | Which clashes stop the start? | Routes registered **after** `install_service` only. A consumer route registered before keeps overriding, as today; documented as a limit. |
| Q-3 | Which toolkit routes does the check cover? | Every route the toolkit mounts, not only `transitions`. |

Proposed by the planner and carried into the PLAN for sign-off at the gate: the test scenarios
(design.md, *Examples*) and the risks RISK-1 to RISK-3.
