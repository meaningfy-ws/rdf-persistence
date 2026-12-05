<!-- Parents: backlog EPIC B4 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 3, approved by the owner 2026-12-04);
     module-size-and-layers DEC-7 (follow-up F1, the persistence split); capabilities
     rp-package-boundaries, rp-aggregate-store. Seeds: inputs/seed.md, inputs/recheck.md,
     inputs/qa.md. -->

# EPIC: Split the session

**Golden-thread parents:** backlog EPIC **B4** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 3), answering F-P0-001 (with F-P1A-001, F-P2-013, F-P7-015), F-P3-003 and F-P1A-023;
`module-size-and-layers` DEC-7 (its follow-up F1, the persistence split, for `session.py`);
capabilities `rp-package-boundaries`, `rp-aggregate-store`.

**Need served (D-12):** no consumer asks for it. B5 needs one place below every surface for its
access check; the first consumer keeps its root imports unchanged and, where it imports a moved
name by deep path, changes one import line (DEC-5).

**The answers:** Q-1 to Q-5 of [inputs/qa.md](inputs/qa.md) are settled by the lead's choice of
the recommended option (a), on the developer's instruction "go ahead, finish" (2026-12-04);
the developer may overrule any of them.

## Appetite

**LARGE.** One module of 2,235 lines becomes thirteen, in four stages, one PR each; its 114
importing files and 830 persistence test ids move with it. Boundaries move inside the persistence
theme; no behaviour, stored triple, public name or test assertion changes.

## Why

`session.py` is the hotspot on every axis: the largest module (1.9 times the next), the most
complex (summed CC 334 over 119 functions) and the most churned (104 commits). It holds six
concerns in two classes: reads, the write request and its guards, the relay outbox, loaded graphs,
file keys and the key report. It was split once, for the cascade only, and has grown back. B5
must put one access check below every surface, and today there is no one place to put it: the
session's 23 store calls are spread over both classes. The size guard now stops it growing; this
change makes it smaller and gives B5 its place.

## Solution outline

1. **The request text** (stage 1). The SPARQL templates and the pure functions that build a
   commit's request (`add_parts`, `replace_parts`, `remove_parts`, `request_text`) and the triples
   a graph stores (`payload_triples`, `without_bookkeeping`, the markers) move to two modules.
   A test pins `Session`'s and `Transaction`'s public face first.
2. **The scope** (stage 2). What every part shares (the store, the database, the tenant, the
   principal, the clock, the IRI policy, the registry and provenance graphs) becomes one object,
   `SessionScope`, which is the only code that calls the store and that builds the catalogue. The
   catalogue can be injected (F-P3-003). This is B5's seam.
3. **The session's parts** (stage 3). Reads of aggregates, the relay outbox and the loaded graphs
   become three classes; `Session` delegates to them.
4. **The transaction** (stage 4). `Transaction` leaves `session.py` with what it collects (a
   ledger), how its request is sent and confirmed, and why a commit is refused.
5. **Proof** at every stage: every existing test passes with only its imports, patch targets or
   private accessors changed; the face test and the root names are unchanged; `make check-all` green.

The design, the module map and the seam for B5: [`design.md`](design.md). The tasks:
[`tasks.md`](tasks.md).

## Key decisions

