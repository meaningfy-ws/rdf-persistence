> Derives from: [`proposal.md`](proposal.md) (EPIC `confirm-stored-write`), DEC-1 to DEC-4.

`P/`, `D/`, *reading*, *store fault* and *unconfirmed* are defined in `design.md`, Context. `S-n`
is a fact of `inputs/qa.md`. One stage, one pull request into `develop`. Tasks 1.1 to 1.4 are one
builder's, in this order; task 1.2 is the riskiest (it adds INV-1 and INV-2).

**Precondition, checked by the lead before task 1.1:** this PLAN is on `develop` (pull request
1337 merged; that merge is the coordinating session's release of the stage). The owner said
"Build it" on 2026-12-29 and confirmed INV-1 and INV-2 as `design.md` words them. The five small
fixes that went first are merged (pull requests 1375, 1379, 1380, 1381 and 1382). Every fact the
tasks below rely on was checked again at `develop` 8d6b51b0a on 2026-12-30, and the fault was
reproduced there.

**The builder's worktree.** Task 1.1 edits `rdf_persistence/core/domain/exceptions.py`, an input
of the generated manifests (RISK-4). The builder works in a worktree of its own, branched from
`develop`, and runs `make generate` there after that edit; the regenerated files go into the
commit of task 1.1. Until then every pytest session of that worktree stops.

**Records shared with other changes.** `graphql-rest-coverage` is merged and archived
(`openspec/changes/archive/2026-12-29-graphql-rest-coverage`), so nothing waits on it: its
entries of `CHANGELOG.md`, the scenario map and the manifests are `develop`'s. Between its merge
and `develop` 8d6b51b0a no source, test or page file of the tasks below changed, except
`tests/unit/api/test_problems.py`, where `ROWS` and the tests this plan names are as they were.
Three records are written by every change: `CHANGELOG.md` (`[Unreleased]`), the committed
scenario map and the generated manifests. If `develop` moves them while this stage is open, the
stage takes `develop`'s copy of the map and the manifests, runs `make scenario-map` and
`make generate` again, and keeps both entries of the changelog.

**This machine's gates.** One full gate of this repository runs at a time, so the lead starts
`make check-all` only when no other session of this repository runs one; `TMPDIR` is a folder
under `/home/lps/.cache/agent-tmp`; a full gate starts only with at least 8 GB of memory free.

## 1. A commit reads its confirmation twice and names what it cannot read

- [ ] 1.1 Name the outcome: the error class, its export and its row · D-2 · DEC-2 · small 6
  Files: `rdf_persistence/core/domain/exceptions.py`, `rdf_persistence/__init__.py`,
  `tests/unit/api/test_problems.py`, `tests/unit/package/test_public_surface.py`; generated:
  the manifests (`make generate`), `tests/fixtures/public-surface.json` (`make refresh-surface`),
  the reference partials and `llms.txt` (`make docs-reference`)
  Steps:
  1. Add the row `(exceptions.CommitUnconfirmed, 503, "unavailable")` to `ROWS` of the test file,
     below the row of `StoreUnavailable`. Run the file: red, the name does not exist.
  2. Add `CommitUnconfirmed(StoreUnavailable)` below `StoreUnavailable`, with the docstring of D-2.
  3. Export it from `rdf_persistence/__init__.py` beside `StoreUnavailable`, in the same form.
  4. Run `make generate`. In `tests/unit/package/test_public_surface.py` set `NAMES = 182` and add
     "confirm-stored-write's CommitUnconfirmed" to its comment, then run `make refresh-surface`
     and that test file. Run `make docs-reference`. Check that each generated
     difference holds the one new name or a changed hash, and nothing else (RISK-5): if it holds
     more, stop and report to the lead.
  5. Run the test file: green.
  Reuses: `kind_of` of `rdf_persistence/api/entrypoints/problem_kinds.py`, which finds the row of
  `StoreUnavailable` through the ancestors (S-5).
  Keep: `ERROR_KINDS` and every surface module unchanged; no new `ProblemSlug`.
  Done when: `uv run pytest tests/unit/api/test_problems.py` passes with the new row,
  `uv run pytest tests/unit/package/test_public_surface.py` passes with 182 names, and
  `from rdf_persistence import CommitUnconfirmed` works.
  Impact: a new symbol, no caller. `StoreUnavailable` is not edited.

- [ ] 1.2 Read the confirmation twice in `send` · D-1 · D-3 · D-4 · DEC-1 · DEC-3 · DEC-4 · INV-1 · INV-2 · small 25 · after 1.1
  Files: `P/commit_request.py`, `tests/unit/persistence/test_commit_unconfirmed.py` (new),
  `tests/unit/persistence/test_session_transaction.py` (one test removed)
  Steps:
  0. `test_a_store_failure_during_the_confirming_ask_propagates_though_the_commit_applied` of
     `tests/unit/persistence/test_session_transaction.py` asserts today's fault: one failing read
     raises `StoreUnavailable`. Remove it in this task; case a) below, for replace, takes its place
     in the same lane (`unit`) and proves the opposite, and case b) keeps its last assertion (the
     write is stored). Run that file after step 2: green.
  1. Write the test file first, one test per row below, each a session opened with
     `opened(store, on_commit=hook)` where `hook` appends the activity to a list. A book that a
     case replaces or removes is stored first through a second session, `opened(store)`, and read
     by the first, so the hook's list is empty when the fault is armed. The fault is armed
     from `store.after_update`, by a function that first sets `store.after_update = None` and then
     calls `store.on("query", <error>, times=<n>, after=<k>)`, so that it reaches only reads after
     the update request:
     - a) row 2 of the error matrix and INV-2, parametrized over add, replace and remove (row 1,
       a commit with no fault, is every commit of the existing suite and gets no new test):
       `StoreUnavailable`, `times=1`. The call returns; the root is stored (removed, for remove);
       the hook's list holds one activity.
     - b) row 4 and INV-1, the same three cases: `times=2`. The call raises `CommitUnconfirmed`
       whose `__cause__` is the `StoreUnavailable`; a read after it finds the write stored; the
       hook's list is empty; `session.outbox.pending_activities()` holds one activity more than before the call; one log
       record has the step `commit-unconfirmed`.
     - c) row 3: another session replaces the book after the first read it, then the first replaces
       it at the version read, `times=1`. The call raises `Conflict` whose `iris` name the book; the
       stored book is the other session's; the hook's list is empty.
     - d) row 5: as c), with `times=1, after=2`. The session records an activity, so reading 1
       asks `CONFIRM` twice (with and without the activity, `_confirmed`) before the diagnosis;
       `after=2` lets both pass and fails the first read of the diagnosis. The same assertions as
       c), and `store.sent("query")` grew by more than three entries since the update (reading 2 ran).
     - e) row 6: `DatabaseGone("x")`, `times=1`, on an add. The call raises `DatabaseGone`, and
       `store.sent("query")` grew by one entry since the update.
     - f) row 4 for a batched commit (INV-1, bulk): a `UnitOfWork` over the session adds one
       book and commits with `batches=True`, `times=2`. The call raises `CommitUnconfirmed` whose
       text ends with `0 of 1 batches committed before it`; the hook's list is empty.
     Run the file: a), b), d), f) red; c) and e) may be green already, which is expected.
  2. Add `_settled` and the constant `UNCONFIRMED` as D-1 says, and make `send` await `_settled`
     where it awaits `_confirmed`. Import `StoreUnavailable` and `CommitUnconfirmed` from
     `rdf_persistence.core.domain.exceptions`.
  3. Run the file: green. Mark the tests with the `spec` marker of `rp-aggregate-store`, "A commit
     that cannot be confirmed is not reported as a store fault", each with its scenario: a) "a fault
     at one moment", b) "the store keeps failing", c) and d) "a refused commit with a fault at one
     moment"; f) "the store keeps failing"; e) carries the requirement alone.
  Reuses: `opened`, `book` and the `after_update` pattern of `overtaken_commit` in
  `tests/unit/activity_helpers.py`; the `store` fixture of `tests/unit/persistence/conftest.py`;
  `FakeStore.on` and `FakeStore.sent` (`rdf_persistence/testkit/fake_instruments.py`).
  Keep: `_confirmed`, `_overtaken_is_stored` and `P/commit_refusals.py` unchanged; the
  `await self._publish(activity)` of `send` where it is; no `except` wider than `StoreUnavailable`;
  no sleep and no setting. Rows 7, 8 and 9 of the error matrix get no new test: each is the answer
  one reading gives today, and `_confirmed` and the diagnosis are not edited; row 7 is held by
  `test_an_overwritten_commit_is_recorded_not_published_and_conflicts`
  (`tests/unit/persistence/test_session_activity_adversarial.py`), and its wider window is RISK-6,
  accepted.
  Done when: `uv run pytest tests/unit/persistence/test_commit_unconfirmed.py
  tests/unit/persistence/test_session_transaction.py` passes, and `make lint` passes.
  Impact (GitNexus at planning, the main checkout's index, which reported itself behind
  `develop`; the lead runs it again at stage start): `_confirmed`, upstream: risk LOW, 1 direct
  caller (`CommitRequest.send`), 1 module (Services). `CommitRequest.send`: no caller resolved by
  the index; by text its one caller is `Transaction.commit` (`P/transaction.py:297`). Read again
  by text at `develop` 8d6b51b0a: the same one caller of each, at the same line, and
  `P/commit_request.py` is unchanged.

