# Decisions log: react-layer-follow-ups

## 2026-12-19, owner ("as you recommend")

- DEC-10 to DEC-13 accepted.
- The wait of stage 2 is restated: it starts after `collaboration-for-clients` is delivered (its
  last stage is the threads stage this EPIC reads). Stage 1 does not wait for it.
- Corrected reason of the order of 2026-12-19: `client-for-servers` moves only the generated
  `rp_react/` copy, and only when `typescript-client` names a folder; the templates stay where
  they are. The order (after `client-for-servers`) stands.
- Still open: the invariants INV-1 to INV-4 await the owner's confirmation.

## Delivery decisions

- **D-1 (2026-12-21, lead, task 1.0).** Re-grounded on `origin/develop` 133af8f2b (`client-for-servers`
  merged): `T` is at `rdf_persistence_generation/templates/typescript/rp_react/`, the toy keeps
  `typescript-client = true`, its copy sits at `tests/fixtures/library/web/src/domain/generated/rp_react/`,
  and every service import in `T` reads `from "../rp_service"`. No drift. `make generate` is clean on the branch.
- **D-2 (2026-12-21, lead).** Stage 1 builders run one after another in the stage worktree, not in three
  lane worktrees: the generated toy copy conflicts on every merge, and the machine is loaded
  (`uptime` load 11.7). Each builder is alone in that worktree, so it runs `make generate` there itself.
  Undo: none needed; lanes would only have saved wall time.
- **D-3 (2026-12-21, lead).** Merge policy: neither `AGENTS.md` nor the rules name `merge-on`, so
  `merge-on: local-gates; ci-lanes: partial`. No tester: no INV row starts `tester` and no stage
  touches a security surface. MEDIUM review: one run, correctness and design lenses; the last stage runs the
  epic-end set.
