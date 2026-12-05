# Hand-over: enforcement-in-the-core, before stage 2

## Done

- **Stage 1** (#838, #845; released in 0.32.0 and 0.33.0): tasks 1.1 to 1.6. Its review was held
  late, with split-the-session's epic-end review: [evidence/stage-1-review.md](evidence/stage-1-review.md).
- **The critical fix** (#855, merged as `17dc61df0`; DD-20): `AccessPolicy.decide_tenant_creation`
  bounds tenant creation by the agent's ceiling; task 1.4's `rg` names `require_tenant_creation`;
  CHANGELOG Fixed (security). Gates: `make check-all` and `make test-containers` green (the
  latter closes review L2 W4). The coordinator proposes 0.33.1 to the owner.
- **B4 split-the-session is complete and archived** (#849, #853): stage 2's wait is met.

## Decided since the PLAN

DD-1 to DD-23 (design.md, Delivery decisions). Those that bind stage 2:

- **DD-21** (owner): stage 2 takes five review items before 2.2: L3 W2 (inject `AccessRules`,
  `from_document`), L45 W1 (relations typed by `RelationCondition`), L45 W2 (`ActorClaim`, the
  `act.sub` pattern), L1 S1 (a tooling test against `.rules.<decision>(` outside
  `access/services/`), L2 W3 (the shapes copy back in the worker thread). L2 W2 → task 3.1.
  Brief them as their own tasks (e.g. 2.0a to 2.0e) and add them to tasks.md first.
- **DD-22** (owner): a cascade checks every part (D-4 as written; no trusted path in the cascade).
- **DD-23** (lead): 0.2's first reading. The commit kinds come from `Ledger.read_at` and
  `removed_graphs()`; `require_commit` goes just before `commit_request.py:133`; `CommitChange`
  and `ChangeKind` are LinkML (a generation input: `make generate` in the builder's worktree).
- Still binding from stage 1: DD-6 (a relation role never enters a read decision), DD-18 (verbs
  that decide on the user's roles check `within_ceiling` themselves; the guard does not check
  inside trusted blocks), DD-17 (the kit holds `policy`), DD-19 (data is LinkML).

## Open

- **Finish 0.2** before briefing 2.1: re-read D-6's site table (`router.py`, `kit.py`,
  `aggregates.py`, `file_removal.py`, `sse.py`, `tenancy.py` line numbers) against develop, and
  fold the drift into D-4 / D-6 (RISK-5).
- **Todos in tasks.md:** split `access.py`'s access-record loading (DD-15); decide whether
  `Assignments` and `Discussion` count a relation role (DD-17) before the guard relies on either.
- **Owed to the epic-end full review** (DD-2, DD-8): stage 1 part one's diff; DD-18's "under the
  floor" (L2-W2, L2-W3, L3-S1 to L3-S4); the review items DD-21 defers; #855 (no review pass).
- **Coordination:** rdf-persistence-6c holds merges, releases and the reindex slot; ask it before
  `make reindex`. Its note: the last reindex failed in GitNexus's embeddings phase ("duplicated
  primary key value :0"). If yours does, report it and use `rg` / Serena for impact meanwhile.
  B10 generator-boundary stage 3 is in flight (generator): rebase on its merge.
- **Gates the task gate misses** (name them in briefs that move or add a module or a model slot):
  `tests/unit/layout_table.py`, `.test_durations`, the size ceilings
  (`tests/unit/tooling/test_module_size.py`; `kit.py` sits at 1028, its ceiling, after #855),
  `make refresh-snapshot`, `make docs-reference` for a public method, `make scenario-map` for new
  marked tests (the fix's first `make check-all` stopped on `check-map` before the test lanes).
- **Rebase rules:** on a generated-file conflict delete the conflicted files and run
  `make generate` (and `make docs-reference`); on a scenario-map conflict take develop's file,
  mark your tests, `make scenario-map` (D-8).

## Next

Stage 2: 0.2's rest, then DD-21's five items, then 2.1 to 2.6 (2.3 after 2.1, 2.4 after 2.2;
2.6 runs `make check-all` and `make test-containers`). Then write this note for stage 3. Read
first: tasks.md §2; design.md D-4 to D-6, D-8, D-9, Delivery decisions; `specs/rp-access/spec.md`
"Access is checked below every surface"; split-the-session's archived design.md "The seam for B5".

## Prompt

Act as the team lead. Deliver stage 2 of openspec/changes/enforcement-in-the-core from
handover.md: finish 0.2 (D-6's site table against develop), add DD-21's five review items to
tasks.md and deliver them before 2.2, then tasks 2.1 to 2.6. Worktree .worktrees/enforcement-2,
branch feat/enforcement-in-the-core-2 from origin/develop; make install; activate it in Serena;
ask rdf-persistence-6c (or whoever coordinates) for the reindex slot. Builder guards word for
word in every brief. The owner says yes to each PR text in the session.