- [ ] 1.3 Prove both answers over the HTTP API · D-2 · DEC-2 · small 0 · after 1.2
  Files: `tests/feature/confirm_stored_write.feature` (new),
  `tests/feature/test_confirm_stored_write.py` (new); generated: `tests/audit/scenario-map.csv`
  (`make scenario-map`)
  Steps:
  1. Copy `features/confirm-stored-write.feature` of this change to
     `tests/feature/confirm_stored_write.feature`, word for word.
  2. Bind its two scenarios in the test module with the `Faults` world of
     `tests/feature/test_testkit_faults.py` (its service, its scene's `http.put` on `scene.book`
     with `If-Match`, and `assert_problem`). Inside `kit.relay.paused()`, arm the fault from
     `store.after_update` as in task 1.2, with `StoreUnavailable("down")` and `times=1` for the
     first scenario, `times=2` for the second; then `PUT` the book with a new label, then `GET` it.
     After the block of the second scenario, wait with `testkit.wait_until_async` until no activity
     is pending.
  3. Name both scenarios in the module's `SPEC_SCENARIOS`, then run `make scenario-map`.
  Reuses: the class `Faults` and the function `assert_problem` of
  `tests/feature/test_testkit_faults.py`, imported. A step of pytest-bdd belongs to the module that
  declares it, so the new module declares its own `faults` fixture and its own given step "a
  service over the fake store with its relay running", each with the body of that module's
  (`faults`, `_service`).
  Keep: no GraphQL or MCP case: both answer through the same error table, proven by task 1.1
  (D-2); `tests/feature/testkit_faults.feature` unchanged.
  Done when: `uv run pytest tests/feature/test_confirm_stored_write.py` passes: 200 with a new
  version and the new label for the first scenario; 503 `unavailable`, then the new label at a new
  version, then the activity relayed, for the second.

