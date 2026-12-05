# Hand-over: split-the-session, after stage 1

## Done
Stage 1 "the request text" (tasks 0.2, 1.1 to 1.3), branch `refactor/split-the-session-stage-1`,
PR into `develop` (number added at merge). `session.py` 2,235 → 1,947 lines (ceiling lowered);
`stored_triples.py` (99) and `write_request.py` (268) hold rows 1 and 2 of D-1; the face test
(`tests/unit/persistence/test_session_face.py`, D-8) pins `Session`, `Transaction`, `open_session`.
`make check-all` green (unit 11,407, feature 381, generator 2,748); review `L1+L2: critical=0
warning=1 suggestion=3`, `L3+L4+L5: critical=0 warning=0 suggestion=3`; checker's two items (DD-6
and the floor uncommitted; 0.2's merge commits unnamed) fixed in `e3491b957`.

## Decided since the PLAN
DD-1 to DD-6 (design.md, Delivery decisions). For the next stages: each worktree gets `make install`
at its start (DD-3); a split import may raise a neighbour's ceiling by one (DD-4); every new module
goes into `tests/unit/layout_table.py`'s `created` names of the `persistence`/`services` row (DD-6,
a D-5 row the PLAN lacked).

## Open
- Under the floor from stage 1 (design.md): `api.adoc:436-437` (task 4.4); `registry_entries` has no
  docstring; the private names `session.py` imports from the parts (DD-5) must not stay private
  cross-module imports after stage 4 (name it in the 4.1 to 4.3 briefs); the CHANGELOG lists D-4's
  names only, `commit_marker_triples`, `START`, `RELEASE`, `REPLACE`, `REMOVE` go into stage 4's
  close entry.
- P-0005 versus this session's brief: the owner asked for the full LARGE review set per stage (L1+L2,
  L3+L4+L5, checker); P-0005 says one L2+L3 pass per stage and the full set once at the end. Stage 1
  followed the owner's brief. The owner then approved the lead's recommendation (2026-12-05): stages
  2 to 4 take P-0005's one L2+L3 pass plus the checker; the full set (L1, L2, L3, L4+L5) runs once
  after stage 4.
- Builders stop a process by its PID only, never `pkill -f` (another session's builder killed
  machine-wide pytest runs on 2026-12-05): every brief says so.

## Next: stage 2 "the scope (B5's seam)" (tasks 2.1, 2.2 ∥ 2.3, 2.4)
1. After this PR merges: worktree `.worktrees/split-the-session-2`, branch
   `refactor/split-the-session-stage-2` from `develop`; activate it in Serena; `make install`; ask the
   coordinating session (`rdf-persistence-b4`) for the reindex slot, then `make reindex`.
2. Re-read D-1's line numbers for `guard_port` and `session_scope` and D-5's files on that `develop`
   (they shifted by the stage-1 move: read by symbol). Grep `tests/` for `layout_table` and bare
   module lists (RISK-8, DD-6).
3. GitNexus impact on `GuardContext`, `WriteGuard`, `utc_now`, `Clock`, `OnCommit` and the fields of
   D-2; HIGH or CRITICAL is accepted under Q-5 (a).
4. Briefs: 2.1 alone (it edits `session.py`), then 2.2 and 2.3 in parallel (2.3 edits only its own
   test files). Each brief pastes AGENTS.md's builder guards, the brief checklist and
   `rules.py load --activity coding --brief`, and adds `layout_table.py` to the files.
5. Close 2.4 as "Each stage ends"; the PR body names design.md's "The seam for B5".
