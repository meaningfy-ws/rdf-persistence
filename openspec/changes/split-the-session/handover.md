# Hand-over: split-the-session, after stage 3

## Done
Stage 3 "the session's parts" (tasks 3.1 to 3.4), branch `refactor/split-the-session-stage-3`,
PR into `develop` (number added at merge). Four parts hold rows of D-1: `find_filters.py`
(`items`, `filters`, `filter_of`, `text_of`), `aggregate_reads.py` (`Stored`, the eight read
templates, `AggregateReads(scope, rules, listings)`), `outbox.py` (`Outbox(scope)`) and
`loaded_graphs.py` (`LoadedGraphs(scope, reads)`); `Session`'s 23 public read, outbox and
loaded-graph members delegate, docstrings kept; `Transaction` calls `session._reads` and
`session._loaded`. `session.py` 1,856 → 1,438 lines (ceiling lowered). `make -k check-all` green
on `c38db76c6`: unit 11,501, feature 382, generator 2,798, spec 44/44. Review `L2+L3:
critical=0 warning=2 suggestion=5` (L2-W1 lead-fixed); checker 28 items, 0 unmet. Rebased on
`fda8925ef` (#839 to #842): `make install`, the outbox test marked, `make scenario-map`,
`check-map`, `check-spec` (44/44), `check-docs` green. GitNexus `detect_changes`: CRITICAL (35
symbols, 21 flows through `Session.heads` and `root_texts`), the expected reach of the delegates,
accepted under Q-5 (a).

## Decided since the PLAN
No new DD. Stage 3's findings under the floor are in design.md ("Stage 3 review, under the
floor"); DD-4 covered two ceiling raises (`router.py` 1174, `api/services/aggregates.py` 471).

## Open
- Private cross-module imports stage 4 must settle (4.1 to 4.3 briefs; DD-5 and the stage-3
  floor): the names `session.py` imports from the parts, and `aggregate_reads.py`'s
  `_tracking_of` from `stored_triples`.
- Docstrings to add at stage 4's close: `registry_entries`, `find_filters.filter_of`.
- Stage 4's CHANGELOG close entry adds `commit_marker_triples`, `START`, `RELEASE`, `REPLACE`,
  `REMOVE`; task 4.3 adds `Transaction` → `transaction`.
- `api.adoc:507`, `:266` (the catalogue) and `:436-437` go with task 4.4.
- D-6 holds for the members its table names; `Transaction` now reads through `session._reads`, so
  a patch of `Session.heads`/`root_values`/`referrer_rows` no longer reaches it (no test does
  that). Stage 4's move of `Transaction` keeps those calls through the parts.
- The two log calls of `Transaction` (`log.warning`, `log.exception`) move in stage 4: a part that
  logs takes the face's `log` injected as `log: logging.Logger` and calls `self._log.<level>`, and
  the first such task extends `tests/unit/package/test_log_calls.py` (DD-9).
- Package-wide style tests the PLAN did not name (`test_log_calls.py`,
  `test_removed_keywords_adversarial.py`, `test_model_guard.py`) run only in `make check-all`:
  name them in every stage-4 brief as narrow checks.
- The scope test flags `.update`/`.query`/`.put_graph` whose receiver is not `scope`/`_scope`;
  stage 4 moves the transaction, which may bring a `set.update`/`dict.update`: the builder narrows
  the receiver check to store-like names, never loosens it; name it in every stage-4 brief.
- The repo's wide-run guard stops a `uv run pytest` over many files on one process: briefs cap a
  command at five files (stage 3 hit it twice).
- Scenario map: a new test carries its `spec` marker (`scenario-map-from-markers` D-8) and the lead
  runs `make scenario-map` and `make check-map` instead of writing CSV rows.
- `develop` moves often; rebase before `make check-all`; after a later rebase re-run only the
  checks the new commits could break (P-0049), `make check-spec` always. After a rebase that
  changes `uv.lock`, run `make install`, never a bare `uv sync` (it drops the extras `linkml` and
  `testcontainers`, and test collection then fails).
- Scenario map after #842: on a conflict in `tests/audit/scenario-map.csv`, take `develop`'s file
  (`git rebase -X ours` when the map is the only conflict, since the hooks refuse
  `git checkout -- <file>`), mark the new tests and run `make scenario-map`; never merge the map by
  hand.
- Review set (owner, 2026-12-05): stage 4 takes one L2+L3 pass plus the checker; then the full set
  (L1, L2, L3, L4+L5) runs once after stage 4.

## Next: stage 4 "the transaction" (tasks 4.1, 4.2, 4.3 in order, 4.4, 4.5, 4.6 after merge)
1. After this PR merges: worktree `.worktrees/split-the-session-4`, branch
   `refactor/split-the-session-stage-4` from `develop`; activate it in Serena; `make install`
   (DD-3); ask the coordinator (`rdf-persistence-6c`) for the reindex slot, then `make reindex`.
2. Re-read D-1's rows `commit_state`, `commit_refusals`, `commit_request`, `transaction` on that
   `develop` by symbol (`session.py` is 1,438 lines; D-1's line numbers have drifted). Grep `tests/`
   for private reads of `Transaction` members and `_guards`, and patches of `Transaction.*`.
3. GitNexus impact on `Transaction`, its five private methods of D-6, `commit` and `Ledger`'s
   source members; HIGH or CRITICAL is accepted under Q-5 (a).
4. Briefs one after another (each edits `session.py`): 4.1, 4.2, 4.3; then 4.4 (docs). Each pastes
   the owner's builder guards, the brief checklist, `rules.py load --activity coding --brief`, the
   general accept line, `layout_table.py` (`created`, DD-6), DD-9's injected-`log` form, the
   named fallbacks of D-1 (`transaction.py` or `commit_state.py` over 300), and, for a module with
   templates, the scan list of `test_term_models.py`. Stage-3 briefs to copy from are in the lead's
   scratchpad only; rebuild from `tasks.md` and this note.
5. Close 4.5 as "Each stage ends", plus `make test-containers` once; then the full review set.
