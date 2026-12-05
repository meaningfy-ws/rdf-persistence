> Derives from: EPIC `split-the-session` (proposal.md), backlog B4 of the toolkit critical review.
> Decisions DEC-1 to DEC-9 are the EPIC's ([proposal.md#key-decisions](proposal.md#key-decisions));
> D-1 to D-9 below are the PLAN's. Q-1 to Q-5 ([inputs/qa.md](inputs/qa.md)) are settled by
> the lead's choice of option (a), on the developer's instruction "go ahead, finish"
> (2026-12-04), overrulable. Clarity gate:
> [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Re-checked on `develop` at `78694b38b` ([inputs/recheck.md](inputs/recheck.md)):

- `rdf_persistence/persistence/services/session.py`, 2,235 lines, on the size guard's list at 2235
  (`tests/unit/tooling/test_module_size.py:40`). Module level `:134-612`: 44 constants (SPARQL
  templates and their parts), 20 functions (request builders, triples a graph stores, markers), `GuardContext`, `WriteGuard`.
  `Session` `:615-1397` (34 public members, 23 direct store calls in the file, one
  `SparqlCatalogue` built per access at `:666-669`). `Transaction` `:1400-2130` (46 methods).
  Module functions `:2133-2172`; `open_session` `:2174-2235`.
- 25 library files and 89 test files import from it or name it (`services.session`); only `Session` and `open_session` are root
  names. The collaboration services call five private `Transaction` methods; tests reach five
  private `Session` attributes, patch two methods and one module constant by name, and pin the
  logger name `rdf_persistence.persistence.services.session` (recheck, "Facts").
- `Transaction` reaches 17 private attributes of its `Session` (`session._store`, `_registry`,
  `_write_guards`, `_keys`, `_clock`, ...). `Cascade` (`cascade.py`, the first split) receives
  callables, not the session: the precedent this PLAN follows.
- `.importlinter` contracts count `TYPE_CHECKING` imports (no `exclude_type_checking_imports`).

## Goals / Non-Goals

**Goals:** `session.py` holds the face only; each concern in a module of at most 300 lines; one
object, `SessionScope`, through which every store call, listing and commit request passes (B5's
seam); the catalogue injectable; every existing test green with only imports or private set-up
changed, at every stage.

**Non-Goals:** the EPIC's no-gos; B5's check; `tenancy.py`, `mapper.py`, `listing.py` and the row's
other findings (DEC-1, todos in [tasks.md](tasks.md#open-issues)).

## Decisions

### D-1

**The module map** (DEC-2, DEC-3). All modules in `rdf_persistence/persistence/services/`. The
lines are the planner's estimate from the source ranges; the guard measures.

| Module (stage) | Holds (from `session.py`) | Est. lines |
|---|---|---|
| `stored_triples.py` (1) | `registry_triples` `:324`, `marker_triples` `:334`, `_tracking_triples` `:339`, `_skolemised` `:349`, `without_bookkeeping` `:362`, `payload_triples` `:367`, `_tracking_of` `:381`, `new_marker` `:393`, `commit_marker_triples` `:398` | 110 |
| `write_request.py` (1) | the write and confirm templates `:164-232` (`START` … `_HOLDS_TOKEN`, `ID_TAKEN`, `CONFIRM`), `_PRESENT`, `_MATCH_GUARD`, `READ_VERSIONS` `:304-311`; `_entries_block` `:389`, `request_text` `:407`, `_fill_marked` `:424`, `add_parts` `:454`, `_absent` `:475`, `_at_version` `:481`, `replace_parts` `:487`, `remove_parts` `:515`; `_NEVER_STORED`, `changed_text` `:2133-2140`; new `registry_entries(tenant, iri, graph, loaded_graphs)` (the body of `Session._entries` `:723`) | 260 |
| `guard_port.py` (2) | `Node` `:539`, `_unwired_absence_guard` `:544`, `GuardContext` `:557`, `WriteGuard` `:583` | 85 |
| `session_scope.py` (2) | `Clock`, `utc_now` `:320`, `OnCommit`, `SESSION_LOGGER`; `SessionScope` (D-2) with the bodies of `_graph` `:700`, `_ask` `:772`, `_asked` `:775`, `catalogue` `:666`; `CommitRules` (D-2, its `guards` typed `WriteGuard`, so it imports `guard_port`) | 160 |
| `find_filters.py` (3) | `_items`, `_filters`, `_filter`, `_text` `:2142-2171` (what `find`'s keywords become), as public names `items`, `filters`, `filter_of`, `text_of` | 45 |
| `aggregate_reads.py` (3) | `Stored`; `AggregateReads` (built with the scope, the rules and `listings`): `stored` (was `_stored` `:780`), `get_graph`, `page`, `referrer_rows`, `root_values`, `root_texts`, `not_aggregates`, `heads`, `graphs_with`, `matches`, `find`, `find_graphs`, `_walk_plan`, `named_file_keys`, `key_duplicates`; templates `READ_STORED`, `READ_GRAPH`, `READ_ROOT_VALUES`, `READ_ROOT_TEXTS`, `READ_NAMED_KEYS`, `READ_HEADS`, `READ_GRAPHS_WITH`, `MATCHES` | 260 |
| `outbox.py` (3) | `_mark_key` `:312`; `Outbox`: `activities` `:961`, `pending_activities`, `relayed_since`, `mark_relayed`, `mark_failed`, `_mark`, `activity_iri`, `is_recorded`; templates `READ_ACTIVITIES`, `READ_PENDING`, `READ_RELAYED_AT`, `READ_RELAYED`, `MARK_ACTIVITY`, `_OF_ENTITY` | 200 |
| `loaded_graphs.py` (3) | `LoadedGraphs` (built with the scope and the `AggregateReads`, whose `stored` `loaded_graphs` calls, `:1309`): `check(iri, loaded_graphs)` (was `_check_commit` `:734`), `registered(iri)` (was `_registered_loaded` `:757`), `load_graph`, `loaded_graph` (reads `READ_GRAPH` from `aggregate_reads`, `:1296`), `loaded_graphs`; templates `MARK_LOAD`, `OWNED_ELSEWHERE`, `READ_LOADED` | 130 |
| `commit_state.py` (4) | `Ledger`, a dataclass built as `Ledger(scope, rules, served=served, refusing=refusing, marker=new_marker(scope.clock()))`: it reads from the scope `graph(iri)` (claims and guards), `registry` (absence guards), `iris` and `tenant` (`placed_activity`), and from the rules `dependent_records` (`note_links`) and `refused_types`, `allowed_types` (`refuse_foreign`); it holds the collected state of `Transaction.__init__` `:1423-1457` (changes, roots, read_at, wrote, required, relied, collected, removed, read_cache, absences, key_claims, allowed, allowed_assignees, links, guards, operations, confirm, marker, served, activity_iri, ended) and `collect` `:1478`, `note_links` `:1499`, `removed_graphs` `:1506`, `require_open` `:1510`, `rely_on_absent` `:1524`, `absence_guards` `:1530`, `rely_on` `:1550`, `claim` `:1569`, `marker_iri` `:1578`, `holds` `:1582`, `require_present` `:1747`, `allow_state` `:1761`, `allow_assignees` `:1768`, `require_match` `:1775`, `placed_activity` (was `Transaction._placed_activity` `:1915`, read by both commit modules), `excluded` `:1972`; `refuse_foreign(rules, iri, triples)` (was `Session._refuse_foreign` `:708`) | 290 |
| `transaction.py` (4) | `Transaction`: `__init__`, `_rows`, `_end`, `_context`, `add_graph`, `replace_graph`, `_keep_pointer`, `remove`, `_remove_read`, `_collect_removal`, `commit`; one-line delegates to the `Ledger` for the five private methods other code calls (`_rely_on`, `_require_present`, `_require_match`, `_allow_state`, `_allow_assignees`) and a read-only property `_guards` (the ledger's guards, read by two tests, D-5) | 280 |
| `commit_refusals.py` (4) | `CommitRefusals` (built with the scope, the rules, the ledger, the cascade, the `AggregateReads` for `heads` and `referrer_rows`, and `readable`): `refuse_links_to_removed` `:1978`, `refuse_dependent_records_of_removed` `:1993`, `_refusing_among`, `_still_referenced`, `_claims_held`, `_versions_found`, `_refused`, `_reasons`, `_taken_activity` (calls `ledger.placed_activity`), `_refused_by_store`, `diagnose` `:2115` | 230 |
| `commit_request.py` (4) | `CommitRequest` (built with the scope, the rules, the ledger, the cascade, the refusals and the `Session`, which the hook receives): `send` (was `_send_and_confirm` `:1810`), `_spend_served`, `_confirmed`, `_overtaken_is_stored`, `_completed`, `_own_triples`, `_record`, `_publish` | 200 |
| `session.py` (face) | `Session` (constructor, 34 public members as delegates with their docstrings, `transaction`), `open_session` | about 650 |

Named fallbacks, decided now: if `transaction.py` measures over 300, the five delegates' docstrings
become one line each; if `commit_state.py` does, `refuse_foreign` and `note_links` move to a
module `commit_intake.py` between `commit_state` and `aggregate_reads`. Any other module over 300
stops its task, and the lead records the cut in `## Delivery decisions` before the merge.

### D-2

**The scope and the rules** (stage 2, DEC-6). Two frozen dataclasses in `session_scope.py`, built
once in `Session.__init__` from its arguments, unchanged in meaning:

- `SessionScope`: `store`, `database`, `tenant` (str), `principal`, `clock`, `iris`, `registry`,
  `provenance`, `may_read`, `catalogue`. Built by the classmethod `SessionScope.of(store, *,
  database, tenant_iri, principal, clock, iris, may_read, catalogue)`, which derives `registry`
  and `provenance` from `iris` and, when `catalogue` is `None`, builds `SparqlCatalogue(store,
  database, registry)` once (it holds no state, so once equals per access); so
  `SparqlCatalogue(` is called in `session_scope.py` only (D-9). Methods,
  each the body it replaces: `graph(iri) -> URIRef` (`_graph`), `query(text)`, `rows(text) ->
  list[ResultRow]` (the `isinstance(r, ResultRow)` filter repeated at `:767`, `:792`, `:1318`,
  `:1471`, `:2060`), `ask(template, **terms)`, `asked(text)`, `update(text)`,
  `put_graph(graph, data)`.
- `CommitRules`: `keys`, `guards`, `dependent_records`, `refused_types`, `allowed_types`,
  `record_activities`, `on_commit`, `removals`, `dependence`, `max_roots`.
- Neither is a LinkML model: both hold behaviour objects (a `Store`, callables, guards), as B1's
  `SessionInvariants` (`safe-defaults-and-green-nightly` D-2); P-0007 covers data.
- `Session` keeps no copy of a field: its properties read `self._scope` and `self._rules`;
  `listings` goes to `AggregateReads` only (stage 3; until then `Session._listings` stays).
- `SESSION_LOGGER = "rdf_persistence.persistence.services.session"`; every module of D-1 that logs
  uses `logging.getLogger(SESSION_LOGGER)` (DEC-4: no logger name changes).

### D-3

**The catalogue** (stage 2, DEC-8). `Catalogue` (`catalogue.py:58`) gains
`async def construct(self, plan: ListPlan) -> Graph`, documented as `SparqlCatalogue.construct`
(`sparql_catalogue.py:102`). `Session.__init__` and `open_session` gain the keyword
`catalogue: Catalogue | None = None`, last, documented "the reads of many aggregates; none: a
`SparqlCatalogue` over the session's store". `Session.catalogue` returns `Catalogue` (was
`SparqlCatalogue`). `Tenancy` and `open_schema_session` do not pass it (no-go; todo).

### D-4

**Moved deep paths** (DEC-5, Q-3 (a)). Every importer in `rdf_persistence/` and `tests/`
imports from the new module in the task that moves the name; `session.py` imports only what it
uses and re-exports nothing (no `__all__` entry for a moved name). The CHANGELOG *Changed* entry
lists, `rdf_persistence.persistence.services.session.<name>` → new module: `Transaction` →
`transaction`; `GuardContext`, `WriteGuard` → `guard_port`; `utc_now`, `Clock`, `OnCommit` →
`session_scope`; `Stored`, `READ_GRAPH`, `READ_HEADS` → `aggregate_reads`; `changed_text`,
`add_parts`, `replace_parts`, `remove_parts`, `request_text` → `write_request`;
`without_bookkeeping`, `payload_triples`, `registry_triples`, `new_marker` → `stored_triples`.
Private names a test imports move with their module: `_unwired_absence_guard` → `guard_port`;
`_filters` → `find_filters.filters` (public there, since `aggregate_reads` imports it).

### D-5

**Tests touched** (DEC-4). Allowed edits: import lines; the private accessor in the lines below
(set-up or the left side of an assertion, never its expected value or message); a `monkeypatch`
target; a module path or module list a structure test pins (the rows below). Nothing else.

| Test file | Today | After |
|---|---|---|
| `tests/unit/collaboration/test_collaboration_cascade.py` (7 lines) | `toy_session._store` | `toy_session._scope.store` |
| `tests/unit/collaboration/test_collaboration_workflow_adversarial.py:961` | `session._store.on(...)` | `session._scope.store.on(...)` |
| `tests/unit/collaboration/test_collaboration_workflow_adversarial.py:159` | `session._write_guards._models` | `session._rules.guards._models` |
| `tests/unit/collaboration/test_collaboration_discussion_adversarial.py:133`, `:745-748` | the `session` fixture uses the default clock; `now_ticks` sets `session._clock` | a new function-scoped fixture `ticking` (`{"t": None}`) that `session` takes, opening with `clock=lambda: ticking["t"] or utc_now()`; `now_ticks` sets `ticking["t"]` in place of `session._clock` (the scope is frozen); a test without `now_ticks` keeps `utc_now` |
| `tests/unit/persistence/test_session_transaction.py:630`, `tests/unit/collaboration/test_collaboration_nesting_cycles.py:92`, `:94` | `t._guards` | unchanged: `Transaction._guards` stays as a read-only property (D-1) |
| `tests/unit/collaboration/collaboration_data.py:92` | `session._ask(...)` | `session._scope.ask(...)` |
| `tests/unit/api/test_iri_policy_adversarial.py:118`, `:144` | `session._registered_loaded(iri)` | `session._loaded.registered(iri)` (stage 3) |
| `tests/perf/store/test_dependents_cost.py:20`, `:30`, `:98`, `:100` | `session_module` is `services.session`; reads `_MARKED`, patches `_DROP_DEPENDENT_RECORDS` | `session_module` imports `services.write_request` (one import line); the reads and patches unchanged |
| `tests/unit/migrations/test_term_models.py:241` (placeholder-dict scan, parametrised over modules), `:335-337` (`session.REPLACE`, `session.REMOVE`, `session._DROP_DEPENDENT_RECORDS`) | reads the templates through the `session` module; scans `session` | the three reads go through `write_request` (stage 1); the scan's module list gains each new module that holds templates (`write_request`, `stored_triples` in stage 1; `aggregate_reads`, `outbox`, `loaded_graphs` in stage 3) and keeps `session` |
| `tests/unit/testkit/test_model_guard.py:76` (`HAND_WRITTEN`; `:151` fails on a stale entry) | `persistence/services/session.py:GuardContext` | `persistence/services/guard_port.py:GuardContext`, plus `session_scope.py:SessionScope` and `session_scope.py:CommitRules` (stage 2) and `commit_state.py:Ledger`, a dataclass (stage 4): hand-written behaviour holders, not data (D-2) |
| `tests/unit/collaboration/test_private_transaction_pieces.py:15` | `DEFINED_IN = "persistence/services/session.py"` | `"persistence/services/transaction.py"` (stage 4, task 4.3): the private pieces' callers are pinned against their defining module |
| `tests/unit/tenancy/test_session_activity.py:275` | logger name | unchanged (D-2 keeps it) |
| `tests/unit/api/test_receive.py:362`, `test_collaboration_cascade.py:297` | patch `Session.is_recorded`, `Transaction._rely_on` | unchanged: both stay on their class, and `_context` binds `self._rely_on` (D-6) |

### D-6

**What stays where callers reach it.** `Transaction` keeps `_rely_on`, `_require_present`,
`_require_match`, `_allow_state`, `_allow_assignees` as one-line delegates to its `Ledger`, and
`_context()` builds `GuardContext(rely_on=self._rely_on, ...)` from the bound method (so a patch of
`Transaction._rely_on` still takes effect). `Session` keeps `is_recorded`, `transaction` and every
public member on the class (a patch of `Session.<member>` still takes effect for its callers).

### D-7

**The contracts** (`.importlinter`). Stage 1 adds a `layers` contract `session-parts` (not
exhaustive), and each stage adds its modules to it and to `session-and-provenance-without-mapper`'s
`source_modules`. Final order, top to bottom:

```
session
transaction
commit_request
commit_refusals
commit_state
loaded_graphs
aggregate_reads | outbox
find_filters
write_request
stored_triples
session_scope
guard_port
```

`ignore_imports` names exactly four edges, each a type hint of the face under `if TYPE_CHECKING:`
(the contracts count them; `test_session_scope.py` checks each sits under `TYPE_CHECKING`, D-9):
`guard_port -> session` (`WriteGuard.prepare(session: Session, ...)`), `session_scope -> session`
(`OnCommit`), `transaction -> session` (the session handed to the guards), `commit_request ->
session` (the session handed to the hook). A real edge the order forbids is fixed by moving the
symbol down, never by reordering the contract or a fifth ignore.

Two existing guards follow the parts. `collaboration-layers` (`.importlinter:269-281`): stage 4
replaces its one `session` row by the rows above, between `access` and `referrers`.
`tests/unit/package/test_lazy_exports.py` `HEAVY` (`:24`): each stage adds its new modules, so
`import rdf_persistence` still loads none of them.

### D-8

**The face test** (stage 1, task 1.1, before any move).
`tests/unit/persistence/test_session_face.py` holds, as literals, for every public member of
`Session` and `Transaction` and for `open_session`: its name, its kind (property, method, async
method, async context manager), and for a callable its parameters as `(name, kind, default)`,
where a callable default (`clock=utc_now`) is compared by its `__qualname__` and any other by its
`repr`. Annotations are not compared: a moved type changes its module path in a signature's text, not
the face. Taken on `develop` at stage 1's start. Green before the move, green after every stage;
stage 2 changes it once, by DEC-8's `catalogue` parameter on `Session.__init__` and
`open_session` only.

### D-9

**The scope test** (stage 2, DEC-6). `tests/unit/package/test_session_scope.py` parses the modules
of the `session-parts` contract but `session_scope.py`, its list read from `.importlinter` (the
contract's `layers`, split on `|`), never written by hand, with `ast`, and fails, naming the module
and line, on: an attribute call of any method of the `Store` port (`store.py:24-67`: `query`,
`update`, `put_graph`, `export_quads`, `import_quads`, `create_dataset`, `drop_dataset`,
`list_datasets`, the list read from the `Store` class) whose receiver is not the name `scope` or an attribute
named `_scope` (`self._scope`, `session._scope` while `Transaction` still sits in `session.py`);
any call of `SparqlCatalogue(`; an import of `rdf_persistence.persistence.services.session` that
is not inside an `if TYPE_CHECKING:` block. A planted fixture module shows each case red.
`cascade.py` is not in the contract: it receives callables (`query=scope.rows`, `asked=scope.asked`).
The test also fails if the contract lists no module, so an emptied contract cannot pass it. It is
the check that holds the four ignored `TYPE_CHECKING` edges of D-7, which
`make check-architecture` cannot see as violations.

## Algorithm / approach

Each task moves one group of D-1 by symbol (Serena `find_symbol`, then the body as it is), fixes
imports, runs the edited test files and `make lint`, then the task gate.

**Worked example, a delegate** (stage 3). Before, `session.py:1001-1023` holds the body of
`pending_activities`. After, `outbox.py`:

```python
class Outbox:
    """The relay's reads and marks in the provenance graph of one session's tenant."""
    def __init__(self, scope: SessionScope) -> None:
        self._scope = scope
    async def pending_activities(self) -> list[tuple[str, Graph]]:
        """See ``Session.pending_activities``."""
        text = fill(READ_PENDING, provenance=term(self._scope.provenance), ...)  # body unchanged
        ...
```

and `Session.pending_activities` keeps its signature and full docstring, with the body
`return await self._outbox.pending_activities()`. `tests/unit/events/test_relay.py` is untouched
and green.

**Worked example, a commit after stage 4.** `async with session.transaction() as t: await
t.add_graph(iri, triples)` → `Transaction.add_graph` (intake, guards through `GuardContext`, the
`Ledger` collects) → leaving the block calls `Transaction.commit` → `CommitRequest(scope, rules,
ledger, cascade, refusals, session).send()` (the served command is the ledger's; `readable` the
refusals') → cascade, `CommitRefusals` before send →
`scope.update(request_text(...))` → `scope.ask(CONFIRM, ...)` → on failure
`CommitRefusals.diagnose()` raises the same `Conflict` with the same message as today.

**Worked example, the catalogue.** `open_session(store, ..., catalogue=FakeCatalogue())`;
`session.find(Book, label="Dune")` calls `FakeCatalogue.walk(plan)`; `session.page(plan)` calls
`FakeCatalogue.construct(plan)`. Without `catalogue`, both reach a `SparqlCatalogue` over `store`.

<a id="the-seam-for-b5"></a>
## The seam for B5

What the lead hands the B5 planner (DEC-6). B4 adds no check here; B5 decides what each point
checks and whether a path is a system read (F-P1A-003).

- **The class:** `SessionScope`, `rdf_persistence/persistence/services/session_scope.py` (D-2).
  One per `Session`, built in `Session.__init__`, shared by every part; the only code of the
  session that calls the `Store` or builds the catalogue (held by `test_session_scope.py`, D-9).
  Code outside the session calls the store too and does not pass the scope: `Tenancy`
  (`tenancy.py:414`, `:739`), the migrations (`migrations.py:523`, `:543`;
  `migration_runner.py:300`), `access.py:155`, the IRI policy guard
  (`tenancy/services/iri_policy_guard.py:78`, `:106`), the tenant sweep
  (`tenancy/services/tenant_sweep.py:114`, `:115`, `:147`); B5 names those paths itself. The principal is
  `scope.principal`; the read predicate the caller gave is `scope.may_read`.
- **Where it is called, and what it receives:**

| Point | Called by | Receives |
|---|---|---|
| `scope.graph(iri)` | every read or change naming one aggregate: `AggregateReads.get_graph`, `root_values`, `root_texts`, `matches`; `LoadedGraphs.load_graph`, `loaded_graph`, `loaded_graphs`; `Ledger.claim`, `rely_on`, `require_present`, `require_match` (so every add, replace and remove) | the aggregate IRI; raises `InvalidIri` today for an IRI the policy does not mint |
| `scope.catalogue` | every listing: `AggregateReads.page`, `find`, `find_graphs`; the router and kit through `Session.catalogue` (`router.py:386`, `catalogue_routes.py:98`, `kit.py:771`) | a `ListPlan` (its `hidden` set is the pre-paging filter's slot) or a `LookupPlan`; B5 can wrap the port (D-3) |
| `CommitRequest.send`, the line before `scope.update(request_text(...))` | every commit: `Transaction.commit`, so `Session.add_graph`, `replace_graph`, `remove` and `UnitOfWork.commit` (DEC-7) | the `Ledger` after the cascade expansion and the refusals before send (`send` runs them in the order `_send_and_confirm` had, `commit_request.py` `CommitRequest.send`): `changes` (root IRI, class IRI, versions), `collected` (triples per root), `removed_graphs()`, `served`; the principal from the scope |
| `scope.query`, `scope.rows`, `scope.ask`, `scope.update`, `scope.put_graph` | the rest: `referrer_rows`, `heads`, `graphs_with`, `named_file_keys`, `key_duplicates`, the outbox's reads and marks, the loaded-graph marker | SPARQL text only: B5 names these paths (system or checked) |

- **`UnitOfWork`** (`mapper.py:457`) reads through `Session.get_graph` and commits through
  `Session.transaction`, so it meets the first and third points; B5 needs no hook in `mapper.py`.
- **What B5 must not need:** a private attribute of `Session` or `Transaction`.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Rewrite a method body while moving it | Move it as it is; a todo for the improvement | DEC-4: a diff reviewers can read as a move |
| Hand a part the whole `Session` | Hand it the scope, the rules and the parts it calls | The precedent of `Cascade`; B5's one place (DEC-6) |
| Re-export a moved name from `session.py` | Change the importer | DEC-5, D-26 |
| Change an assertion to make a test pass | Find the behaviour the move changed and restore it | DEC-4: the suite is the proof |
| Rename a logger, span or message | Keep `SESSION_LOGGER` and the span names | No-go; a pinned test and operators' filters |
| Reorder `session-parts` or add a fourth ignore to pass the contract | Move the symbol down a layer | D-7 |
| Make `SessionScope` a LinkML model | A frozen dataclass | It holds a `Store` and callables (D-2) |
| Raise `session.py`'s ceiling | Lower it to the measured size each stage | `module-size-and-layers` DEC-3 ratchet |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A moved method changes behaviour | the unchanged suite: `make check-all` at the stage end; the edited test files per task | restore the moved body; the stage does not merge red |
| A public signature drifts | `test_session_face.py` (D-8) | fails naming the member; restore it |
| A root name moves or changes object | `test_public_surface.py`, `test_public_api.py` | fails; `Session`, `open_session` stay defined in `session.py` |
| A part calls the store directly | `test_session_scope.py` (D-9) | fails naming module and line; route it through the scope |
| A part imports the face at run time | `make check-architecture` (`session-parts`); for the four ignored type-hint edges, `test_session_scope.py` (D-9) | fails naming both modules; move the symbol down |
| An import cycle at load time | the first test importing the package | move the shared name down (D-7 order) |
| The logger name changes | `test_session_activity.py:275` | `SESSION_LOGGER` in every logging part |
| A patch by name stops taking effect | `test_receive.py:362`, `test_collaboration_cascade.py:297` | D-6: members stay on their class; `_context` binds `self._rely_on` |
| The perf test patches a constant that moved | `tests/perf/store/test_dependents_cost.py` (perf lane) | its target becomes `write_request` (D-5) |
| A module-level template composed at import time reads a moved constant | import error or the request text tests | compose in the module that holds every part (`write_request.py`) |
| A new module over 300 lines | `test_module_size.py` g4 | not merged; the lead splits a named group (D-1) |
| `session.py`'s ceiling left at the old size | review of the stage diff | lowered to the measured size in the stage's last task |
| An importer still names a moved deep path | `make lint` (ruff F401 or an ImportError at collection) | import from the new module |
| A consumer imports a moved deep path | not detectable here | the CHANGELOG list (D-4); RISK-1 |
| Docs name `session.py` for a moved symbol | `make check-docs` does not check prose paths; the checker reads the four pages | the page names the new module (task 4.4) |
| A parallel change edits `session.py` between stages | the stage's rebase conflicts | re-apply the move by symbol on the new `develop` (RISK-2) |
| A guard or hook gets a different object | collaboration and tenancy tests (`WriteGuard.prepare(session, ...)`, `on_commit(activity, session)`) | the `Session` itself is passed, as today (D-7's `transaction -> session` edge) |

## Risks / Trade-offs

Asked: what outside this work could change, who is hurt and how badly, what we do, what we accept
(R-0002).

- **RISK-1** The first consumer imports a moved name by deep path (`Transaction`, `WriteGuard`,
  `utc_now`, ...). Likelihood medium (its imports are unverified, the review's Q-25); impact low
  to medium: an `ImportError` at upgrade, fixed by one import line. Mitigation: the CHANGELOG list
  (D-4), the consumer trace (task 4.6). Accepted with Q-3 (a).
- **RISK-2** A change merged between stages edits `session.py` or its importers (B2's docstring at
  `:1794`, a fix). Likelihood high over four stages; impact a rebase per stage. Mitigation: each
  stage branches from `develop`, re-reads the line numbers and moves by symbol; stages are short.
- **RISK-3** A move changes behaviour the suite does not cover. Likelihood low (830 persistence ids,
  collaboration and tenancy suites, pure moves); impact high (a silent change in commits).
  Mitigation: DEC-4; review of each stage as a move (no body changed but the named delegates);
  the face test.
- **RISK-4** `session.py` stays at about 650 lines on the ceiling list (Q-2 (a)). Accepted: the
  face carries the documented API; the 300 rule holds for every new module.
- **RISK-5** B5's answers need a point the seam lacks (for example the cascade's discovered parts
  before expansion). Likelihood low; impact one more B5 task in `commit_request.py`. Mitigation:
  the seam is a module boundary B5 may extend; accepted.
- **RISK-6** `module-size-and-layers` stage 3 is not merged when B4 starts. Impact: every task's
  imports of `LogContext` and `telemetry` conflict. Mitigation: task 0.2 checks it; B4 waits.
- **RISK-8** A test pins a module path or a module list (`test_term_models.py`,
  `test_model_guard.py`, `test_private_transaction_pieces.py` were found; others may be added by
  then). Likelihood medium; impact a stage red on a structure test, not on behaviour. Mitigation:
  task 0.2 greps `tests/` for `session.py` and `services.session` (text, not imports) and adds each
  hit to D-5 before the stage's brief.
- **RISK-7** B3 moves or renames test files under `tests/unit/persistence`. Impact: D-5's paths
  drift. Mitigation: task 0.2 re-reads them on its `develop`.

## Delivery decisions

- **DD-1 (stage 1, lead):** task 1.1 was briefed before `make reindex`, which waited for the
  machine's one reindex slot. 1.1 adds a test and moves no symbol, so it needs no impact run; the
  index and the impact on the stage-1 symbols come before the 1.2 brief.
- **DD-2 (stage 1, task 1.1):** D-8 compares a non-callable default by its `repr`. A default whose
  `repr` carries an address (`iris=Iris()`) is recorded by its type, `<Iris instance>`, since the
  address changes per run. The face also records `Session.transaction` and `open_session` as
  async context managers, and `find_graphs` as an async generator with positional-only parameters,
  as they stand on `develop`.
- **DD-3 (stage 1, lead):** the worktree's `.venv` was built by a builder's first `uv run`,
  without the extras, so `make check-quality` failed on missing imports. The lead ran
  `make install` (`uv sync --all-extras`) in the worktree. Each later stage's worktree gets
  `make install` at its start.
- **DD-4 (stage 1, task 1.2):** a moved name imported next to one that stays splits one import
  line into two. `assignments.py` and `write_guards.py` sat at their ceilings, so their ceilings in
  `test_module_size.py` rise by one each (325, 469); shortening them elsewhere would change code a
  pure move must not touch (DEC-4). `ruff.toml` gives `write_request.py` the `PLR0913` ignore
  `session.py` has, since `add_parts`, `replace_parts`, `remove_parts` moved with their parameters.
- **DD-5 (stage 1, task 1.2):** `session.py` imports private names (`_skolemised`, `_tracking_of`,
  `_MARKED`, `_absent`, ...) from the two new modules, because the code left in it uses them. They
  stay private: they are the session's parts, not a public surface. The three labels of
  `test_term_models.py`'s template reads name `write_request` (lead-fixed).
- **DD-6 (stage 1, lead):** `tests/unit/layout_table.py` (`LAYOUT`, read by
  `test_theme_layout.py`) lists every module of `persistence/services` by its bare name, so
  RISK-8's grep for `session.py` and `services.session` missed it; `make check-all` found it. Each
  stage adds its new modules to the `created` names of the `persistence`/`services` row (lead-fixed
  in stage 1; a D-5 row for stages 2 to 4).

- **DD-7 (stage 2, lead):** the machine's one reindex slot was taken when stage 2 started, so the
  impact run for task 2.1 used the `enforcement-1` worktree's index (`457fc5e37`, `develop` one
  merge before stage 1's `cfe2956e8`). Stage 1 moved none of 2.1's symbols nor their importers'
  lines, so that index holds for them. `GuardContext`, `WriteGuard`: HIGH (26 direct, 66 in all),
  accepted under Q-5 (a). `utc_now`, `Clock`, `OnCommit`: UNKNOWN (no resolved edge); a text
  search found 17 importing files, all in task 2.1's list. The outside reads of D-2's fields are
  D-5's rows exactly. This worktree is re-indexed when the slot comes, before 2.2 and 2.3 are
  briefed and before `detect_changes`.
- **DD-8 (stage 2, task 2.1):** D-5 lacked two private store reads whose variable is not named
  `session`: `guarded._store` and `refusing._store` in `test_collaboration_cascade.py` (beyond its
  row) and `test_collaboration_collections_adversarial.py` (about 30 lines, no row). Each became
  `._scope.store`, the accessor only (a D-5 kind of edit); they are D-5 rows from now on.
  `ruff.toml` gives `guard_port.py` (`WriteGuard.prepare`, 7 arguments) and `session_scope.py`
  (`SessionScope.of`, 8) the `PLR0913` ignore `session.py` has (as DD-4). `write_guards.py`'s
  ceiling rises 469 → 470 (DD-4). Bodies that changed beyond field reads, as D-2 names them: the
  five `isinstance(r, ResultRow)` filters became `scope.rows`; `Session._graph`, `_ask`, `_asked`
  moved into the scope and their callers bind `session._scope.graph` / `.asked`.
- **DD-9 (stage 2, lead; changes D-2's last bullet):** `tests/unit/package/test_log_calls.py`
  admits only `log = logging.getLogger(__name__)` at module level, so D-2's `SESSION_LOGGER`
  (`getLogger(<constant>)` in each part) fails it. `session.py` keeps `getLogger(__name__)` (the
  same name, DEC-4 holds) and `SESSION_LOGGER` is dropped (no part logs yet). From stage 3, a part
  that logs takes the face's `log` injected as `log: logging.Logger` and calls `self._log.<level>`,
  and `test_log_calls.py` is extended to hold those calls to the style: the form `split-the-themes`
  and B6 use, so the three changes share one (coordinator `rdf-persistence-6c`, 2026-12-05). Also
  `CommitRules` joins `ALLOWED` in `test_removed_keywords_adversarial.py` (the entry names the
  class): its field `max_roots` holds the value the session reads from `LimitSettings`, not a
  settings keyword.
- **DD-10 (stage 4, lead; settles DD-5 and the stage-1 and stage-3 L3 suggestions):** after stage
  4 no module among `session.py` and the modules of `session-parts` imports a private name from
  another of them. A private name the moved code imports from another part becomes public in its
  defining module, where it stays (D-1's map holds); every user, and each test that reads or
  patches it (a D-5 kind of edit), follows. A name used only inside its own module stays private.
  The renamed names were never public (no `__all__`, no root export), so the CHANGELOG does not
  list them.
- **DD-11 (stage 4, lead):** impact on `develop` `b2872508d`'s index: `Transaction` HIGH (24
  direct, 77 in all), `Transaction.commit` HIGH (flows `comment`, `transition`,
  `delete_cascade`), both accepted under Q-5 (a). The five private methods of D-6 resolve no
  caller (UNKNOWN); a text search finds exactly the callers `test_private_transaction_pieces.py`
  pins, plus tests. The `Ledger`'s source members have no user outside `session.py`.
- **DD-12 (stage 4, tasks 4.1 and 4.2):** `Ledger.placed_activity()` takes no argument: the
  ledger holds the scope, whose `iris` and `tenant` it reads (TC-4.1g's `(iris, tenant)` named the
  inputs, not a signature). `CommitRequest` takes one input D-1 did not list, `remove_read`, the
  `Transaction._remove_read` the cascade calls for each part it finds: a callable, as `Cascade`
  receives (anti-pattern "hand a part the whole `Session`"). `CommitRequest._publish` carries
  `# noqa: BLE001`: ruff recognises a logger by name and cannot see that the injected
  `self._log` (DD-9) is one; ruff's `logger-objects` names module-level objects only, so it
  cannot cover an attribute.
- **DD-13 (stage 4, task 4.3; the cut D-1 asks the lead to record):** `transaction.py` measured
  346 lines after the move and 323 after D-1's named fallback (one-line delegate docstrings).
  Three more cuts, each by responsibility: the class docstring's two limits of the diagnosis
  (PD-4) move to `CommitRefusals.diagnose`, whose behaviour they describe; the ledger's set-up
  (`refusing` from `removals`, the marker from the clock) becomes `Ledger.of(scope, rules,
  served)` in `commit_state.py`; `commit` binds the scope and the rules once, so its two
  constructor calls take one argument line each. D-1's estimate of 280 was low.
- **DD-14 (stage 4, task 4.3):** D-7 replaced `collaboration-layers`' one `session` row by the
  `session-parts` rows, so that contract now sees the same four `TYPE_CHECKING` edges to
  `session` and ignores them too: four ignores in each contract, the same four edges, still
  held under `TYPE_CHECKING` by `test_session_scope.py`. `Session` keeps the module `log` as
  `_log`, which `Transaction` hands to `CommitRequest` (DD-9), since `transaction` imports
  `session` for type hints only. `api/services/aggregates.py`'s ceiling rises 471 → 472 for a
  split import line (DD-4).

**Stage 1 review, under the floor** (no Critical; `L1+L2: critical=0 warning=1 suggestion=3`,
`L3+L4+L5: critical=0 warning=0 suggestion=3`; none fixed in this stage):

- L2 W: `architecture/api.adoc:436-437` names `replace_parts`, `request_text`, `payload_triples`
  under `session.py`; task 4.4 fixes it.
- L1 S: `face_of` reads `vars(cls)`; a member moved to a base class would read as missing (false
  red). No stage plans a base class.
- L2 S: `test_session_records_34_public_members` partly repeats the face test (P-0048); kept as
  the accept line's check.
- L2 S: the `session-parts` pin does not pin `exhaustive = false`.
- L3 S: the private names `session.py` imports from the parts (DD-5) must not stay private
  cross-module imports in the final map; stage 4's brief names them.
- L3 S: `write_request.registry_entries` has no docstring.
- L4 S: the CHANGELOG lists D-4's names; `commit_marker_triples`, `START`, `RELEASE`, `REPLACE`,
  `REMOVE` also left `session` (never public: no `__all__`, no importer outside the tests edited);
  stage 4's close lists them with the rest of the moved constants.

**Stage 2 review, under the floor** (no Critical; `L2+L3: critical=0 warning=1 suggestion=4`;
L2-S1 lead-fixed, the rest not fixed in this stage):

- L2 W: `architecture/api.adoc:507` says `Session.page` calls `SparqlCatalogue.construct` (now
  `Catalogue.construct`, a `SparqlCatalogue` by default), and `:266` does not name the `catalogue`
  keyword; task 4.4 fixes both, with the stage-1 lines of the same page.
- L2 S (lead-fixed): the CHANGELOG names `Session.catalogue`'s new type `Catalogue`.
- L2 S: task 2.3 plants its cases as strings into the test, not a fixture module under
  `tests/unit/package/` (nothing for lint, types or pytest to scan; the same proof). Its planted
  table repeats one equivalence class (three direct store calls; two `_scope` receivers); kept,
  each names a D-9 receiver shape.
- L3 S: the scope test flags any `.query`, `.update`, `.put_graph` call whose receiver is not
  `scope`/`_scope`, so a `set.update` moved in stage 3 or 4 would fail it falsely. If it does, the
  builder narrows the receiver check (store-like names), never loosens it; the stage-3 briefs say so.
- L3 S: `write_guards.py`'s ceiling 469 → 470 (DD-8); kept, as DD-4.

**Stage 3 review, under the floor** (no Critical; `L2+L3: critical=0 warning=2 suggestion=5`;
L2-W1 lead-fixed, the rest not fixed in this stage; checker 28 items, 0 unmet):

- L2 W (lead-fixed): `reference/rules-and-checks.adoc:121` named `Session._check_commit`; now
  `LoadedGraphs.check`.
- L2 W: the reviewer read `check-all` before its test lanes ended; the lead read the full result
  (PR body).
- L2 S: `router.py` 1173 → 1174 and `api/services/aggregates.py` 470 → 471 for a split import;
  kept, as DD-4.
- L2 S: `test_outbox_unit.py` proves only TC-3.2a (an empty tenant reads `[]`); that the outbox
  reaches the store only through the scope is the scope test's proof (D-9). Kept, as specified.
- L2 S: `Transaction` calls `session._reads.heads`, `.root_values`, `.referrer_rows`, `.stored` and
  `session._loaded.check`, `.registered`, as tasks 3.1 and 3.3 say, so a patch of `Session.heads`
  (or `root_values`, `referrer_rows`) no longer reaches the transaction's reads. No test or code
  patches them; D-6 holds for the members its table names (`Session.is_recorded`). Kept.
- L3 S: `aggregate_reads.py` imports the private `_tracking_of` from `stored_triples`; it joins the
  private cross-module imports of DD-5 that stage 4 (4.1 to 4.3) makes public or removes.
- L3 S: `Session.find_graphs` wraps `AggregateReads.find_graphs` in one more async generator; an
  early `aclose()` reaches the inner ones through the event loop's generator hooks. No test
  depends on it; kept.
- Checker: `find_filters.filter_of` has no docstring; stage 4's close adds it with
  `registry_entries`'.

**Epic review after stage 4, under the floor** (the full set, P-0005: `L1: critical=0
warning=0 suggestion=0`, `L2: critical=0 warning=3 suggestion=3`, `L3: critical=0 warning=1
suggestion=3`, `L4+L5: critical=0 warning=5 suggestion=6`; checker stage 4 pass, 0 findings).
Lead-fixed: L2-W1 (two face scenarios mapped), L2-W3 (tasks ticked), L2-S4 (the seam cites
`CommitRequest.send`), L45-W5 (19 moved constants added to the CHANGELOG), L45-S10 in part (the
stale "``session`` imports this module" docstrings and the `_graph` comment). The rest, not fixed
here (a pure split, DEC-4):

- L2 W: `make test-containers` timed out once in `test_activity_cost.py` under load (load average
  ~9.8); the file alone passed in 61 s. Recorded in the PR body, not a defect.
- L2 S: no direct test of the four one-line delegates' forwarding; the transaction suites and
  `test_private_transaction_pieces.py` cover them.
- L3 W, L45 W1: `Transaction` reads six private attributes of `Session` 41 times; a todo in
  tasks.md ("The transaction's hold on the session"), since D-8 pins its constructor.
- L3 S: `Transaction` builds its `Ledger`, `Cascade`, refusals and request itself (inject them
  through the same todo); `Session._entries` exists only for it; the scope test does not pin
  `session._x` reads in a part (the same todo).
- L45 W2: `Transaction` and `CommitRequest` change the ledger's fields after `collect`
  (`collected`, `read_cache`, `key_claims`, `ended`, `removed`, `guards`); a
  `Ledger.collect_write` and `Ledger.end` would keep it in one place.
- L45 W3: `Ledger.removed` equals `set(removed_graphs().values())`, recomputed seven times in the
  commit parts.
- L45 W4: `HOLDS_TOKEN` duplicates `_AT_VERSION` (`$new`/`$old`), so `Ledger.holds` equals
  `at_version`.
- L45 S6 to S9, S11: seven `isinstance(r, ResultRow)` filters remain in `aggregate_reads.py` and
  `outbox.py` beside `scope.rows`; repeated row grouping and relay and registry keywords
  (`v.registry_terms` exists); `commit_refusals` spells out `changed_text(root, None)`;
  `find_filters`' public `items`, `filter_of`, `text_of` are used only in their module; the two
  stage-4 unit tests copy one 22-line scope set-up. A later change: they rewrite bodies DEC-4
  froze.
- L45 note: `CommitRequest.send` and `Transaction.replace_graph` are 60 lines each (moved as
  they were).

These go to one follow-up, "tidy the session's parts", listed in tasks.md's open issues.

## Open Questions

None open. Q-1 to Q-5 are settled as option (a) by the lead on the developer's instruction "go
ahead, finish" (2026-12-04) ([inputs/qa.md](inputs/qa.md)). If the developer overrules one: Q-1 (b) adds a stage 5 (`tenancy.py`); Q-2 (b) replaces
D-1 to D-6 by mixins (re-plan); Q-3 (b) adds a `__getattr__` with a `DeprecationWarning` to
`session.py` and a removal todo; Q-4 (b) adds an allow-all port to D-2 and a task to stage 2;
Q-5 (b) adds an owner check-point to task 0.2 of each stage.
