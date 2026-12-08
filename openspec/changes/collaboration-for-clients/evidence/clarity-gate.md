# Clarity gate of collaboration-for-clients

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite MEDIUM. Bar 9 (the skill); R-0005 would accept 8.8.
At most two runs; run 2 reads only the gaps run 1 listed.

Before the gate the planner attacked the PLAN against the code at `0245365a0` and folded in two
fixes (D-1 checks `read` before reading the stored graph; D-5's class resolution). Run 1 was a
fresh read-only reviewer (an attack against the code, then the gate); run 2 another fresh
reviewer on run 1's gaps only. Each load-bearing claim of run 1 was checked in the code by the
planner before the fold-in.

run 1, 2026-12-08, 8.2/10, fail
run 2, 2026-12-08, 9.1/10, pass

No gap was accepted below the bar; no `DEC-` was added for one.

## Scores

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 8.0 | 9.5 |
| Specificity | 0.20 | 8.5 | 9 |
| Consistency | 0.15 | 8.0 | 9 |
| Structure | 0.15 | 8.5 | 9 |
| Disambiguation | 0.15 | 8.0 | 9 |
| Reference clarity | 0.10 | 8.5 | 9 |

## Run 1 gaps and their fold-in

| # | Severity | Gap | Fold-in |
|---|---|---|---|
| 1 | major | By-IRI `GET` through `ThreadApi.thread`: `page_request` refuses `target` | D-5.3: `thread` takes the paging; task 2.3 |
| 2 | major | By-IRI `POST`: `Location` is the request path | D-5.3: `comment` takes `location`; task 2.3 test |
| 3 | major | A foreign `sub` breaks the Zitadel id pattern: 500 | D-4 drops such ids, no call when none left; E15; task 1.2 test |
| 4 | major | `audience_roles` tenant-only, the `POST` accepts aggregate-level roles too | D-3 widened to tenant and aggregate, both role tables; Q-4 to the owner; task 2.1 |
| 5 | major | `design.md` over the MEDIUM budget (18,117 bytes) | Cut to 12,269 bytes |
| 6 | minor | Class resolution re-invented | D-5.2 reuses `served_class_of`, moved to `router.py` |
| 7 | minor | 404 detail text | Standard `not-found`, no detail |
| 8 | minor | `access.py` called a generator input | Preamble names the schemas only |
| 9 | minor | 0.1 ticked before the evidence existed | Ticked with this file |
| 10 | minor | Take/drop rows overlapped, order unstated | E4, E7 fixed; order in D-1 |
| 11 | minor | `_require_stored` unnamed | Context, D-1, task 1.3 |
| 12 | minor | Anchors, paths, "extend" | Fixed in tasks |
| 13 | minor | Two scenarios unproved | OpenAPI assertion in 1.3; "one port call" in the spec |
| 14 | minor | Mount point of `rp-comments` | Before the aggregate loop, beside `rp-events` |
| - | note | The by-IRI 403 after #994 | Task 0.3 re-checks; RISK-5 |

## Run 2 new gap

| # | Severity | Gap | Fold-in |
|---|---|---|---|
| 15 | minor | D-3's widening assumes #977 refuses system-level audiences | Task 0.3: #977 merged before stage 2 |

## Scenario sign-off

Signed off by the owner, 2026-12-08, with (a) for Q-1 to Q-4 (task 0.2). The answers are the
PLAN's recommendations, so the gated PLAN needs no re-gate.
