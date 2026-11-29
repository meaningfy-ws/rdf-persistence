# Q&A record of assignee-release-hardening (secondary; never deleted or groomed)

The planner ran as a subagent with the owner away and could not ask. Each question holds the
options, the answer taken by the lead for the developer on 2026-11-28 (owner away), and its
evidence. A different answer from the developer re-opens the PLAN, not the EPIC, unless it is
marked as a re-shape. Code facts were read on `develop` at `8d3a0b1a`.

## Round 1: which paths change grants, and who releases (2026-11-28)

**Q-1 Which paths change who may read an aggregate?**
Found by reading every writer of grants and roles:
- a. `PUT …/grants` (`router.py` l.404, `TenantApi.set_grants`): releases today.
- b. a direct `kit.tenancy.set_grants` (`tenancy.py` l.830): releases nothing. The consumer does
  exactly this: `mwb2/services/members.py` l.110 adds members through `Tenancy.set_grants`.
- c. a migration's `grant_roles` on the system database at start-up (`migration_runner.py`
  l.75-84, `service.py` l.228): releases nothing. The consumer uses it
  (`v2-06-roles-and-workflow` design.md D-2: a migration renames or drops a role).
- d. a change of the roles file between two deploys (a role loses `read`): not detected anywhere.
- e. a restore into a new tenant (`tenancy.py` l.562): grants only the creator; the restored
  assignees stay (error-matrix row of `workflow-assignees`).
- f. `Tenancy.create`: no aggregate exists yet. Tenant state: only `active` and `deleting`
  (`rp_tenancy.py` l.49).
Answer: a, b and c release (DEC-2, DEC-3); d and e stay documented (No-gos); f needs nothing.

**Q-2 Where does the release hang for paths a and b?**
- A. A kit-level `ServiceKit.set_grants(tenant, grants, if_version, principal)` that sets, then
  releases and logs; the router calls only it. *(taken)*
- B. Inside `Tenancy.set_grants`.
- C. Keep it in the router and document.
Answer A (DEC-2). Evidence: B is refused by `.importlinter` (tenancy sits below collaboration;
`workflow-assignees` anti-pattern row 4); C leaves path b, which the consumer uses. The signature
equals `Tenancy.set_grants` so the consumer's `Records` protocol (`members.py` l.26-34) can take
the kit with a one-word change of wiring.

**Q-3 How does path c release?**
- A. The start-up releases on every active tenant not set aside, after `migrate_tenants`, only when
  this start-up applied a migration holding `grant_roles` to the system database. *(taken)*
- B. Release on every start-up.
- C. Document; the consumer calls `release_assignees` per tenant.
Answer A (DEC-3). Evidence: B pays a full scan of every tenant per start-up and would release a
restored tenant's assignees before its administrator re-grants them (contradicting row e); C
leaves the consumer's real path (Q-1 c) silent. The release must follow `migrate_tenants`: a
tenant database below the current schema cannot be written (`TenantBehind`, `tenancy.py` l.254).

**Q-4 How is `release_unreadable` kept from a forged access record?**
- A. Off the `Collaboration` facade; `Assignments.release_unreadable` is called only by
  `ServiceKit.release_assignees`, which reads the record itself; a test pins the caller. *(taken)*
- B. Derive the record inside `Assignments` (it would need `Tenancy`).
Answer A (DEC-4). Evidence: the pinned-caller pattern exists
(`tests/unit/collaboration/test_private_transaction_pieces.py`); B widens `Assignments`'
dependencies for no gain once nothing outside the kit can call it. No consumer calls
`Collaboration.release_unreadable` (grep of the consumer repository, 2026-11-28): the removal is
BREAKING on paper only.

## Round 2: failures, visibility, cost, the race (2026-11-28)

**Q-5 Which exceptions does `_release_root` catch?**
- A. Conflict (all subclasses) retried once; `Forbidden`, `InvalidBody`, `StoredDataInvalid`,
  `RuleRefusal` leave the root; `NotFound` (deleted meanwhile) is nothing to release; anything
  else aborts the tenant's release. *(taken)*
- B. The issue's list only (`Forbidden`, `InvalidBody`, `StoredDataInvalid`, `Conflict`).
Answer A (DEC-5). Evidence: `Session.replace_graph`'s `Raises` (`session.py` l.1162-1171) and
`RuleRefusal` (consumer write rules, `exceptions.py` l.70) are refusals of one root; `get_graph`
raises `NotFound` for a root deleted after the scan (`session.py` l.781).

**Q-6 Does the per-root warning carry `exc_info`?**
- A. No: `error.type` only; the abort at the boundary carries `exc_info`. *(taken)*
- B. Yes, as the issue proposes.
Answer A (DEC-5). Evidence: `rp-observability` "Log records carry a constant message…": a failure
record SHALL carry `exc_info` except where the exception's text can carry tenant data; a validator's
`InvalidBody` or a rule's `RuleRefusal` quotes values. The unexpected errors, which need the
traceback, now reach the boundary and are logged there with it.

