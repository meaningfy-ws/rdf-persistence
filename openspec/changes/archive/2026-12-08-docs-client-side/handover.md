# Hand-over: docs-client-side, after stage 1

## Done
Stage 1 "the frame" (tasks 0.2, 0.3, 1.1 to 1.5), branch `docs/docs-client-side`, PR into `develop`
(number added at merge), rebased onto `develop` `681b50314` (after #825, B16 stage 1). `check_pages_owed` in
`docs/tools/check_docs.py` applies rules 0 to 3 of D-2 to `docs/pages-owed.toml` (rows 1 to 7 of
page-list.md); the written rule is `develop/agents.adoc#pages-owed`, with its question in
`questions.adoc`. T1 is one parametrised test, TC-1.1-1 to 15. Gates: `make check-all` on `e15eea4bd` green up to the feature lane (quality, docs, example, map,
unit 11,454 passed at 96.33 %), which waited in the shared test queue past the run's limit and runs
alone (`make test-feature`, result in the PR body); after the rebase onto `681b50314`,
`make check-quality check-map` green;
checker `verdict=pass findings=0`; review `L2+L3: critical=0 warning=0 suggestion=5`.

## Decided since the PLAN
DD-1 to DD-3 (design.md, Delivery decisions): the builder that adds a test writes its
scenario-map row (DD-1); 1.1's red run was not seen and is accepted on T1's exact asserts (DD-2);
T1 has one `requirement` row naming the four scenarios, since the map holds one row per test id
(DD-3, so T2 in 2.6 gets one row too).

## Open
- Under the floor from stage 1 (design.md): S1 to S5. S2 (a register that does not parse ends
  `make check-docs` in a traceback) and S5 (rule 3 copies `check_nav`'s xref regex) are cheap to
  fix with task 2.1, which edits `check_docs.py` and its test anyway; name them in its brief if the
  owner wants them.
- The open issues of tasks.md (R-0012) stand: B9 and B11 register their own rows; rows 1 to 5 move
  with their pages; the leads of `typed-ts-client`, `mcp-surface`, `generator-boundary` and
  `split-the-api-kit` are told the nav section of their row. The coordinating session can pass the
  last one on now that the register is on `develop`.
- No nav section `How-to: clients and surfaces` exists yet: the first change that ships a page in
  it (rows 1 and 3) adds it, or rule 3 fails on its PR.

- Lessons of stage 1 (`evidence/retrospective-stage-1.md`): start `make check-all` with the longest
  background timeout (the test queue held the feature lane 90 min); rebase before the full gates
  when a merge the PLAN names is imminent; ask each builder for its red run's one-line output.
- The proposal's `## Reconciliation` table is rolling: stage 2 updates its rows before its PR
  (P-0004). DD-4 narrowed the first requirement's last sentence to match D-2.

## Next: stage 2 "the two unclaimed pages" (tasks 2.0 to 2.6)
Do not start before both prerequisites hold (tasks.md § 2): `typed-ts-client` (B7) archived and in a
tagged release that holds `typescript-client`, and `generator-boundary` (B10) stage 3 merged. If only
one holds, ship the ready page alone and the other in a stage 3 (design.md, error matrix).
1. Worktree `.worktrees/docs-client-side-2`, branch `docs/docs-client-side-2` from `develop`;
   activate it in Serena; `make install`; ask the coordinating session (`rdf-persistence-6c`) for the
   reindex slot, then `make reindex`.
2. Task 2.0 first (the lead): re-read B7's merged D-3 (`createRpClient`, `pages`, `orThrow`), its
   pins and `rp-openapi` usage, and B10's merged artefact table; fold any drift into D-4 and D-6 as a
   delivery decision (RISK-3).
3. Briefs: 2.1 alone (it edits `check_example.py`, `check_docs.py` and their tests), then 2.2, then
   2.3 and 2.4 in parallel (separate pages; both touch `nav.adoc` and `questions.adoc`, so give them
   separate worktrees or run them one after the other). Each brief pastes AGENTS.md's builder guards
   word for word, the checklist of `develop/agents.adoc#brief` and
   `rules.py load --activity coding --brief`.
4. 2.5 cold reads M1 and M2 (a fresh agent given only the page); 2.6 closes: T2's scenario-map
   row, checker and one L2+L3 pass, `make check-all`, CHANGELOG, PR 2, then the archive, where rows
   6 and 7 must already hold.
