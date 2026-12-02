# Design: workflow-route-control

Derives from: EPIC `workflow-route-control` (proposal.md, DEC-1 to DEC-5); issue #662.

## Context

`install_service` includes the generic router at `service.py:220`; `build_router` calls
`add_aggregate_routes` per served root, which calls `add_workflow_routes` (`router.py:911`): it
mounts `POST` and `GET …/{aggregate_id}/transitions` when `kit.workflows.for_class(cls.name)` is
not `None`. FastAPI (0.162, pinned) builds the OpenAPI document from the mounted routes, so a route
not mounted is not listed. `include_router` is lazy: it appends **one** `_IncludedRouter` entry to
`app.router.routes`, which has no `path`, `path_regex` or `methods`;
`fastapi.routing.iter_route_contexts(routes)` flattens entries into `RouteContext`s carrying the
full (prefixed) `path` and `methods`, as FastAPI's own OpenAPI does. Entries the consumer adds after
`install_service` returns come later in `app.router.routes`; the first route whose path and method
match is served, and a path-only match does not stop the search.

## Algorithm

**Declined moves (DEC-1, DEC-2).**

1. `install_service(..., declined_moves: Iterable[str] = ())` passes `frozenset(declined_moves)` to
   `build_router(kit, declined_moves=...)`.
2. `build_router` computes `movable = {cls.name for each served root cls if
   kit.workflows.for_class(cls.name) is not None}`, the same classes `add_workflow_routes` serves
   today. A name in `declined_moves - movable` raises `ValueError("declined_moves names <name>,
   which is no served root class under a workflow")`; with several, the first in sorted order.
3. `add_aggregate_routes` passes `declined=cls.name in declined_moves` to `add_workflow_routes`,
   which then skips only the `POST` line; the `GET` stays.

**Shadow check (DEC-3, DEC-4, DEC-5).**

1. In `install_service`, `first = len(app.router.routes)` before `include_router`, and
   `ours = app.router.routes[first:]` after it: the toolkit's entries (today one
   `_IncludedRouter`).
2. `_run_at_startup(app, kit, ours)`: the lifespan's first statement, before
   `ensure_system_database`, is `_refuse_shadowed(app.router.routes, ours)`.
