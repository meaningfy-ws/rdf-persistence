# Design: member-reads-for-jobs

> Derives from: EPIC `member-reads-for-jobs` (`proposal.md`, issues #527, #536, #529). Its DEC-1 to
> DEC-6 are cited, not restated. Planning decisions are D-n, each a heading (`design.md#d-1`, …).

## Context

Code facts, read on `develop` at `9eed2ea1` (v0.20.0):

More evidence per question in `inputs/qa.md`.

- `kit.require` (`api/entrypoints/kit.py` l.450) = `Gate.check(caller, tenant, tenant, action)`
  (`api/entrypoints/auth.py` l.43-57: `load_caller_access`, then `rules.require`) +
  `Gate.authorised` (l.73-81). `kit.collaboration` (l.669-682) takes any `Authorised`;
  `kit.session` (l.825) checks nothing.
- `AccessRules.require` (`access/services/access.py` l.251-273): `NotFound` (tenant not active,
  nothing visible), `Forbidden` (Prohibition, action missing). A Prohibition matches the tenant
  IRI or the aggregate's graph IRI (`_scope`, l.363-369; `graph_iri`, `iris/domain/layout.py`
  l.54), never the aggregate IRI.
- `ReferenceCollections._listed` (`collaboration/services/reference_collections.py` l.354-359)
  counts hidden named members only. `Collaboration` keeps `_access` (`collaboration.py` l.63);
  `Session` keeps `_tenant` (`persistence/services/session.py` l.664).
- `kit.set_grants` (`kit.py` l.722), `Tenancy.get` (`tenancy/services/tenancy.py` l.709),
  `Tenancy.toolkit` (l.351). Testkit names load lazily through `_LAZY_NAMES`.

## Goals / Non-Goals

**Goals:** the three ADDED requirements of `specs/rp-service-api/spec.md` and
`specs/rp-testkit/spec.md`, and the scenarios of `features/member_reads_for_jobs.feature`, in one
stage.

**Non-Goals:** the EPIC's No-gos; any model change; any change to what `members` or
`collections_of` answer.

## Decisions

### D-1

**`ServiceKit.require_principal`** (DEC-1, DEC-2, DEC-3), in `kit.py` beside `require`:

```python
async def require_principal(self, tenant: str, principal: str, action: Action) -> Authorised:
    caller = VerifiedCaller(principal=principal, global_roles=[])
    access = await self.gate.check(caller, tenant, tenant, action)
    return self.gate.authorised(caller, access, tenant)
```

Its docstring says: for trusted code that acts for a principal without a request (a background
job); it verifies no token and trusts its caller to name a principal that a verified request gave
it; the grants are read at the call; no global role counts. `Raises`: `NotFound` (no access record,
tenant not active, the principal sees nothing of it, or `tenant` is not a tenant IRI),
`Forbidden` (a Prohibition of `action` on the tenant, or `action` not permitted).

`kit.collaboration`'s docstring becomes: "``authorised`` must be the answer of ``require``,
``require_aggregate``, ``require_principal`` or ``authorise``, never one built by hand".

### D-2

**`Collaboration.tenant`** (DEC-5): a `@property` returning `self._access.tenant`, docstring "The
IRI of the tenant this collaboration was opened for." **`Session.tenant`**: a `@property`
returning `self._tenant`, docstring "The IRI of the tenant this session reads and writes; for an
application session, the application IRI." Both read-only (no setter). `_tenant` keeps its own
uses (Rabbit-holes).

### D-3

**`testkit.prohibit`** (DEC-6), new module `rdf_persistence/testkit/access.py`:

1. `record, version = await kit.tenancy.get(tenant)` (raises `NotFound` when there is none).
2. `scope = tenant if target == tenant else str(graph_iri(target))`; when `target` is neither the
   tenant nor `kit.iris.is_aggregate(tenant, target)`, raise `ValueError` naming it (before any
   write).
3. `ban = Prohibition(assignee=principal, target=scope, action=action)`; when an equal one is
   already in `record.prohibitions`, return `version` (nothing written).
