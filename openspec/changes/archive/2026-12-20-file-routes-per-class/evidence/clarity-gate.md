# Clarity gate of file-routes-per-class

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite LARGE. Pass at 9/10 or above (the owner's
instruction, 2026-12-08). At most two runs; run 2 reads only the gaps run 1 listed. Who ran each:
P-0006, a fresh read-only reviewer who did not write the PLAN.

## Runs

run 1, 2026-12-08, 8.50/10, fail (fresh reviewer)
run 2, 2026-12-08, 9.23/10, pass (the same fresh reviewer, run 1's gaps only)

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 8.5 | 9 |
| Specificity | 0.20 | 8.5 | 9.5 |
| Consistency | 0.15 | 8 | 9 |
| Structure | 0.15 | 8.5 | 9.5 |
| Disambiguation | 0.15 | 9 | 9 |
| Reference clarity | 0.10 | 8.5 | 9.5 |

Checklist gaps in run 1: item 1 (actionable, `hard.py`), item 12 (deep links, test paths). Run 2:
all 13 pass.

Run 1 also checked, and found correct: the D-15 old-to-new path table against `split-the-themes`
D-4, D-5 and D-7; the side (generated contract or model-derived data) each new artefact names;
the manifest guard on tasks 1.1, 1.2, 2.1 and 2.5; the module sizes D-13 quotes; that each stage
can ship.

## Run 1 gaps and their fold-in

| # | Gap | Fold-in |
|---|---|---|
| 1 | the new tags miss `checks/hard.py`; `test_hard_check.py:1373` turns red and the UML converter accepts any value | `rp_max_file_bytes` in `PATTERNED_ANNOTATIONS`, the booleans in `ALLOWED_ANNOTATIONS`; value cases in `test_hard_check.py`; tasks 1.1, 2.1 and D-13 name `hard.py` |
| 2 | task 1.1 adds `file_class` to `HardRule`; D-1 calls the check from `boundary_problems` (`BoundaryRule`) | `BoundaryRule.file_class` in D-1 and task 1.1 |
| 3 | TC-1.4a expects `PATCH`, which task 1.5 adds later | TC-1.4a expects four routes; TC-1.5i: a declined class gets no `PATCH` |
| 4 | "one session" promised for the route, tested only inside `FileUpload`; `FileApi.replace` opens a second for `If-Match: *` | the file service reads, checks and writes in one session, the `If-Match` lookup apart (D-11, spec, TC-1.5g) |
| 5 | three test paths wrong | corrected in tasks 1.6, 3.1, 3.5 |
| 6 | D-13 hedges "boundary.py if listed" | 387 +1 in task 1.1 |
| 7 | task 1.3 says four readers; there are two | two, named |
| 8 | tasks 3.3 and 3.5 name no spec scenario | a new streaming requirement (3.3), a new dump-name requirement (TC-3.5a), existing scenario (TC-3.5c), `spec(none="tooling")` (TC-3.5b) |
| 9 | `design.md` 23,749 bytes against the 16,384 budget for LARGE | 16,379 bytes |
| 10 | the spec's `file_validators` key differs from D-6; D-4 names no gate action for `PATCH` | aligned; `Action.MODIFY` |

## Run 2 gaps, folded in without a third run

| # | Gap | Fold-in |
|---|---|---|
| A | D-9 does not say how `FileReads` reaches `_Reader`, nor which of the three readers get it; the size cut dropped the D-15 `reader` row | each registry takes `files: FileReads \| None`; all three readers get `file_content`, none without `files` (`RuntimeError`); signatures and call sites unchanged (`split-the-themes` D-7 holds); TC-2.6f per registry; D-15 row restored |
| B | the dump-name scenario uses a tenant id the id rules forbid | scenario uses tenant `t1`; the non-ASCII case is a unit test of `content_disposition` (TC-3.5a) |
| C | task 3.3 names no tier | unit |

Owner questions carried outside the score: Q-1 (a streaming multipart parser: `python-multipart`
as a direct dependency or our own), Q-2 (`PATCH` or `PUT` for the document-only change), Q-3
(#948's in-process write items: a follow-up or stage 3).

## Owner answers, 2026-12-08

No new gate run: the planner attacked the changed parts with the 13-item checklist.

| Answer | What changed |
|---|---|
| Q-1: `python-multipart` direct, pinned to the locked 0.0.34 | task 3.2 opens with the lead's step (`pyproject.toml`, `uv lock`, `uv sync`); D-10, RISK-1 |
| Q-2: `PUT {member}`, not `PATCH` | proposal DEC-5 amended in place ("was `PATCH`"); D-3, D-4, D-11, the algorithm; task 1.5 and its TCs, TC-2.3f, TC-2.5a, task 1.7; `rp-service-api` requirement and scenarios, a new scenario "a declined class has no document change" (TC-1.5i); new TC-1.5j (a consumer `PUT {member}` and the decline hint) and TC-1.5k (one `PUT {member}` per file class in the OpenAPI). Checked: no route takes `PUT {member}` on a file class today (design.md anchor row) |
| Q-3: fold #948's in-process write items into stage 3 | new task 3.6 (`write_planned`, TC-3.6a to d); docs and close renumbered 3.7, 3.8; D-12 and anchor rows; a new `rp-service-api` requirement and a new `rp-catalogue` delta (scenario "a read stopped early") |

Self-attack findings, folded in: D-3's `_decline_hint` read only the last path segment, so it could
not name `declined_file_classes` on a collection `POST` (TC-1.4e) nor on `PUT {member}`: D-3 now
has `build_router` give it the file route paths; TC-3.6a is a branch already present in the code,
so it is expected green and TC-3.6b is the red test; `design.md` kept at 16,380 bytes by tightening
wording (the error matrix's fallback column became one line above it).

## Run 3, 2026-12-09: re-score after the owner's answers

run 3, 2026-12-09, 8.85/10, fail (a fresh reviewer, the whole PLAN, stage 3, task 1.5 and the
`rp-catalogue` delta attacked hardest; asked by the stage 1 lead before its first brief)

| Criterion | Weight | Run 3 |
|---|---|---|
| Actionability | 0.25 | 8.5 |
| Specificity | 0.20 | 9 |
| Consistency | 0.15 | 8.5 |
| Structure | 0.15 | 9.5 |
| Disambiguation | 0.15 | 8.5 |
| Reference clarity | 0.10 | 9.5 |

Checklist: item 1 (actionable) fails; items 2 to 13 pass. `openspec validate --strict` valid;
task 3.6's claims and the `rp-catalogue` delta hold against d80cdedfe. Stage 1 stops before its
first brief until the PLAN is revised and re-gated.

| # | Gap | Blocking | Smallest fix |
|---|---|---|---|
| 1 | D-13 names neither `api/services/file_upload.py` (293 lines) nor `api/entrypoints/route_assembly.py` (299), neither in `CEILINGS`; tasks 1.4 and 1.5 (then 2.3, 2.4, 3.2, 3.4, 3.5) add code there, so `test_module_size` turns red with no rule for the builder. Checked by the lead | yes | a D-13 row per module naming where the new code goes (for example the write session into a new `api/services/file_write.py`, the `declined_file_classes` check into a new module), each task's Files list naming it |
| 2 | D-3: `_decline_hint` is reached only through `refuse_shadowed(routes, ours)`, called by `service.py:275` after `build_router` returns; nothing carries the file routes to it, and `{member}` paths are shared with `GET {member}`, so the hint needs `(method, path)` pairs. Task 1.4's Files omit `refuse_shadowed` and `service.py`. Checked by the lead | yes | name the carrier (`build_router` gives the file routes' `(method, path)` set; `refuse_shadowed` takes it) and add both call sites to task 1.4 |
| 3 | TC-3.6a "a book the caller may not read": a read Prohibition gives `Forbidden` on both paths and would trip the stop clause | no | "a book outside the caller's grants (no Prohibition)" |
| 4 | D-4 "the `document` part's JSON": the body itself or an object with a `document` key | no | "the body is the document JSON itself" |
| 5 | D-3 "four in stage 1, five once D-4's `PUT {member}` exists": 1.5 is in stage 1 | no | "four before task 1.5, five after" |
| 6 | task 3.6 names no test file for the route half of TC-3.6a | no | name it |

Outside the PLAN: `proposal.md` What Changes, Capabilities and Impact miss what Q-3 added
(`kit_writes.py`, `transaction_routes.py`, the identity lookup, the dump name, the buffers).

## Run 4, 2026-12-09: after the run 3 fold-in (214d5f311)

run 4, 2026-12-09, 8.98/10, fail (a fresh reviewer; run 3's gaps and the text edited since,
every criterion scored over the whole PLAN). The re-gate's second run: below 9, the gaps go to the
owner as one question round (`epic-planning` step 8).

| Criterion | Weight | Run 4 |
|---|---|---|
| Actionability | 0.25 | 9 |
| Specificity | 0.20 | 9 |
| Consistency | 0.15 | 8.5 |
| Structure | 0.15 | 9 |
| Disambiguation | 0.15 | 9 |
| Reference clarity | 0.10 | 9.5 |

Run 3's gaps 1 to 6 closed; its proposal note partly (What Changes still omits `write_planned` and
the lift by identity). Checklist: item 1 fails on gap A; 2 to 13 pass. `design.md` 16,373 bytes.

| # | Gap | Blocking | Smallest fix |
|---|---|---|---|
| A | `tests/unit/api/test_api_faces.py` pins the faces of `build_router`, `install_service` and `ServiceKit` (`SERVICE_KIT_ATTRIBUTES`); tasks 1.3, 1.4, 1.5, 2.3, 2.5 change them and none names the file, so it turns red first in the lead's `make check-all`. Present since run 1. Checked by the lead | yes | one line under "Tests moved or rewritten" and the file in those five Files lists |
| B | D-12 and task 3.5 keep `FILES`, `TENANT_DUMP` once in `route_assembly.py`, but task 1.4 moves `_FAMILY_SEGMENTS` to `route_checks.py`, which imports nothing from it | no | D-12: once in `route_checks.py`, imported by `route_assembly.py` |
| C | `LIFESPAN_STARTED` (`service.py:50`) is used by `_run_at_startup` and imported by `testkit/streams.py:20`; task 1.4's move does not say where it goes. Checked by the lead | no | it moves with `_run_at_startup`; `service.py` re-exports it |
| D | tasks.md "Tests moved": "the 404 now comes from `FileUpload`"; under D-11 it is `FileWrite` | no | the word |

**Owner's decision, 2026-12-09:** fold gaps A to D in and proceed without a third run (the
recommended option, of: fold in and re-run; accept 8.98 as is; send back to a planner). Folded in:
A, `test_api_faces.py` in "Tests moved or rewritten" and in the Files of 1.3, 1.4 (with
`build_router` taking `declined_file_classes`), 1.5, 2.3, 2.5; B, `FILES`, `TENANT_DUMP` once in
`route_checks.py` (D-12, task 3.5); C, `LIFESPAN_STARTED` moves with `_run_at_startup`, re-exported
by `service.py` (task 1.4); D, `FileWrite`. The proposal note: What Changes names the identity
lookup and `write_planned`. The PLAN is gated on this decision.
