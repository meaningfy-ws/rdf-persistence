# Clarity gate of delete-with-referenced

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite SMALL. Pass at 9/10 or above (the owner's
instruction, 2026-12-08). At most two runs; run 2 reads only the gaps run 1 listed. Who ran each:
P-0006, a fresh read-only reviewer who did not write the PLAN.

## Runs

run 1, 2026-12-08, 8.73/10, fail (fresh reviewer)
run 2, 2026-12-08, 9.15/10, pass (the same fresh reviewer, run 1's gaps only)

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 9 | 9.5 |
| Specificity | 0.20 | 8.5 | 8.5 |
| Consistency | 0.15 | 8 | 8.5 |
| Structure | 0.15 | 9.5 | 9.5 |
| Disambiguation | 0.15 | 8 | 9.5 |
| Reference clarity | 0.10 | 9.5 | 9.5 |

Checklist gaps in run 1: item 5 (prompt-ready, D-5), item 10 (test cases placed). Run 2: all 13 pass.

Run 2 checked two load-bearing points against the code: widening `whole_class_iris` (D-8)
reaches only the OpenAPI's 413 (`kit_wiring` → `kit.wholes` → `aggregate_openapi.remove`); the
other readers of `whole_classes` read the field directly. The combined `MIN(CONCAT(...))` key
(D-3) is sound: `?by` is an integer from VALUES, and an IRI holds no space.

## Run 2 gaps, folded in without a third run

| # | Gap | Fold-in |
|---|---|---|
| A | TC-1.4a promises unchanged query text without a mark, but D-3 changed the discovery template for every schema | D-3: develop's template sent unchanged when no link carries `swept_pointers`; `discovered` reads both row shapes; TC-1.4a checks both |
| B | task 1.3 omits the OpenAPI and served TypeScript goldens D-8 changes | task 1.3 lists `openapi.json` and `rp_service.ts`, refreshed with `make refresh-served-golden` in its worktree |
| C | `whole_class_iris` docstring and test id keep the narrower meaning; no `swept_classes` case | task 1.3: docstring and test id `classes-whose-delete-cascades`; TC-1.3c |

## Run 1 gaps and their fold-in

| # | Gap | Fold-in |
|---|---|---|
| 1 | the existing `dependent_records` drop (PD-15, DD-31; `write_request._DROP_DEPENDENT_RECORDS`) is not weighed nor ruled out | D-1 weighs and rejects it; anti-pattern row; one line in the `rp-reverse-references` delta |
| 2 | the OpenAPI lists 413 only for `wholes`; a class whose records a mark sweeps answers 413 undocumented | D-8: `DependenceLink.swept_classes` feeds `whole_class_iris`; TC-1.3b; `rp-service-api` scenario |
| 3 | no test for E3 (too many roots), E6 (a delete rule refuses a swept record), nor the hiding of an unreadable swept record | TC-1.4j, TC-1.4k, TC-1.4n |
| 4 | error matrix omits a swept record changed between discovery and write | E7 (version guard, 409), TC-1.4l; E5's counterpart, TC-1.4m |
| 5 | D-5 does not keep the marked targets out of `_parts`; D-3 does not tie `?whole` to the chosen `?by` | D-5 `_swept_targets`; D-3 one combined key per row, TC-1.4i |
| 6 | test tier differs between design (feature) and task 1.5 (unit); scenario 1 claimed by a fake-store test | unit tier plus one Fuseki case; task 1.5 drives the route and claims the route scenarios |
| 7 | owner questions filed under Close; the Waits line contradicts the proposal's wait for #932 | task 0.1 "Before the stage starts"; Waits names #932 |

Owner questions carried outside the score: Q1 (where the mark may sit), Q2 (the right a swept
record needs; D-4 differs on purpose from the `dependent_records` drop, judged as cascaded), Q3
(lift the wait for #932). Answered by the owner, 2026-12-08: Q1 the class naming the pointer
(D-2, DEC-3 amended), Q2 a delete grant on each swept record (D-4), Q3 the wait for #932 stays.
The PLAN already followed Q1 and Q2; no design change.