4. Else `return await kit.set_grants(tenant, GrantSet(grants=record.grants,
   prohibitions=[*(record.prohibitions or []), ban]), version, kit.tenancy.toolkit)`.

Signature `async def prohibit(kit: "ServiceKit", tenant: str, principal: str, target: str,
action: Action = Action.READ) -> str`; `ServiceKit` imported under `TYPE_CHECKING` only. Exported
lazily: `"prohibit": ("rdf_persistence.testkit.access", "prohibit")` in `_LAZY_NAMES`, the name in
`__all__` and in the `TYPE_CHECKING` block.

### D-4

**Docs.** `howto/reference-collections.adoc`, after *Read the members*, a section `[#from-a-job]
== Read the members from a background job`: `checked = await kit.require_principal(tenant,
principal, Action.READ)`, then `kit.collaboration(checked)` and `members`/`collections_of`; the
`hidden_count` rule restated in one line (named members only, DEC-4); `collaboration.tenant`.
`user-manual/access.adoc`, *What the check answers*: one paragraph on `require_principal`: what it
checks, that it verifies no token, where the principal must come from (DEC-2), no global role
(DEC-3). `user-manual/test.adoc`, a section `== Hide one aggregate from one principal`:
`prohibit`, the graph-IRI trap it removes, an example with `collections_of` and `hidden_count`.
`CHANGELOG.md` *Unreleased*: the What Changes of the EPIC. No new page, so `questions.adoc` is
unchanged.

## Algorithm / approach

