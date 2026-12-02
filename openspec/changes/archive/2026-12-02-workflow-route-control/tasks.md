> Derives from: EPIC `workflow-route-control` (proposal.md); serves issue #662 and
> mapping-workbench-v2's upgrade past v0.22.0 (D-12). Decisions: DEC-1 to DEC-5 (proposal.md),
> D-1, D-2 and RISK-1 to RISK-4 (design.md), Q-1 to Q-3 (inputs/qa.md).

One stage, one PR into `develop`. Every code task: the failing test first in `tests/unit/api/`,
seen red for the reason the test names; narrow checks `uv run pytest <file>` and `make lint`; task
gate `make lint check-quality` once, after the edited test files are green (P-0049). Every test
added gets its row in `tests/audit/scenario-map.csv` naming its scenario of
`specs/rp-service-api`. Commit body `Refs: workflow-route-control <task> <DEC-n>`, `Closes #662`
on the last. Builders never commit, never run `make generate` or `uv sync`, never run by hand
`make test`, `make test-fast`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`, and never wait with `tail --pid`, `tail -f … | grep -m1` or `timeout`.

## 1. Stage 1

- [x] **1.1 Decline the move per class** (entrypoints; `router.py`, `service.py`; DEC-1, DEC-2,
  D-1; [design.md#algorithm](design.md#algorithm) *Declined moves*). Tests in
  `tests/unit/api/test_transition_route.py`: [E1 to E4](design.md#examples-the-scenarios-to-sign-off).
  Fixture: add a `declined_moves` pass-through to `ToyService` (`tests/toy_service.py`) and to
  `served()` (`tests/unit/api/transition_scene.py`); E1 to E3 use `served(schema,
  declined_moves=...)`, E3 with `library_with` putting `Magazine` under `review`; E4 uses
  `installed(app, toy, declined_moves=...)`. E2 here asserts only that the consumer route answers.
  Code: `declined_moves` on `install_service` (docstring: parameter and `Raises`), on
  `build_router`, and the skip in `add_workflow_routes`. Accept: E1 to E4 green; no edit to
  `kit.py`.
- [x] **1.2 Refuse a shadowed route at start-up** (entrypoints; `service.py`; DEC-3, DEC-4,
  DEC-5; [design.md#algorithm](design.md#algorithm) *Shadow check*). Depends on 1.1. Tests in a
  new `tests/unit/api/test_service_shadowed_routes.py`: E5 to E10, each entering
  `app.router.lifespan_context(app)`; E5 asserts no database was created (the system database is
  absent from the store afterwards); E2's "the service starts" is added here. Code:
  `_refuse_shadowed` (flattening with `iter_route_contexts`, never reading attributes off
  `app.router.routes`) and its call as the lifespan's first statement; `install_service`
  docstring `Raises` gains the start-up `ValueError`. Accept: E5 to E10 green.
- [x] **1.3 Document** (lead; DEC-1 to DEC-4). `howto/workflow.adoc`: under *Over HTTP*, a
  subsection *Keep your own move*: decline the class with `declined_moves` and mount your route;
  the 405 of D-1; the start-up refusal and its earlier-route limit; the lifespan-only check
  (RISK-3). Remove the stale limit *No route for a transition*. Where `user-manual/serve.adoc`
  lists `install_service`'s parameters, add `declined_moves`. Accept: `make check-docs` green.
- [x] **1.4 Close the stage** (lead). Rebase on `develop` (onto #707 if merged); `make check-all`
  once; one review pass (D-2); fix pass; `make check-all` once more; PR.

## 2. Follow-ups (not this stage)

- [x] **2.1 Open an issue** (#725): `tests/unit/api/test_comment_routes_adversarial.py:57` collects
  `toy.app.routes` with `hasattr(route, "path")`, which on FastAPI 0.162 never sees the toolkit's
  lazily included routes, so its "no rp-comments route" check passes whatever is mounted. Why: a
  test that cannot fail (found by this PLAN's gate, outside its scope).
- [x] **2.2 Open an issue** (#726): `tests/unit/api/test_contract.py::test_every_json_body_is_valid_against_its_schema[POST /libraries/{t}/reviews]`
  failed once under `make check-all` on 2026-12-02 (schemathesis: "Additional properties are not
  allowed ('id' was unexpected)" in `/components/schemas/Invalidation` of the 201) and passed
  alone. Why: the response and its schema disagree on a nested activity's `id`; a random search
  will hit it again.
