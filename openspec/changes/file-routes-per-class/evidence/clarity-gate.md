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
