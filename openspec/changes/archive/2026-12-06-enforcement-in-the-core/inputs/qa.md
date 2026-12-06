<!-- SECONDARY INPUT: preserved, never groomed. -->

# Q&A record of enforcement-in-the-core

The planner ran as a subagent on 2026-12-04 and could not ask the owner. On 2026-12-04 the owner
told the lead "go ahead, finish": no question round is sent. **Each question below is answered by
the lead's choice of the recommended option, on that instruction (2026-12-04); the owner may
overrule any of them**, and a reversal is a re-shape logged in `proposal.md` (Key decisions).
Each question gives a little context, the options and the recommendation with its reason (R-0014).
Evidence: [recheck.md](recheck.md); the review's Q table in
`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`.

## Round 1 (shaping, 2026-12-04): the lead's choices

| Q | Choice (lead, 2026-12-04, overrulable) | Decision |
|---|---|---|
| Q-27 order with `fine-grained-access` | (b) reshape it to land on B5's point | DEC-10 |
| Q-B5-1 which sessions are checked | (a) a session opened for a caller is checked; one opened without is system reach, by name | DEC-2 |
| Q-B5-2 the REST gate | (a) keep its early check, on the same policy object | DEC-3 |
| Q-B5-3 the toolkit's own verbs | (a) they decide with their own rule, then write in a named trusted block | DEC-4 |
| Q-B5-4 roots a commit changes by cascade | (a) checked like the roots the caller names | DEC-5 |
| Q-B5-5 the one policy file | (a) the roles file grows into the policy file; a list stays valid | DEC-6 |
| Q-B5-6 a service agent | (a) OAuth 2.0 Token Exchange `act` claim, the agent's ceiling in the policy | DEC-7 |
| Q-B5-7 relation conditions | (a) `assignee` only, never for `read` | DEC-8 |
| Q-20 SHACL in the core | (a) a library capability, one function every surface calls | DEC-9 |
| Q-21 delete events | (a) filtered by the same policy; delivery and revocation bound stated | DEC-11 |

## The questions as they were written

### Q-27 Which goes first, `fine-grained-access` or this EPIC?

`fine-grained-access` (in flight, proposal only, VERY LARGE, last in the backlog) adds per-property
access in the REST-side checks (`router.py`, `listing.py`, `documents.py`). This EPIC moves the
check below every surface.

- (a) finish `fine-grained-access` as planned; B5 moves its checks later (written twice).
- (b) **recommended**: reshape `fine-grained-access` to land on B5's point: its property checks
  are written once, where REST, MCP, SPARQL and GraphQL all reach them; its own proposal puts it
  last anyway.
- (c) pause it until B5 is delivered, unchanged.

### Q-B5-1 Which sessions does the core check?

`open_session` and `Tenancy.tenant_session` have about 100 call sites, many of them trusted
toolkit code (migrations, the relay, the tenant sweep, the assignee release).

- (a) **recommended**: a session opened **for a caller** (a new keyword `guard`, which the kit and
  every surface pass) is checked on every read, listing and commit; a session opened without one
  is **system reach**, named so in its docstring, its span attribute and the docs. Breaks no
  caller; every surface goes through the kit's one factory.
- (b) a guard required on every session (system reach by an explicit `SYSTEM` value): closes the
  door for library users too, but changes about 100 call sites and every direct MWBv2 call.
- (c) checked by default from the principal alone (grants loaded inside the session): one more
  query per session and no way to express system reach.

Preview of (a):

```python
async with kit.caller_session(caller, tenant_id) as session:   # checked
    await session.get_graph(book)          # NotFound / Forbidden as the REST gate answers
async with tenancy.tenant_session(tenant, TOOLKIT) as session: # system reach, by name
    ...
```

### Q-B5-2 What happens to the REST gate?

- (a) **recommended**: keep `Gate`'s early check (a 404 or 403 before a body is parsed), calling
  the same `AccessPolicy` the session uses; the session checks again from the access already
  loaded (no second query). A stage never leaves REST less guarded.
- (b) remove the gate's check; the session alone decides (bodies parsed before a refusal; a
  route that reads nothing would check nothing).

### Q-B5-3 How do the toolkit's own verbs write?

