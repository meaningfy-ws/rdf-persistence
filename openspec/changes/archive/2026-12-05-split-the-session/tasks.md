> Derives from: EPIC `split-the-session` (proposal.md), backlog B4 of the toolkit critical review. Decisions: DEC-1 to DEC-9 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-9 ([design.md#decisions](design.md#decisions)). Q-1 to Q-5 are settled as option (a) by the lead on the developer's instruction "go ahead, finish" (2026-12-04), overrulable ([inputs/qa.md](inputs/qa.md)). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or
`uv sync` in a shared worktree. Commit body `Refs: split-the-session <task> <D-n>`. Review set for
LARGE per `epic-delivery`; the checker per stage.

**Moves.** A move task moves the symbols its row of [D-1](design.md#d-1) names, by symbol (Serena),
bodies unchanged (DEC-4); its "test first" is the edited test files' imports from the new module,
red with `ImportError` (or `ModuleNotFoundError`) before the move, green after. The tasks of a
stage run one after another: each edits `session.py`.

**No generator input** is edited by any task; no `make generate`.

**Tests moved or rewritten.** None moved, renamed or removed. Edited only as
[D-5](design.md#d-5) allows; each still runs in its lane as today (`tests/unit/**` in the unit
lane, `tests/feature/**` in the feature lane, `tests/integration/**` in `make test-containers`,
`tests/perf/**` in the perf lane) and proves what it proved.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): each new test gets
its row; each ADDED scenario of `specs/` is named by at least one row. Builders list their new
test ids; the lead adds the rows in the stage's close task.

**Each stage starts** (lead): branch `refactor/split-the-session-<n>` from `develop`; re-read the
line numbers of D-1 and the files of D-5 on it (a drifted one is folded into the brief);
`make reindex`; GitNexus impact on the symbols the stage moves (HIGH or CRITICAL accepted under
DEC-9, Q-5 (a)). **Each stage ends** (lead, its close task): `session.py`'s ceiling in
`tests/unit/tooling/test_module_size.py` lowered to its measured lines; the CHANGELOG
*Unreleased* *Changed* entry extended with the stage's moved paths ([D-4](design.md#d-4));
scenario-map rows; `make check-all`; the review set and the checker; GitNexus `detect_changes`
before the last commit; PR into `develop` (`refactor:` subject, not breaking).

## 0. Before stage 1

- [x] 0.1 Q-1 to Q-5 settled as option (a) by the lead on the developer's instruction "go ahead,
  finish" (2026-12-04) and folded into proposal.md, design.md and this file (planner,
  2026-12-04). Accept: no open question left; [evidence/clarity-gate.md](evidence/clarity-gate.md)
  at or above 8.8 (R-0005). If the developer overrules one, design.md *Open Questions* says what
  changes, and the gate re-runs.
- [x] 0.2 Dependencies merged on `develop` (lead): `module-size-and-layers` stages 2 and 3 (its
  `tasks.md` 2.1 to 3.4 checked; `session.py` imports `LogContext` and `log_extra` from
  `core.adapters`), B2's docstring edit at `session.py:1794`, B1's `open_schema_session`, B3.
  Then (RISK-8) `grep -rn "session.py\|services.session" tests/` for text that pins the module,
  not an import line; each hit not in [D-5](design.md#d-5) is added there before the brief.
  Accept: each named with its merge commit in the stage-1 brief; RISK-6, RISK-7, RISK-8 closed
  or the stage waits.
  Done (lead, 2026-12-05, on `develop` `d4be23577`): `module-size-and-layers` stage 2 #795
  (`241aa9250`) and stage 3 #815 (`d4be23577`); B1 `open_schema_session` #789 (`68e7b6940`); B2
  #778; B3 #803. RISK-6 closed (`session.py` imports `LogContext`, `log_extra` from
  `core.adapters`); RISK-7 closed (every D-5 path present); RISK-8 closed (no new hit; the bare-name
  `layout_table.py` was missed and found by `make check-all`, DD-6).

## 1. Stage 1: the request text

- [x] 1.1 The face test ([D-8](design.md#d-8)). Tier unit. Files:
  `tests/unit/persistence/test_session_face.py` (new). Test first: a helper `face_of(obj)` (per
  public member, as D-8 says: name, kind, and parameters as `(name, kind, default)`, a callable
  default by its `__qualname__`, no annotations) run on a planted class with one extra keyword
  against the literal of its original, red naming the member; then the literals for `Session`,
  `Transaction`, `open_session`, taken on the stage's `develop`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1a | `Session`, `Transaction`, `open_session` on `develop` | pass; `open_session`'s `clock` default recorded as `utc_now`, not an address |
  | TC-1.1b | a planted copy of `Session` with `get_graph(self, iri, extra=None)` | fails naming `get_graph` |
  | TC-1.1c | a planted copy missing `heads` | fails naming `heads` |

  Accept: green on `develop` before any move; 34 `Session` members listed.

- [x] 1.2 `stored_triples.py` and `write_request.py` (rows `stored_triples` and `write_request`
  of [D-1](design.md#d-1); [D-5](design.md#d-5), [D-7](design.md#d-7)), after 1.1. Files: the two
  modules (new); `session.py`; importers: `persistence/services/mapper.py`
  (`without_bookkeeping`), `collaboration/services/{assignments,transitions,write_guards}.py`
  (`changed_text`), every test file importing a moved name (`add_parts`, `replace_parts`,
  `remove_parts`, `request_text`, `payload_triples`, `new_marker`, `registry_triples`,
  `without_bookkeeping`; the builder lists them with `ast-grep` on
  `from rdf_persistence.persistence.services.session import $$$` and reports the list);
  `tests/perf/store/test_dependents_cost.py:20` (D-5); `tests/unit/migrations/test_term_models.py`
  (`:335-337` read through `write_request`; the `:241` scan list gains `write_request` and
  `stored_triples`, D-5); `.importlinter` (`session-parts` with
  `session`, `write_request`, `stored_triples`; both in `session-and-provenance-without-mapper`);
  `tests/unit/package/test_theme_contracts.py` (a pin of `session-parts`' layer list, as the pin
  of `themes-layered`); `tests/unit/package/test_lazy_exports.py` (`HEAVY` gains both modules).
  Test first: the edited imports red; the pin red (no contract).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2a | every test file that imports a moved name, importing it from its new module | green, expected values unchanged |
  | TC-1.2b | `test_theme_contracts.py` pin; `make check-architecture` | the pin names `session`, `write_request`, `stored_triples` in that order; the check green |
  | TC-1.2c | `uv run pytest tests/perf/store/test_dependents_cost.py` | green with `session_module` the `write_request` module |
  | TC-1.2d | `test_module_size.py`; `test_lazy_exports.py` | both modules at most 300 lines; neither loaded by `import rdf_persistence` |

  Accept: `session.py` holds no name of rows 1 and 2; `make lint check-quality` green.

- [x] 1.3 Close stage 1 (lead): as "Each stage ends". The CHANGELOG entry opens with one line:
  "`persistence/services/session.py` is split by concern (`split-the-session`); `Session` and
  `open_session` and every root name are unchanged; these deep paths moved:" and the stage's list.

## 2. Stage 2: the scope (B5's seam)

- [x] 2.1 `session_scope.py` and `guard_port.py` (rows `guard_port` and `session_scope` of
  [D-1](design.md#d-1); [D-2](design.md#d-2), [D-5](design.md#d-5), [D-6](design.md#d-6),
  [D-7](design.md#d-7)). Files: the two modules (new); `session.py` (`Session.__init__` builds
  `SessionScope.of(...)` and `CommitRules`; each read of the fields D-2 lists (`self._store`,
  `_database`, `_tenant`, `_principal`, `_clock`, `_iris`, `_registry`, `_provenance`, `_may_read`,
  `_keys`, `_write_guards`, `_dependent_records`, `_refused_types`, `_allowed_types`,
  `_record_activities`, `_on_commit`, `_removals`, `_dependence`, `_max_roots`) becomes
  `self._scope.<field>` or `self._rules.<field>`; `Transaction` reads `session._scope` and
  `session._rules`; each of the 23 direct store calls becomes a scope method); importers of
  `utc_now`, `Clock`, `OnCommit` (`api/entrypoints/sse.py`,
  `tenancy/services/{tenancy,tenant_dump,tenant_sweep}.py`, `testkit/fakes.py`,
  `tests/dump_helpers.py`, test files) and of `GuardContext`, `WriteGuard`
  (`collaboration/services/{aggregate_validators,hidden_referrers,write_guards}.py`,
  `tenancy/services/tenancy.py`, `testkit/fakes.py`, test files); D-5's rows for
  `test_collaboration_cascade.py`, `test_collaboration_workflow_adversarial.py`,
  `test_collaboration_discussion_adversarial.py` and `collaboration_data.py`; `.importlinter`
  (two modules, the `guard_port -> session` and `session_scope -> session` ignores);
  `test_theme_contracts.py` (pin); `test_lazy_exports.py` (`HEAVY`);
  `tests/unit/testkit/test_model_guard.py` (`HAND_WRITTEN`: the `session.py:GuardContext` entry
  becomes `guard_port.py:GuardContext`; `session_scope.py:SessionScope` and
  `session_scope.py:CommitRules` added, D-5).
  Test first: the edited imports red; then a unit test of `SessionScope` in
  `tests/unit/persistence/test_session_scope_unit.py` (new) red (no module).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1a | `SessionScope(...).graph(tenant_iri)` and `.graph(aggregate_iri)` | the meta graph; `graph_iri(aggregate_iri)` |
  | TC-2.1b | `.graph("https://elsewhere/x")` | `InvalidIri`, message as `session.py:703` |
  | TC-2.1c | `.rows(text)` over a fake store answering a `SELECT` | only `ResultRow`s |
  | TC-2.1d | `dataclasses.replace(scope, clock=...)`; `scope.clock = ...` | the first works; the second raises `FrozenInstanceError` |
  | TC-2.1e | `test_session_activity.py` (logger pinned) | green, logger `rdf_persistence.persistence.services.session` |
  | TC-2.1f | `test_receive.py`, `test_collaboration_cascade.py` (patches by name) | green |

  Accept: no `self._store` left in `session.py`; `make lint check-quality` green.

- [x] 2.2 The catalogue ([D-3](design.md#d-3), DEC-8), after 2.1. Tier unit. Files:
  `persistence/services/catalogue.py` (`construct` on `Catalogue`), `session_scope.py`,
  `session.py` (`catalogue` keyword on `Session.__init__` and `open_session`, last; the docstring
  line of D-3), `tests/unit/persistence/test_session_face.py` (the two signatures, the only
  literal change of the face test), `tests/unit/persistence/test_session_catalogue.py` (new).
  Test first: `open_session(..., catalogue=FakeCatalogue())` red with `TypeError`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2a | a session with a recording `Catalogue`; `find(Book, label="Dune")` | the recording catalogue's `walk` got one plan; the IRIs it yields are returned |
  | TC-2.2b | the same; `page(plan)` | its `construct` got `plan` |
  | TC-2.2c | a session without `catalogue` | `session.catalogue` is a `SparqlCatalogue` over the session's store, database and registry; the same object on two reads (built once, the one difference DEC-4 records) |
  | TC-2.2d | `session.catalogue` with one given | that object |

  Accept: green; the existing catalogue and find tests green unchanged.

- [x] 2.3 The scope test ([D-9](design.md#d-9), DEC-6), after 2.1. Tier unit. Files:
  `tests/unit/package/test_session_scope.py` (new), a planted fixture module under
  `tests/unit/package/` read as text by the test, never imported. Test first: the planted cases
  red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.3a | planted `self._store.query(...)`, `store.drop_dataset(name)`, `self._store.export_quads(db)` | each fails naming the planted module and line |
  | TC-2.3f | a contract text whose `session-parts` lists no module | fails ("no session modules") |
  | TC-2.3b | planted `SparqlCatalogue(store, db, reg)` | fails naming it |
  | TC-2.3c | planted `self._scope.update(text)`, `session._scope.query(text)` and `scope.rows(text)` | pass |
  | TC-2.3d | planted `from rdf_persistence.persistence.services.session import Session` at module level; the same under `if TYPE_CHECKING:` | the first fails naming the line; the second passes |
  | TC-2.3e | the modules `session-parts` lists after 2.1 (`session`, `write_request`, `stored_triples`, `session_scope`, `guard_port`) | pass |

  Accept: green; the test reads its module list and the `Store` methods from `.importlinter` and
  `store.py`, so later stages add nothing to it.

- [x] 2.4 Close stage 2 (lead): as "Each stage ends". The PR body names design.md's "The seam for
  B5" as this stage's result.

## 3. Stage 3: the session's parts

Every stage-3 and stage-4 task also edits `.importlinter` (its modules in `session-parts` and
`session-and-provenance-without-mapper`), `test_theme_contracts.py` (the pin),
`test_lazy_exports.py` (`HEAVY`) and, for a module holding templates, the scan list of
`test_term_models.py:241` (D-5), and its accept
line includes: `make lint check-quality` green, each new module at most 300 lines
(`test_module_size.py`), the face test green.

- [x] 3.1 `find_filters.py` and `aggregate_reads.py` (rows `find_filters` and `aggregate_reads` of
  [D-1](design.md#d-1)). Files: the two modules (new); `session.py` (`Session` builds
  `AggregateReads(scope, rules, listings)`; its 13 public read members delegate, docstrings kept;
  `Transaction` calls `session._reads.stored`, `.root_values`, `.heads`, `.referrer_rows`);
  importers of `Stored`, `READ_GRAPH`, `READ_HEADS`, `_filters` (`api/entrypoints/{responses,router}.py`,
  `api/services/aggregates.py`, `collaboration/services/aggregate_validators.py`,
  `testkit/fakes.py`, test files). Test first: the edited imports red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.1a | `tests/unit/persistence/test_session.py`, `test_session_may_read.py`, `test_catalogue.py`, `test_catalogue_lookup.py`, `test_catalogue_summary.py`, `test_listing_query.py`, `test_cursor_walk_attack.py`, `tests/unit/collaboration/test_find_adversarial.py` | green, expected values unchanged |
  | TC-3.1b | the test importing `_filters` | green, importing `filters` from `find_filters` |

  Accept: `session.py` holds no read body of the row; the general accept line.

- [x] 3.2 `outbox.py` (row `outbox` of [D-1](design.md#d-1)), after 3.1. Files: the module (new);
  `session.py` (its 7 public members delegate). Test first: a unit test
  `tests/unit/persistence/test_outbox_unit.py` (new) that builds `Outbox(scope)` over the
  testkit's fake store and reads an empty pending list, red (no module).

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.2a | `Outbox(scope).pending_activities()` on an empty tenant | `[]` |
  | TC-3.2b | `tests/unit/events/test_relay.py`, `test_relay_adversarial.py`, `tests/unit/tenancy/test_session_activity.py` | green unchanged |
  | TC-3.2c | `tests/unit/api/test_receive.py:362` (patch of `Session.is_recorded`) | green |

  Accept: the general accept line.

- [x] 3.3 `loaded_graphs.py` (row `loaded_graphs` of [D-1](design.md#d-1)), after 3.2. Files: the
  module (new); `session.py` (`Session` builds `LoadedGraphs(scope, reads)`; its 3 public members
  delegate; `Transaction` calls `session._loaded.check` and `.registered`);
  `tests/unit/api/test_iri_policy_adversarial.py:118`, `:144` (D-5). Test first: the two edited
  lines red (`AttributeError`, no `_loaded`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.3a | `tests/unit/persistence/test_session_loaded_graphs.py`, `test_loading.py`, `tests/unit/api/test_iri_policy_adversarial.py` | green, expected values unchanged |

  Accept: the general accept line; `session-parts` has `loaded_graphs` above `aggregate_reads | outbox`.

- [x] 3.4 Close stage 3 (lead): as "Each stage ends".

## 4. Stage 4: the transaction

- [x] 4.1 `commit_state.py` (row `commit_state` of [D-1](design.md#d-1)). Files: the module
  (new); `session.py` (`Transaction` holds a `Ledger`; the five private methods of
  [D-6](design.md#d-6) delegate; `_guards` a read-only property; `_context` binds
  `self._rely_on`); `tests/unit/testkit/test_model_guard.py` (`HAND_WRITTEN` gains
  `commit_state.py:Ledger`, D-5); a unit test `tests/unit/persistence/test_commit_ledger.py`
  (new), building `Ledger(scope, rules, served=None, refusing=frozenset(), marker=...)` as D-1
  gives it. Test first:
  the ledger test red (no module).

  | ID | Input | Expected |
  |---|---|---|
  | TC-4.1a | `ledger.rely_on(iri, "v1")` twice | one guard collected |
  | TC-4.1b | `ledger.rely_on(iri, "v1")` then `(iri, "v2")` | `Conflict` naming `iri`, message `changed_text(iri, "v2")` |
  | TC-4.1c | `ledger.claim(iri)` twice | `ValueError` "already has a change in this transaction" |
  | TC-4.1d | any guard request after `ended` | `RuntimeError` "the transaction has ended" |
  | TC-4.1e | `test_collaboration_cascade.py:297` (patch of `Transaction._rely_on`) | green |
  | TC-4.1f | `test_session_transaction.py:630`, `test_collaboration_nesting_cycles.py:92` (`t._guards`) | green unchanged |
  | TC-4.1g | `ledger.placed_activity(iris, tenant)` twice, no served command | one IRI, the same both times |

  Accept: the general accept line.

- [x] 4.2 `commit_refusals.py` and `commit_request.py` (rows `commit_refusals` and
  `commit_request` of [D-1](design.md#d-1)), after 4.1. Files: the two modules (new); `session.py`
  (`Transaction.commit` builds `CommitRefusals(...)` and `CommitRequest(...)` and awaits `send()`);
  `.importlinter` (the `commit_request -> session` ignore, [D-7](design.md#d-7)). Test first: a
  unit test `tests/unit/persistence/test_commit_refusals_unit.py` (new): `CommitRefusals.diagnose()`
  over a ledger whose one add's graph now holds another version, red (no module).

  | ID | Input | Expected |
  |---|---|---|
  | TC-4.2a | `test_session_transaction.py`, `test_session_unique_keys*.py`, `test_session_referenced_removal*.py`, `test_session_activity_adversarial.py`, `test_session_spans.py` | green unchanged (spans `rp.session.commit`, `rp.session.cascade`) |
  | TC-4.2b | `tests/unit/tenancy/test_session_activity.py:275` (hook failure logged) | green, same logger |
  | TC-4.2c | `tests/unit/collaboration/test_collaboration_cascade.py`, `test_collaboration_workflow_adversarial.py`, `test_collaboration_nesting_cycles.py` | green unchanged |
  | TC-4.2d | the new unit test: one add whose graph now holds version `v2` | `Conflict`, `iris == (root,)`, message "<root> already exists" |

  Accept: the general accept line.

- [x] 4.3 `transaction.py` (row `transaction` of [D-1](design.md#d-1)), after 4.2. Files: the
  module (new); `session.py` (imports `Transaction`; `Session.transaction` unchanged); importers of
  `Transaction` (`api/services/aggregates.py`, test files); `.importlinter` (the
  `transaction -> session` ignore; the final order of D-7; `collaboration-layers`' `session` row
  replaced by D-7's rows); `tests/unit/collaboration/test_private_transaction_pieces.py:15`
  (`DEFINED_IN` becomes `"persistence/services/transaction.py"`, D-5). Test first: the edited
  imports of `Transaction` red; `test_private_transaction_pieces.py` red until `Transaction` moves.

  | ID | Input | Expected |
  |---|---|---|
  | TC-4.3a | the face test | green: `Transaction`'s members and parameters unchanged |
  | TC-4.3b | `make check-architecture`; `test_session_scope.py` | green; four ignores, each under `TYPE_CHECKING` |
  | TC-4.3c | `test_module_size.py` | every D-1 module at most 300; `session.py` measured (about 650) |

  Accept: the general accept line; `session.py` holds only `Session` and `open_session`.

- [x] 4.4 Docs (after 4.3). Files: `docs/modules/ROOT/pages/architecture/index.adoc:190` (the
  `Session` row names its parts and `SessionScope` as the one store point),
  `architecture/data-flows.adoc:336`, `:647`, `architecture/api.adoc:434` (the module that now
  holds the named symbol). Accept: `make check-docs` green (checker); no other page names a moved
  symbol under `session.py` (Grep).
- [x] 4.5 Close stage 4 (lead): as "Each stage ends", plus `make test-containers` once (RISK-3:
  the request reaches a real Fuseki unchanged), and `session.py` stays listed with its final
  ceiling (RISK-4).
- [x] 4.6 After merge (lead): hand design.md's [The seam for B5](design.md#the-seam-for-b5) to the
  B5 planner; tell the first consumer's owner the moved deep paths and this change id (D-12),
  through the owner, nothing sent without consent; open the follow-up issues of the open issues
  below, through the owner.
  Done in the close (2026-12-05): nothing sent. The seam message (a), the consumer note (b) and
  one draft per open issue (c1 to c12) are drafted in the close (`temp/b4-close-drafts.md`),
  filed by the coordinator on the owner's yes.

## Open issues

Todos for what this change leaves (R-0012); each names what is to be done and why. Each is
handed over: drafted in the close, filed by the coordinator on the owner's yes (P-0057). F4, F5
and F6 already have issues (#819, #820, #821) and a planned change, `split-the-themes`, so their
drafts are comments on those issues.

- [x] **F5 `split-tenancy`**: split `tenancy.py` (routing, lifecycle, restore; F-P7-019,
  F-P0-005) and replace `Tenancy`'s three invariant parameters by B1's `SessionInvariants`
  (F-P1A-020); breaking, so its own `feat!`. Why: out of B4 by DEC-1; `Tenancy` has 20 parameters.
  Handed over: comment c1 on #820 (`split-the-themes` stage 2).
- [x] **F4 `split-collaboration`**: one keyed rule registry for `AggregateValidators`,
  `DeleteValidators`, `WriteTransformers` (F-P1A-009, F-P7-020); one home for provenance and
  activity ids, one `urn:uuid:` constant (F-P1A-011, F-P1A-029). Why: out of B4 by DEC-1.
  Handed over: comment c2 on #819 (`split-the-themes` stage 4b).
- [x] **F6 `split-iris-schema-core-access`**: `iris.py` 785 lines (F-P0-005). Why: DEC-7 order.
  Handed over: comment c3 on #821 (`split-the-themes`).
- [x] **The public face**: separate the library's root names from the service kit's `api` names
  and stop `testkit/access.py:10`, `testkit/streams.py:20` importing `api` (F-P0-004, F-P1A-007).
  Why: no change owns it; the root `__init__.py` is exempt from the size guard.
  Handed over: draft issue c4.
- [x] **`served_root`**: after `class-hierarchy-parts` task 2.2 merges, rename the module function
  `specificity.served_root` (not public) to say it searches a family (F-P1A-010). Why: two
  functions, one name, two meanings; `Listings.served_root` is public and stays.
  Handed over: draft issue c5.
- [x] **The rest of F1**: split `mapper.py` (677, `UnitOfWork`) and `listing.py` (639). Why: DEC-7
  lists them with `session.py`; B4 takes the session only (DEC-1). Handed over: draft issue c6.
- [x] **The catalogue elsewhere**: let `Tenancy` and `open_schema_session` pass a `catalogue`
  (D-3). Why: no-go here (their signatures), but a consumer with an index-backed catalogue
  needs it through the kit. Handed over: draft issue c7.
- [x] **The three write paths**: B5 decides whether `Session.add_graph`, `replace_graph`, `remove`
  stay or are deprecated in favour of `transaction()` (DEC-7, F-P1A-023). Why: an API change, not
  a split. Handed over: draft issue c8, and the seam message (a) names it.
- [x] **Archived `catalogue-port` task 7.7**: note on its issue that this change delivers it.
  Done in the close: no issue exists for 7.7, so 7.7 is ticked in the archived `catalogue-port`
  tasks.md with that note; the comment, should the owner want one on an issue, is draft c11.
- [x] **The transaction's hold on the session**: `Transaction` reads about 40 private attributes
  of `Session` (`_scope`, `_rules`, `_reads`, `_loaded`, `_entries`, `_log`; epic review L3-W1).
  Have `Session.transaction()` hand it the scope, rules, parts and log, the session only as the
  object the guards and hook receive, and pin "no `session._x` in a part" in the scope test
  (L3-S4). Why: D-8's face test pins `Transaction(session, served, readable)`, so the change
  needs a constructor change outside this pure split; B5's seam (`CommitRequest.send`) needs
  none of those attributes. Handed over: draft issue c9.
- [x] **Tidy the session's parts**: the epic review's L4+L5 warnings W2 to W4 and suggestions
  (design.md "Epic review after stage 4, under the floor"): one ledger method for a write's
  bookkeeping, one home for the removed roots, one version-guard template, `scope.rows` and
  `v.registry_terms` everywhere, private helpers in `find_filters`. Why: DEC-4 froze the
  bodies during the split; each is a body change with its own tests. Handed over: draft issue c10.
- [x] **`check-map` and an in-flight change's ADDED scenarios** (handover "Open"): `make
  check-map` did not flag the two unmapped ADDED scenarios of this change (epic review L2-W1
  found them). Why: a scenario of a change in flight can go unproven unseen. It was meant for
  `scenario-map-from-markers` stage 2, which merged (#850) and is archived before this close, so
  it is handed over as draft issue c12.

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 2.1 · [x] 2.2 ∥ [x] 2.3 · [x] 2.4 · [x] 3.1
  · [x] 3.2 · [x] 3.3 · [x] 3.4 · [x] 4.1 · [x] 4.2 · [x] 4.3 · [x] 4.4 · [x] 4.5 · [x] 4.6

(2.2 and 2.3 in parallel: 2.3 edits only its new test files.)

## Verification

Each ADDED scenario of `specs/` maps to a test in `tests/audit/scenario-map.csv`; `make check-all`
green at each stage's end and `make test-containers` at stage 4's; the face test unchanged but for
DEC-8's keyword; `openspec validate split-the-session --strict` green.
