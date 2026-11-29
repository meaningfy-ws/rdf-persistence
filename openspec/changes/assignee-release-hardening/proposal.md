<!-- Parents: issue #460 (follow-ups of workflow-assignees, #426, PRs #443 and #458; archive
     2026-11-28-workflow-assignees). Consumer need: MWB2 adds members through `Tenancy.set_grants`
     (mwb2/services/members.py) and drops roles by migration (v2-06-roles-and-workflow D-2); its
     v2-06-cm-assignees adopts the assignees. -->

# EPIC: assignee-release-hardening

## Appetite

MEDIUM. One stage, one PR. Golden-thread parents: issue #460 (all four sections), which carries
the findings left under the floor of `workflow-assignees` (#426; archive
`2026-11-28-workflow-assignees`, its D-6, D-18, D-23, RISK-2, RISK-3); `rp-workflow` "Losing read
access releases an assignment"; `rp-observability` "The toolkit's own work is traced". Consumer
need: the first consumer changes members through `Tenancy.set_grants` and drops roles by
migration, so today its assignees are never released (`inputs/qa.md` Q-1).

## Why

`workflow-assignees` promised that an assignee is released when it can no longer read the work,
but only one of the three paths that change grants keeps the promise, the release can be called
with a forged access record, it swallows a dead database and programming errors alike, and a
failure is one warning no monitor sees. Its reviews also left tests unwritten and code repeated.
The first consumer adopts assignees next (`v2-06-cm-assignees`), on exactly the paths that do not
release: this is the moment to close them.

## Solution outline

- **Every grants path releases.** `ServiceKit.set_grants` sets the grants, then releases; the
  grants route calls only it. A start-up that applied a migration's `grant_roles` releases on
  every active tenant once the tenants are migrated.
- **The release is a system act no one else can trigger.** It leaves the `Collaboration` facade;
  only `ServiceKit.release_assignees` calls it, with the record it reads itself through one public
  tenancy function.
- **It fails narrowly and visibly.** A refused root is logged and left; a dead store aborts the
  tenant's release, logged once with its traceback at the boundary; each tenant's release is a span
  that turns ERROR when it aborts or leaves a root.
- **The gaps are tested**, the repeated code is said once, and the docs say who authorises and what
  a token-role reader gets.

The PLAN: [`design.md`](design.md) (decisions D-1 to D-9, the error matrix, the risks) and
[`tasks.md`](tasks.md).

## Key decisions

Each decision below was **decided by the lead for the developer on 2026-11-28 (owner away)**;
evidence in `inputs/qa.md` (the question named); revisit at sign-off.

- **DEC-1**: Scope is every point of #460. Points not fixed are decided here or in
  `design.md#d-9` with their reason; none is silently dropped. *Rejected:* fixing §1 only.
