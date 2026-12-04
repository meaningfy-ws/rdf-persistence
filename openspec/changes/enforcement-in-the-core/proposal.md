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

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-access`: access checked below every surface; the policy file; service agents; the assignee
  condition.
- `rp-aggregate-store`: `find` on a guarded session honours Prohibitions of `read`.
- `rp-events`: what a delete event discloses; the delivery guarantee and the revocation bound.
- `rp-service-api`: one checked session per caller for every surface; SHACL in the library.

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
