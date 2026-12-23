> Derives from: EPIC `openfga-role-source` (`proposal.md`, DEC-1 to DEC-7)

**Delivery waits for a consumer's request** (DEC-6). Re-read the Context against the code then.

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

## Goals / Non-Goals

**Goals:** the `rp-access` delta; no change in behaviour without a role source.

**Non-Goals:** the No-gos of the EPIC.

## Decisions

### D-1 The port

`access/adapters/ports.py`, a `Protocol` named `RoleSource`:

| Method | Does | I/O |
|---|---|---|
| `async confirmed(tenant, principal, grants) -> list[Grant]` | the subset of `grants` the source holds | reads only |
| `async sync(tenant, grants)` | makes the tenant's content equal `grants` | reads and writes |
| `async drop(tenant)` | removes the tenant's content | writes |

`RoleSourceUnavailable`, in `core/domain/exceptions.py`, subclasses `StoreUnavailable`, so it
answers 503 through the existing mapping (DEC-5). `confirmed` raises it for every failure. `sync`
and `drop` raise it when the source cannot be reached (connection, timeout, server error) and let
any other failure (a refused or conflicting write) pass as it is.

### D-2 Attachment (DEC-3)

`AccessRules.with_role_source(source)` returns a copy carrying the source; `AccessRules.role_source`
reads it (`None` by default); `with_iris` keeps it. `AccessPolicy.with_role_source(source)` returns
`self.with_rules(self.rules.with_role_source(source))`. A composition root builds the policy from its
policy file (`load_policy`, then `AccessPolicy.from_document`), calls it and passes the result as
`rules=`.

### D-3 Confirm (DEC-2)

A new module `access/services/role_source.py`: `async confirmed(source, access, principal)
-> CallerAccess`. With no source, or no grant of the principal, it returns `access` and makes no
call. Else it asks the source about the principal's grants and drops those not in its answer. It
never adds one, and changes nothing but `grants`.

`Gate.check` and `access_of` call it after `load_caller_access`, which does not change. Every grant
goes through the source, a grant of an undefined role included: it gives nothing, as today.

### D-4 Sync (DEC-1, DEC-4)

In `AccessRecords`, which already holds the rules. With no role source, `sync_roles`, `drop_roles`
and `sync_all_roles` return at once, reading nothing (`sync_roles` answers True).
`sync_roles(tenant) -> bool` answers False only when the source could not be reached, and never
raises:

1. Read the record and its version. No record → True, nothing to do.
2. `source.sync(tenant, record.grants)`.
3. Read the version again. Unchanged → True.

`RoleSourceUnavailable` is not retried: it logs ERROR with the tenant and answers False, so a
hanging source costs a write or a start-up one `timeout`. Any other exception, or a moved version,
starts over at 1, at most 3 attempts; after the third it logs ERROR with the tenant and the reason
(the exception, or "the record kept moving") and answers True.

- `drop_roles(tenant)`: `source.drop`, failures logged; it never raises.
- `sync_all_roles()`: `sync_roles` for every active tenant, in IRI order; it stops at the first
  False, so a source that is down does not hold start-up once per tenant. A tenant that fails for
  any other reason is logged and the pass goes on.

`set_grants`, `create` and `restore` call `sync_roles` after their record write. `finish_deletion`
calls `drop_roles` after removing the record: what a failed drop leaves is inert (DEC-2). Start-up
calls `sync_all_roles` after the migrations, which covers role renames, a source newly switched on
and earlier failures.

### D-5 The OpenFGA adapter

`OpenFgaRoleSource(settings: OpenFgaSettings)` with `async aclose()`, in
`access/adapters/openfga.py` on `openfga-sdk` (extra `openfga`). Only a composition root imports it,
from `rdf_persistence.access.adapters.openfga` (not from the top-level package, which must import
without the extra); it imports no service.

- **Settings** `OpenFgaSettings` in the central settings, the group `openfga` of `ToolkitSettings`,
  so `RP_OPENFGA__URL` and its siblings: `url` (optional; the adapter's constructor raises
  `ValueError` without it), `api_token` (optional secret, never logged), `timeout` (5 seconds),
  `store_prefix` (`rp`).
- **Stores**: one per tenant, `<store_prefix>-<first 40 hex of sha256(tenant IRI)>`. Deployments that
  share a server set different prefixes. Created by `sync` only, which lists the name again after
  creating it and uses the smallest id (ids are ordered by creation time, so two creators agree);
  `drop` removes all of the name. The adapter remembers a store's id and forgets it when the server
  no longer knows it: that call fails as any other, the next looks the store up.
