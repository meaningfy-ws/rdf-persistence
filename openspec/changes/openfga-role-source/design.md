> Derives from: EPIC `openfga-role-source` (`proposal.md`, DEC-1 to DEC-5)

## Context

Code read on `develop` at `92a191876`.

- The request check is `Gate.check` (`api/entrypoints/auth.py`): `load_caller_access` reads the
  tenant's access record with the caller's grants, then the policy decides. HTTP, MCP and GraphQL
  go through it. The one other lookup of a principal's grants is collaboration's `access_of`
  (`api/entrypoints/kit_collaboration.py`).
- Grant writers: `AccessRecords.set_grants`, `TenantLifecycle.create`, `TenantRestore.restore`,
  system-database migrations that rename or drop roles, and `TenantLifecycle.finish_deletion`
  (removes the record).
- `AccessPolicy.rules` (an `AccessRules`) already reaches the tenancy, hence `AccessRecords`.
- The design of `fine-grained-access` (D-7, § 3) is superseded here: it revoked in OpenFGA before
  the record write, listed objects, and added a selector setting. Its race (a slow resync re-adding
  a revoked tuple, a crash leaving it for good) is closed by DEC-2.

## Goals / Non-Goals

**Goals:** the `rp-access` delta; no change in behaviour without a role source.

**Non-Goals:** the No-gos of the EPIC.

## Decisions

### D-1 The port

`access/adapters/ports.py`, a `Protocol` named `RoleSource`:

| Method | Does | I/O |
|---|---|---|
| `declare(tenant_roles, aggregate_roles)` | remembers the role names of the policy | none |
| `async confirmed(tenant, principal, grants) -> list[Grant]` | the subset of `grants` the source holds | yes; raises `RoleSourceUnavailable` |
| `async sync(tenant, grants)` | makes the tenant's content equal `grants` | yes; raises |
| `async drop(tenant)` | removes the tenant's content | yes; raises |

`RoleSourceUnavailable` subclasses `StoreUnavailable`, so it answers 503 through the existing
mapping (DEC-5).

### D-2 Attachment (DEC-3)

`AccessRules.with_role_source(source)` returns a copy carrying the source, after calling
`source.declare(...)` with `roles_at(tenant)` and `roles_at(aggregate)`; `AccessRules.role_source`
reads it (`None` by default); `with_iris` keeps it. `AccessPolicy.with_role_source(source)` returns
`self.with_rules(self.rules.with_role_source(source))`. A composition root builds the policy, calls
it and passes the result as `rules=`.

### D-3 Confirm (DEC-2)

A new module `access/services/role_source.py`: `async confirmed(source, access, principal)
-> CallerAccess`. With no source, or no grant of the principal, it returns `access` and makes no
call. Else it returns `access` with `grants` replaced by the source's answer, intersected with
`access.grants`. `Gate.check` and `access_of` call it after `load_caller_access`, which does not
change.

### D-4 Sync (DEC-1, DEC-4)

In `AccessRecords`, which already holds the rules:

- `sync_roles(tenant)`: read record and version; `source.sync(tenant, grantable grants)`; read the
  version again; repeat if it moved, at most 3 times. A grant naming an undefined or system-only
  role is left out. Any failure, and a third moved version, is logged at ERROR with the tenant;
  it never raises.
- `drop_roles(tenant)`: `source.drop`, failures logged; it never raises.
- `sync_all_roles()`: `sync_roles` for every active tenant.

`set_grants`, `create` and `restore` call `sync_roles` after their record write. `finish_deletion`
calls `drop_roles` after removing the record: what a failed drop leaves is inert (DEC-2). Start-up
calls `sync_all_roles` after the migrations, which covers role renames, a source newly switched on
and every earlier failure.

### D-5 The OpenFGA adapter

`access/adapters/openfga.py` on `openfga-sdk` (extra `openfga`), imported by the composition root
only; it imports no service.

- One store per tenant, named `rp-<sha256 of the tenant IRI>`; several stores of one name (two
  processes creating it) → the smallest id is used, `drop` removes all.
