<!-- Parents: backlog EPIC B5 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 4, approved by the owner 2026-12-04), the review's DEC-13
     and the owner's option B (analysis/p6-generate-or-configure.md); capabilities rp-access,
     rp-aggregate-store, rp-events, rp-service-api. Seeds: inputs/seed.md, inputs/recheck.md,
     inputs/qa.md. -->

# EPIC: Enforcement in the core, one policy

**Golden-thread parents:** backlog EPIC **B5** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 4), answering F-P5-005 (critical, with F-P4-004), F-P1A-003, F-P5-006, F-P5-011, F-P1A-008,
F-P4-005, F-P4-015, F-P3-012, F-P1A-004, F-P1A-016, F-P1A-030, F-P1B-022, F-P1B-023, F-P3-004; the
review's DEC-13 (surfaces in the order REST, MCP, gated SPARQL, GraphQL) and the owner's option B
(`analysis/p6-generate-or-configure.md`, § Owner's decision); capabilities `rp-access`,
`rp-aggregate-store`, `rp-events`, `rp-service-api`.

**Need served (D-12):** MWBv2, the first consumer, gets access decided below every surface it will
use (REST today, an assistant over MCP next), and reviewers who act only when assigned (story S4),
without re-implementing either. MWBv2's own change names this change id when it adopts the policy
file's mapping form or a service agent.

**The answers:** the owner said "go ahead, finish" on 2026-12-04; the lead took every recommended
option ([inputs/qa.md](inputs/qa.md)); each decision below cites its question and may be overruled.

## Appetite

**LARGE.** Several related capabilities move between owners: the decision leaves the API kit for
one policy object in the library, the check lands in the session at B4's seam, and three new
rules (service agent, assignee condition, delete events) join it. Existing call sites migrate in
the kit; no stored data migrates. Three stages, one PR each.

## Why

Access is decided once, in the REST gate (`Gate`, `ServiceKit.require*`); `Session`, `Transaction`,
`UnitOfWork` and message-bus handlers check nothing and hold full reach (F-P5-005, F-P1A-003). Every
surface the backlog adds next (MCP B8, gated SPARQL and GraphQL B9, search B13) would have to
re-implement enforcement, and one mistake there exposes every tenant. B4 has just built the one
object every store call passes through (`SessionScope`); this is the moment to put the check there,
before the first new surface is written.

## Solution outline

1. **One decision point** (DEC-1, DEC-6). An `AccessPolicy` in the library answers every access
   question from the policy file, the caller and the caller's access record: decide an action on a
   target, the graphs hidden before paging, the slots readable (always "all" until
   `fine-grained-access`). The REST gate, the kit, the SSE stream and the toolkit's verbs all ask it;
   `AccessRules` becomes its internal rule table. The roles file grows into the policy file, a
   mapping that still accepts today's list.
2. **The check in the core** (DEC-2 to DEC-5). A session opened for a caller carries a guard on
   B4's `SessionScope`: every read naming an aggregate is checked for `read`, every listing gets the
   pre-paging filter, every commit is checked before its update request (`modify` to create or
   replace, `delete` to remove, cascade included). The REST gate keeps its early check on the same
   policy. Message-bus handlers and units of work get the caller's checked session; the toolkit's
   own verbs write in a named trusted block after their own decision. A session opened without a
   caller is system reach, by name.
3. **Who may act, and on what condition** (DEC-7, DEC-8). A service agent acts for a user with at
   most the user's rights (token exchange `act` claim, the agent's ceiling in the policy). A role may
   hold only while the caller is the aggregate's assignee.
4. **What the stream and the shapes promise** (DEC-9, DEC-11). Delete events pass the same policy;
   the stream states its delivery guarantee and how soon a revoked grant takes effect. SHACL
   validation becomes a library function every surface calls.
5. **The contract for later surfaces** (DEC-12): one kit call opens a checked session for a
   verified caller; the error mapping is fixed; gated SPARQL receives the pre-paging filter as data.