- [ ] 1.4 Say it on the page and in the changelog · D-5 · small 0 · after 1.2
  Files: `D/howto/store-and-read.adoc`, `D/architecture/commits.adoc`,
  `D/architecture/data-flows.adoc`, `CHANGELOG.md`
  Steps: add the paragraph, the two clauses and the entry of D-5; check each edited page against
  the code and move its `:page-checked:` to the day of the edit.
  Reuses: the section of the page that shows `except StoreUnavailable as outage`; the form of the
  entries under `[Unreleased]`, `### Fixed`.
  Keep: the code example of the page as it is; no new page, so no row in `docs/pages-owed.toml`.
  Done when: `make check-docs` passes and the page names `CommitUnconfirmed` once in that section.

- [ ] 1.5 Close the stage (lead) · D-1 to D-5 · DEC-1 to DEC-4 · INV-1 · INV-2 · after 1.1 to 1.4
  Reuses: the gates of `AGENTS.md`, "Working here"; nothing new is built in this task.
  Steps:
  1. Run `make lint check-quality` once, in the background.
  2. With the reindex slot, run `make reindex-graph`, then `detect_changes`; a change outside the
     files and generated records that tasks 1.1 to 1.4 list is a stop.
  3. Run `make check-all` once, in the background. No `make test-containers`: no adapter changed.
  4. Run the review the appetite sets, by a reviewer independent of the builder, before the
     merge; have the accepted findings fixed by one fixer, and run `make check-all` again if code
     changed.
  5. Run `make check-map CHANGE=confirm-stored-write`: each of the four ADDED scenarios is marked
     by a test.
  6. Open the pull request into `develop` with `Refs: confirm-stored-write` and `Refs: #1324`.
     No release is cut by this stage.
  Done when: the gates are green, the pull request is merged, and the two scenarios of the feature
  file are shown to the owner as the demo.
