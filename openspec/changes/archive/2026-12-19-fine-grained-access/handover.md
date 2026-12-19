# Hand-over: fine-grained-access, after stage 2

## Done

Stage 2 (writes), the PR of branch `feat/fine-grained-access-2`, rebased on develop `150b9dc04`
(0.40.0, B13 #968, B12 #972, B11 #974). `make check-all` was green on `f75d050f9`:
- unit: 12,707 passed, coverage 96.54 %
- feature: 509 passed, coverage 78.69 %
- generator: 2,968 passed, coverage 97.48 %
- typed client: 8 passed

`make test-containers` and the PR body carry the rest of the results. `detect_changes` against
develop rated the stage HIGH: every changed symbol is in the stage's diff, and the 8 flows it named
all pass through `CallerSessions.guard`, which now wires the stored reader (DD-21).

- `Session.completed(iri, body)` keeps the stored values of the slots the caller may not read
  (D-5): the aggregate decision first, then the completion in `access/services/body_completion.py`.
  A body that names a hidden slot, or drops or re-mints a part holding one, is `Forbidden`. A hidden
  part named in a body, as a subject or through an open slot, gets the `InvalidBody` of a foreign
  part.
- `Aggregates.replace` and `write_all` parse, complete, then validate. A failure after completion
  names no slot.
- The commit refuses a created or replaced root that writes or changes a frozen slot (D-6):
  `CommitChange.triples` (generated), `access/services/commit_slots.py`, and the stored reader
  wired in `caller_sessions.py`.
- `guard.py` is split: the slot questions are the `GuardSlots` mixin in `guard_slots.py`.
- Feature: `tests/feature/protected_slots_write.feature`, through REST, `kit.caller_session` and a
  handler's unit of work. The shared steps are in `tests/feature/protected_slots_steps.py`.
- Read cost: at most +9 % (`evidence/read-cost.md`).
- Docs: `howto/access.adoc`, `architecture/access-control.adoc` and
  `howto/enforce-access-on-a-new-surface.adoc`.

Review: L2+L3 found 8 and the security lens 6; the tester wrote 24 tests, 4 of which failed first.
F-6 to F-9 were fixed (DD-28) and the rest are under the floor (DD-29). The checker found one unmet
item, the how-to's step 4, which was fixed on the owner's answer (DD-30).

## Decided since the PLAN

DD-16 to DD-30 (design.md, Delivery decisions). The spec's first write scenario has a new actor, a
caller who may modify but not read `published` (DD-28, wording only).

## Open

- **For the owner:**
  - DD-24: the application guard skips the commit's slot check. Apply it there too, with every
    protected slot frozen?
  - DD-29 STALE-FORBIDDEN: a stale version answers 403, not 409, when a frozen value changed
    meanwhile.
  - Both are todos in tasks.md.
- **Under the floor, todos in tasks.md:**
  - untyped subjects on writes (with stage 1's read case);
  - the `refuses_predicate` fold (DD-20);
  - Security N1, a frozen slot's part content, owed to stage 3's how-to.
- **No coordinator.** The rdf-persistence coordinator exited during the close. The owner told the
  lead to carry on: the reindex ran after a check that no other reindex was running, and the PR
  waits for a merge by the owner or a new coordinator (P-0064). rdf-persistence-27 (mcp-surface
  stage 2) ran its gates at the same time and will rebase onto this PR if it merges first.
- **Process.**
  - The task gate (`make lint check-quality`) runs no unit lane, so the unit guards (session face,
    system-reach sites, cross-test imports) and the served TypeScript golden failed only at
    `make check-all`. It took three runs.
  - Brief a builder whose task adds a public `Session` member, a toolkit session or a generated
    slot to run those four test files: `test_session_face.py`, `test_system_reach_sessions.py`,
    `test_no_cross_test_imports.py` and `test_ext_typescript.py`.
  - Parallel builders: one builder wrote into another's worktree, because its launch directory
    differed from its brief. Give every builder its absolute path, and check `git status` in every
    worktree before each commit.
- GitNexus: query by the worktree path, not the name `rdf-persistence`.

## Next

Stage 3 (OpenFGA as a role source), wave A: 3.1, the spike. Read first:
- tasks.md § 3 with its TC tables;
- design.md D-7, DEC-10, DEC-11, RISK-6 to RISK-8;
- `specs/rp-access/spec.md`, "An alternative role source agrees". Its three scenarios are the only
  ones `make check-map CHANGE=fine-grained-access` still lists.

Task 3.3 edits a generation input (`rp_api_settings.yaml`): brief it in its own worktree, with
`make generate` and `make refresh-served-golden`.

## Prompt

Act as the team lead. Deliver stage 3 of openspec/changes/fine-grained-access from handover.md.
