# EPIC: Decline the generic move, refuse a shadowed route

Golden thread: issue #662; README row 39; the need it serves (D-12): mapping-workbench-v2 stays
on v0.22.0 until its own move route on `…/transitions` is reachable again. Q&A: `inputs/qa.md`.

## Appetite

SMALL: one capability (the generic router as `install_service` mounts it) touched in two
places, `service.py` and `router.py`, plus its how-to.

## Why

Since 0.23 the toolkit mounts `POST …/{aggregate_id}/transitions` for every class under a
workflow, with no way to leave it out, and before any route the consumer adds. A consumer whose
move checks more than the edge (a review gate on data it gathers) loses its own route on that path
without a word: Starlette answers with the route registered first, and the generic move, which runs
no validator, moves the aggregate past the gate.

## Solution outline

1. A consumer names the classes whose generic move it declines; for them the move is not mounted,
   the OpenAPI document lists none, and the consumer's own route on that path is the one served.
2. When the app starts, a route registered after `install_service` that repeats a method and path
   the toolkit serves stops the start with an error naming both. Shadowing is never silent again.
3. `howto/workflow.adoc` tells a consumer with its own move checks to decline the generic move, and
   drops the stale limit "No route for a transition".

## Key decisions

- **DEC-1**: `install_service(..., declined_moves: Iterable[str] = ())`, class names; for a named
  class only `POST …/transitions` is not mounted; `GET …/transitions` (the history) stays. Reason:
  the history has no consumer-specific checks to lose; rejected: dropping both routes, and a schema
  annotation (it would need the generator and the hard check, beyond SMALL). (Q-1)
- **DEC-2**: A name matches the class of a served route exactly; a subclass served at its own path
  keeps its move unless named too. A name that is not a served root class whose own class follows a
  workflow stops `install_service` with `ValueError` naming it, as a bad validator key does.
  Reason: a typo must not leave the generic move in place silently. (Q-1)
- **DEC-3**: The shadow check runs at start-up, first thing in the toolkit's lifespan, before any
  database work: a route registered after the toolkit's routes, whose method and compiled path
  (parameter names ignored) equal a toolkit route's, raises `ValueError` naming the method and the
  path. Reason: the consumer adds its routes after `install_service` returns, so only start-up sees
  them all; rejected: documenting a manual check (silent when forgotten). (Q-2)
- **DEC-4**: Only later routes are refused; a route registered before `install_service` still
  overrides the toolkit's, as today. Reason: a deliberate earlier override is the one way to replace
  a generic route that cannot be declined, and refusing it would break consumers that rely on it;
  rejected: refusing both orders. (Q-2)
- **DEC-5**: The check covers every route the toolkit mounts. Reason: any generic path can be
  shadowed the same way, and the check costs one comparison per route; rejected: `transitions`
  only. (Q-3)

## Rabbit-holes

- Partial overlaps (a later `{rest:path}` catch-all, a different converter): only equal compiled
  paths are a clash. Do not build a path-overlap solver.
- Mounted sub-applications (`app.mount`) and WebSocket routes have no methods to compare: skip them.
- PR #707 changes `router.py` and `kit.py`: if it merges first, rebase before the PR; keep this
  diff out of `kit.py` so the conflict stays small.

## No-gos

- No opt-out of any other generic route (create, replace, delete, grants, label, history).
- No change to `Collaboration.transition` or the in-process move.
- No hook to run the consumer's validators on the generic move (that is #711's question).
- No refusal of routes registered before `install_service` (DEC-4).
- No schema annotation and no generator change.

---

## What Changes

- `install_service` takes `declined_moves`; the named classes get no generic `POST …/transitions`
  and no OpenAPI operation for it.
- The service refuses to start when a later route repeats a toolkit route's method and path.
  **BREAKING** only for a service that already has such a route: that route was never reached.
- `howto/workflow.adoc`: which of the two a consumer with its own move checks uses; the stale limit
  goes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: the move route can be declined per class; a shadowed route stops the start.

## Impact

`rdf_persistence/api/entrypoints/service.py`, `router.py`; their unit tests;
`docs/modules/ROOT/pages/howto/workflow.adoc`. No change to `kit.py`, the generator or the
generated files.