- **Model**: one fixed model for every deployment and release: type `user`, type `grant` with the
  relation `holder: [user]`. `sync` writes it to a store that has no model. No role name is in it, so
  a new, renamed or dropped role changes tuples only; no model id is pinned.
- **Tuples**: `user:<sha256 of the principal>` `holder` `grant:<sha256 of the JSON array [kind, name,
  target]>`, where kind is `role` or `action`. One per grant of the record, never read back.
- **`confirmed`**: batch checks of the grants' tuples, split at the server's per-request cap, at the
  higher consistency. A missing store or any item error → unavailable. It writes nothing.
- **`sync`**: read all the store's tuples page by page; write the difference in chunks.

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
| Give each role a relation in the model | the fixed model | replicas would overwrite each other's models |

## Invariants

Confirmed by the owner, with the six scenarios of the `rp-access` delta (2026-12-23: "Accept all
six, plan only"; `inputs/qa.md` § Round 1, Q5). INV-2 was since made precise
(`evidence/decisions-log.md`).

| Id | Invariant | Example | Write paths that can break it | Test |
|---|---|---|---|---|
| INV-1 | A caller's effective grants are a subset of the record's grants for them | holds: a stale tuple is not effective; breaks: a stale tuple allows a read | create: `TenantLifecycle.create`; update: `set_grants`; replace: `set_grants`; delete: `finish_deletion`; bulk or import: `restore`; internal: `sync_all_roles`, a source changed by hand | one property over all six: any record grants against any source content, `confirmed` answers a subset of the record (task 1.2) |
| INV-2 | After a writer returns and its sync succeeded (the source up and accepting), the source holds exactly the record's grants; a failed sync or drop is logged instead (DEC-4) | holds: a removed grant has no tuple; breaks: the creator of a new tenant has none | create: `create`; update: `set_grants`; replace: `set_grants`; delete: `finish_deletion`; bulk or import: `restore`; internal: `sync_all_roles` | one test per path: `set_grants` (1.6, add and remove), `create`, `restore`, `finish_deletion` (1.7), `sync_all_roles` (1.8) |
| INV-3 | A role source never changes a Prohibition, a ceiling or a slot rule | holds: a prohibited editor stays refused; breaks: the Prohibition is lost in filtering | create: none; update: none; replace: none; delete: none; bulk or import: none; internal: `confirmed` | the property of task 1.2 asserts everything but `grants` is unchanged |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| Source down or slow at a request | client error or timeout | 503; callers with no grant in the tenant are unaffected |
| Source fails at an open event stream's refresh | `Gate.check` raises | the stream ends, as for a store failure; a reconnect answers 503 |
| Tenant has no store (its sync failed) | store lookup | 503 until the next sync |
| Sync fails after a record write | exception | log ERROR, write succeeds (one attempt if unreachable, else 3); next write or start-up repairs |
| Source down at start-up | `sync_roles` answers False | skip the rest, start |
| One tenant's write is refused at start-up | other exception | log ERROR, go on to the next tenant |
| Two writers sync one tenant | version moved, or write conflict | start over, at most 3 attempts |
| Two processes create one tenant's store | several stores of one name | smallest id |
| More grants than one batch | grant count | split |
| Drop fails on tenant deletion | exception | log; the orphan store is inert |

## Risks / Trade-offs

The owner accepted RISK-1 to RISK-7 (2026-12-23: "Accept all six, plan only").

- RISK-1 `Gate.check` rates CRITICAL (every request passes it). → The change is inert without a
  source; the whole existing suite proves it.
- RISK-2 The server and SDK behaviour is assumed. → Spike first; the port does not depend on it.
- RISK-3 No consumer asks: a dependency and a container lane to maintain with no user. → Delivery
  waits for a consumer's request (DEC-6).
- RISK-4 One store lookup (then remembered) and one more round trip per request for grant holders;
  answers are not cached. → Accept; client timeout.
- RISK-5 After a failed sync the new grantees are refused until the next write or a restart; a new
  tenant has nobody who can write, so a restart is the repair. → Accept; stated in the how-to.
- RISK-6 The tenant list and its `allowed_actions` are computed from the records, so it may offer
  what a request to a lagging source then refuses. → Accept; stated in the how-to.
- RISK-7 Start-up reads and syncs every active tenant before serving. → Accept at today's tenant
  counts; a later EPIC moves it behind the start if a deployment measures it as too slow.

## Open Questions

None for the owner (`inputs/qa.md`, answered). The server and SDK facts of D-5 are settled by the
spike, task 2.1.