`Collaboration.comment`, `transition` and `assign` decide with richer rules than a plain write
(`annotate`, workflow edge roles) and then write roots the caller could not `modify`.

- (a) **recommended**: they keep their own decision (on the same `AccessPolicy`) and write inside
  a **trusted block** of the session's guard, opened only by toolkit code, named by the verb and
  traced (`rp.access.trusted`). Their behaviour is unchanged.
- (b) every verb maps to plain actions the commit check knows (a comment needs `annotate` on its
  target, a move needs the edge's role): one rule, but each verb's intent must be inferred from
  triples at commit.

### Q-B5-4 Are roots changed by a cascade checked?

A commit's ledger, after the cascade, also holds roots the caller did not name (dependent records
removed with their whole, collections whose membership changes).

- (a) **recommended**: checked like named roots (`modify` or `delete` on each): a Prohibition on a
  dependent stops the commit. Safer; the test suite shows any refusal that was not meant
  (RISK-2).
- (b) only named roots are checked; the cascade inherits the named root's decision.

### Q-B5-5 What is the "one policy file"?

Today: role definitions in a YAML list (`load_role_definitions`), grants and Prohibitions in each
tenant's ODRL access record, tenant creators in a setting (B1).

- (a) **recommended**: the roles file grows into the policy file: a YAML **mapping** with `roles`
  (as today), `agents` (DEC-7) and a role's optional `relation` (DEC-8), validated by a generated
  LinkML class whose terms map to ODRL IRIs; a file that is a **list** stays valid and means
  `roles` alone. Grants stay in the access records (data, per tenant); deployment values
  (`tenant_creator_roles`, `creator_role`) stay settings (P-0009). Breaks no consumer.
- (b) a new ODRL policy in JSON-LD or Turtle replacing the YAML file: purest W3C form, but every
  consumer rewrites its roles file and the toolkit needs an ODRL parser and its own validation.
- (c) no file change; "one policy" means only one decision point.

Preview of (a):

```yaml
roles:
  - {role: editor, level: tenant, actions: [read, modify, delete]}
  - {role: reviewer, level: aggregate, actions: [annotate], relation: assignee}
agents:
  - {agent: "https://id.example.org/agents/assistant", actions: [read, annotate]}
```

### Q-B5-6 How does a service agent act for a user? (F-P5-006)

- (a) **recommended**: the identity provider issues the agent a token for the user by OAuth 2.0
  Token Exchange (RFC 8693): `sub` is the user, the `act` claim names the agent. The verifier reads
  `act.sub` into the caller; the policy's `agents` entry is the agent's ceiling; an action is
  allowed only when the user's rights and the ceiling both allow it. An agent the policy does not
  name is refused. A standard, no secret of the user's held by the agent.
- (b) the agent's own token plus a header naming the user: the toolkit must then trust the agent
  to name users truthfully.
- (c) grants on the agent's principal in each access record: per tenant set-up, and no binding to
  one user.

### Q-B5-7 How far do relation conditions go? (F-P5-011)

- (a) **recommended**: one relation, `assignee`, on a role definition: the role's actions count on
  an aggregate only while the caller is one of its assignees. Never for `read` (refused when the
  file is loaded), so listings stay a filter computed before paging. Delivers S4 ("approve only
  if assigned") through workflow edge roles.
- (b) a general ODRL constraint language (assignee, author, member of, any slot): no standard
  evaluation (F-P4-015), and a read condition breaks the pre-paging filter.
- (c) leave it to the workflow files (an edge flag `assignee_only`): not policy.

### Q-20 Is SHACL shape validation a library capability? (F-P1A-008)

- (a) **recommended**: yes: `shacl.py` moves into the library (`schema/services/`), with one
  function every surface calls before it stages a body; REST calls it from there; the stale
  docstring is fixed. A commit-time shape guard is not added (a body and a stored aggregate are
  validated differently; todo).
- (b) no: fix the docstring and say SHACL is the API kit's.

### Q-21 What may a delete event reveal, and what does the stream guarantee? (F-P4-005)

- (a) **recommended**: a delete event reaches a follower only when the policy lets it read the
  aggregate as it stood before the delete, and carries the IRI and class only; the stream states
  "at least once, in order per aggregate, resumable for 7 days" and that a revoked grant takes
  effect within `access_ttl_seconds`.
- (b) leave as is and document.