- **DEC-1 The session only** (Q-1 (a)). B4 splits `session.py` and answers F-P3-003 and
  F-P1A-023; the row's other findings go to the follow-ups of `module-size-and-layers` DEC-7, each a
  todo in [tasks.md](tasks.md#open-issues). Rejected: adding `tenancy.py` (VERY LARGE, and a
  breaking `Tenancy` signature against B1's LD-1); the whole row (HUGE).
- **DEC-2 Composition behind the same face** (Q-2 (a)). Each concern is a class that
  receives only what it needs; `Session` keeps its 34 public members as delegates under their
  docstrings; `session.py` stays on the size guard's list at its new size (about 650). Rejected:
  mixins (coupling unchanged, no one place for B5); a thin face (the reference loses its detail).
- **DEC-3 One stage per seam, four stages, in this order**: request text, scope, session parts,
  transaction. Each stage is one PR into `develop`, green on its own. Rejected: one big PR (no
  review could follow 2,235 moved lines); the transaction first (it reads the parts stage 3 makes).
- **DEC-4 Pure moves.** Code moves with its docstrings and decision citations; no logic, query
  text, exception, message, span or logger name changes. A test may change only its imports, a
  `monkeypatch` target, the private accessor it reaches on a session, and a module path or
  module list a structure test pins (design D-5), never an expected value or message. One
  deliberate difference: the default catalogue is built once per session, not per access, so
  `session.catalogue` read twice is the same object (`SparqlCatalogue` holds no state; D-2,
  TC-2.2c). Rejected:
  fixing what the move reveals in the same PR (each finding becomes a todo).
- **DEC-5 No shim for moved deep paths** (Q-3 (a)). Importers in this repository move
  with the name; the CHANGELOG's *Changed* entry lists every old and new path. Root names do not
  move. Rejected: re-exports with a deprecation (against `rp-package-boundaries` D-26).
- **DEC-6 B4 builds the seam, not the check** (Q-4 (a)). `SessionScope` is the one
  object every store call, every listing and every commit request passes, and a test holds it.
  Rejected: an allow-all access port now (it would fix B5's signature before B5's questions).
- **DEC-7 The three write paths stay** (F-P1A-023). `Session.add_graph`, `replace_graph` and
  `remove` remain shorthands for a transaction of one change, and `UnitOfWork` commits through
  `Session.transaction`: all three reach the store through `Transaction` and so through the
  seam. Rejected: deprecating the shorthands (an API change, not a split; B5 may propose it).
- **DEC-8 The catalogue is injected** (F-P3-003). `Session` and `open_session` take an optional
  `catalogue: Catalogue`; without one, a `SparqlCatalogue` over the session's store, as today. The
  `Catalogue` port gains `construct`, which `Session.page` calls. Rejected: injection on `Session`
  only (`open_session` is how sessions are opened); leaving `page` on the concrete class.
- **DEC-9 GitNexus HIGH and CRITICAL impacts on moved symbols are pre-approved** (Q-5 (a)),
  on condition that no expected value of a test changes and `make check-all` is green.

## Rabbit-holes

- **Improving what moves.** The move reveals duplicated helpers, long methods and odd names; each
  becomes a todo, never an edit in the move (DEC-4).
- **Tenancy's 20 parameters.** Nine are session options; a bundle is the fix, and it breaks
  `Tenancy`'s signature. It belongs to follow-up F5 (DEC-1).
- **Designing B5's check.** The seam's section in design.md names where it lands and what it
  receives; what it decides is B5's (DEC-6).
- **Parallel edits of `session.py`.** B2 edits one docstring (`:1794`); a change merged between
  stages moves under it. Each stage starts from `develop` and moves by symbol (RISK-2).
- **The mapper and the listings.** `mapper.py` (677) and `listing.py` (639) are DEC-7's F1 too;
  they stay for a later change (todo).

## No-gos

- No behaviour change: no request text, stored triple, exception type or message, log record,
  logger name, span name or public signature changes, but DEC-8's optional `catalogue` keyword.
- No root name moves; `public-surface.json` and `NAMES` in `test_public_surface.py` do not change.
- No shim or re-export at an old deep path (DEC-5).
- No test file moves, is renamed or loses a test; no expected value or message changes (DEC-4).
- No access check, port or default of B5's (DEC-6).
- No change to `tenancy.py`, `mapper.py`, `listing.py`, `aggregate_validators.py`, the root
  `__init__.py` or `open_schema_session` (B1), but their import lines.
- No generator input edited; no `make generate`.
- No consumer term in package code, tests or pages.

## Dependencies and position

Fourth in the backlog's order: after B1 and B2 (merged as plans), B3, and before B5. Before stage
1 starts, merged on `develop`: **`module-size-and-layers` stages 2 and 3** (they move `LogContext`
and `telemetry`, which `session.py` imports, and rewrite the contracts this change extends); **B2**
(its docstring edit at `session.py:1794`); **B1** (its `open_schema_session` calls `open_session`);
**B3** (the lanes each stage's `make check-all` runs on). **B5** starts after stage 4 merges, from
design.md's "The seam for B5".

---

## What Changes

- `rdf_persistence/persistence/services/session.py` keeps `Session` and `open_session`; its code
  moves to twelve new modules beside it: `stored_triples`, `write_request`, `guard_port`,
  `session_scope`, `find_filters`, `aggregate_reads`, `outbox`, `loaded_graphs`, `commit_state`,
  `transaction`, `commit_refusals`, `commit_request` (thirteen with `session`).
- `Session(...)` and `open_session(...)` gain an optional `catalogue` keyword; the `Catalogue`
  port gains `construct` (DEC-8).
- Deep paths change (not root names): `Transaction`, `GuardContext`, `WriteGuard`, `utc_now`,
  `Clock`, `OnCommit`, `Stored`, `changed_text`, `READ_GRAPH`, `without_bookkeeping`,
  `payload_triples`, `registry_triples`, `new_marker`, `add_parts`, `replace_parts`,
  `remove_parts`, `request_text`, `READ_HEADS` now import from their new modules (DEC-5; list in
  design.md D-4).
- `.importlinter`: a `session-parts` layers contract; the new modules join
  `session-and-provenance-without-mapper` and `collaboration-layers`.
- `tests/unit/tooling/test_module_size.py`: `session.py`'s ceiling lowered at each stage;
  `test_lazy_exports.py` lists the new modules as heavy.
- New tests: the face test, the scope test, the catalogue test, and unit tests of the scope, the
  outbox, the ledger and the refusals.
- Docs: the architecture pages that name `session.py` name the part; the CHANGELOG lists the paths.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-package-boundaries`: ADDED "A session's concerns live in their own modules behind one face".
- `rp-aggregate-store`: ADDED "A session reaches its store through one scope" and "A session reads
  listings through the catalogue it is given".

## Reconciliation

What was built against this shape (P-0004), stage by stage:

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 the request text | #826 | the face test; `stored_triples`, `write_request` | five stage-1 constants and helpers were missing from the CHANGELOG list until stage 4 (DD-5, L4 S) |
| 2 the scope | #837 | `guard_port`, `session_scope` (`SessionScope`, `CommitRules`); the catalogue keyword and `Catalogue.construct`; the scope test | `SESSION_LOGGER` dropped for `getLogger(__name__)` and the injected `log` (DD-9) |
| 3 the session's parts | #844 | `find_filters`, `aggregate_reads`, `outbox`, `loaded_graphs`; `session.py` 1,438 | none beyond DD-4's ceiling raises |
| 4 the transaction | #849 | `commit_state` (`Ledger`), `commit_refusals`, `commit_request`, `transaction`; `session.py` 626, the face only | the parts' private names made public (DD-10); `transaction.py` needed three more cuts beyond D-1's fallback (DD-13); `collaboration-layers` ignores the same four type-hint edges (DD-14); `CommitRequest` takes `remove_read` (DD-12); `Transaction` still reads six private attributes of `Session` (a todo: D-8 pins its constructor) |

What Changes, Capabilities and Impact below hold as delivered, with these additions: `Session`
keeps a private `_log` for the commit request (DD-14); the CHANGELOG lists every deep path that
left `session.py` (stage 4's entry adds those stages 1 to 3 missed). The spec deltas are true of
the code; each ADDED scenario has a scenario-map row (two added at the epic review, L2-W1).
Promised and not delivered: nothing; the epic review's structural findings (the transaction's
hold on the session, the ledger's bookkeeping spread over three modules) are tasks.md open issues.
Closed 2026-12-05: all four stages merged (#826, #837, #844, #849); accepted by the owner without
a demo, no use case changed ([evidence/acceptance.md](evidence/acceptance.md)); no docs owed
([evidence/docs-owed.md](evidence/docs-owed.md)); task 4.6's messages and the follow-up issues
drafted for the owner, none sent from the close.

## Impact

`rdf_persistence/persistence/services/` (one module split into thirteen; `catalogue.py` gains one
method); the import lines of 25 library files and 89 test files; `.importlinter`;
`tests/unit/tooling/test_module_size.py`; `tests/audit/scenario-map.csv`;
`docs/modules/ROOT/pages/architecture/{index,data-flows,api}.adoc`; `CHANGELOG.md`. The first
consumer: unchanged at the root; a deep import of a moved name changes one line (DEC-5, RISK-1).
