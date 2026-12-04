# Clarity gate of mcp-surface

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite LARGE. Acceptance at 8.8 or above (R-0005, the
developer's rule in force; the skill's bar is 9). At most two runs; run 2 reads only the gaps run 1
listed.

Run 1 was a fresh read-only reviewer (P-0006: an attack on the PLAN against the code at
`e9d227672`, then the gate). Run 2 was the planner, on run 1's gaps only, each checked in the code
before the fold-in.

run 1, 2026-12-04, 8.05/10, fail
run 2, 2026-12-04, 8.9/10, pass (planner)
fresh reviewer (lead's), 2026-12-04, 8.78/10, fail (just under 8.8); its 2 security blockers and
7 gaps folded in once (below), each checked in the code first; not re-scored by the planner
fresh reviewer re-score, 2026-12-04, 9.2/10, pass (actionability 9.5, specificity 9.5,
consistency 8.5, structure 9.5, disambiguation 9, reference clarity 9); every fix checked in the
code; the B5-area edits leave REST unchanged for callers without an agent. Its one residual gap
(the No-gos line on REST and public names) fixed by the lead

## Scores

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 8.5 | 9 |
| Specificity | 0.20 | 8.5 | 9 |
| Consistency | 0.15 | 7 | 8.5 |
| Structure | 0.15 | 9 | 9 |
| Disambiguation | 0.15 | 7.5 | 9 |
| Reference clarity | 0.10 | 7 | 8.5 |
| **Weighted** | | **8.05** | **8.9** |

Minimums for LARGE met in run 2: 13 anti-pattern rows, 39 error-matrix rows, 3 worked examples.
Run 1 failed checklist items 2, 3, 12 and 13; all 13 pass in run 2. Consistency stays at 8.5: B5
and B6 are plans, so `kit.policy` and B5's other names are taken from their plans and re-read at task 0.3
(RISK-5). Reference clarity stays at 8.5: the SDK facts rest on its documentation, confirmed only
by spike 1.1 (RISK-1, RISK-7). The seven questions were answered by the developer after run 2,
option (a) each, the options the PLAN was scored on: no re-score needed.

## Gaps of run 1 (the attack), folded in once

| # | Severity | Gap (checked in the code) | Fold-in |
|---|---|---|---|
| G1 | blocker | MCP would move a class whose move the consumer declined; the kit does not keep `declined_moves` (`service.py:77`, `:239`) | D-5: `kit.declined_moves`, `bad-query`; DEC-6; TC-3.2-11; error row |
| G2 | blocker | `structured_problem` returns `None` for a `RuleRefusal`; REST answers it by `refusal_response`, an HTTP response (`problems.py:238-248`, `:287-315`) | D-8: `refusal_problem` and `problem_of` moved out of `problems.py`'s HTTP functions; task 1.5; RISK-12 |
| G3 | major | `rendered_class` on a free IRI raises `StoredDataInvalid` (500), e.g. the tenant root (`documents.py:169-222`, `access.py:261-266`) | D-5 `served_class_of`; TC-1.6-12; error row; anti-pattern |
| G4 | major | 500-kind errors would be silent tool errors; REST logs them (`problems.py:349-363`) | D-8: `problem_of` logs as REST; TC-1.5-2, TC-1.6-13 |
| G5 | major | `list_tenants` used `kit.rules`, ignoring the ceiling (`tenancy.py:878-900`) | D-5: `visible_tenants` takes the policy; TC-2.1-4, TC-2.1-5 |
| G6 | major | `mcp-modules-reach` allowed too little for D-4 and D-5 | D-1: a `forbidden` contract and the full list of what the modules import |
| G7 | major | the token's `act` agent overrides the MCP agent's ceiling, undecided | DEC-3 accepts it; RISK-11; TC-1.6-11 |
| G8 | major | B5 D-11 item 1 says "the kit's verifier"; DEC-2 forbids it | DEC-2 records the refinement; the report asks B5's how-to to follow |
| G9 | major | the proposal said `tool_groups`, the design two booleans | DEC-6 and *What Changes* point to D-2 |
| G10 | major | SDK mount path, lifespan re-entry, host checks unverified | D-7 `streamable_http_path="/"`; RISK-7; TC-1.1-5 to -7 |
| G11 | minor | the evidence file was missing | this file |
| G12 | minor | `completed` at `:139`; `kit.policy` not B5's name; `base` and `locate` unsaid | fixed; Context names `kit.policy` as this PLAN's word; D-8 names both |
| G13 | minor | delete's `cls` unsourced; `list_tenants` cap unruled; `limit` inside `query` | D-5 rows |
| G14 | minor | missing cases: `install_mcp` refusals, `NotAcceptable`, lookup and the agent | TC-1.6-8, TC-1.6-14, TC-2.3-3; error row |
| G15 | minor | the D-11 policy example's comment contradicted its actions | fixed |
| G16 | minor | observers' writes attributed to the agent; the bare delegation triple not tied to an activity | D-9: the qualified `prov:Delegation` per activity; observers' attribution argued; TC-3.1-6 |
| G17 | minor | B4 needed before stage 1, not 3; `ScopeGuard` fakes | proposal *Dependencies*; D-9 names the implementations to update |

No gap accepted as a `DEC-`.

## Gaps of the fresh reviewer (8.78), folded in once

| # | Severity | Gap (checked in the code) | Fold-in |
|---|---|---|---|
| F1 | blocker | a move checks `read` and the edge's roles, never `modify` (`transitions.py:109-114`, `:163`), and B5 writes it in a trusted block: a `[read]` agent with writes on could move | D-5 "Moves and the ceiling": a move by an agent needs `modify` (and `annotate` with a comment) in its ceiling, via B5's `AccessPolicy.require_ceiling` called in `Transitions.transition`, so REST agrees; DEC-6; spec scenario; error rows; TC-3.2-12 to -15; TC-3.2-8 moved to `[read, modify]` |
| F2 | blocker | REST mounts no `POST`/`PUT`/`DELETE` for a service-written class but mounts its moves (`router.py:1100-1108`); only create was refused | D-5 "Service-written classes": create, replace, delete refused, move allowed; DEC-6; spec scenario; error rows; TC-3.2-6, -16, TC-3.3-5, -6 |
| F3 | major | `problem_response` sets a bare `Bearer` on every 401 (`problems.py:257-258`) | D-4 step 1: the edge builds its 401 itself; TC-1.3-1 pins the header; error row |
| F4 | major | the verifier's audience and `resource`'s path unchecked | D-7: `JwksTokenVerifier.audience` made public (`jwks.py:114`), checked when exposed; `resource` path = `mcp.path`; TC-1.6-15, -16 |
| F5 | major | "`act` not in policy → forbidden on any call" false for `list_tenants`, `describe_class` | D-5 rows: empty page; answered; worked example and error rows; TC-2.1-6, -7 |
| F6 | minor | the delegation's principal taken from `was_associated_with[0]` | D-9: `activity_triples(..., principal=)`, `ValueError` when missing or not associated; callers named (`session.py:1949`, two test files unchanged); TC-3.1-7, -8 |
| F7 | minor | DEC-8 said one transaction; replace and move open two or three sessions (`aggregates.py:259-279`) | DEC-8 and the idempotency note: at most one commit per call, `version` guards the gap |
| F8 | minor | D-1's name list missed `streamable_http_path` and `ctx.request` | D-1 lists both, keywords pinned by `inspect.signature`, `ctx.request` by TC-1.1-2 |
| F9 | minor | task 2.1's test ids out of order; DEC references without anchors | reordered; D-section heads and task references link `proposal.md#key-decisions` |
