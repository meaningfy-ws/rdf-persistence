> Derives from: EPIC `openfga-role-source` (`proposal.md`, DEC-1 to DEC-5)

## Context

Code read on `develop` at `92a191876`.

- The request check is `Gate.check` (`api/entrypoints/auth.py`): `load_caller_access` reads the
  tenant's access record with the caller's grants (all of them in the tenant), then the policy
  decides. HTTP, MCP, GraphQL and the refresh of an open event stream go through it. The one other
  lookup of a principal's grants is collaboration's `access_of`
  (`api/entrypoints/kit_collaboration.py`).
- Grant writers: `AccessRecords.set_grants`, `TenantLifecycle.create`, `TenantRestore.restore`,
  system-database migrations that rename or drop roles, and `TenantLifecycle.finish_deletion`
  (removes the record).
- `AccessPolicy.rules` (an `AccessRules`) already reaches the tenancy, hence `AccessRecords`.
- An earlier design, D-7 and § 3 of the tasks in
  `openspec/changes/archive/2026-12-19-fine-grained-access/`, is superseded here: it revoked in
  OpenFGA before the record write, listed objects and added a selector setting. Its race (a slow
  resync re-adding a revoked tuple, a crash leaving it for good) is closed by DEC-2.

## Goals / Non-Goals

**Goals:** the `rp-access` delta; no change in behaviour without a role source.

**Non-Goals:** the No-gos of the EPIC.

## Decisions

### D-1 The port

`access/adapters/ports.py`, a `Protocol` named `RoleSource`:

| Method | Does | I/O |
|---|---|---|
| `declare(tenant_roles, aggregate_roles)` | remembers the role names of the policy | none |
| `async confirmed(tenant, principal, grants) -> list[Grant]` | the subset of `grants` the source holds | reads only |
| `async sync(tenant, grants)` | makes the tenant's content of the declared roles and of the actions equal `grants` | reads and writes |
| `async drop(tenant)` | removes the tenant's content | writes |

Every I/O method raises `RoleSourceUnavailable` when the source cannot answer.
`RoleSourceUnavailable` is in `core/domain/exceptions.py` and subclasses `StoreUnavailable`, so it
answers 503 through the existing mapping (DEC-5).

### D-2 Attachment (DEC-3)

`AccessRules.with_role_source(source)` returns a copy carrying the source, after calling
`source.declare(...)` with `roles_at(tenant)` and `roles_at(aggregate)`; `AccessRules.role_source`
reads it (`None` by default); `with_iris` keeps it. `AccessPolicy.with_role_source(source)` returns
`self.with_rules(self.rules.with_role_source(source))`. A composition root builds the policy from its
policy file (`load_policy`, then `AccessPolicy.from_document`), calls it and passes the result as
`rules=`.

### D-3 Which grants go through the source (DEC-2)

A new module `access/services/role_source.py`.

- A grant is **sourced** when it has an `action`, or its `role` is defined at its target's level
  (the test of `AccessRules.undefined_roles`, tenant or aggregate). Every other grant gives nothing
  today: it is neither synced nor checked, and stays in the access as it is.
- `async confirmed(rules, access, principal) -> CallerAccess`. With no source, or no sourced grant
  of the principal, it returns `access` and makes no call. Else it asks the source about the sourced
  grants and drops those not in its answer. It never adds one.

`Gate.check` and `access_of` call it after `load_caller_access`, which does not change.

### D-4 Sync (DEC-1, DEC-4)

In `AccessRecords`, which already holds the rules:

- `sync_roles(tenant)`: read record and version; `source.sync(tenant, sourced grants)`; read the
  version again. A moved version **or a failed `sync`** starts over, at most 3 attempts; then the
  last failure is logged at ERROR with the tenant. It never raises, and answers whether the source
  answered.
- `drop_roles(tenant)`: `source.drop`, failures logged; it never raises.
- `sync_all_roles()`: `sync_roles` for every active tenant, in IRI order, stopping at the first
  tenant whose source did not answer, so a source that hangs does not hold start-up once per tenant.

`set_grants`, `create` and `restore` call `sync_roles` after their record write. `finish_deletion`
calls `drop_roles` after removing the record: what a failed drop leaves is inert (DEC-2). Start-up
calls `sync_all_roles` after the migrations, which covers role renames, a source newly switched on
and earlier failures.

### D-5 The OpenFGA adapter

`OpenFgaRoleSource(settings: OpenFgaSettings)` with `async aclose()`, in
`access/adapters/openfga.py` on `openfga-sdk` (extra `openfga`). Only a composition root imports it;
it imports no service.

- **Settings** `OpenFgaSettings` in the central settings, the group `openfga` of `ToolkitSettings`:
  `url` (required when used), `api_token` (optional secret, never logged), `timeout` (5 seconds),
  `store_prefix` (`rp`).
- **Stores**: one per tenant, `<store_prefix>-<first 40 hex of sha256(tenant IRI)>`. Deployments that
  share a server set different prefixes. Several stores of one name (two processes creating it) →
  the smallest id is used, `drop` removes all. Created by `sync` only. The adapter remembers a
  store's id and forgets it when the server no longer knows it.
- **Model**: types `user`, `tenant`, `aggregate`; relations `role_<name>` and `act_<action>`.
  `sync` writes a model only when the store's latest one lacks a declared relation, as the union of
  both, so relations are never removed. No model id is pinned: checks and writes use the latest, so
  replicas and a rolling upgrade need no shared state.