3. `_refuse_shadowed`: find the position of `ours[-1]` by identity
   (`next(i for i, r in enumerate(routes) if r is ours[-1])`; the entry is a dataclass, so
   `index` would compare by equality); `later = routes[i + 1:]`. Flatten both with
   `iter_route_contexts`. A context's key is `(method, compile_path(ctx.path)[0].pattern` with
   `(?P<name>` turned into `(`)` for each of its `methods` (`starlette.routing.compile_path`); a
   context with `methods` `None` (a `Mount`, a WebSocket route, a `Route` wrapping an ASGI app) has
   no key. The first later context with a key a toolkit context also has raises
   `ValueError(f"{method} {clash.path} repeats {mine.path}, which the toolkit serves; a route added
   after install_service is never reached")`, both paths full (prefixed); for a toolkit
   `POST …/transitions` the message adds `"; decline it with declined_moves"`.
4. Nothing goes in `kit.py` (it conflicts with PR #707). `router.py` gains only the parameter and
   the skip; the check lives in `service.py`.

## Examples (the scenarios to sign off)

| # | Given | When | Then |
|---|---|---|---|
| E1 | toy service, `declined_moves={"Book"}` | `POST /…/books/{id}/transitions` | 405 (D-1); the book's state is unchanged; the OpenAPI document has no `post` on that path and keeps the `get` |
| E2 | E1, plus a consumer `POST` route on that path added after `install_service` | the consumer route is posted to | the consumer's endpoint answers (task 1.1); the service starts (task 1.2) |
| E3 | a toy schema with `Magazine` also under `review` (`library_with`, as the special-issue tests do), `declined_moves={"Book"}` | `POST` to a magazine's `transitions` | 200 as today |
| E4 | `declined_moves={"Nope"}`, or `{"Shelf"}` (served, under no workflow) | `install_service` | `ValueError` naming the class |
| E5 | no `declined_moves`; a later `POST` route on `…/books/{cm_id}/transitions` (other parameter name) | the app starts | `ValueError` naming `POST`, the path and `declined_moves`; no database was created |
| E6 | a later `PUT` on a toolkit member path | the app starts | `ValueError` naming `PUT` and the path (DEC-5) |
| E7 | a later `PATCH` on a toolkit member path, a later `GET` on a path the toolkit does not serve, an `app.mount` | the app starts | it starts |
| E8 | a consumer `POST …/transitions` registered *before* `install_service` | the app starts and it is posted to | it starts; the consumer's route answers (DEC-4) |
| E9 | a service with `prefix="/api"` and a later clashing route under `/api` | the app starts | `ValueError` naming the full path |
| E10 | a later `app.include_router(r)` whose `r` has `POST …/books/{x}/transitions` | the app starts | `ValueError` naming `POST` and the path |

## Anti-patterns

| Do not | Do instead |
|---|---|
| Read `path`, `methods` or `path_regex` off `app.router.routes` (an included router has none: the check would never fire) | Flatten with `iter_route_contexts` |
| Compare `route.path` strings (`{id}` vs `{cm_id}` would miss the clash) | Compare compiled patterns with group names stripped |
| Compare all pairs of routes, or earlier routes too | Only routes after the toolkit's last one (DEC-4) |
| Add a field or a check to `ServiceKit` | Pass the set to `build_router`; check in `service.py` |
| Check at `install_service` time | Check in the lifespan: the consumer's routes do not exist yet at install time |
| Return 404 by adding a stub route for a declined move | Mount nothing; accept 405 (D-1) |

## Error matrix

| Input or state | Result |
|---|---|
| `declined_moves` names no served root class, or one under no workflow | `ValueError` from `install_service`, naming it |
| a declined class with no consumer route, `POST …/transitions` | 405, `Allow: GET` |
| a later route, same method and compiled path as a toolkit route | `ValueError` at start-up, before any database work |
| a later route, same path, other method | starts; no clash |
| an earlier consumer route that repeats a toolkit route | starts; the consumer's route answers (documented limit) |
| a later `Mount`, WebSocket route, or `Route` wrapping an ASGI app (`methods` `None`) | skipped; documented limit |
| a later included router holding a clashing route | `ValueError` at start-up (E10) |
| a test client that never runs the lifespan | no check (RISK-3) |

## Decisions (PLAN level)

- **D-1**: A declined class keeps `GET …/transitions`, so a `POST` with no route of the consumer's
  answers 405 with `Allow: GET`, not the 404 #662 expected. The 405 is what Starlette does and is
  true; a stub for a 404 would be a toolkit route for the check to trip on. Signed off by the
  developer, 2026-12-02.
- **D-2**: One builder takes T1 then T2 (both edit `service.py`); the lead writes T3 (the docs); one
  review pass (SMALL, `meaningfy-code-review` one pass).

## Delivery decisions

- **D-3** (stage 1 review, L2+L3, 6 findings, none Critical): lead-fixed as light chores W1 (the
  `PUT` scenario's map row), W2 (E10 asserts the path), W3 (E5/E6 assert the toolkit path and that
  only a move hints `declined_moves`), S4 (status rows in order), S5 (the docs say a converter is
  another pattern). Under the floor: S6 (E2's 1.1 test adds its route after start-up by design; the
  start is checked in `test_service_shadowed_routes.py`).

## Risks

- **RISK-1** (likely for a consumer that copied the 0.22 path, impact: no start): a service that
  already has a later clashing route stops starting after the upgrade. Accepted: that route was
  never reached; the message names it and the fix. Release notes say so.
- **RISK-2** (likely, low impact): PR #707 changes `router.py`. Mitigated: no edit to `kit.py`;
  rebase onto it if it merges before this PR.
- **RISK-3** (certain, low impact): an app driven without its lifespan runs no check. Accepted and
  documented; production servers run the lifespan.
- **RISK-4** (possible, low impact): an existing test or the toy service adds a later route that
  clashes. Caught by `make check-all`; fix the test's route, never weaken the check.

## Tests that move

None move or are rewritten; the OpenAPI golden is unchanged (the toy declines nothing).
