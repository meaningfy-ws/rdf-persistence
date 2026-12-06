> Derives from: EPIC `consumer-upgrade-fixes` (proposal.md; #871, #872, #869). Decisions: DEC-1 to DEC-3, D-1 to D-4 ([design.md](design.md)). One stage (SMALL), one pull request.

Every task: the failing test first, seen red for the reason it names; narrow checks
`uv run pytest <file>` and `make lint`; task gate `make lint check-quality`, once, in the
background. Each task edits manifest inputs: its builder works in its own worktree and runs
`make generate` there. Builders never commit; the lead does, one commit per issue,
`Refs: consumer-upgrade-fixes <task> <D>`.

## 1. Stage 1

- [x] 1.1 #871: the annotations are read from the one carrier (D-1); wrapper-root fixture (a root
  importing the converted root and `rdf_persistence/model/rp_prefixes`), two-carrier refusals.
- [x] 1.2 #872: the protocol's `principal_template` typed `str | None`; `PrincipalIris` exported; a strict
  mypy check of the documented call, red before (D-2).
- [x] 1.3 #869: the hand-written roles and workflow read path removed, a file without the annotation ignored, one beside it
  still refused (D-3); the `schema_structure` shim removed (D-4).
- [x] 1.4 Lead: CHANGELOG `[Unreleased]` (Fixed: #871, #872; BREAKING / Removed: #869); the
  how-tos (access, generate, workflow), `architecture/generation.adoc` and the first-api tutorial
  (its example now uses `rp_policy`) say the files are no longer read; the upgrade notes get a 0.35.0 entry naming each consumer step; close the
  `split-the-themes` todo on the shim.
- [x] 1.5 Lead: rebase on develop; `make check-all`, `make check-spec`, `make check-docs`; PR text
  to the owner.

## Open issues

- [x] **Merge PR #882**: rebased on develop after B5 (#883, #886, #890); `make check-all`,
  `make test-containers`, `make check-spec` and `make check-docs` green on d0a9329; merged by the
  session coordinator as f5f74387d (2026-12-06).
- [ ] ~~**Cut 0.35.0**~~ not this change's work: the session coordinator cuts it (release PR
  #878) right after #882; the first consumer then drops its #871 and #872 workarounds in its own
  change (upgrade note, Unreleased entry).
- [x] **Archive this change** after the merge (`/opsx:archive`), syncing the rp-generation delta.
- [x] **GitNexus re-index**: `make reindex` run on develop at f5f74387d in the closing session,
  on the coordinator's slot (2026-12-06).
