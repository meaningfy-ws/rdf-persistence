# Hand-over: catalogue-port, after stage 1

## Done
Stage 0 (the timing spike), PR #675. Stage 1 (the port, parity, `id=`, the members slice, the
public read by slot value, the readable-slots seam), PR #707 (merged by the watch-and-merge command
after this note).

## Decided since the PLAN
D-22 to D-34 (design.md, Delivery decisions). D-32 sets each stage's review to one L2+L3 pass and
the full review once, on stage 4. D-31: briefs name the repository guard tests as narrow checks.

## Open
- Task 0.3: stage 1 is on `develop`; no release until stage 4 merges (DEC-11). The developer is
  told.
- Under the floor from stage 1 (D-33): S1-4 port injection (follow-up 7.7), S1-7 isomorphic graph
  tests, S1-8 `model_copy(update=)` in six test sites, S1-9 `data-flows.adoc` (task 5.6), S1-11
  `find_graphs` docstring. D-19's generator warning comes with task 3.1.
- `tests/unit/api/test_members_slice_attack.py` keeps a dead helper (`Watch.gone`, `Watching`) and
  a stale module docstring after the tester sort: a light chore for stage 2.
- GitNexus: `make reindex` fails on a duplicate embedding key on this worktree's index (twice);
  the recovery in `develop/agents.adoc#reindex` works (external, gitnexus).
- Overlaps: `review-floor-sweep` merged first and edited the toy schema: stage 2's task 3.2 builds
  on its version and re-runs `make generate`.
- Skillery: `meaningfy-code-review`'s reviewer refuses a repository rule's review set (P-0005)
  without a `D-n`; worth a `skillery-feedback` issue.

## Next
Stage 2 (after 0.1, met), task 3.1 (then 3.2 to 3.6). Branch `feat/catalogue-port-2` from
`develop`. Read first: tasks.md §3, design.md D-5 to D-8, D-16, D-18, D-30, D-31, D-32,
specs/rp-metamodel, specs/rp-catalogue (summaries), specs/rp-service-api (`fields=`, "The contract
shows…"). 3.1 and 3.2 are [manifest]: their builder runs `make generate` in the worktree, one at a
time.

## Prompt
Act as the team lead. Deliver stage 2 of openspec/changes/catalogue-port from handover.md, in the
worktree .worktrees/catalogue-port on a new branch feat/catalogue-port-2 from origin/develop.
