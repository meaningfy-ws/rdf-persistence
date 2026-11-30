<!-- Parents: issues #527 (a job reads collection members), #536 (testkit: hide one collection from
     a member), #529 (the tenant of a collaboration and a session); requirements `rp-reference-collections`
     "Membership can be given by a stored rule" and "A collaboration lists the collections a resource
     belongs to", `rp-service-api` "A consumer authorises a further aggregate by IRI". Consumer need
     (D-12): MWB2 change v2-05-target-and-fragments, tasks 3.4 (a re-validation job reads the members
     of a collection as the member who triggered it), 2.4 (the hidden branch of `collections_of`,
     tested without stubbing the toolkit) and 2.1 (the tenant a collaboration was opened for). -->

# EPIC: member-reads-for-jobs

## Appetite

SMALL. One stage, one PR. It touches the access entry of the kit, two read-only properties and one
testkit function; it reuses `Gate.check`, `Collaboration` and `kit.set_grants` as they are. No model
change, no `make generate`, no adapter change. Golden-thread parents: issues #527, #536, #529; the
requirements named in the comment above. Seeds: `inputs/seed.md`; questions: `inputs/qa.md`.

## Why

A background job that acts for a member (it was queued by that member's request and runs later in a
worker, with no token) cannot read the members of a reference collection: `kit.collaboration` takes
only an `Authorised` that `require` or `require_aggregate` answered from a bearer token, and the
privileged identity a job once used was removed in v0.15 (#410). The job can open
`kit.session(tenant, principal)`, but a session lists no members, and reading `has_part` from the
stored collection misses the members its rule selects and applies no access filter: the job would
silently disagree with the routes. A consumer's tests cannot reach the hidden branch of
`collections_of` without stubbing the toolkit, because no public helper hides one aggregate from
one principal, and the obvious way to write a Prohibition (on the aggregate IRI) forbids nothing.
And a service holding a collaboration must be handed its tenant a second time.

## Solution outline

- **A job asks for its principal's access as a request does.** `ServiceKit.require_principal(tenant,
  principal, action)` answers an `Authorised` after the same check a request gets (`Gate.check`:
  the principal's stored grants and prohibitions, read now), with no global role. The job passes it
  to `kit.collaboration` and reads `members` and `collections_of` exactly as a route does.
- **Trusted code names the principal.** No token is verified: the method trusts its caller, as
  `kit.session(tenant, principal)` already does. The docs say where the principal must come from.
- **The tenant is a property.** `Collaboration.tenant` and `Session.tenant`, read-only.
- **The testkit hides one aggregate from one principal.** `prohibit(kit, tenant, principal, target)`
  adds a Prohibition on the target's graph through the public `kit.set_grants`.

The PLAN: [`design.md`](design.md) (D-1 to D-6, the error matrix, the risks) and
[`tasks.md`](tasks.md).

## Key decisions

Each decision below was proposed by the planner (owner away) and **accepted by the owner on
2026-11-29, as recommended**; evidence in `inputs/qa.md` (the question named).

- **DEC-1** (Q-1): `ServiceKit.require_principal(tenant: str, principal: str, action: Action) ->
  Authorised`, `tenant` an IRI (as `kit.session` takes it). It is `Gate.check(caller, tenant,
  tenant, action)` then `Gate.authorised`, `checked_target` the tenant IRI. The answer is an
  `Authorised` like any other: `kit.collaboration` and `kit.authorise` take it unchanged.
  *Rejected:* `kit.job_collaboration` (a second opener, no `Authorised` for `authorise`);
  `Session.members` (the session holds no access; the member filter written twice, a layer down);
  an `Authorised` carried in the job payload (stale grants, built by hand); a privileged identity
  (#410).
- **DEC-2** (Q-2): No proof beyond the caller's trust. `require_principal` verifies no token; it
  trusts the code that calls it, as `kit.session` does, and checks the principal's stored grants
  at the time of the call, so a principal who lost access since the job was queued is refused.
  The docs say: pass a principal a verified request gave you, never one read from outside input.
  No HTTP route calls it. *Rejected:* a signed job ticket (a key, an expiry and a format to keep,
  between two parts of the same trusted process).
- **DEC-3** (Q-3): The job's caller holds no global role (`global_roles=[]`): a principal who
  reads only through a role of its token is refused, as the assignee release counts no token role.
  *Rejected:* roles passed by the caller (a system role claimed with no token).
- **DEC-4** (Q-4): A job sees what a request sees. `hidden_count` counts the hidden members the
  collection names, never those its rule only selects (`rp-reference-collections`). #527's first
  acceptance is restated accordingly (`features/member_reads_for_jobs.feature`); its issue gets a
  comment saying so. *Rejected:* counting rule members for jobs.
- **DEC-5** (Q-5): `Collaboration.tenant` and `Session.tenant` are read-only `str` properties:
  the tenant IRI the object was opened for (an application session answers the application IRI).
  For any `Authorised` `checked`, `collaboration.tenant == checked.caller_access.tenant`.
- **DEC-6** (Q-6, Q-7): `rdf_persistence.testkit.prohibit(kit, tenant, principal, target,
  action=Action.READ) -> str` adds one Prohibition, on `target`'s graph IRI (the tenant IRI when
  `target` is the tenant), keeping every grant and prohibition, through `kit.set_grants` with the
  toolkit principal; it answers the record's version. A lazy public name of the testkit. The
  members of a prohibited collection answer `Forbidden`, as today. *Rejected:* a fake access
  store (there is none to extend; it would drift from `AccessRules`); docs only (the graph-IRI
  trap stays).

## Rabbit-holes

- `require_principal` must not grow a second access check: it calls `Gate.check`, so a later
  change of the check (the candidate `fine-grained-access`) reaches jobs and requests alike.
- `prohibit` must not write the access record itself: through `kit.set_grants` only, so the
  record's version, its validators and the assignee release behave as in production.
- `Session.tenant` must not become a setter, nor be used inside the session in place of `_tenant`:
  the property is for callers; a refactor of the session's own reads is out of scope.

## No-gos

- Verifying a job's principal cryptographically (a signed ticket) (DEC-2). Trigger: a consumer
  runs its jobs outside the process that verified the request (another service, another trust
  domain).
- Global roles for jobs (DEC-3). Trigger: a consumer needs a job to act on a system role; then a
  decision on how a job proves one.
- A members read on `Session` (DEC-1), or a `job_collaboration` opener.
- Counting rule-only hidden members (DEC-4).
- A fake access store, or `prohibit` for grants (a test grants through `kit.set_grants`).

---

## What Changes

- `ServiceKit.require_principal(tenant, principal, action)` (new): an `Authorised` for trusted code
  acting as a principal, without a token.
- `Collaboration.tenant`, `Session.tenant` (new, read-only).
- `rdf_persistence.testkit.prohibit(kit, tenant, principal, target, action=Action.READ)` (new).
- `kit.collaboration`'s docstring names `require_principal` among the answers it takes.
- Docs: reading members from a background job; the trust `require_principal` asks; hiding one
  aggregate in a test.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: two ADDED requirements, "Trusted code acts as a principal without a token" and
  "A collaboration and a session name their tenant".
- `rp-testkit`: one ADDED requirement, "A test prohibits one aggregate for one principal".

## Impact

`rdf_persistence/api/entrypoints/kit.py`, `rdf_persistence/collaboration/services/collaboration.py`,
`rdf_persistence/persistence/services/session.py`, `rdf_persistence/testkit/{__init__,access}.py`
(`access.py` new); tests under `tests/unit/{api,collaboration,persistence,testkit}`,
`tests/feature/member_reads_for_jobs.feature` and its step file; `tests/audit/scenario-map.csv`;
docs `howto/reference-collections.adoc`, `user-manual/access.adoc`, `user-manual/test.adoc`;
`CHANGELOG.md`. No model change, no `make generate`, no adapter change, no file under an
`rp-manifest.json` `inputs`.

## Delivered

Reconciled with what was built (P-0004), 2026-11-30.

| Shaped | Delivered | PR |
|---|---|---|
| `ServiceKit.require_principal` (DEC-1 to DEC-3) | As shaped: `Gate.check` then `Gate.authorised`, `global_roles=[]` | #547 |
| `Collaboration.tenant`, `Session.tenant` (DEC-5) | As shaped, read-only | #547 |
| `testkit.prohibit` (DEC-6) | As shaped; a private `_scope` helper resolves the target | #547 |
| `hidden_count` unchanged (DEC-4) | As shaped; #527 commented | #547 |
| Docs (D-4) | As shaped, plus the regenerated public-API reference partial | #547 |

**What Changes, Capabilities:** as listed above; the two `rp-service-api` and one `rp-testkit`
ADDED requirements hold of the code, each scenario mapped to its test in
`tests/audit/scenario-map.csv`.

**Impact, as delivered:** as listed, except that the tests sit under `tests/unit/{api,persistence,
testkit}` (none under `tests/unit/collaboration`: `Collaboration.tenant` is tested through the kit
in `tests/unit/api/test_collaboration_tenant.py`), and
`docs/modules/ROOT/partials/reference/public-api.adoc` was regenerated for the new public names.

**Promised and not delivered:** none. *It SHALL work over real stores* (`rp-testkit`) holds by
construction (every write goes through `kit.set_grants`); no container test of `prohibit` was
planned or added (`design.md`, *Review findings*, under the floor).
