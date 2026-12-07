# Hand-over: model-extension, stage 1 (paused before Challenge)

Written 2026-12-07 by the stage 1 lead, at the owner's request to close the session. This is a
mid-stage note, not the merge note: the stage's PR is not open yet.

## Where it stands

- Branch `feat/model-extension-1`, worktree `.worktrees/model-extension-1`, based on `develop`
  `031cae35b`; not pushed. `develop` had not moved at the last check.
- **Build done.** Every stage 1 task is committed and ticked: 0.2, 1.1 to 1.7 (1.7 is #762).
  Decisions D-12 to D-15 are in `design.md`; the owner accepted the lead's recommendations on
  2026-12-07 ("I accept your recommendations"): D-14 (#762's shape), D-15's choices, and the
  `most_specific` CRITICAL left to the pooled stage 3 (D-9 note).
- **Stages 2 and 3 are in the deferred pool** (D-12). The EPIC stays open after stage 1 merges.
- **Not done:** the full gates. The one `make check-all` run was cut by the session ending
  (its log stops in `check-spec`, 41/41 passed so far): no result counts.

## Next session, in order

1. `git fetch`; if `develop` moved (B6 stage 5, B11 merge first), rebase onto it (P-0050), run
   `make generate` if the API schema conflicts (B6 stage 5 adds `TenantCreate.store` to
   `rp_api_entrypoints.yaml`), keep the CHANGELOG entries under `## [Unreleased]`.
2. `make check-all` once (no adapter changed: no `make test-containers`). Expect a possible
   stale generated reference from the automatic merges of `python-api.adoc`; a fix is a brief.
3. Open the PR (draft body in the lead's scratchpad is lost with the session; rebuild it from the
   feat commits): Why, What, the gate report, `tester: no, no Invariants row and no D-n asks`,
   `Closes #762`, `Refs: model-extension stage 1`.
4. Review set (repository override, `develop/agents.adoc#challenge`, last stage of this series):
   L1 alone, L2+L3 together, L4+L5 together. Focus for L1+L2: each TC-1.7 test fails without its
   code (D-15: 1.7's tests were written after the code).
5. Floor and one fix pass, `make check-all` again, the checker (`make check-docs` is its gate),
   `make check-map CHANGE=model-extension` (stages 2 and 3 scenarios have no tests: expect
   them listed; record that they belong to the pool), `make reindex-graph` after the coordinator
   grants the slot, `detect_changes`.
6. This note rewritten as the merge note (stages 2 and 3 in the pool), the PR's last commit;
   merge on a passing local `make check-all` (P-0021); PR number to the coordinator.

## Open

- Whether the TC-1.5-6 collection-guard half needs a toy prefix (D-15 says no).
- An upgrade note for RISK-2 and RISK-3 at the next release (`reference/upgrade-notes.adoc`).
- The builder branches `feat/model-extension-1-t11`, `-t13`, `-t14`, `-t15` are kept, worktrees
  removed; delete them once the stage merges.
