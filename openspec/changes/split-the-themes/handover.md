# Hand-over: split-the-themes, after stage 2

## Done

- **Stage 1, the testkit** (tasks 1.1 to 1.4, PR #870): the face test
  (`tests/unit/testkit/test_testkit_faces.py`, helper `tests/face_helpers.py`); `testkit/fakes.py`
  and the three test-control tools split into faces and parts. DD-1 to DD-3.
- **Stage 2, the move PR** (tasks 2.1 to 2.4, PR #1072): `tenancy.py`, `tenant_dump.py`,
  `migration_runner.py`, `migrations.py` split behind their faces. DD-4, DD-5.
- **Stage 2, the bundle PR** (tasks 2.5 and 2.6, branch `refactor/split-the-themes-2b`, `feat!:`):
  `Tenancy(..., invariants=SessionInvariants(...), sessions=TenantSessionOptions(...))` in place of
  the eight session keywords (the bundle decision of design.md, DEC-12); `SessionInvariants` now in
  `persistence/services/session_scope.py`; the constructor's part-building in
  `tenancy/services/tenancy_wiring.py`; the `Tenancy` face is 300 lines and left `CEILINGS`; the
  eight access-record delegates and `_add_root`, `_replace_root` gone, callers on
  `tenancy.records` (DEC-17, DD-4 option (a)). CHANGELOG *Unreleased* has the `feat!` entry and the
  migration note. DD-6 (the decisions), DD-7 (review and checker).
- **Gates:** local `make check-all` green on the head (13,071 unit and 539 feature passed; strict
  `check-map` green); `make test-containers` not run (no adapter moved). Review L2+L3
  `critical=0 warning=4 note=2`, checker `pass`; all findings under the floor (DD-7).

## Decided since the PLAN

DD-1 to DD-7 (design.md, Delivery decisions). What binds later stages:

- **`tests/face_helpers.py`** is every stage's face helper (DD-3). Stage 3's face test imports it.
- **Every private name a sibling imports became public**, but the names a test patches or
  `HAND_WRITTEN` lists (DD-1, DD-2). Brief it explicitly.
- **A dropped delegate or a changed receiver is found by whole-lane runs, not by the builder's
  file-by-file runs.** Stage 2b needed five `make check-all` runs: stand-ins of a changed class
  (`SimpleNamespace`, instance patches, a variable not named `tenancy`) were missed each time. For
  a stage that drops or renames a public member, brief the builder to grep every receiver name,
  not one, and every stub that supplies the member.
- **Spec markers** of new tests name the requirement and, as third argument, a scenario of the
  change's spec delta; a made-up requirement name fails `check-map` (`Unknown names`).
- **Patches of toolkit code** in a new test carry an `# X1` to `# X5` marker
  (`test_patch_markers.py`).
- **CHANGELOG after a release:** check that *Unreleased* entries are not inside a released section
  after every rebase.
- **Carried, not blocking:** the two todos under task 1.4 of tasks.md (B4's `test_session_face.py`
  onto `face_helpers.py`; the two `seed_commit` functions); the floor notes of DD-3, DD-5 and DD-7
  (DD-7 W3: scope `B008` with ruff's `extend-immutable-calls`; W4: the `mcp-surface` and
  `collaboration-for-clients` PLANs repoint `tenancy.visible_tenants` and its kin to
  `tenancy.records` at their stage start); the full review (P-0005: L1, L2, L3 as passes, L4 and
  L5 as one), owed at the end of the epic or of a series of stages, not after each stage.
- **A shared machine's test queue** can hold a full run for many minutes; run it once in the
  background and wait for its notice.

## Open

None.

## Next

**Stage 3: iris, schema, core, access** (start at task 3.1, through task 3.5), one session, branch
`refactor/split-the-themes-3`. Re-checked on `develop` after the bundle merge: #914, #920 to #924
are closed (merged), so the refactors stage 3 waited for are met. Start from this note: confirm
with `gh pr list` that no stage 3 PR is open or merged, confirm the waits and what is in delivery
(`fix/reference-classes` edits `commit_state.py` and `transaction.py`, tasks.md stage 3 and 4 Waits,
the in-delivery rule of design.md), take the reindex slot and `make reindex-graph` (use
`repo=<worktree path>`), re-read the stage's rows in design.md, re-draw the `access.py` and
`discussion.py` rows at the stage's start (tasks.md § Open issues), then brief. Tasks 3.3 and 3.4
carry the `rp-manifest.json` guard: their builders work in their own worktree and run
`make generate` there.

## Prompt

Lead stage 3 of the change `split-the-themes` (tasks 3.1 to 3.5) of meaningfy-ws/rdf-persistence, per
`epic-delivery`: read `openspec/changes/split-the-themes/handover.md`, then the stage's tasks in
`tasks.md` and the rows in `design.md`. Work in a new worktree under `.worktrees/`; check `gh pr list`
first, then confirm the waits, take the reindex slot, brief the builders with the guards of AGENTS.md
word for word, and stop at the stage's merge with the hand-over committed last.