- Types `user`, `tenant`, `aggregate`; relations `role_<name>` and `act_<action>`, from `declare`.
- Ids `user:<sha256 of the principal>`, `tenant:root`, `aggregate:<sha256 of the target IRI>`; ids
  are never read back into IRIs. The access record's graph is an aggregate target like any other.
- `confirmed`: one batch check of exactly the candidate grants, at the server's higher consistency,
  with the model id the process wrote. A missing store or any item error → unavailable.
- `sync`: read the store's tuples page by page, write the difference in chunks; a conflict from a
  concurrent writer is retried once, then raised.
- Settings `OpenFgaSettings` (url, API token, timeout) in the central settings, as the group
  `openfga` of `ToolkitSettings`; the token is a secret and is never logged.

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

Idempotency: `sync` sets the content to the record's grants, so replaying it changes nothing.
`drop` of a missing store succeeds. A request only reads.

### Anti-patterns
| Don't | Do instead | Why |
|---|---|---|
| Add a grant the source holds and the record does not | intersect | DEC-2 |
| Fall back to the record when the source fails | 503 | DEC-5 |
| Filter Prohibitions through the source | leave them | dropping one gives more rights |
| Raise from a writer after the record is stored | log | DEC-4 |
| Import the adapter in entrypoints or services | composition root | layers |
| List the objects a user holds | check the candidates | truncated listings |

## Invariants

Proposed, not confirmed (`inputs/qa.md`, Q5).

| Id | Invariant | Example | Write paths that can break it | Test |
|---|---|---|---|---|
| INV-1 | A caller's effective grants are a subset of the record's grants for them | holds: stale tuple, not effective; breaks: stale tuple allows a read | create: `TenantLifecycle.create`; update: `set_grants`; replace: none (grants change only through `set_grants`); delete: `finish_deletion`; bulk or import: `restore`; internal: start-up sync and migrations, a source changed by hand | one property test of `confirmed` over arbitrary record and source sets (task 1.1); it covers every path, since none can reach the decision except through it |
| INV-2 | After a writer returns with the source reachable, the source holds exactly the record's grantable grants of the tenant | holds: a removed grant has no tuple; breaks: the creator of a new tenant has none | create: `create`; update: `set_grants`; replace: none (as above); delete: `finish_deletion`; bulk or import: `restore`; internal: `sync_all_roles` after migrations | one test per path, tasks 1.5 and 1.6 |
| INV-3 | A role source never changes a Prohibition, a ceiling or a slot rule | holds: a prohibited editor stays refused; breaks: the Prohibition is lost in filtering | create, update, replace, delete, bulk or import: none (the filter only reads); internal: `confirmed` | task 1.1 and the parity matrix, task 2.5 |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| Source down or slow at a request | client error or timeout | 503; callers with no grant in the tenant are unaffected |
| Tenant has no store (its sync failed) | store lookup | 503 until the next sync |
| Sync fails after a record write | exception | log ERROR, write succeeds; next write or start-up repairs |
| Source down at start-up | exception per tenant | log ERROR, start anyway |
| Two writers sync one tenant | record version moved | sync again, at most 3 times |
| Concurrent duplicate tuple write | server conflict | retry once |
| Drop fails on tenant deletion | exception | log; the orphan store is inert |
| Role name the source cannot name | `declare` | `ValueError` naming the role, at wiring |
| Grant names an undefined role | `AccessRules.grantable` | left out of the sync; it gives nothing today either |

## Risks / Trade-offs

- RISK-1 `Gate.check` rates CRITICAL (every request passes it). → The change is inert without a
  source; the whole existing suite proves it.
- RISK-2 The server and SDK behaviour is assumed. → Spike first; the port does not depend on it.
- RISK-3 No consumer asks: a dependency and a container lane to maintain with no user. → Owner's
  call (Q1); recommended: deliver on demand.
- RISK-4 One more round trip per request for grant holders, no cache. → Accept; client timeout.
- RISK-5 After a failed sync the new grantees are refused until the next write or a restart; a new
  tenant has nobody who can write, so a restart is the repair. → Accept; stated in the how-to.
- RISK-6 The tenant list is computed from the records, so it may list a tenant whose requests a
  lagging source then refuses. → Accept; stated in the how-to.

## Open Questions

Q1 to Q6 of `inputs/qa.md`, each planned on its recommendation.
