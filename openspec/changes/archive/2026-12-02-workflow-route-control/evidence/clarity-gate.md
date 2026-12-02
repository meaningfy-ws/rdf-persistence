# Clarity gate: workflow-route-control PLAN

run 1, 2026-12-02, 8.0/10, fail
run 2, 2026-12-02, 9.1/10, pass

Scored: `design.md` + `tasks.md`, read against `proposal.md` and `specs/rp-service-api`, by an
independent agent (`clarity-gate`, full gate), after an attack pass against the pinned FastAPI
0.162 / Starlette 1.10.

Run 1 gaps, all fixed before run 2: C1 (critical) `include_router` is lazy, so the toolkit's entry
in `app.router.routes` has no `path`, `path_regex` or `methods`: the check would never fire; it now
flattens with `iter_route_contexts`. C2 a later included router (E10). C3 routes with `methods`
`None`. C4 the test fixture pass-through. C5 E2 split across tasks. C6 deep links.

Run 2 nits folded in: the variable names in the error message; E2's split noted on its row.

No accepted gaps.

Developer sign-off, 2026-12-02: scenarios E1 to E10; D-1 (405 for a declined move); RISK-1 to
RISK-3 accepted as written.
