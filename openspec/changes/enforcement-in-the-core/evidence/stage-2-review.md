# Stage 2 review (DD-2: one L2+L3 pass; task 2.6: the security lens L1 on D-4), 2026-12-06

Read-only reviewer runs over `origin/develop...feat/enforcement-in-the-core-2` at `9646c96ce`.
Results: `L2,L3 critical=1 warning=5 suggestion=6`; `L1 critical=0 warning=5 suggestion=5`.
Decisions on each: design.md DD-34. Paths under `rdf_persistence/` unless named.

## Fixed in stage 2

- **L23-C1** `tests/unit/testkit/test_model_guard.py:102` allows `write_guards.py:_CollectionCheck`,
  which moved to `collaboration/services/collection_check.py:CollectionCheck` (a dataclass):
  rename the allow-list entry (check other allow lists for the same stale path).
- **L1-W3** a per-aggregate grantee lists the tenant. `GuardedCatalogue` (`persistence/services/
  scope_guard.py:70-76`) adds only `hidden()`; `CallerGuard.hidden` (`access/services/guard.py:80-85`)
  returns only `read` Prohibitions; nothing asks `tenant_readable`. A user holding a role on A
  only: `kit.collaboration(authorised_for_A)`'s session, or a bus handler's
  `work.session.find(Book)` / `.page(plan)`, returns every Book in the tenant. Fix: outside a
  trusted block, a guarded listing (`walk`, `construct`, `page`, `lookup`) whose caller may not
  read the tenant (`policy.visible_graphs(...).tenant_readable` false) is refused with
  `Forbidden`, naming nothing. The toolkit's own finds run in system reach (write rules, DD-31).
- **L1-W4** `persistence/services/transaction.py:293-294`, `commit_refusals.py:110-116`,
  `referenced_removals.py:50`: the removal diagnosis reads referrers in system reach and
  `readable=None` means "show all", so a guarded removal's `InUse` from a bus handler names
  referrers and counts the caller may not read (REST passes `readable`, `router.py:632`, `:718`).
  Fix: with a guard, `readable` defaults to the guard's `may_read`.
- **L1-W2 / L23-W2** the fence `tests/unit/tooling/test_trusted_blocks.py`: `HELPERS` (`:22-23`)
  omits `in_system_reach` and `cascaded_graph`; `t = session.guard.trusted; t("x")` and
  `getattr(guard, "trusted")(...)` pass; `ALLOWED` is the whole `collaboration/services/` folder.
  Fix: name `in_system_reach` and `cascaded_graph` in the import rule, match `.trusted` as an
  attribute (not only `.trusted(`), allow named files only (`collaboration/services/
  toolkit_writes.py`, the verbs' files, `write_guards.py`, `reference_collections.py`,
  `messaging/services/messagebus.py`, and `persistence/services/` for `cascaded_graph`).
- **L23-W3** `tests/unit/access/test_caller_guard.py:72-96` vs `guard.py:104-126`: add rows: a
  delete ban on the part for ANOTHER principal → passes; a tenant-wide delete ban → `Forbidden`;
  a caller with no grants, `REMOVED` → `Forbidden` (the `NotFound` conversion); an assignee whose
  relation role lacks the action → `Forbidden` (the second decision).
- **L23-W4** `tests/unit/api/test_caller_session.py:88` (TC-2.4-5), `:110` (TC-2.4-6) pass with
  the old code (the routes already filtered). Pin the seam: assert the request's sessions carry
  `rp.access.reach=caller` (the `spans` fixture), or require one `checked_session` call.
- **L23-W5** `tests/unit/messaging/test_checked_bus.py:189-217` carries scenario `system reach`
  but runs `release_unreadable` in a guarded session; the kit releases unguarded (`kit.py:877`).
  Drive `kit.release_assignees` and assert reach `system`, or retitle it and drop the marker.
- **L23-W1 / L1-S3** `persistence/services/cascade.py:122-133`: the `try/except (NotFound,
  Forbidden)` around `held(part)` is dead (`cascaded_graph` has no guard). Remove it; DD-29's text
  is updated by the lead.
- **L1-S1 / L23-S6b** `api/services/aggregates.py:191` and siblings, `api/services/
  file_removal.py`: `guard=None` defaults to silent system reach. Make `guard` a required keyword
  (callers that mean system reach pass `guard=None` explicitly).
- **L23-S6a** `tests/unit/tooling/test_module_size.py:45`: `session.py` 623 under ceiling 626:
  lower to the count (DD-30).
- **L23-S2** `persistence/services/session.py:~158` and `open_session`'s docstring: `may_read`
  "the session checks nothing with it" is false with a guard.
- **L23-S3** `tenancy/services/assignee_reader.py`: a one-line module redefining the alias beside
  `guard.py`'s `AssigneesReader`; remove it, `caller_sessions` calls `session.assignees`.
- **L23-S4 / L1-S2** `collaboration/services/toolkit_writes.py:36-37`: `getattr(session, "guard",
  None)` exists for the bus tests' stand-ins; give the stand-ins `guard = None` and use
  `session.guard`.
- **L23-S1** `tests/unit/persistence/test_scope_guard.py:154`: the "names nothing hidden" test's
  fake raises a fixed text, so it cannot catch a leak; the real message is pinned in
  `test_caller_guard.py:96`. Remove it.

## Under the floor (DD-34)

- **L1-W1** a caller with `modify` on part P and `delete` on whole W re-points P to W, then deletes
  W: P is deleted as `CASCADED`. Same as before the stage (the route checked W only); DEC-2. Todo
  for the epic-end review and `fine-grained-access`.
- **L1-W5** `Session.load_graph` (`loaded_graphs.py:73-88`) writes a marker and `put_graph` with a
  read check only; `mark_relayed` / `mark_failed` take any activity IRI. Reachable from consumer
  code, not caller data. Named in 3.4's docs.
- **L1-S4** `Session.guard` is public: consumer code could open `trusted` (docs, 3.4). **L1-S5**
  an observer awaiting `bus.handle(...)` directly runs inside `trusted("observe")` (docs, 3.4).
- **L23-S5** `guard.py:114-127` re-implements Prohibition matching beside `AccessRules`
  (epic-end review). The collection-rule count oracle: pre-existing, DD-31 keeps it.