## Key decisions

- **DEC-1** One `AccessPolicy` (library, `access` theme) is the only place an access decision is
  made; `Gate`, `ServiceKit.require*`, `readable_by`, the SSE stream and `Collaboration` call it.
  Rejected: a decision per surface (the finding); moving `Gate` into the library (it is FastAPI).
- **DEC-2** (Q-B5-1 (a)) A session opened with a `guard` (a caller's) is checked on every read,
  listing and commit; a session opened without one is **system reach**, named in its docstring, a
  span attribute and the docs. Rejected: a guard required on every session (about 100 call sites
  and every direct consumer call); a default built from the principal alone (one more query, no way
  to name system reach).
- **DEC-3** (Q-B5-2 (a)) The REST gate keeps its early check, on the same policy; the session's
  check reuses the access the gate loaded (no second query). Rejected: removing the gate (bodies
  parsed before a refusal; REST less guarded for a stage).
- **DEC-4** (Q-B5-3 (a)) The toolkit's verbs (`comment`, `transition`, `assign`) decide with their
  own rule on the same policy, then write inside a trusted block of the guard that only toolkit
  code opens, named by the verb and traced; message-bus observers, which react to a stored fact,
  run in the same kind of block (`observe`). The assignee release runs in system reach. Rejected:
  inferring each verb's intent from triples at commit; checking observers as the caller (every
  projection a refused caller triggers would break). *(Corrected 2026-12-04 after the fresh gate:
  the release was listed twice; observers were undecided.)*
- **DEC-5** (Q-B5-4 (a)) The commit check covers every root in the ledger after the cascade.
  Rejected: named roots only (a Prohibition on a dependent would not hold).
