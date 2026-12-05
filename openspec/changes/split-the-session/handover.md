# Hand-over: split-the-session, after stage 2

## Done
Stage 2 "the scope (B5's seam)" (tasks 2.1 to 2.4), branch `refactor/split-the-session-stage-2`,
PR into `develop` (number added at merge; merged by the lead with `--admin` on the owner's
instruction "skip cis, merge admin", 2026-12-05). `session_scope.py` (`SessionScope`,
`CommitRules`, `Clock`, `utc_now`, `OnCommit`) and `guard_port.py` (`GuardContext`, `WriteGuard`)
hold rows 3 and 4 of D-1; every store call of the session goes through the scope; `Session` and
`open_session` take `catalogue` (D-3); `tests/unit/package/test_session_scope.py` (D-9) holds the
seam. `session.py` 1,947 → 1,856 lines (ceiling lowered). `make -k check-all` green but for
`check-spec`, which failed only on `develop`'s seed-only `themes-follow-features` (fixed by #835):
unit 11,481, feature 382, generator 2,748; after the rebase on `ae27770dd`, `check-spec` (44/44),
`check-docs`, `check-map` and `test_check_docs.py` green. Review `L2+L3: critical=0 warning=1
suggestion=4`; checker 34 items, 0 unmet. GitNexus `detect_changes`: CRITICAL (122 symbols, 66 in
`session.py`; 129 flows), the expected reach of routing every store call, accepted under Q-5 (a).

## Decided since the PLAN
DD-7 (impact from another worktree's index while the reindex slot was taken), DD-8 (D-5 grows by
`guarded._store` / `refusing._store` in `test_collaboration_cascade.py` and
`test_collaboration_collections_adversarial.py`; `PLR0913` ignores for `guard_port.py` and
`session_scope.py`; `write_guards.py` ceiling 470) and DD-9 (no `SESSION_LOGGER`: from stage 3 a
part that logs takes the face's `log` injected as `log: logging.Logger` and calls
`self._log.<level>`, and the first such task extends `tests/unit/package/test_log_calls.py` to hold
those calls, the form `split-the-themes` and B6 use; `CommitRules` in `ALLOWED` of
`test_removed_keywords_adversarial.py`), design.md, Delivery decisions. The owner accepted the
lead's recommendations, DD-9 included (2026-12-05).

## Open
- Package-wide style tests the PLAN did not name (`test_log_calls.py`,
  `test_removed_keywords_adversarial.py`) run only in `make check-all`: name them in every stage-3
  and stage-4 brief as narrow checks.
- Under the floor from stage 2 (design.md): `api.adoc:507` and `:266` (the catalogue; task 4.4,
  with stage 1's `:436-437`); the scope test flags any `.update`/`.query`/`.put_graph` whose receiver
  is not `scope`/`_scope`: a stage-3 or stage-4 move that brings a `set.update` or `dict.update`
  fails it falsely. The builder then narrows the receiver check to store-like names, never loosens
  it; name this in every stage-3 and stage-4 brief.
- Still open from stage 1: `registry_entries` has no docstring; the private names `session.py`
  imports from the parts (DD-5) must not stay private cross-module imports after stage 4 (4.1 to
  4.3 briefs); stage 4's CHANGELOG close entry adds `commit_marker_triples`, `START`, `RELEASE`,
  `REPLACE`, `REMOVE`.
- Review set (owner, 2026-12-05): stage 3 and 4 take one L2+L3 pass plus the checker; the full set
  (L1, L2, L3, L4+L5) runs once after stage 4.
- B5 (`enforcement-in-the-core`) builds on this seam: the lead tells it through the coordinator
  (`rdf-persistence-6c`) when this PR merges; design.md "The seam for B5" is what it reads.
- Builders: stop a process by its PID only; check every path edited starts with the worktree (the
  2.1 builder once wrote to the main checkout's `ruff.toml` by a wrong path, reverted at once).
- `develop` moves often while a stage runs (#825, #831, #835, #836 during stage 2): rebase before
  `make check-all`, not after, and after a later rebase re-run only the checks the new commits
  could break (P-0049), `make check-spec` always (CI's path filter can skip it).

## Next: stage 3 "the session's parts" (tasks 3.1, 3.2, 3.3 in order, 3.4)
1. After this PR merges: worktree `.worktrees/split-the-session-3`, branch
   `refactor/split-the-session-stage-3` from `develop`; activate it in Serena; `make install` (DD-3);
   ask the coordinator (`rdf-persistence-6c`) for the reindex slot, then `make reindex`.
2. Re-read D-1's rows `find_filters`, `aggregate_reads`, `outbox`, `loaded_graphs` on that `develop`
   by symbol (`session.py` is 1,856 lines). Grep `tests/` for private reads of `_listings`,
   `_stored`, `_registered_loaded`, `_check_commit` and for module lists (RISK-8, DD-6, DD-8:
   search by attribute, not only by a variable named `session`).
3. GitNexus impact on `Stored`, `READ_GRAPH`, `READ_HEADS`, `_filters` and the public read, outbox
   and loaded-graph members of `Session`; HIGH or CRITICAL is accepted under Q-5 (a).
4. Briefs one after another (each edits `session.py`): 3.1, then 3.2, then 3.3. Each pastes the
   owner's builder guards, the brief checklist, `rules.py load --activity coding --brief`, the
   general accept line of stage 3, `layout_table.py` (`created` names, DD-6), DD-9's injected-`log`
   form for a part that logs, and, for a module with templates, the scan list of
   `test_term_models.py`.
5. Close 3.4 as "Each stage ends".