**Q-7 How does monitoring see a failed release?**
- A. A span `rp.assignees.release` per tenant, status ERROR when the release aborts or leaves a
  root, beside the existing WARNING and an ERROR record at the boundary. *(taken)*
- B. An OpenTelemetry metric (a counter of left roots).
- C. An event on the bus.
Answer A (DEC-6). Evidence: the package has no meter anywhere (grep `get_meter`, 2026-11-28) and
`rp-observability` covers spans and logs only (rule P-0010: spans through the API only); a first
metric is a capability of its own. C adds a message type for an operator concern. An ERROR span
and an ERROR record are what every OpenTelemetry back-end alerts on.

**Q-8 Reuse the graph of the scan, or narrow the scan?**
- A. Neither; recorded as a no-go with a trigger. *(taken)*
- B. Reuse the scan's graph with a version read afterwards.
- C. Narrow to the principals whose grants changed.
Answer A (DEC-7). Evidence: `graphs_with` returns triples without the version
(`session.py` l.877-902); a version read later can be newer than the graph, and writing the old
triples with it overwrites a concurrent write (a lost update). C helps paths a and b only (c and
the public `release_assignees` have no diff) and adds a second code path; `workflow-assignees`
RISK-4 already accepts the cost and names the upgrade (the bus).

**Q-9 Close the assign/grants race or document it?**
- A. Document it (docstring `Raises` and the how-to). *(taken)*
- B. Re-check inside the commit.
- C. Re-read the added principals' access after the commit and release them.
Answer A (DEC-8). Evidence: B cannot close it (grants are in the system database, the commit in the
tenant's; no shared transaction, `workflow-assignees` Rabbit-holes); C closes it but costs one
access query per added principal on every `assign`, and answers success for a set that the same
call then shrinks. Likelihood: an administrator's grant change landing in the milliseconds between
one `assign`'s check and its commit, on the principal being assigned.

## Round 3: product points, risks, scenarios (2026-11-28)

**Q-10 Should `assignments(iri)` of an aggregate added again at the same IRI hide the old history?**
- A. Keep it documented; name `assignments` beside `transitions` in the how-to. *(taken)*
- B. Scope by creation time.
Answer A (DEC-12). Evidence: the generic API mints a new IRI for every add; only application code
with a session can re-add at an IRI (`howto/workflow.adoc` l.517-521); `transitions` behaves the
same through the shared `activities_about`, so B for one would split the two.

**Q-11 Should a Prohibition of `modify` block an assignee from dropping itself?**
- A. Keep: a Prohibition beats every permission. *(taken)*
- B. Let self-removal pass a Prohibition.
Answer A (DEC-13). Evidence: `workflow-assignees` DEC-4 and its error-matrix row; `transition`
checks the same Prohibition first (`transitions.py`); whoever set the Prohibition, or any holder
of `modify`, can unassign.

**Q-12 What does `access.adoc` say?** It says (DEC-10, DEC-11): `ServiceKit.set_grants` and
`release_assignees` check no right, so the caller authorises first (`administer` on the tenant, as
the route does through `require`); a principal reading only through a token role is refused when
someone else names it, may take the work itself (its own token counts, D-4), and is released by
the next change of grants (the release counts no token role). Evidence: `access.adoc` l.83-91,
`assignments.py` l.176-184 and l.243-253.

**Q-13 Risks (R-0002).** What outside the work could change: a consumer keeps calling
`Tenancy.set_grants` (RISK-1); the store fails between the grant commit and the release (RISK-2);
a start-up crashes after the migration and before the release (RISK-3); a tenant with many
assigned aggregates makes every grant change slow (RISK-4); the race of Q-9 (RISK-5). Who is hurt:
an assignee named on work it cannot open (low), an administrator waiting on a grants request
(medium on a big tenant). What we do: mitigate RISK-1 by docs and the consumer's one-word change,
accept the rest with the idempotent recomputation finishing it. Answers in `design.md#risks`.

**Q-14 What must the EPIC prove (test-scenario interview)?**
1. A member removed through `ServiceKit.set_grants`, the route, or a migration that drops a role,
   is released.
2. A consumer cannot strip assignees through a `Collaboration`.
3. A conflict retried once succeeds; a root that keeps conflicting is named once; a deleted root is
   skipped; a gone database aborts the release, is logged once with its traceback, and the grants
   stay.
4. A failed release leaves an ERROR span.
5. The release still works under a workflow no longer assignable; it does nothing on a tenant
   being deleted.
6. A principal reading only through a token role is refused when added by another and released by
   the release.
7. The queue shows only the books the caller may read, in the page and in the total.
8. A kept principal is not re-checked; a given `command` is stored with the computed slots; the
   history names two agents; the kit's `access_of` reads stored grants.
9. The refactors change no behaviour (the existing suites stay green unchanged).
