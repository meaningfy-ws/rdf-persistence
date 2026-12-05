<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check of B4's findings on develop `78694b38b` (review pin `1431881bb`)

Read-only, 2026-12-04, by the planner and one read-only helper (P-0054; its notes were in the
worktree's `temp/`). Between the pin and `78694b38b`, 11 commits touch `rdf_persistence/`, all
from `class-hierarchy-parts` stage 1; none edits `session.py`, `tenancy.py`, `iris.py`,
`aggregate_validators.py`, `specificity.py`, `listing.py`, `provenance.py`, `messagebus.py` or the
root `__init__.py` (their only commits rewrite `generated/rp-manifest.json`). New since the pin:
`tests/unit/tooling/test_module_size.py` (`module-size-and-layers` stage 1): 300 lines, a ceiling
per listed module, the root `__init__.py` exempt. **No finding of the row is fixed.**

| Finding | State | Evidence today | This change |
|---|---|---|---|
| F-P0-001 hotspot on size, CC, churn | open | `persistence/services/session.py` 2,235 lines (`wc -l`), ceiling 2235 in `test_module_size.py` | in scope, stages 1 to 4 |
| F-P1A-001 six concerns in `Session` and `Transaction` | open | `Session` `:615-1397`, `Transaction` `:1400-2130`; outbox `:961-1119`; loaded graphs `:1252-1310`; file keys and key report `:1312-1339` | in scope |
| F-P2-013 restructured once, regrown | open | 2,361 → 2,171 → 2,235 (P2); unchanged since the pin | in scope |
| F-P7-015 split `session.py` first | open | `tests/unit/persistence` 63 files; 88 test files and 25 library files (`rdf_persistence/__init__.py` included) import from `session.py` | in scope |
| F-P3-003 `Session.catalogue` builds `SparqlCatalogue`, no injection point | open | `session.py:666-669`; `Session.page` calls `construct` (`:828`), which the `Catalogue` port (`catalogue.py:58`) lacks; archived `catalogue-port` task 7.7 left unchecked, picked up by no live change | in scope, stage 2 |
| F-P1A-023 three write paths with overlapping signatures | open | `Session.add_graph/replace_graph/remove` `:1203`, `:1225`, `:1341` differ from `Transaction`'s `:1591`, `:1633`, `:1707` only by `served`, `readable`; `UnitOfWork` now `mapper.py:457` (was `:443`) | in scope as a decision (DEC-7), no API change |
| F-P1A-011 activity ids in three places | open, reworded | one minter `provenance.new_activity_id` (`provenance.py:33-36`, 5 callers); `urn:uuid:` defined twice (`provenance.py:31`, `iris.py:105`); `session.py:393-395` `new_marker` mints `urn:uuid:` for commit markers, not activities | out: follow-up F4 (todo) |
| F-P1A-009 three rule registries | open | `collaboration/services/aggregate_validators.py` 694 lines: `AggregateValidators` `:118`, `DeleteValidators` `:212`, `WriteTransformers` `:499` | out: follow-up F4 (todo) |
| F-P1A-010 two `served_root` | open | `schema/services/specificity.py:49` (module function, `None` when absent, 1 caller); `persistence/services/listing.py:368` `Listings.served_root` (public class, `ValueError`, 5 callers); `class-hierarchy-parts` task 2.2 adds uses of the first | out: todo after `class-hierarchy-parts` 2.2 |
| F-P1A-029 themes do not follow feature areas | open | `collaboration/services/` 15 hand-written modules; provenance in `provenance.py`, `decoding.py`, `aggregate_activities.py` | out: follow-up F4 (todo) |
| F-P7-020 one rule registry; one home for activity ids | open | as F-P1A-009, F-P1A-011 | out: follow-up F4 (todo) |
| F-P0-003 CC gate caps blocks at 10, cannot rank | open, answered elsewhere | `ruff.toml:38` `max-complexity = 10`; `Makefile:434-435` xenon; the size guard of `module-size-and-layers` now ranks by lines | no task: the size guard is the ranking |
| F-P0-004 root `__init__.py` 527-line facade | open | 527 lines, 53 imports into 12 themes, 180 names (90 eager, 90 lazy, 20 from `api`); exempt in the size guard | out: todo (a public-face change) |
| F-P1A-007 public face not separable from `api` | open | 20 lazy root names from `api`; `testkit/access.py:10`, `testkit/streams.py:20` import `api` | out: same todo |
| F-P0-005 `tenancy.py`, `iris.py` large | open | 1,047 and 785 lines (ceilings equal) | out: follow-ups F5, F6 (todo) |
| F-P1A-020 `Tenancy` 20 parameters | open | `tenancy/services/tenancy.py:132-155`, 20 parameters; 9 of them are session options passed on (`clock`, `iris`, `listings`, `guards`, `dependent_records`, `on_commit`, `removals`, `dependence`, `limits`) | out: follow-up F5 (todo), Q-1 |
| F-P7-019 split `tenancy.py` | open | as F-P0-005 | out: follow-up F5 (todo) |
| F-P0-015 theme graph acyclic, library never imports the generator | holds | AST walk: 13 themes, no cycle; `.importlinter` `library-never-imports-the-generator` | kept by the new contracts (no task) |

## Facts the PLAN relies on (checked in the code)

- Names other modules import from `session.py` (AST, `rdf_persistence/`, `tests/`):
  `Session` 79, `open_session` 39, `GuardContext` 9, `utc_now` 7, `Clock` 4, `Stored` 4,
  `Transaction` 4, `changed_text` 3, `remove_parts` 3, `READ_GRAPH` 2, `OnCommit` 2,
  `WriteGuard` 2, `without_bookkeeping` 2, `new_marker` 2, `payload_triples` 2, `replace_parts` 2,
  `request_text` 2, `add_parts` 1, `registry_triples` 1, `_filters` 1, `_unwired_absence_guard` 1,
  `READ_HEADS` 1. Only `Session` and `open_session` are root names (`rdf_persistence/__init__.py:311-312`;
  `tests/fixtures/public-surface.json:120`, `:173`).
- Private members other code reaches: `transaction._require_match` (1 library, 10 tests),
  `_allow_state`, `_allow_assignees`, `_require_present`, `_rely_on` (collaboration services);
  tests reach `session._store` (8), `session._registered_loaded` (2), `session._clock` (assigned,
  `test_collaboration_discussion_adversarial.py:748`), `session._ask` (`collaboration_data.py:92`),
  `session._write_guards` (1).
- Patches by name: `monkeypatch.setattr(Session, "is_recorded", ...)` (`tests/unit/api/test_receive.py:362`),
  `monkeypatch.setattr(Transaction, "_rely_on", ...)` (`test_collaboration_cascade.py:297`),
  `monkeypatch.setattr(session_module, "_DROP_DEPENDENT_RECORDS", ...)` (`tests/perf/store/test_dependents_cost.py:98,100`).
- A test pins the logger name: `caplog.at_level(..., logger="rdf_persistence.persistence.services.session")`
  (`tests/unit/tenancy/test_session_activity.py:275`); spans `rp.session.commit`,
  `rp.session.cascade` (`session.py:1807`, `:1813`).
- `.importlinter` names the module in `collaboration-layers` (`:280`) and
  `session-and-provenance-without-mapper` (`:287`).
- Docs naming `persistence/services/session.py`: `architecture/index.adoc:190`,
  `architecture/data-flows.adoc:336`, `:647`, `architecture/api.adoc:434`.
- In-flight overlap: `module-size-and-layers` stages 2 and 3 are open (contracts in the owner's
  order; `LogContext` and `telemetry`, both imported by `session.py:65-66`, move to
  `core/adapters`); `record-rules-and-decisions` (B2) edits the docstring at `session.py:1794`;
  `safe-defaults-and-green-nightly` (B1) adds `open_schema_session` beside `open_session` and moves
  nothing; `class-hierarchy-parts` and `fine-grained-access` do not touch `session.py`.