Worked example (D-1, the issue's case restated by DEC-4). Tenant T; Pia reads T; collection C
names b1 and its rule selects b2 and b3; Pia is prohibited from b1 and b3. Pia's upload queued a
job with `(T, pia)`. The job calls `kit.require_principal(T, pia, Action.READ)`: `Gate.check`
loads Pia's grants and prohibitions now, `read` on T passes; the answer's principal is pia,
`global_roles` `[]`, `checked_target` T. In `kit.collaboration(checked)`, `members(C)` answers
`member_iris [b2]`, `hidden_count 1` (b1, named; b3, rule-only, is dropped uncounted);
`collaboration.tenant` is T. Had the administrator removed Pia's grant before the job ran,
`require_principal` raises `NotFound` and the job reads nothing.

Worked example (D-3). `await prohibit(kit, T, pia, C2)` reads T's record at v4, adds
`Prohibition(assignee=pia, target=graph_iri(C2), action=read)`, stores v5 through `kit.set_grants`
and answers v5. Pia's `collections_of(f)` for a file f held by C1 and C2 answers `[C1]`,
`hidden_count 1`; `members(C2)` raises `Forbidden`. A second identical `prohibit` answers v5 and
writes nothing.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Build an `Authorised` from a job payload | `require_principal` at the job's start | Stale grants; "never one built by hand" |
| Read `has_part` from the stored collection in a job | `collaboration.members` | Misses rule members and the access filter |
| Pass a principal read from an incoming message | The principal the queuing request verified | `require_principal` trusts its caller (DEC-2) |
| A Prohibition whose target is the aggregate IRI | `prohibit`, which uses the graph IRI | `_scope` never matches the aggregate IRI: nothing is forbidden |
| Stub `Collaboration.collections_of` in a test | `prohibit` then the real call | A renamed field would still pass |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| The principal holds no grant in the tenant | `AccessRules.require`: nothing visible | `NotFound`; nothing opened |
| The principal lost its grant after the job was queued | grants read at the call | `NotFound` |
| A Prohibition of `action` on the tenant for the principal | `_prohibited` | `Forbidden` |
| The principal reads only through a token role | `global_roles=[]` | `NotFound` (DEC-3) |
| The tenant is `deleting` | `access.state` | `NotFound` |
| `tenant` has no access record, or is not a tenant IRI (the application IRI, a typo) | `load_caller_access` | `NotFound` |
| `tenant` or `principal` is not usable in a query (not an IRI) | `load_caller_access` (`term`) | `SparqlError`, propagated unchanged; T1 pins it |
| The tenant is set aside (migration failed) | `Tenancy.tenant_session` on `kit.collaboration` | `TenantBehind`, as for a request |
| The job keeps a collaboration open while grants change | not detected | the access read at the call holds, as for a request (RISK-3) |
| `members` of a collection prohibited to the principal | `ReferenceCollections.members` | `Forbidden` (unchanged) |
| A hidden member the rule only selects | `_listed` | dropped, not counted (DEC-4) |
| `prohibit` on a target outside the tenant | `is_aggregate` check (D-3 step 2) | `ValueError`; nothing written |
| `prohibit` on a tenant with no record | `Tenancy.get` | `NotFound` |
| `prohibit` twice with the same arguments | equal Prohibition present | the current version; nothing written |
| A consumer's grant validator refuses the new record in `prohibit` | `kit.set_grants` | `InvalidBody`, propagated; nothing written |
| `prohibit` races another grants change | `kit.set_grants` | `Conflict`, propagated (the test's own race) |

## Risks / Trade-offs

Each risk: what outside this work could change, who is hurt and how badly, what we do, what we
accept. All **accepted by the owner on 2026-11-30**, as written.

- **RISK-1** A consumer passes a principal it did not get from a verified request (an id from an
  incoming event or a message body): the job reads as someone else. Who: the tenant's members,
  whose hidden aggregates could be read. Likelihood low (the call is only in the consumer's own
  code), impact high. We do: the docstring and `access.adoc` (D-4) name where the principal must
  come from; no route calls it. We accept the rest: `kit.session` already trusts its caller more
  (no check at all).
- **RISK-2** The access check changes (the candidate `fine-grained-access`, or a new action):
  jobs and requests change together because D-1 calls `Gate.check`. Who: no one. We accept.
- **RISK-3** A job runs long after it was queued, or keeps a collaboration open while grants
  change: it reads with the access of its `require_principal` call. Who: a member whose access was
  just withdrawn, low impact (the job reads what was readable minutes before). We accept, as for a
  long request; a job that needs fresher access calls `require_principal` again.
- **RISK-4** The consumer expects `hidden_count` to count rule-only members (#527's first
  acceptance): its test fails, or its warning logic misreads zero. Who: the consumer's job, low
  impact. We do: DEC-4, the restated scenario, a comment on #527 (tasks.md, open issues).

## Tests

Tier unit unless named. New tests, each written first and red:

| Id | Proves | File |
|---|---|---|
| T1 | `require_principal` answers principal, `global_roles` `[]`, `checked_target` the tenant, and the stored grants; refuses `NotFound` for no grant, a `deleting` tenant, the application IRI, a grant removed between two calls; `SparqlError` for a principal that is no IRI; `Forbidden` for a Prohibition of the action on the tenant; its answer works with `kit.authorise` and `kit.collaboration` | `tests/unit/api/test_kit_require_principal.py` (new; fixtures as `test_kit_require.py`) |
| T2 | `collaboration.tenant == checked.caller_access.tenant` for `require` and `require_aggregate` (task 1.1) and `require_principal` (task 1.2); no setter (`AttributeError`) | `tests/unit/api/test_collaboration_tenant.py` (new) |
| T3 | `Session.tenant` is the tenant IRI for `kit.session`, the application IRI for `kit.application_session`; no setter | `tests/unit/persistence/test_session_tenant.py` (new) |
| T4 | `prohibit` adds one Prohibition on the graph IRI and keeps every grant and prohibition; the tenant as target; a target outside the tenant is `ValueError` and nothing written; twice writes once; the version answered is the record's | `tests/unit/testkit/test_prohibit.py` (new) |
| T5 | `prohibit` is a public, lazily loaded testkit name | `tests/unit/testkit/test_testkit_lazy_import.py` |
| T6 | the scenarios of `features/member_reads_for_jobs.feature` | feature, `tests/feature/member_reads_for_jobs.feature`, `tests/feature/test_member_reads_for_jobs.py` |

No test is moved or rewritten. `tests/audit/scenario-map.csv`: one row per new spec scenario.

## Delivery decisions

The lead's, taken during delivery (R-0007); the owner may overrule any.

- **D-5** Wave A (1.1, 1.2, 1.3) runs as three parallel builders in the one worktree, on disjoint
  files. Each runs its narrow checks and `make check-quality`; the lead runs `make test-changed`
  once after the wave, since a builder's selection would pick up the others' half-done edits
  (`stage-loop.md`, step 2).
- **D-6** At stage start the GitNexus re-index competed with another session's run and was slow;
  the briefs went out with impact read from the code (every task is additive: two read-only
  properties, one new method, one new testkit module). The lead runs `make reindex`,
  `detect_changes` and `impact` before the stage's last commit as planned.
- **D-7** Review: SMALL appetite, one pass of L2 and L3 together (P-0005; the epic has one stage,
  but P-0005's full review applies from MEDIUM up). No adversarial tester (SMALL; no `## Invariants`
  row asks for one). No checker run at SMALL by the workflow; tasks.md asks for one alongside the
  review, so it runs once, read-only, after the fix pass, and covers the docs gate.
- **D-8** The fresh worktree's environment lacked the optional extras (mypy failed on
  `pydantic_settings`, `faststream`, `jinja2`): the lead ran `make install` and seeded again. Wave
  A's test gate is task 1.4's `make test-changed`, which compares against `develop` and so selects
  Wave A's changes too; no separate run.
- **D-9** Task 1.5's pages and CHANGELOG run in parallel with 1.4 (disjoint files; they depend on
  the committed API, not on 1.4's tests). The `scenario-map.csv` rows are keyed by test id, so the
  lead adds them after 1.4.
- **D-10** Impact before the stage's last commit: the GitNexus server answered from an index 212
  commits behind, so `detect_changes` mapped the new hunks onto neighbouring methods
  (`sweep_tenant`, `store_of`, `Session.now`) and called the risk high. The diff against `develop`
  is 82 added lines and one changed docstring (`kit.collaboration`): every symbol is new, no
  existing behaviour moves. Not a HIGH impact; not sent to the owner.

### Review findings (stage 1, one L2+L3 pass; PR #547)

Accepted, fixed in the one fix pass:

- **F-1** (review W1, re-labelled Critical): the spec scenario *no global role* (DEC-3) is mapped to
  the no-grant row of T1, whose principal has no system role at all, so nothing proves that a
  principal who reads only through a token role is refused. Re-label reason: a signed-off scenario
  carrying an owner's trust decision has no test. Fix: a T1 row where one principal reads the
  tenant through `kit.require` with a system-role token and `require_principal` answers `NotFound`
  for it; the scenario-map row points at it.
- **F-2** (review W2, re-labelled Critical): T4 runs on a `SimpleNamespace` stand-in for the kit
  (`# type: ignore` at each call), so the signed-off scenarios *grants kept* and *a target outside
  the tenant* are proven against no toolkit code. Re-label reason: as F-1, a signed-off scenario
  with no test against the code. Fix: T4 on the real kit over the testkit's fakes (the `scene`
  fixture), the record read back through `kit.tenancy.get`; *grants kept* with the spec's data
  (three grants, one aggregate already prohibited).

Under the floor (not fixed in this stage):

- Review W2, second half: no test of `prohibit` over a real store. It writes only through
  `kit.set_grants`, which the container lane covers; T4 planned no container test.
- Review W3: error-matrix rows with no test (`prohibit` on a tenant with no record; `InvalidBody`
  and `Conflict` from `kit.set_grants`; `TenantBehind` on `kit.collaboration`). Each is the
  unchanged behaviour of the method it propagates from, tested there.
- Review S4: the feature scenario *a member who has left* repeats T1's removed-grant row; the
  feature row is the signed-off scenario, the unit row the error-matrix row.
- Review S5: the T1 refusal table has no positive row or `# Class:` comment (the positive case is
  its own test).
- Review S6: `require_principal`'s `Raises` omits `SparqlError` (the design lets it propagate
  unchanged; T1 pins it).
- Review S7: `kit.collaboration`'s edited docstring line runs past 100 columns (lint passes).

## Open Questions

None. DEC-1 to DEC-6 were accepted by the owner on 2026-11-29; RISK-1 to RISK-4, the scenarios
and the spec deltas on 2026-11-30.