- **Ids** `user:<sha256 of the principal>`, `tenant:root`, `aggregate:<sha256 of the target IRI>`,
  never read back into IRIs. The access record's graph is an aggregate target like any other.
- **`confirmed`**: batch checks of the candidate grants, split at the server's per-request cap, at
  the higher consistency. A missing store or any item error → unavailable. It writes nothing.
- **`sync`**: read the store's tuples page by page; write the difference in chunks. It deletes only
  tuples of relations this process declared, so an older replica leaves a newer role's tuples. A
  conflict is raised; D-4 starts over.

Exact limits and signatures come from the spike (task 2.1) and may refine this list, not the port.

## Algorithm / approach

```text
request:  record -> CallerAccess(grants of principal) -> confirmed(source) -> policy.decide
write:    store record -> sync_roles(tenant)   (never fails the write)
start-up: migrations -> sync_all_roles()
```

| Record grants of Ana | Source holds | Effective |
|---|---|---|
| editor on T | editor on T | editor on T |
| editor on T | nothing (sync failed) | none: refused |
| none (just revoked) | editor on T (stale) | none: refused |
| none | nothing | none; no call made |

Idempotency: `sync` sets the content to the grants given, so replaying it changes nothing. `drop` of
a missing store succeeds. A request only reads.

### Anti-patterns
| Don't | Do instead | Why |
|---|---|---|
| Add a grant the source holds and the record does not | filter | DEC-2 |
| Fall back to the record when the source fails | 503 | DEC-5 |
| Filter Prohibitions through the source | leave them | dropping one gives more rights |
| Raise from a writer after the record is stored | log | DEC-4 |
| Import the adapter in entrypoints or services | composition root | layers |
| List the objects a user holds | check the candidates | truncated listings |
| Pin a model id in the process | use the latest model | a replica that never wrote one could not check |

## Invariants

Proposed, not confirmed (`inputs/qa.md`, Q5).

| Id | Invariant | Example | Write paths that can break it | Test |
|---|---|---|---|---|
| INV-1 | A caller's effective grants are a subset of the record's grants for them | holds: a stale tuple is not effective; breaks: a stale tuple allows a read | create: `TenantLifecycle.create`; update: `set_grants`; replace: `set_grants`; delete: `finish_deletion`; bulk or import: `restore`; internal: `sync_all_roles`, a source changed by hand | one property over all six: any record grants against any source content, `confirmed` answers a subset of the record (task 1.2) |
| INV-2 | After a writer returns with the source reachable, the source holds exactly the record's sourced grants of the declared relations | holds: a removed grant has no tuple; breaks: the creator of a new tenant has none | create: `create`; update: `set_grants`; replace: `set_grants`; delete: `finish_deletion`; bulk or import: `restore`; internal: `sync_all_roles` | one test per path: `set_grants` (1.6, add and remove), `create`, `restore`, `finish_deletion` (1.7), `sync_all_roles` (1.8) |
| INV-3 | A role source never changes a Prohibition, a ceiling or a slot rule | holds: a prohibited editor stays refused; breaks: the Prohibition is lost in filtering | create: none; update: none; replace: none; delete: none; bulk or import: none; internal: `confirmed` | the property of task 1.2 asserts everything but `grants` is unchanged |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| Source down or slow at a request | client error or timeout | 503; callers with no sourced grant in the tenant are unaffected |
| Source fails at an open event stream's refresh | `Gate.check` raises | the stream ends, as for a store failure; a reconnect answers 503 |
| Tenant has no store (its sync failed) | store lookup | 503 until the next sync |
| Sync fails after a record write | exception | 3 attempts, log ERROR, write succeeds; next write or start-up repairs |
| Source down at start-up | first tenant's sync fails | log ERROR, skip the rest, start |
| Two writers sync one tenant | version moved, or write conflict | start over, at most 3 attempts |
| More grants than one batch | grant count | split |
| Drop fails on tenant deletion | exception | log; the orphan store is inert |
| Role name the source cannot name | `declare` | `ValueError` naming the role, at wiring |
| Grant names a role undefined at its level | D-3 | not sourced; gives nothing, as today |

## Risks / Trade-offs

- RISK-1 `Gate.check` rates CRITICAL (every request passes it). → The change is inert without a
  source; the whole existing suite proves it.
- RISK-2 The server and SDK behaviour is assumed. → Spike first; the port does not depend on it.
- RISK-3 No consumer asks: a dependency and a container lane to maintain with no user. → Owner's
  call (Q1); recommended: deliver on demand.
- RISK-4 One store lookup (then remembered) and one more round trip per request for grant holders;
  answers are not cached. → Accept; client timeout.
- RISK-5 After a failed sync the new grantees are refused until the next write or a restart; a new
  tenant has nobody who can write, so a restart is the repair. → Accept; stated in the how-to.
- RISK-6 The tenant list is computed from the records, so it may list a tenant whose requests a
  lagging source then refuses. → Accept; stated in the how-to.
- RISK-7 Start-up reads and syncs every active tenant before serving. → Accept at today's tenant
  counts; a later EPIC moves it behind the start if a deployment measures it as too slow.

## Open Questions

Q1 to Q6 of `inputs/qa.md`, each planned on its recommendation.