- **DEC-6** (Q-B5-5 (a)) The policy file is the roles file grown into a YAML mapping (`roles`,
  `agents`, a role's `relation`), validated by a generated LinkML class whose terms map to ODRL IRIs
  (option B's "ODRL vocabulary"); a list stays valid and means `roles`. Grants stay in the access
  records; `tenant_creator_roles` and `creator_role` stay settings (P-0009). Rejected: a JSON-LD or
  Turtle ODRL file (every consumer rewrites, the toolkit adds a parser); no file change.
- **DEC-7** (Q-B5-6 (a)) A service agent is named by the token's `act` claim (RFC 8693); its
  ceiling is the policy's `agents` entry; an action is allowed only when the user's decision and
  the ceiling both allow it; an agent the policy does not name is refused (403). Rejected: a header
  naming the user (trusts the agent); grants on the agent (per tenant, unbound to a user).
- **DEC-8** (Q-B5-7 (a)) One relation condition, `assignee`, on a role definition; never on a role
  that permits `read` (refused at load), so listings stay a pre-paging filter. Rejected: a general
  constraint language (no standard evaluation, F-P4-015); a workflow flag (not policy).
- **DEC-9** (Q-20 (a)) SHACL validation is a library capability: the pyshacl module moves to
  `schema/services/`, with one function a surface calls before staging a body; no commit-time
  shape guard. Rejected: keeping it in `api` (every new surface would copy it).
- **DEC-10** (Q-27 (b)) `fine-grained-access` is reshaped to land on this EPIC's point
  (`AccessPolicy.readable_slots`, the guard's read and commit checks); this EPIC moves the seam and
  keeps its answer "every slot". Rejected: finishing it REST-side first (written twice); pausing it.
- **DEC-11** (Q-21 (a)) A delete event reaches a follower only when the policy lets it read the
  aggregate as it stood before the delete; the stream promises at least once, in order per
  aggregate, resumable for 7 days, and a revoked grant takes effect within `access_ttl_seconds`.
  Rejected: leaving it undeclared.
- **DEC-12** The contract for later surfaces: a surface verifies the token (401 is the surface's),
  opens a checked session with `ServiceKit.caller_session`, and maps `NotFound`, `Forbidden`,
  `InvalidBody` as REST does; a gated SPARQL surface takes `AccessPolicy.visible_graphs`. Rejected:
  leaving each surface to find its own way.
- **DEC-13** Accepted as they are, stated in the specs: refused writes look like absence when the
  caller sees nothing (F-P1A-030, deliberate); a collection modifier learns whether an IRI is a
  registered aggregate (F-P1A-016, RISK-8 of its change); a failed assignee release is left and
  retried by the next grant change, and grants nothing once the core checks (F-P1B-022). Rejected:
  changing them here (each is a deliberate trade, not a hole).

## Rabbit-holes

- **A general ODRL evaluator.** No standard algorithm exists (F-P4-015). The toolkit's subset stays:
  permissions by role and level, Prohibitions win, `read` implied, one relation condition.
- **Per-property access.** `fine-grained-access` does it on this point (DEC-10); here the seam only
  moves.
- **Checking the session's raw SPARQL paths.** `scope.query`, `rows`, `ask`, `update`, `put_graph`
  serve invariants, the outbox and markers after a checked entry point; they stay unchecked and are
  named as such (design D-4). Two public reads that return other aggregates' IRIs (`graphs_with`,
  `heads`) are filtered.
- **Recording the agent in provenance.** The activity's agent stays the user; naming the service
  agent in the activity is a todo for B8, which needs it.
- **Splitting `access.py`.** New code goes into new modules; the existing file is not reorganised.

## No-gos

- No change to the refusal order of `rp-access` (inactive tenant 404, Prohibition 403, nothing
  visible 404, otherwise 403) or to the meaning of any role, grant or action.
- No change to the access record's storage, the ODRL terms already stored, or any stored data.
- No new surface (MCP, SPARQL, GraphQL, search): B8, B9, B13 consume the point.
- No guard required on `open_session`, `Tenancy.tenant_session` or `open_schema_session`.
- No per-property decision (always "every slot" here) and no OpenFGA engine.
- No commit-time SHACL guard.
- No relation other than `assignee`; no relation condition on `read`.
- No edit of the `fine-grained-access` or `graphql-read-api` folders here; the report says what
  they need.
- No consumer terms in package code, tests or architecture pages.

---

## What Changes

- New `AccessPolicy` and `CallerGuard` in `rdf_persistence/access/services/`; `Gate`,
  `ServiceKit.require*`, `readable_by`, the SSE stream and `Collaboration` call the policy.
- New port `ScopeGuard` in `rdf_persistence/persistence/services/`; `SessionScope` holds one;
  reads naming an aggregate, listings and commits are checked when it is set.
- `open_session`, `Tenancy.tenant_session`, `application_session` and `open_schema_session` gain
  the keyword `guard` (default `None`: system reach, as today).
- New `ServiceKit.caller_session(caller, tenant_id)`; the kit's routes, the message bus and
  `require_principal`'s users get checked sessions.
- **BREAKING (behaviour, guarded sessions only)** `Session.find` and `find_graphs` on a guarded
  session leave out aggregates a Prohibition of `read` hides (today they ignore Prohibitions); a
  commit whose cascade touches a root the caller may not `delete` or `modify` is refused.
- The roles file accepts a mapping (`roles`, `agents`, a role's `relation`); a list keeps working.
- `VerifiedCaller` and `Authorised` gain `agent` (the `act` claim's subject); the JWKS verifier
  reads it; the kit rebuilds callers through one `caller_of`.
- New `ServiceKit.checked_session`; every toolkit path that opened `kit.session` for a caller
  (listings, members, referrers, collections, lookup, `aggregates_with`, the catalogue page, the SSE
  replay) uses it; `kit.session` stays public as system reach.
- **BREAKING (API-kit services)** `Aggregates.create`, `replace`, `remove`, `write_all` and
  `remove_with_files` take `guard` in place of `may_read`.
- `rdf_persistence/api/services/shacl.py` moves to `rdf_persistence/schema/services/shacl.py`,
  with `require_conforms`; the stale docstring is fixed.
- Specs: delete events, delivery and revocation bound in `rp-events`; the check below every
  surface, service agents, the assignee condition and the policy file in `rp-access`; `find` on a
  guarded session in `rp-aggregate-store`; the surface contract in `rp-service-api`.
- Docs: `user-manual/access.adoc` (the policy file, agents, the assignee condition, system reach),
  a new page answering "how does a new surface enforce access?".

### What Changes, as delivered

The list above holds as planned, with these differences (the rows of the reconciliation table
below say where each came from):

- **The cascade is not checked as a root** (DD-31, DD-32; supersedes DD-22). The BREAKING line
  above said a commit whose cascade touches a root the caller may not `delete` or `modify` is
  refused. As built, a part a removal cascades to needs no grant of its own, because the whole's
  `delete` is enough (DEC-2 of `dependent-delete`); a cascaded part is refused only on an explicit
  Prohibition of `delete` on it or on the tenant, and the refusal names the removed root, never the
  part. DEC-5 ("every root in the ledger after the cascade") holds for roots, not for cascaded
  parts. Nine existing tests went red on the first reading and the owner chose this line.
- **A guarded enumeration needs the right to list** (DD-34, DD-36). A guarded session refuses a
  listing, or a lookup by text, to a caller who may not read the tenant (`ScopeGuard.require_listing`);
  a plan that names its IRIs keeps the IRIs the guard allows. Not in the plan; found by the stage-2
  review (a per-aggregate grantee's session listed the whole tenant).
- **Toolkit reads that judge integrity run in system reach** (DD-31, DD-32). Write rules,
  validators and the collections' hidden-holder count read in the session's trusted block
  (`toolkit_writes.in_system_reach`), as before; their refusals keep today's veil.
- **A service agent is bounded on every verb and route** (DD-18, DD-20, 3.2). A workflow move and
  a change of assignees need `modify` in the agent's ceiling (a move with a comment also
  `annotate`); tenant creation runs through `AccessPolicy.decide_tenant_creation`;
  `ServiceKit.require_principal` takes `agent` as a required keyword and holds a background job to
  the ceiling (DD-38): a job that forgot it would have run with the user's full rights.
- **BREAKING (API kit)** `ServiceKit.require_principal(tenant, principal, action, *, agent)`: pass
  the request's agent (`caller_of(request).agent`) or `None` for a job that acts for the user alone
  (#886).
  `AccessPolicy` also gained `within_ceiling`, `from_rules`, `with_rules`, `with_iris`,
  `from_document` and `prohibits`; it takes its `AccessRules` injected (DD-21).
- **More of the shapes are generated models** (P-0007, DD-19, DD-25, 2.0c): `Visibility`,
  `CommitChange`, `ChangeKind` and `ActorClaim` are LinkML classes, not dataclasses; `agent` is one
  optional slot reused by `AgentCeiling`, `VerifiedCaller` and `Authorised` (DD-4); the `act`
  claim helpers sit in `access/adapters/jwt_claims.py` (DD-9).
- **The check is a port with three parts**: `ScopeGuard` (`persistence/services/scope_guard.py`),
  `CallerGuard` (`access/services/guard.py`, with `trusted`, `application`, `require_commit`,
  `require_listing`) and `GuardedCatalogue`; the kit holds `guard`, `checked_session`,
  `caller_session`, `caller_of`. The guard refuses a commit before the served command is spent
  (DD-27).
- **`Aggregates.*` and `remove_with_files`** take `guard`, required on the service functions;
  `ServiceKit.remove_with_files` keeps `guard=None` as its public default (DD-36).
- **`kit.session` stays public as system reach**, and `Tenancy.vet_root`, `Tenancy`'s own sessions
  and `application_session` (incoming events) stay named system reach (DD-26).
- **Docs**: `howto/access.adoc` and `architecture/access-control.adoc` revised, and
  `howto/enforce-access-on-a-new-surface.adoc` added (task 3.4), not `user-manual/access.adoc`.
- **Evidence**: `evidence/agent-token.md` records that Zitadel v4.20.1 issues `act` by token
  exchange once the instance's impersonation setting is on (RISK-6, answered yes).
- **Tests moved**: one test removed with its method (DD-16, `readable_slots` on `AccessRules`),
  the only exception to "no test is removed"; nine tests went red at 2.4 and were triaged one
  by one, in three classes, in DD-31.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-access`: access checked below every surface; the policy file; service agents; the assignee
  condition.
- `rp-aggregate-store`: `find` on a guarded session honours Prohibitions of `read`.
- `rp-events`: what a delete event discloses; the delivery guarantee and the revocation bound.
- `rp-service-api`: one checked session per caller for every surface; SHACL in the library.

As delivered: the same four capabilities, no new one. The `rp-access` delta also states that a
cascaded part is refused only on an explicit Prohibition of `delete`, that a listing needs the
right to read the tenant, and that a command an observer queues runs checked (corrected in
reconciliation, below).

## Impact

- Code: `rdf_persistence/access/services/` (new `policy.py`, `guard.py`, `policy_file.py`),
  `rdf_persistence/access/adapters/jwks.py`, `rdf_persistence/model/rp_access.yaml` and the access
  callers model (generated), `rdf_persistence/persistence/services/{session_scope.py,
  aggregate_reads.py, commit_request.py, session.py}` (B4's modules), new
  `persistence/services/scope_guard.py`, `rdf_persistence/tenancy/services/tenancy.py`,
  `rdf_persistence/collaboration/services/{collaboration.py, schema_sessions.py, assignments.py,
  transitions}`, `rdf_persistence/messaging/services/messagebus.py`,
  `rdf_persistence/api/entrypoints/{auth.py, kit.py, router.py, sse.py, service.py}`,
  `rdf_persistence/api/services/{documents.py, shacl.py}` → `rdf_persistence/schema/services/shacl.py`.
- Tests: new unit tests in `tests/unit/access/` and `tests/unit/persistence/`, feature tests in
  `tests/feature/` for the spec scenarios; the REST access tests stay green unchanged (the proof
  that REST is no less guarded).
- **MWBv2 (consumer), medium:** its routes that call `kit.require*` keep working; a direct
  `tenant_session` without `guard` keeps system reach (its code should move to
  `kit.caller_session` to be checked); its roles file keeps working; a cascade refused by a
  Prohibition is a new 403 it may meet. Whether it opens sessions directly is unverified (Q-25 of
  the review). Its own change names `enforcement-in-the-core`.
- **Backlog position:** fifth in order, after B1, B2, B15, B3 and B4. Needs on `develop` before
  stage 1: B1 delivered (`open_schema_session`, `tenant_creator_roles`); before stage 2: B4's stages
  2 to 4 delivered (`SessionScope`, `AggregateReads`, `CommitRequest`). Consumed by B6 (the API
  kit split), B8 (MCP), B9 (gated SPARQL, GraphQL; `graphql-read-api` moves onto the point), B13
  (search), and by `fine-grained-access` reshaped (DEC-10).

### Impact, as delivered

- Code, beyond the list above: `rdf_persistence/access/services/{guard.py, policy_file.py}`,
  `access/adapters/jwt_claims.py`, `persistence/services/scope_guard.py`, `api/entrypoints/assignee_release.py`, the models
  `rp_access.yaml`, `rp_access_callers.yaml`, `rp_access_adapters.yaml`,
  `rp_persistence_services.yaml`, `rp_core_adapters.yaml` (the `access_verb` log slot) and
  `rp_api_entrypoints.yaml`, with their generated code and the served TypeScript golden.
- The blast radius was larger than the plan said: the stage-start impact rated `AccessRules`
  HIGH, `ServiceKit.collaboration` CRITICAL, and `Tenancy.tenant_session` and `open_session`
  CRITICAL; `detect_changes` rated stage 2 CRITICAL (every read, listing, commit and move route),
  which is its intent. The owner decided each (DD-1, DD-28, DD-37).
- MWBv2 (consumer): as planned, medium. The extra points for its owner (task 4.1): a token whose
  agent the policy does not name is refused with 403 on every route (DD-14); a listing by a
  per-aggregate grantee is refused; the Zitadel instance needs impersonation enabled before it
  issues `act`.
- Public names added to `rdf_persistence`: `AgentCeiling`, `PolicyDocument`, `RelationCondition`
  (DD-7).

## Reconciliation

What was built against this shape (P-0004), stage by stage; rolling, one row per merged PR:

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 one decision point, part one | #838 | 1.1 the policy file (`load_policy`, `PolicyDocument`, `AgentCeiling`, `RelationCondition`); 1.2 `agent` on `VerifiedCaller` and `Authorised`, the verifier reads `act`; 1.5 SHACL in `schema/services/shacl.py` with `require_conforms` | split in two after the impact rated `AccessRules` HIGH and `ServiceKit.collaboration` CRITICAL (DD-1, owner); merged on the local gate, without the stage review or CI (DD-8, owner); `jwks.py` claim helpers moved to `jwt_claims.py` (DD-9); `Documents._check` removed (DD-5) |
| 1b one decision point, part two | #845 | 1.3 `AccessPolicy` (`decide`, `visible_graphs`, `readable_slots`, the agent ceiling, the relation roles); 1.4 every caller of `AccessRules` on the policy, `caller_of`, `install_service` takes a path, rules or policy | `Visibility` a LinkML class, not a dataclass (DD-19, P-0007); `readable_slots` left `AccessRules` in 1.4 (DD-11); `router.py` and the tenant listing joined 1.4 (DD-12); `kit.py` and `access.py` ceilings rose (DD-13, DD-15); a workflow move and a change of assignees bound by the agent's ceiling after the review (DD-18); one test removed with its method (DD-16) |
| Fix before stage 2 | #855 | `AccessPolicy.decide_tenant_creation`: tenant creation bounded by the agent's ceiling | not in the plan: stage 1's review found `require_tenant_creator` skipped the ceiling (DD-20); a security fix with its own PR |
| Hand-over | #857 | the stage-2 hand-over notes | docs only |
| 2 the check in the session | #883 | 2.0a to 2.0e the review warnings of stage 1; 2.1 `ScopeGuard`, `GuardedCatalogue`, `require_commit` before the update; 2.2 `CallerGuard`; 2.3 the `guard` keyword on every session opener; 2.4 `caller_session`, `checked_session`, trusted blocks for the verbs and observers, the checked bus; 2.5 `core_enforcement.feature`; 2.6 the gates | the cascade is not checked as a root: only an explicit Prohibition of `delete` refuses a cascaded part (DD-31, DD-32, supersedes DD-22); `CommitChange` and `ChangeKind` are LinkML (DD-25); `GuardedCatalogue` covers `page` and `lookup` too (DD-27); a guarded listing needs the right to read the tenant (DD-36); no size ceiling rose, blocks moved into parts (DD-30); no coordinator, the lead merged on green local gates (DD-33, DD-37) |
| 3 conditions, agents and the stream | #886 | 3.1 the `assignee` condition end to end (`assignee_condition.feature`); 3.2 the service agent end to end, `require_principal` takes `agent` as a required keyword (DD-38, breaking), the Zitadel evidence; 3.3 the stream's promises pinned (`event_stream_access.feature`, `test_events_route.py`); 3.4 the docs, with a new how-to for a new surface; a text lookup refused like a listing; the observer-queued command pinned | `Assignments` and `Discussion` count no relation role (DD-35); the stream's promises are stated and pinned by tests (3.3); 3.5 the close is the lead's |

Closed after the table was written: 3.5 (#886 merged), 4.1 (the note handed to the owner, who
passes it on), 4.2 (#887), the archive (#890).

### Spec deltas, checked against the code

Each requirement and scenario of `specs/` was read against the code and `tests/audit/scenario-map.csv`.
Every scenario has a test row. Four statements were false or missing and were corrected:

1. `rp-access`, "Access is checked below every surface": the delta said the roots a cascade adds
   need `delete`. The code refuses a cascaded part only on an explicit Prohibition of `delete`
   (DD-31, DD-32); the sentence now says so.
2. Same requirement: a listing or text lookup refused to a caller who may not read the tenant
   (DD-36) was not stated; it is now.
3. Same requirement: the scenario "a command an observer queues runs checked" was marked by
   `test_checked_bus.py` and named in the scenario map, but absent from the delta (`make check-map`
   reported it as an unknown name); it is now a scenario.
4. `rp-access`, "Creating a tenant is closed until the consumer names who may": the main spec
   decides from the caller's global roles alone, but #855 (DD-20) bounds creation by the agent's
   ceiling too; the delta now modifies the requirement, with three agent scenarios mapped to the
   #855 tests (epic-end review L2-1).

### Promised but not delivered

- **`prov:actedOnBehalfOf` in the commit's PROV activity.** The activity's agent stays the user.
  Left out to keep the activity's shape (the rabbit-hole above); B8 needs it for the assistant's
  audit and does it there.
- **A commit-time SHACL guard.** A no-go here (DEC-9): a body and a stored aggregate validate
  differently, so a surface that writes without a body (B8 tools may) is not checked against the
  shapes. Decide when B8 writes.
- **Relations beyond `assignee`** (author, member of), and any relation condition on `read`.
  A no-go: only when a story needs one (R-0021).
- **Splitting `access/services/access.py`.** The file stays whole and its size ceiling rose to 475
  (DD-15) and 1.4 lowered it to 462; the access-record loading would touch 15 importers, the public surface
  and the generated reference, so it is its own small change (P-0059).
- **`fine-grained-access` and the GraphQL surface.** Reshaped by their owners' changes, not here
  (DEC-10; task 4.2, #887): `readable_slots` still answers "every slot", and the GraphQL surface
  moves onto `kit.caller_session` in B9 (`gated-sparql-graphql`, which superseded
  `graphql-read-api`).
- **Checking the session's raw SPARQL paths.** As the rabbit-hole said: they stay unchecked and
  named, and `load_graph`, `mark_relayed` and `mark_failed` on a caller's session are reachable
  from consumer code only (DD-34, in the docs).
- **Revocation inside a long session.** Access is read once when the session opens; revisit if
  B8's work handle keeps a session across calls.
- **Whether MWBv2 opens sessions directly** (review Q-25): unverified, it decides the consumer
  impact's weight.
- **The epic-end review's findings left under the floor** (DD-38), each filed:
  - a part re-pointed to a whole the caller may delete is deleted with it (L1-W1): #887, with
    `fine-grained-access`;
  - the assignee relation decided in one place: #892;
  - the rule table handed out without the ceiling (`kit.rules`): #894;
  - a fence against system-reach sessions for a caller's data: #895;
  - Prohibition matching in one place (L23-S5): #896;
  - the small test debts, including the e2e agent-token test unrun since its fix: #897;
  - the collection-rule count oracle, which was there before.

B4 DEC-7 (#864), open when the table was written, is decided: the session's write shorthands stay
(DD-39).

"Three stages, one PR each" (Appetite) became six PRs: stage 1
split in two (DD-1), one critical fix (DD-20) and one hand-over page.
