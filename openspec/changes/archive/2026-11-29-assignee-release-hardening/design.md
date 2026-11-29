# Design: assignee-release-hardening

> Derives from: EPIC `assignee-release-hardening` (`proposal.md`, issue #460). Its DEC-1 to DEC-13
> are cited, not restated. Planning decisions are D-n, each a heading (`design.md#d-1`, …).

## Context

Code facts, read on `develop` at `8d3a0b1a`:

- `TenantApi.set_grants` (`api/entrypoints/router.py` l.404-425) calls `kit.tenancy.set_grants`,
  then `kit.release_assignees`, catching `Exception` (WARNING, `exc_info=True`, step
  `release-assignees-after-grants`).
- `ServiceKit.release_assignees(tenant, caller)` (`kit.py` l.682-705) builds a `CallerAccess`
  field by field from `tenancy.get`, opens `_collaboration` and calls
  `Collaboration.release_unreadable(access)` (`collaboration.py` l.254), which hands over to
  `Assignments.release_unreadable` (`assignments.py` l.153).
- `_release_root` (`assignments.py` l.186-206) loops `for _ in range(2)`, rebinding `_` in
  `graph, _, version`; catches `Exception` (`noqa: BLE001`).
- `Tenancy._access_of(record)` (`tenancy.py` l.905) is the private twin of the kit's code.
- `migrate_shared` (`tenancy/services/migration_runner.py` l.70) returns `None`; `_apply` sends
  `migration_request(…, grants=True)` on the system database only.
- The lifespan (`service.py` l.221-233): `migrate_shared`, `report_grants`, `sweep`,
  `migrate_tenants`.
- `traced(name, context)` (`core/services/telemetry.py` l.46) yields the span and marks it ERROR on
  an exception; nothing in the package uses a meter.
- "The assignees of the root" is written in `assignments.py` l.127, l.180, l.195 and
  `transitions.py` l.193; `_workflow_of` twice (`assignments.py` l.212, `transitions.py` l.146);
  `_assigned` (`assignments.py` l.283) and `_moved` (`transitions.py` l.236) both drop root
  predicates and append triples; `Assignment(id=new_activity_id(), **slots) if command is None
  else command.replaced(**slots)` twice (`assignments.py` l.270, `transitions.py` l.205).
- `ruff.toml` l.76-78 waive `PLR0913` for `assignments.py`, `transitions.py`, `workflows.py`.

## Goals / Non-Goals

**Goals:** the three MODIFIED requirements of `specs/rp-workflow/spec.md`, the MODIFIED requirement
of `specs/rp-observability/spec.md`, and the dispositions of D-9, in one stage.

**Non-Goals:** the EPIC's No-gos; any model change.

## Decisions

### D-1

**`ServiceKit.set_grants`** (DEC-2), in `kit.py` beside `release_assignees`:

1. `version = await self.tenancy.set_grants(tenant, grants, if_version, principal)`; its errors
   propagate unchanged and nothing is released.
2. `try: await self.release_assignees(tenant, VerifiedCaller(principal=principal.id,
   global_roles=[]))`; `except Exception`: one ERROR record, message `could not release the
   assignees after a change of grants`, `exc_info=True`, `LogContext(step=
   "release-assignees-after-grants", tenant_id=tenant, error_type=error_type(error))`.
3. Return `version`.

`TenantApi.set_grants` keeps its `If-Match` and body reading and calls `self._kit.set_grants`; its
own `try/except` goes. `Tenancy.set_grants`' docstring gains: "Releases no assignee: call
`ServiceKit.set_grants`."

### D-2

**`ServiceKit.release_assignees(tenant, caller)`** (DEC-4, DEC-9) keeps its signature:

0. `self.view.get_class("Assignment") is None` (the schema does not import `rp_workflow`): return.
   `kit.workflows` is never `None` (`Workflows.from_files(())`), so without this step
   `_require_module` raises `LookupError` and D-1 logs an ERROR on every grants change.
1. `record, _ = await self.tenancy.get(tenant)`; `record.state != active`: return (a `deleting`
   tenant reads for no one; the release would strip every assignee).
2. `access = self.tenancy.caller_access(record)`.
3. Open the tenant session as `_collaboration` does (`may_read` always true), build
   `Assignments(session, view=…, rules=…, mapper=…, caller=caller, access=access,
   workflows=self.workflows)` directly, and `await assignments.release_unreadable()`.

`Assignments.release_unreadable()` takes no argument: it tests every assignee against
`self._access`, the whole record the kit built it with. No call anywhere takes an access record to
release by; the `access` a `Collaboration` builds its `Assignments` with is the caller's own
(`kit.collaboration`), and `Collaboration` no longer exposes the release.

`Collaboration.release_unreadable` is deleted. T7, a test function of its own with its own
defining file (`collaboration/services/assignments.py`, not that file's `DEFINED_IN`), pins the
callers of `release_unreadable` in the package to `api/entrypoints/kit.py`, by the `ast` walk of
`tests/unit/collaboration/test_private_transaction_pieces.py`.

`Tenancy.caller_access(record: TenantAccess) -> CallerAccess` is `_access_of` renamed public;
`visible_tenants` calls it.

### D-3

**Start-up after `grant_roles`** (DEC-3).

- `migrate_database` returns the `Migration`s it applied, in order (`_migrate_schema` collects
  them); existing callers ignore it.
- `migrate_shared` returns `True` when a migration applied to the system database has
  `grant_roles`; else `False`.
- `ServiceKit.release_assignees_everywhere() -> None`: for each `tenancy.tenants()` that is
  `active` and not in `tenancy.behind`, in IRI order, `release_assignees(tenant,
  VerifiedCaller(principal=tenancy.toolkit.id, global_roles=[]))`; `except Exception` per tenant:
  ERROR, `exc_info=True`, step `release-assignees-at-start-up`, `tenant_id`; the next tenant goes on.
  Never raises.
- The lifespan keeps `regranted = await migrate_shared(…)` and, after `migrate_tenants`, calls
  `release_assignees_everywhere()` when `regranted`.

### D-4

**`_release_root`** (DEC-5), per attempt `for attempt in range(2)`:

| Raised while reading or storing the root | Handling |
|---|---|
| `Conflict` (a lost race), first attempt | re-read and try again |
| `Conflict`, second attempt | WARNING, the root left |
| `KeyConflict` (a `Conflict` subclass: another aggregate claims a key; no race, so no retry) | WARNING, the root left at once |
| `Forbidden`, `InvalidBody`, pydantic `ValidationError` (a consumer validator's, passed through by `run_aggregate_validators`, `aggregate_validators.py` l.470-499), `InvalidIri` (`Session.replace_graph`'s `Raises`; `write_guards.py` l.331), `StoredDataInvalid`, `RuleRefusal` | WARNING, the root left, no retry |
| `NotFound` | return: the root was deleted, nothing to release |
| anything else (`DatabaseGone`, `StoreUnavailable`, `TenantBehind`, a bug) | propagates: the tenant's release stops |

The WARNING is today's (`left the assignees of an aggregate that lost its readers`, step
`release-assignees`, `resource`, `error_type`), without `exc_info`. `_release_root` returns whether
it left the root.

### D-5

**The span** (DEC-6). `release_unreadable` runs inside `traced("rp.assignees.release",
LogContext(step="release-assignees", tenant_id=self._access.tenant))`. When one or more roots were left,
it sets on the span, before leaving the block, `error.type` = that of the first root left and
status `ERROR` (through `opentelemetry.trace.Status`, as `traced` does). An abort is marked by
`traced` itself. No new `LogContext` slot, no model change.

### D-6

**Small fixes in `assignments.py`.** `_require_readers` binds `access_of = self._access_of` once and
narrows it with the `LookupError` check, so the `assert` goes. `release_unreadable` keeps its
in-memory `_unreadable` filter on the scanned graph and `_release_root` computes it again on the
fresh graph: two graphs, two answers; the second is the one stored (L4 #7 closed by a comment,
not by code).

### D-7

**Docs.** `user-manual/access.adoc`, the *Assignees* list (DEC-10, DEC-11): "Losing access" names
`ServiceKit.set_grants`, the route and a migration's `grant_roles`; says `Tenancy.set_grants`, a
change of the roles file and a restore release nothing, and `kit.release_assignees(tenant,
caller)` finishes them; says both kit calls check no right, so authorise first (`administer` on
the tenant). "Who may be named" adds the token-role case of DEC-11. `howto/workflow.adoc`: the
re-add limit names `assignments` beside `transitions` (DEC-12). In "Assign the work", the release
paragraph and its first limit (l.427-437: "It runs after the route…", "a warning is logged",
"Only that route releases. A migration that renames or drops a role, or a direct call to
`Tenancy.set_grants`, releases nothing…") are rewritten: the release runs after
`ServiceKit.set_grants` (the route calls it) and after a start-up that applied a `grant_roles`
migration; a failure is an ERROR record and an ERROR span; only a direct `Tenancy.set_grants`, a
change of the roles file and a restore release nothing, and `kit.release_assignees` finishes them.
The second limit states the race of DEC-8. `CHANGELOG.md`: the What Changes of the EPIC, the removal marked BREAKING.

### D-8

**Refactors** (#460 §3), behaviour-preserving; every existing test stays unchanged and green:

- `workflows.py`: `assignees_of(graph, iri) -> set[str]` beside `current_state`; used by the four
  sites. `with_root_values(graph, iri, dropped, added) -> list[Triple]`: the stored triples without
  the root's `dropped` predicates, then `added`; `_assigned` and `_moved` call it.
  `workflow_of(workflows, iri, graph) -> Workflow` (the `_workflow_of` body, `workflows` may be
  `None`); both services call it.
- `aggregate_activities.py`: `activity_record(cls, command, **slots)` (the two record builders);
  `_of` takes parts bound by a `Protocol` with `entity: str`, so the `type: ignore` goes.
- `Assignments._store(change: _Change, command)`, where `_Change` is a frozen dataclass `(iri,
  graph, version, added, removed)` and the written set is `assignees_of(graph, iri) | added −
  removed`. `workflows._replaced(flows, root, triples, state, assignees)`, `state` and
  `assignees` being `(named, held, allowed)` tuples, `flows` `(stored, written)`.
- `ruff.toml`: the `PLR0913` lines for `assignments.py` and `workflows.py` go; a line `noqa:
  PLR0913` with a reason stays only on `Assignments.__init__`, `Workflows.keep_state` (the
  `WriteGuard.prepare` port) and any constructor `make lint` names. `transitions.py` keeps its line
  (`Transitions._store` is out of #460's scope).
- `for _ in range(2)` → `for attempt in range(2)`; `URIRef(str(x))` on a `str` → `URIRef(x)`
  (`workflows.py` l.339, l.354).
- `Assignments` loses its unused `iris` parameter; `vocabulary.py` loses `ASSIGNED_PRINCIPALS`,
  `RELEASED_PRINCIPALS`.
- `persistence/services/listing.py` l.210 calls `is_absolute_iri` (D-18) in place of
  `_SCHEME.fullmatch(...) or FORBIDDEN_IRI_CHARS.search(...)`, and `_SCHEME` goes. A Unicode space
  outside ASCII becomes acceptable (RFC 3987 `ucschar`); a test pins it. `jsonld.py` keeps its
  check: it tells a relative IRI (`RelativeIriRefused`) from a bad one (`InvalidIriRefused`) and
  matches a prefix.

### D-9

**Points of #460 not changed in code**, each with its reason:

| Point | Decision |
|---|---|
| §1 reuse the first graph, narrow the scan | No-go (DEC-7) |
| §1 the race | Documented (DEC-8, D-7) |
| §3 `_allow_assignees` called from other modules | Kept private: its callers are pinned by `test_private_transaction_pieces.py`, as `_allow_state`'s |
| §3 the `access_of` partial built per `collaboration()` | Kept: one `partial` per open costs nothing measurable and binds the tenant |
| §3 `_unreadable` computed twice | Kept, commented (D-6) |
| §4 re-created IRI, Prohibition and self-removal | DEC-12, DEC-13 |

## Algorithm / approach

Worked example 1 (D-1, path b): the consumer removes Pia's tenant `reader` grant through
`kit.set_grants(t, grants, v7, Principal(id=ada))`. Tenancy stores v8. The release reads the
record, scans: b1 holds {Pia, Pol}, Pia may no longer read b1; one commit writes `b1 assignedTo
Pol` with `Assignment(released_principals=[Pia])`, agent Ada; one `rp.assignees.release` span,
status unset. Returns v8.

Worked example 2 (D-4): the release finds b1 and b2. b1's first commit raises `Conflict`
(somebody edited it); the re-read still shows Pia; the second commit passes. b2's validator raises
`InvalidBody`: one WARNING naming b2, `error.type` `…InvalidBody`; the span ends ERROR. Had the
store raised `DatabaseGone` on b1, nothing after it is tried, the span is ERROR, `kit.set_grants`
logs one ERROR with the traceback and still returns v8.

Idempotency: the release recomputes from the current grants and assignees; a second run stores
nothing. A start-up that crashed after `migrate_shared` does not see the migration again: RISK-3.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Catch `Exception` per root | The table of D-4 | A dead store gives one warning per root; a bug hides |
| `exc_info` on the per-root record | `error.type` only | A validator's text can quote tenant data (`rp-observability`) |
| Write the scan's triples with a version read later | Re-read graph and version together | A lost update of a concurrent write |
| Release on a `deleting` tenant | Return at once (D-2) | `may` answers false for everyone there |
| Seed test assignees with `_allow_assignees` | `collaboration.assign`, except where `assign` cannot make the state (no workflow, not assignable, a token-role assignee: T5) | The test proves the path users take |
| A module-level mutable flag in a test | A closure per test | Order-dependent tests |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| Grants changed by the route | — | release (D-1) |
| Grants changed by `ServiceKit.set_grants` | — | release (D-1) |
| Grants changed by a direct `Tenancy.set_grants` | not detected | no release; documented (D-7, RISK-1) |
| A migration's `grant_roles` at start-up | `migrate_shared` returns `True` | release on each active tenant not set aside (D-3) |
| The roles file changes, or a restore brings assignees | not detected | no release; documented (No-gos) |
| `Tenancy.set_grants` refuses (`Conflict`, `UnknownRole`, `InvalidGrant`, `InvalidBody`, `NotFound`) | raised by step 1 of D-1 | propagates; nothing released |
| A caller passes a forged or partial `CallerAccess` | no call takes one: `release_unreadable()` has no parameter and reads the record the kit built (D-2) | T7 fails on a new in-package caller |
| The schema does not import `rp_workflow` | `view.get_class("Assignment") is None` (D-2 step 0) | the release returns; no record, no ERROR |
| A tenant `deleting` | `record.state` (D-2) | nothing released, no write |
| A tenant set aside | `TenantBehind` from the session | abort; ERROR at the boundary; the start-up skips it before calling |
| One root conflicts once / twice | `Conflict` | retry; then WARNING naming it (D-4) |
| One root refused | a refusal of D-4's "left" rows (`KeyConflict`, `Forbidden`, `InvalidBody`, `ValidationError`, `InvalidIri`, `StoredDataInvalid`, `RuleRefusal`) | WARNING naming it; the others go on; span ERROR |
| A root deleted after the scan | `NotFound` | skipped, no record |
| The store gone mid-release | `DatabaseGone`, `StoreUnavailable` | abort; one ERROR with `exc_info`; grants kept; next change finishes |
| A `grant_roles` start-up where a tenant's migration failed | `tenancy.behind` (D-3) | that tenant is skipped; its next grants change or a `release_assignees` call releases it (RISK-3) |
| `migrate_shared` raises after a `grant_roles` migration committed (a later migration of the chain, or the application database, fails) | `MigrationFailed` stops the start-up before D-3's release | the service does not start; the next start-up finds the migration applied and releases nothing; the next grants change or a `release_assignees` call releases (RISK-3) |
| Two grant changes release the same root at once | `Conflict` on the second commit | retry re-reads; nothing left to drop; no record |
| A start-up release fails for one tenant | exception per tenant (D-3) | ERROR naming the tenant; the next tenant; the start-up goes on |
| A workflow no longer assignable holds assignees | `of_types` still finds it | released like any other |
| A principal reads only through a token role | `may` with no global role | refused when another adds it; released by the release; may self-add |
| `assign` races a grants change | not detected | documented (DEC-8, RISK-5) |
| A filter IRI with a Unicode space | `is_absolute_iri` | queried (D-8) |

## Risks / Trade-offs

All accepted by the lead for the developer on 2026-11-28 (owner away), `inputs/qa.md` Q-13.

- **RISK-1** A consumer keeps calling `Tenancy.set_grants`. Likelihood high today (the consumer's
  `members.py`), impact low. Mitigation: docs (D-7); the consumer's `Records` protocol takes the
  kit unchanged; the consumer's change names this change id.
- **RISK-2** The store fails between the grant commit and the release. Low, low. Accepted: the next
  grant change finishes it; the ERROR span and record make it seen.
- **RISK-3** A start-up applies a `grant_roles` migration and does not reach the release: it
  crashes after `migrate_shared`, `migrate_shared` itself raises after that migration committed
  (a later migration, or the application database, fails), or the tenant is set aside. Every next
  start-up finds the migration applied and releases nothing. Low, low. Accepted: the next grants
  change or a `release_assignees` call finishes it; the failed start-up is already an ERROR
  (`migrate-shared`) an operator sees. Persisting a "release owed" mark was rejected: a new piece
  of system-database state for a rare, self-healing case.
- **RISK-4** A big tenant makes each grant change slow (`workflow-assignees` RISK-4). Medium, medium.
  Accepted (DEC-7).
- **RISK-5** The race of DEC-8. Very low, low. Accepted.
- **RISK-6** The route's record moves from WARNING to ERROR: a consumer's alert on the WARNING
  changes. Low, low. CHANGELOG entry.

## Tests

Tier unit unless named. New tests:

| Id | Proves | File |
|---|---|---|
| T1 | `caller_access` equals the record's fields; `visible_tenants` unchanged | `tests/unit/tenancy/test_tenancy.py` |
| T2 | a conflict once, then stored; twice, one WARNING naming the root. The conflict is a real one: a `FakeStore.after_read` hook (`testkit/fakes.py` l.305) commits another write to the root after the release re-reads it, once or twice | `tests/unit/collaboration/test_assignee_release_service.py` (new) |
| T3 | `DatabaseGone` (`FakeStore.on("query", …)`, l.81) aborts, roots after it untouched; a deleted root is skipped; a consumer validator raising pydantic `ValidationError` on one root leaves that root and releases the next (not an abort); a `KeyConflict` is left without a retry; the span: ERROR with `error.type` `…InvalidBody` when a validator refuses a root, ERROR on abort, no ERROR otherwise (an in-memory span exporter, as the `rp-observability` tests do) | same |
| T4 | a workflow no longer assignable: stored assignees released (a second `Workflows` over the same session) | same |
| T5 | a token-role-only reader: refused when another adds it; released by the release. The release half seeds the assignee with `_allow_assignees`: `assign` lets it in only through an edge role of its token, which the test roles do not define | same |
| T6 | `kit.set_grants` releases; refusal propagates and releases nothing; release failure logs ERROR with `exc_info` and returns the version; a `deleting` tenant is left: made by `kit.tenancy.delete` with `FakeStore.on("drop_dataset", StoreUnavailable(…))`, which leaves the record `deleting`, then `release_assignees` stores nothing; a service whose schema does not import `rp_workflow`: `kit.set_grants` logs no ERROR and `release_assignees` returns | `tests/unit/api/test_assignee_release.py` |
| T7 | only `kit.py` calls `release_unreadable`; `Collaboration` has no such method. Its own test function, with its own defining file `collaboration/services/assignments.py` (not the module's `DEFINED_IN`), reusing the module's `uses_and_definitions` walk | `tests/unit/collaboration/test_private_transaction_pieces.py` |
| T8 | `migrate_shared` returns `True` only after a system-database migration with `grant_roles` | `tests/unit/tenancy/test_migration_runner.py` |
| T9 | `release_assignees_everywhere` skips `deleting` and set-aside tenants, goes on after one fails; the lifespan calls it only when `regranted` | `tests/unit/api/test_assignee_release.py` |
| T10 | the kit's `access_of`: `kit.collaboration` assigns a principal with a stored grant, refuses one without | same |
| T11 | a kept principal who lost read is not re-checked; a given `command` is stored with the computed slots | `tests/unit/collaboration/test_collaboration_assignees.py` |
| T12 | the queue for a caller who cannot read b1: page and total hold b2 only | feature, `tests/feature/assignees.feature` |
| T13 | a member removed through the kit is released | feature, same |
| T14 | a filter IRI with U+00A0 is queried; one with a space is `BadQuery` | `tests/unit/persistence/test_listing*.py` (the file holding `BadQuery` cases) |

Rewritten tests (each still in the unit lane, and proving what it proved):
- `test_assignee_release.py`: `ARMED` becomes a closure per scene; seeding goes through
  `collaboration.assign` except `test_a_root_of_no_workflow_class_is_left_alone` (assign refuses a
  root under no workflow); the failing-release test asserts the ERROR record from `kit.set_grants`
  and still a 200.
- `test_the_history_of_assignments_is_oldest_first_and_kept_after_a_delete`: two agents (e1, e2),
  as the spec scenario says; still order and survival after delete.
- Any test calling `Collaboration.release_unreadable` calls `kit.release_assignees`.

The spec scenario "a role dropped by a migration" is proven by T8 (the runner reports the
`grant_roles`) with T9 (the lifespan then releases each tenant) and the release tests: its map rows
name both.

`tests/audit/scenario-map.csv`: rows for the T14 cases "nobody leaves" and "a prohibition takes the
reading" (requirement rows), and one per new spec scenario.

## Open Questions

None; Q-1 to Q-14 of `inputs/qa.md` are decided.

## Delivery decisions

Taken by the lead at stage start (R-0007), 2026-11-29; the developer may overrule each.

### D-10

**Review set.** One stage, MEDIUM: P-0005 gives an epic of one stage the stage pass and the full
review on the same PR; the full review's own L2 and L3 runs are the stage pass. So four read-only
runs in parallel: L1, L2, L3 each alone, L4 with L5 (`develop/agents.adoc#challenge`). Then the
checker, after the fix pass.

### D-11

**Tester.** The developer asked for it on the release paths (access control). Riskiest task: 1.3
(the release core and, by D-12, the kit's release path: the boundary that decides who keeps an
assignment). The tester runs right after 1.3's commit, on its diff only, while 1.4 and 1.5 build;
its findings wait for the fix pass unless one is Critical and blocks 1.6. No second run at
Challenge: 1.6 adds only callers of the release, proven by T6, T9 and T13 and read by the reviewers.

### D-12

**D-2 moves from 1.6 to 1.3.** 1.3 makes `Assignments.release_unreadable()` take no argument; its
only caller chain is `Collaboration.release_unreadable(access)` → `ServiceKit.release_assignees`.
Left in 1.6, the commit of 1.3 would ship a kit path that releases against the caller's own access
record. So 1.3 also rewrites `ServiceKit.release_assignees` (D-2 steps 0-3), deletes
`Collaboration.release_unreadable` and adds T7. 1.6 keeps D-1, D-3, the route, the lifespan and
T6, T9, T10, T13. Files added to 1.3: `api/entrypoints/kit.py`,
`collaboration/services/collaboration.py`, `tests/unit/collaboration/test_private_transaction_pieces.py`.
1.4 and 1.5 stay disjoint from it.

### D-13

**No `_Change` dataclass** (amends D-8). The repository's model guard
(`tests/unit/testkit/test_model_guard.py`, P-0007) refuses a dataclass outside generated code; the
seed after 1.2 failed on it. The change already has a model: the `Assignment` record. So
`Assignments._store(iri, graph, version, record: Assignment)`; the caller builds the record with
`activity_record`, and the written set is `assignees_of(graph, iri) | assigned_principals −
released_principals` of the record. Four parameters: no `PLR0913` waiver. Made in task 1.3, which
holds `assignments.py`.

### D-14

**The sort of the tester's tests before the full gates.** The tester found nothing (17 probes,
none red), so its sort is the whole of its part of the fix pass. It runs now, not after review: its
file imports helpers from `test_assignee_release_service.py`, which
`tests/unit/tooling/test_no_cross_test_imports.py` refuses, so `make check-all` would be red. The
sort keeps a test that alone covers an error-matrix row or a scenario and deletes the rest; shared
helpers move into a non-test module beside `assignees_world.py`.

### D-15

**Accepted review findings** (PR #512; four lenses, none labelled Critical). The lead re-labels
five to Critical, each because it leaves a decision or a spec scenario of this change unmet, which
the checker would send to the developer:

- **F-1** (L1 W1, L4 W3; `api/entrypoints/kit.py`, `release_assignees_everywhere`): the listing
  `tenancy.tenants()` is outside the catch, so a store failure there stops the start-up, against
  D-3 "never raises". Fix: guard it too (ERROR, step `release-assignees-at-start-up`, no tenant,
  return); a test with the listing failing.
- **F-2** (L2 W1; `tests/unit/api/test_assignee_release.py`, the lifespan test): the scenario "a
  role dropped by a migration" is proven only with `migrate_shared` patched, and nothing pins that
  the release comes after `migrate_tenants`. Fix: one test that starts the toy service with a
  system-database chain carrying `grant_roles` and sees the stale assignee released, with the
  release after the tenants' migration.
- **F-3** (L2 W2; `tests/unit/collaboration/test_assignee_release_service.py`): four of D-4's "left"
  refusals (`Forbidden`, `InvalidIri`, `StoredDataInvalid`, `RuleRefusal`) have no test, nor an
  error outside the table that must propagate. Fix: one row each in the refusals table, and a
  negative row.
- **F-4** (L2 W3; same file, the conflict test): "a root that keeps conflicting" does not assert
  that the next root (b2) is still released. Fix: seed b1 and b2, assert b2 released.
- **F-5** (L2 W4; `docs/modules/ROOT/pages/howto/observability.adoc`, *Internal spans*): the span
  `rp.assignees.release` the `rp-observability` delta requires is missing. Fix: one row.

Under the floor (not fixed; each could be a follow-up):

- L1 W2: the start-up skip of a set-aside tenant logs nothing (D-3 decided the skip; RISK-3).
- L1 S3: the two kit ERROR records carry `exc_info`; only non-refusals reach them (D-4 catches
  refusals per root).
- L1 S4, L3 S5, L4 S7: `_replaced` takes positional tuples (D-8's shape; a NamedTuple is refused by
  the model guard, D-13).
- L3 W1, L4 S9: `Assignments` is built in two places, the kit and `Collaboration` (D-2 decided the
  kit builds it directly); the `noqa: PLR0913` reason on `Assignments.__init__` names only
  `Collaboration`.
- L3 W2, L4 W4: the kit's two catch-and-log blocks repeat each other; the tenant selection could be
  a `Tenancy` method.
- L3 S3, L4 S8: `with_root_values` could live beside `Triple` in `core/domain/sparql.py`.
- L3 S4: `workflow_of` reads a `None` registry as "not under a workflow" (the callers' old
  behaviour).
- L3 S6, L4 W1: the left-root span marking repeats three lines of `traced`; a shared
  `mark_failed` in `telemetry.py`.
- L4 W2: the kit tests `get_class("Assignment")` with a literal beside `ASSIGNMENT_CLASS`.
- L4 S5: the `KeyConflict` clause could join `_ROOT_REFUSALS` before `except Conflict`.
- L4 S6: `first_left` and `left` hold an `error.type`, not an IRI.
- L2 S5: the store-gone scenario through `kit.set_grants` is proven in pieces (the kit with a
  patched release, the service with a real `DatabaseGone`).
- L2 S6: the CHANGELOG omits internal signature changes (`migrate_shared`, `migrate_database`,
  `Assignments.__init__`, two vocabulary constants).
- L2 S7: the T14 test branches on `queried` in one body.
- `Refused` (a `Conflict` subclass) is retried once; a release never removes a root.

Noted by the F-3 fixer, no change: `run_aggregate_validators` wraps every error of a consumer
validator but `InvalidBody` and pydantic `ValidationError` in a `RuntimeError`, so a validator
that raises `Forbidden`, `InvalidIri` or `StoredDataInvalid` stops the tenant's release (D-4's
"a bug" row) rather than leaving its root; those three leave a root only when the store or a write
guard raises them. That is the validator contract, not a gap of this change.

### D-16

**The CRITICAL impact rating is accepted** (developer, 2026-11-29). GitNexus `detect_changes`
against `origin/develop` rates the stage CRITICAL by breadth: 178 changed symbols, 344 flows,
through the shared helpers `Workflows.keep_state` and `typed_value` that task 1.2 refactored
without a behaviour change (D-8). Every task's symbols were LOW at stage start; every existing
test passes unchanged; no review lens found a defect in the refactor. *Rejected:* an extra L3
review of the refactor alone; splitting the refactor into its own PR (1.3 builds on its helpers).