- **DEC-2** (Q-1, Q-2): `ServiceKit.set_grants(tenant, grants, if_version, principal) -> str`,
  the signature of `Tenancy.set_grants`, sets the grants and then calls `release_assignees`; a
  release failure is logged at ERROR and the new version is still returned. The router calls only
  it. `Tenancy.set_grants` stays as it is and says it releases nothing. *Rejected:* releasing
  inside `Tenancy` (layering), documenting only (the consumer's path).
- **DEC-3** (Q-3): A start-up that applied a migration holding `grant_roles` to the system database
  releases on every `active` tenant not set aside, after `migrate_tenants`; it never stops the
  start-up. *Rejected:* releasing on every start-up; documenting only.
- **DEC-4** (Q-4): `Collaboration.release_unreadable` is removed (**BREAKING**, no known caller);
  `Assignments.release_unreadable` has one caller, `ServiceKit.release_assignees`, pinned by a
  test. *Rejected:* deriving the record inside `Assignments`.
- **DEC-5** (Q-5, Q-6): `_release_root` retries a `Conflict` once (a `KeyConflict` is no race and
  is left at once); leaves a root on `KeyConflict`, `Forbidden`, `InvalidBody`, pydantic
  `ValidationError`, `InvalidIri`, `StoredDataInvalid` or `RuleRefusal` (WARNING, `error.type`, no
  `exc_info`: their text can quote tenant data); skips a root deleted meanwhile; lets anything else abort the
  tenant's release, logged once at the boundary with `exc_info`. *Rejected:* `exc_info` on the
  per-root record.
- **DEC-6** (Q-7): A failed release is seen through a span `rp.assignees.release` per tenant,
  status ERROR when it aborts or leaves a root, and the ERROR record at the boundary. No metric.
  *Rejected:* a metric (the toolkit has none; a capability of its own), a bus event.
- **DEC-7** (Q-8): The scan's graph is not reused and the scan is not narrowed (No-gos).
- **DEC-8** (Q-9): The race between `assign` and a grants change is documented, not closed.
  *Rejected:* a re-check inside the commit (cannot close it), a post-commit re-read (a query per
  added principal on every `assign`).
- **DEC-9**: `Tenancy.caller_access(record)` is the one public way to build a `CallerAccess` from
  a whole `TenantAccess`; the kit and `visible_tenants` use it.
- **DEC-10** (Q-12): `access.adoc` says the caller of `ServiceKit.set_grants` or
  `release_assignees` authorises first; they check no right.
- **DEC-11** (Q-12): The RISK-3 wording becomes: refused when another names it, may take the work
  itself, released by the next change of grants.
- **DEC-12** (Q-10): The history of an aggregate added again at the same IRI stays as documented,
  for `assignments` as for `transitions`.
- **DEC-13** (Q-11): A Prohibition of `modify` still blocks an assignee from dropping itself.

## Rabbit-holes

- The release and the grant change live in two databases: nothing here makes them atomic; the
  idempotent recomputation stays the repair (`workflow-assignees` RISK-1).
- The refactors of #460 §3 must change no behaviour; a refactor that needs a test changed is a
  defect of the refactor (`design.md#d-8`).
- `ruff`'s `PLR0913` waiver is per file: removing it for `assignments.py` and `workflows.py` must
  leave a line-level `noqa` only on constructors and on the `WriteGuard.prepare` port, never on a
  private helper.

## No-gos

- Reusing the scan's graph without its version, or narrowing the scan (DEC-7). Trigger: a grants
  request on a real tenant slower than the request timeout, or the move of the release to the bus
  (`workflow-assignees` RISK-4).
- An OpenTelemetry metric (DEC-6). Trigger: a consumer asks for toolkit metrics; one change then
  adds a meter for every toolkit step.
- Detecting a change of the roles file between deploys, or releasing after a restore (Q-1 d, e):
  both stay documented; the consumer calls `release_assignees`.
- Closing the assign/grants race (DEC-8). Trigger: a consumer reports an assignee left unreadable.
- Scoping the history by creation time (DEC-12). Trigger: a consumer that re-adds aggregates at
  the same IRI and needs the histories split; then `transitions` and `assignments` change together.
- Releasing inside `Tenancy.set_grants`, or making `kit.tenancy` private.

---

## What Changes

- `ServiceKit.set_grants` (new); the grants route calls it. The route's failure record becomes
  ERROR (was WARNING); its step and the 200 answer are unchanged.
- The start-up releases after a migration's `grant_roles`.
- **BREAKING**: `Collaboration.release_unreadable` is removed; use `ServiceKit.release_assignees`.
- `ServiceKit.release_assignees` does nothing on a tenant that is not `active`; a dead store aborts
  it instead of one warning per root.
- `Tenancy.caller_access(record)` (new, public).
- A span `rp.assignees.release` per tenant release.
- The listing's IRI filter check reuses `is_absolute_iri` (D-18): a filter IRI holding a Unicode
  space other than the ASCII ones is queried, no longer refused.
- Tests, refactors and docs of #460 §2 to §4.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-workflow`: "Losing read access releases an assignment" (every path, failure handling),
  "An assignee may read the aggregate" (the token-role reader), "A person's queue is one listing"
  (what the caller may not read).
- `rp-observability`: "The toolkit's own work is traced" (the release span).

## Impact

`rdf_persistence/api/entrypoints/{kit,router,service}.py`,
`rdf_persistence/collaboration/services/{assignments,collaboration,transitions,workflows,aggregate_activities}.py`,
`rdf_persistence/tenancy/services/{tenancy,migration_runner}.py`,
`rdf_persistence/persistence/services/listing.py`, `rdf_persistence/schema/services/vocabulary.py`,
`ruff.toml`; tests under `tests/unit/{api,collaboration,tenancy,persistence}` and
`tests/feature/assignees.feature`; `tests/audit/scenario-map.csv`; docs
`user-manual/access.adoc`, `howto/workflow.adoc`; `CHANGELOG.md`. No model change, no
`make generate`, no adapter change.

## Delivered (reconciled 2026-11-29, PR #512)

Delivered as shaped: DEC-1 to DEC-13 hold, and the developer confirmed them at sign-off
(`evidence/signoff.md`). What the delivery added or changed, recorded in `design.md` D-10 to D-16:

- D-2's work (the kit builds the release from the whole record) moved into task 1.3, so no commit
  shipped a release against the caller's own record (D-12).
- `_store` takes the `Assignment` record instead of a new dataclass, which the model guard refuses
  (D-13).
- `Assignments.release_unreadable()` takes no argument, and `Assignments` no longer takes `iris`.
  `migrate_shared` returns whether a system-database migration carried `grant_roles`, and
  `migrate_database` returns the migrations it applied (internal signatures).
- Review fixes (D-15): the start-up release also survives a failed listing of the tenants; the
  span is listed in `howto/observability.adoc` (an extra page under Impact).
- The CRITICAL impact rating, by breadth of the 1.2 refactor, was accepted by the developer
  (D-16).

Not delivered, as decided: the No-gos above; the findings under the floor of D-15.
