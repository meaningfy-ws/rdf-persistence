# Clarity gate of react-layer-follow-ups

The PLAN pair (`design.md` + `tasks.md`), scored with the full checklist and the 6-criterion rubric
of `clarity-gate`, appetite MEDIUM. Run 1 by a fresh read-only reader who did not write the PLAN;
run 2 inline by the lead, on run 1's gaps only.

## Runs

run 1, 2026-12-19, 8.7/10, fail (fresh reader; items 10 and 12)
run 2, 2026-12-19, 9.0/10, pass (lead, run 1's gaps only)

## Run 1 gaps and their fold-in

| # | Gap | Fold-in |
|---|---|---|
| 1 | INV-4's replace cell carried a reason | bare `none`; the reason is a line under the table |
| 2 | tasks 1.10 and 2.8 cited no decision | they cite D-2 to D-7, DEC-2 to DEC-6 and D-8 to D-11, DEC-7 to DEC-9 |
| 3 | D-8 did not say how a 409's referrer is matched to the read's item | matched on `referrer`; the order of the fallbacks is stated |
| 4 | D-10 did not name the file of `Call` | `T/layer.ts` |
| 5 | `useCreate` read as drift from DEC-3 | D-4 says it narrows DEC-3 on purpose |

## Open at the gate

- The invariants INV-1 to INV-4 are the planner's proposals; the owner has not confirmed them.
- The scenario sign-off is skipped (rule R-0033). On 2026-12-20 the owner chose this PLAN over the
  2026-12-09 draft (branch `docs/plan-react-layer-follow-ups`, gated 8.94) and had its five
  owner-signed scenarios restored to the spec delta: a move's refresh, the 401 stop, the IRI state,
  a reference's label, no Download without `content`. Each is already a test case of tasks 1.3,
  1.4, 1.7, 2.3 and 2.4.
- DEC-10 to DEC-13 are the planner's choices, open to the owner's overrule.
- Stage 2 waits on a stage of `collaboration-for-clients` (owner's order of 2026-12-19), which the
  method's "EPICs depend on EPICs" rule does not allow; the owner accepts it or restates it.
