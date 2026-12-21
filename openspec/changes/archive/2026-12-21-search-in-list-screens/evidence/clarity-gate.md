# Clarity gate of search-in-list-screens

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite SMALL. Pass at 9/10 or above (the owner's
instruction, 2026-12-08). At most two runs; run 2 reads only the gaps run 1 listed. Who ran each:
P-0006, a fresh read-only reviewer who did not write the PLAN.

## Runs

run 1, 2026-12-08, 8.60/10, fail (fresh reviewer)
run 2, 2026-12-08, 9.33/10, pass (the same fresh reviewer, run 1's gaps only)

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 9 | 9.5 |
| Specificity | 0.20 | 9 | 9 |
| Consistency | 0.15 | 8 | 9.5 |
| Structure | 0.15 | 9 | 9.5 |
| Disambiguation | 0.15 | 8 | 9 |
| Reference clarity | 0.10 | 8 | 9.5 |

Checklist gaps in run 1: item 9 (anti-patterns placed), item 12 (deep links). Run 2: all 13 pass.

## Run 1 gaps and their fold-in

| # | Gap | Fold-in |
|---|---|---|
| 1 | "sorted and paged" expects B first, but `sort=-label` puts `x` (A) before `f-y` (B) (`listing.py:283`) | ascending sort in the spec delta and task 1.4; first page B |
| 2 | stage-start re-anchoring names three expected changes from `listing-queries` s2; its diff also changes `cursor.fingerprint`, `AggregateOpenApi`, `Listings.plan`, `nested_hops`, `ListRequest`/`ListPlan`; "drift" undefined | drift = an anchor claim that no longer holds; the five additive changes listed as expected |
| 3 | no anti-pattern rows (SMALL needs 3) | three-row anti-pattern table in `design.md` |
| 4 | how task 1.2's own worktree returns to the stage branch is not said | task 1.2 Return line: the lead merges after 1.3, runs `make generate` once before 1.4 |
| 5 | tasks cite D-n without `design.md#` anchors | anchors `d-1` to `d-9`; tasks link `[D-n](design.md#d-n)` |
| 6 | `design.md` 12,963 bytes against the 8,192 budget for SMALL | trimmed to 7,768 bytes |

Owner question carried outside the score: Q-1, the status for an unusable `q` (DEC-2 said 422;
every listing filter refuses with `400 bad-query`; the PLAN plans 400). Answered by the owner,
2026-12-08: 400 `bad-query`; DEC-2 amended.
