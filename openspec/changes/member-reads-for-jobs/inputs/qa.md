# Q&A record of member-reads-for-jobs (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the owner. Each question holds the options read
from the code, the answer the planner recommends, and its evidence; every answer is a `DEC-` of
`proposal.md` with `status: proposed — owner to confirm`. A different answer re-opens the PLAN,
not the EPIC, unless it is marked as a re-shape. Code facts were read on `develop` at `9eed2ea1`
(v0.20.0).

## Round 1: how a job proves the principal it acts for (2026-11-29)

**Q-1 Through which call does a job get a member read with the request's access checks?** (#527)
- a. `ServiceKit.require_principal(tenant, principal, action) -> Authorised`: the token-less twin
  of `require`, built on `Gate.check` (`auth.py` l.43-57) and `Gate.authorised` (l.73-81); the
  answer goes to `kit.collaboration` (`kit.py` l.669-682) and `kit.authorise` (l.488) unchanged.
- b. `kit.job_collaboration(tenant, principal)`, an async context manager (the issue's first
  suggestion): a second opener of `Collaboration`; the job still has no `Authorised` for
  `kit.authorise` or a consumer function that takes one.
- c. `Session.members(collection, deep=…)` (the issue's second suggestion): the session
  (`persistence/services/session.py` l.619) holds no access record and no `AccessRules`; the
  member filter of `ReferenceCollections._listed` (l.354-359) would be written twice, in a lower
  layer.
- d. The job carries the request's `Authorised` in its payload: grants read when the request ran,
  and an `Authorised` decoded from a payload is one "built by hand" (`kit.collaboration`'s
  docstring).
- e. A privileged identity for jobs: removed in v0.15 (#410), not brought back.
**Recommended: a.** Evidence: `Gate.check` already is "the same access checks a request gets";
one opener of `Collaboration` stays. → DEC-1.

**Q-2 How does the toolkit know the principal is genuine, with no token?**
- a. It does not verify it: `require_principal` trusts its caller, as `kit.session(tenant,
  principal)` (`kit.py` l.825) already does; it checks the principal's stored grants, read fresh.
  The docs say: call it only from your own code, with a principal that a verified request gave
  you (the one that queued the job), never with one read from outside input.
- b. A signed job ticket (an HMAC over tenant, principal and expiry, minted by `require` at
  enqueue time and verified by the job): proves the principal came from a verified request, but
  adds a key, an expiry and a format to keep, for code that already runs in the trusted process.
**Recommended: a.** The toolkit has no boundary between the request and the worker that a ticket
would protect: both are the consumer's code, wired by its composition root. → DEC-2.

**Q-3 Which global roles does the job's caller hold?**
- a. None (`global_roles=[]`, as `ServiceKit.release_assignees` builds its caller, `kit.py`
  l.741): a principal who reads only through a token role is refused.
- b. Roles the caller passes: any code could then claim a system role with no token, the
  privileged identity again.
**Recommended: a.** → DEC-3.

**Q-4 What does `hidden_count` count when a hidden member only meets the collection's rule?**
#527's first acceptance expects `hidden_count` 1 for a rule-selected member the principal may not
read. The truth says otherwise: `rp-reference-collections` "Membership can be given by a stored
rule" (l.30-32) and `ReferenceCollections._listed` (l.354-359): a rule-only member that is hidden
is neither listed nor counted, so a rule cannot count what its author may not read.
- a. Keep the truth; the job sees what a request sees. The issue's acceptance is restated: a
  collection that *names* the hidden member counts it; one whose rule only selects it does not.
- b. Count rule members for jobs: two answers to one question, and the leak the rule closes.
**Recommended: a.** → DEC-4.

**Q-5 What does the tenant property hold?** (#529)
- a. `Collaboration.tenant` and `Session.tenant`, read-only `str`, the tenant IRI the object was
  opened for (`access.tenant`; the session's `_tenant`, l.664); for an application session, the
  application IRI.
- b. A method `tenant_of()` or a `TenantAccess`: more than the issue needs.
**Recommended: a.** #529's acceptance `collaboration.tenant == checked.checked_target` holds for
`require` only (for `require_aggregate`, `checked_target` is the aggregate); the PLAN states it as
`checked.caller_access.tenant`, which holds for both. → DEC-5.

## Round 2: the testkit, and what the change must prove (2026-11-29)

**Q-6 How does a test hide one collection from a member who keeps reading its members?** (#536)
- a. A testkit function `prohibit(kit, tenant, principal, target, action=Action.READ) -> str`:
  adds one `Prohibition` to the tenant's access record through `kit.set_grants` (the public
  path, the toolkit principal as agent), keeping every grant and prohibition, and answers the new
  version. It works over the fakes and over real stores alike.
- b. A `prohibit` method on a fake access store: there is none; the access record lives in the
  system database of `FakeStore`, so a fake of it would drift from `AccessRules`.
- c. Documenting `kit.set_grants` with a `Prohibition`: possible today, but its trap is silent: a
  Prohibition matches the aggregate's *graph* IRI (`AccessRules._scope`, `access.py` l.363-369;
  the repository's own tests build it with `graph_of`, `tests/scene.py` l.112), so one written
  with the aggregate IRI forbids nothing.
**Recommended: a**, with the graph IRI computed inside. → DEC-6.

**Q-7 What do the members of the prohibited collection answer?** #536 leaves it "refused or
hidden, as the toolkit defines". The toolkit defines it: `ReferenceCollections.members` calls
`AccessRules.require` on the collection (l.190), which raises `Forbidden` for a Prohibition
(`access.py` l.267-268). No change; a scenario pins it.

**Q-8 What must the change prove?** (test-scenario interview, answered from the issues)
The two acceptances of #527 (members as the job's principal, `collections_of` through two
collections), #536's (one of two collections hidden, `hidden_count` 1; `Forbidden` on the
hidden one's members), #529's (the tenant of a collaboration and a session), and the refusals:
a principal without a grant, a tenant not active, a principal who lost the grant after the job
was queued. → `features/member_reads_for_jobs.feature`, `design.md#tests`.

**Q-9 Risks** (what outside this work could change, who is hurt, how badly, what we do, what we
accept) → `design.md#risks--trade-offs`, RISK-1 to RISK-4.

## The owner's answer (2026-11-29)

The owner, through the coordinator, accepted every recommended answer: Q-1 a (DEC-1), Q-2 a
(DEC-2), Q-3 a (DEC-3), Q-4 a (DEC-4), Q-5 a (DEC-5), Q-6 a (DEC-6). The answer named the
decisions only; RISK-1 to RISK-4 and the scenario sign-off were not named.

## The owner's sign-off (2026-11-30)

The owner, through the coordinator, accepted RISK-1 to RISK-4 as written (Q-9) and signed off
every scenario of `features/member_reads_for_jobs.feature` and both spec deltas (Q-8).
