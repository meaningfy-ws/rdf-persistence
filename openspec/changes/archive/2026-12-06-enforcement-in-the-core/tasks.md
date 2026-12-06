> Derives from: EPIC `enforcement-in-the-core` (proposal.md), backlog B5 of the toolkit critical review. Decisions: DEC-1 to DEC-13 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-11 ([design.md#decisions](design.md#decisions)). Q-20, Q-21, Q-27 and Q-B5-1 to Q-B5-7 answered by the lead's choice on the owner's "go ahead, finish", 2026-12-04, overrulable (inputs/qa.md). Clarity gate: evidence/clarity-gate.md.

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Commit body
`Refs: enforcement-in-the-core <task> <D-n>`. Builders never commit, never run by hand
`make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest
--testmon`; wait for a long command through its completion notice, never `tail --pid`, `tail -f …
| grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv sync` in a
shared worktree. Three stages, one PR each (LARGE); review set for LARGE per `epic-delivery`, with
the security lens reading [D-4's table](design.md#d-4) against the code at stages 2 and 3.

**`rp-manifest.json` inputs.** Tasks 1.1 and 1.2 edit `rdf_persistence/model/rp_access.yaml` and
the access callers model (`rdf_persistence/model/technical/access/rp_access_services.yaml`,
`rp_access_callers.yaml` once `module-size-and-layers` DEC-15 lands) and, in 1.2,
`rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` (`Authorised.agent`): each builder works in its own
worktree and runs `make generate` there after each edit; the regenerated code goes into its commit.
They run one after the other (both regenerate the access models). No other task edits an input.

**Stage rule (security first).** No stage leaves a surface less guarded: every existing access
test (`tests/unit/access/`, `tests/unit/api/`, the feature files on grants and hidden aggregates,
`tests/e2e/test_library_policy.py`) stays green with its assertions unchanged at the end of each
stage. A test that turns red is a finding for the lead (RISK-2), never an assertion to edit.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row; each ADDED or MODIFIED scenario of `specs/` is named by at least one row. Builders list
their new test ids; the lead adds the rows at each stage's close.

**Tests moved or rewritten.** `tests/unit/api/test_shacl.py` moves to
`tests/unit/schema/test_shacl.py` (import changed only); it still runs in the unit lane and proves
the warm-up and lock rules of D-7. `tests/unit/access/test_session_find.py:199` (`find` ignores
Prohibitions) keeps proving it for a session **without** a guard; the guarded case is a new test.
No test is removed.

## 0. Before the stages

- [x] 0.1 The lead's choices of inputs/qa.md folded into proposal.md, design.md and this file;
  the clarity gate run and logged in [evidence/clarity-gate.md](evidence/clarity-gate.md)
  (planner, 2026-12-04). Accept: no assumed answer left; gate at or above 8.8 (R-0005).
- [x] 0.2 (Stage-1 part done 2026-12-05: branch, B1 confirmed, recheck re-read, reindex, impact,
  drift in design.md DD-3; stage-2 part done: B4 archived, D-6's sites re-read in
  [evidence/stage-2-d6-sites.md](evidence/stage-2-d6-sites.md), drift in DD-26.)
  Branch `feat/enforcement-in-the-core-1` from `develop`; confirm B1 is delivered
  (`open_schema_session`, `tenant_creator_roles` present) and, before stage 2, B4's stages 2 to 4
  (`session_scope.py`, `aggregate_reads.py`, `commit_request.py`, `commit_state.py` present); re-read
  [inputs/recheck.md](inputs/recheck.md) and D-4's table against B4's delivered code and fold a
  drift into D-4 (RISK-5); `make reindex`; GitNexus impact on `AccessRules`, `Gate`,
  `ServiceKit.collaboration`, `Tenancy.tenant_session`, `SessionScope` (lead). Accept: facts hold
  or are folded in; a HIGH or CRITICAL impact goes to the owner.

## 1. Stage 1: one decision point (REST answers unchanged)

Wave A: 1.1 ∥ 1.5. Wave B: 1.2 (after 1.1: both regenerate). Wave C: 1.3. Wave D: 1.4. Wave E: 1.6.

- [x] 1.1 The policy file ([D-2](design.md#d-2), DEC-6, DEC-8). Layer: domain model (generated)
  and access services. Files: `rdf_persistence/model/rp_access.yaml` (`PolicyDocument`,
  `AgentCeiling`, `RelationCondition`, `RoleDefinition.relation`) and its regenerated code; new
  `rdf_persistence/access/services/policy_file.py` (`load_policy`); `access.py`
  (`load_role_definitions` returns `load_policy(path).roles`). Own worktree, `make generate`.
  Tests: `tests/unit/access/test_policy_file.py` (new, unit). Test first: TC-1.1-2 red (no
  `load_policy`). Accept: the table green; every existing `load_role_definitions` test green
  unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1-1 | today's list file (`editor`, `reader`) | `PolicyDocument(roles=[…], agents=[])` |
  | TC-1.1-2 | mapping with `roles` and one `agents` entry | both decoded |
  | TC-1.1-3 | mapping with key `grants` | `InvalidRoleDefinition` naming the file and `grants` |
  | TC-1.1-4 | role `reviewer`, `relation: assignee`, actions `[read, annotate]` | `InvalidRoleDefinition` naming `reviewer` |
  | TC-1.1-5 | the same agent IRI twice | `InvalidRoleDefinition` naming the agent |
  | TC-1.1-6 | agent with empty `actions` | `InvalidRoleDefinition` |
  | TC-1.1-7 | `relation: author` | `InvalidRoleDefinition` (not in the enum) |

- [x] 1.2 The caller's agent ([D-3](design.md#d-3), DEC-7), after 1.1. Layer: technical model,
  adapter. Files: the access callers model (`VerifiedCaller.agent`) and its regenerated code;
  `rdf_persistence/access/adapters/jwks.py`; `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`
  (`Authorised.agent`, also a generation input) and its regenerated code;
  `rdf_persistence/api/entrypoints/auth.py` (`Gate.authorised` copies the agent). Own worktree,
  `make generate` after each model edit. Tests:
  `tests/unit/access/test_jwks_agent.py` (new, unit, the testkit's signing keys). Test first:
  TC-1.2-1 red. Accept: table green; the verifier's existing tests green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2-1 | `sub: u1`, `act: {sub: a1}` | `principal={iss}/users/u1`, `agent={iss}/users/a1`, the user's roles |
  | TC-1.2-2 | no `act` | `agent is None` |
  | TC-1.2-3 | `act: "a1"` (not an object) | `InvalidToken` |
  | TC-1.2-4 | `act: {}` or `act: {sub: "."}` | `InvalidToken` |
  | TC-1.2-5 | `act: {sub: a1, act: {sub: a2}}` | `InvalidToken` (chain) |
  | TC-1.2-6 | `Gate.authorised(caller with agent a1, access, b1)` | `Authorised.agent == {iss}/users/a1` |

- [x] 1.3 `AccessPolicy` and the relation roles ([D-1](design.md#d-1), [D-9](design.md#d-9),
  DEC-1, DEC-7, DEC-8), after 1.2. Layer: access services. Files: new
  `rdf_persistence/access/services/policy.py`; `access.py` (`_relation_permits`, the `relations`
  keyword on `require`, `may`, `roles`, `allowed_actions`; `readable_slots` removed). Tests:
  `tests/unit/access/test_policy.py` (new, unit; one parametrised table from the
  [worked example](design.md#algorithm--approach) rows on `decide`). Test first: the agent rows
  red. Accept: table green; `tests/unit/access/` green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3-1 | editor, `decide(b1, MODIFY)` | passes |
  | TC-1.3-2 | outsider, `decide(b1, READ)` | `NotFound` |
  | TC-1.3-3 | agent A (`[read]`) for editor, `decide(b1, READ)` / `(b1, MODIFY)` | passes / `Forbidden` |
  | TC-1.3-4 | agent Z (absent) for editor, `decide(b1, READ)` | `Forbidden` |
  | TC-1.3-5 | agent A for outsider, `decide(b1, READ)` | `NotFound` (user first) |
  | TC-1.3-6 | reviewer granted on T, `decide(b1, ANNOTATE)` without / with `relations={"assignee"}` | `Forbidden` / passes |
  | TC-1.3-6b | holding only `reviewer` on T, `decide(b1, READ, relations={"assignee"})` | `NotFound` (DD-6, DD-10) |
  | TC-1.3-7 | `visible_graphs` for editor with a Prohibition of `read` on b1 | `Visibility(True, {graph(b1)})` |
  | TC-1.3-8 | `readable_slots(...)` | `None` |
  | TC-1.3-9 | `decide_application(agent A for app-editor, MODIFY)` | `Forbidden` |
  | TC-1.3-10 | `holds_relation_role(reviewer, …, b1)` / `(editor, …, b1)` | `True` / `False` |

- [x] 1.4 Every caller on the policy ([D-1](design.md#d-1), [D-2](design.md#d-2),
  [D-8](design.md#d-8), DEC-1, DEC-3), after 1.3. Layer: entrypoints, services. Files:
  `rdf_persistence/api/entrypoints/{auth.py,kit.py,service.py,sse.py,catalogue_routes.py}`,
  `rdf_persistence/api/services/lookup.py`, `rdf_persistence/collaboration/services/{collaboration.py,
  transitions.py,assignments.py,prefixes.py,discussion.py,reference_collections.py}` (each
  `AccessRules` call, `require`, `may`, `roles`, `allowed_actions`, `hidden_graphs`, `prohibits`,
  → the policy; the kit holds `policy`, `kit.rules` returns `policy.rules`); `kit.py` gains
  `caller_of` and uses it at `:592`, `:796`, `:815` (D-3); `install_service` accepts `Path`,
  `AccessRules`, `AccessPolicy`. Tests: `tests/unit/api/test_service_kit.py` (new cases:
  `install_service` with each of the three; an agent token through `kit.require` refused when
  absent from the policy; `kit.authorise` on an agent's `Authorised` keeps the ceiling). Test
  first: the agent case red. Accept: new cases green; `rg "_?rules\.(require|may|roles|allowed_actions|hidden_graphs|prohibits|require_application|require_tenant_creation|readable_slots)\("
  rdf_persistence/` (`require_tenant_creation` added by DD-20) finds calls only inside
  `rdf_persistence/access/services/policy.py`; every
  existing access test green unchanged (stage rule).
- [x] 1.5 SHACL in the library ([D-7](design.md#d-7), DEC-9). Layer: schema services. Files:
  `rdf_persistence/schema/services/shacl.py` (moved, plus `require_conforms`),
  `rdf_persistence/api/services/documents.py`, `rdf_persistence/core/domain/sparql_parsing.py`
  (docstring), `rdf_persistence/testkit/guards.py` (import), `tests/unit/schema/test_shacl.py`
  (moved), `tests/unit/schema/test_require_conforms.py` (new, unit). Test first:
  `test_require_conforms.py` red (no function). Accept: a book without its required title raises
  `InvalidBody` naming `title`; a valid one passes; `make check-architecture` green; the REST body
  validation tests green unchanged.
- [x] 1.6 Close stage 1 (lead): scenario-map rows; `make check-all`; review set; PR into
  `develop` (`feat: decide access at one policy point`), GitNexus `detect_changes` before the last
  commit. Accept: the stage rule holds.

## 2. Stage 2: the check in the session

Wave A: 2.0a ∥ 2.0c ∥ 2.0d+2.0e ∥ 2.1. Wave B: 2.2 (after 2.0a) ∥ 2.3 (after 2.1). Wave C: 2.4.
Wave D: 2.5. Wave E: 2.6. (DD-21 added 2.0a to 2.0e and moved 2.2 after 2.0a.)

- [x] 2.0a The policy's rules injected; relations typed (DD-21: review L3 W2, L45 W1). Layer:
  access services. Files: `rdf_persistence/access/services/{policy.py,access.py}` (a generation
  input: `make generate` in the builder's worktree), `rdf_persistence/collaboration/services/
  transitions.py`, the kit and service where they build a policy. `AccessPolicy(rules, ceilings)`
  takes its `AccessRules` injected; `AccessPolicy.from_document(document, iris)` builds both;
  `from_rules` and `with_rules` construct through `__init__` (no `cls.__new__`, no
  `copy.copy`). `relations` is `frozenset[RelationCondition]` on every signature; the
  `access.ASSIGNEE` string constant goes (the vocabulary's `ASSIGNEE` predicate keeps its name).
  Tests: `tests/unit/access/test_policy.py` (a policy from rules alone refuses an unnamed agent;
  `with_rules` keeps the ceilings). Accept: existing access tests green unchanged but for the
  constructor call sites.
- [x] 2.0c `act.sub` validated as `sub` is (DD-21: review L45 W2). Layer: access adapters.
  Files: `rdf_persistence/model/technical/access/rp_access_adapters.yaml` (new class `ActorClaim`,
  `sub` with the pattern `JwtClaims.sub` has; a generation input), `rdf_persistence/access/
  adapters/jwt_claims.py`. Tests: `tests/unit/access/test_jwks_agent.py` (`act.sub = " a"` →
  `InvalidToken`; a valid one still names the agent).
- [x] 2.0d The ceiling cannot be skipped again (DD-21: review L1 S1, closes L3-S4). Files: new
  `tests/unit/tooling/test_policy_decisions.py`: fails when `.rules.<name>(` or `_rules.<name>(`
  for the 1.4 names plus `require_tenant_creation` appears outside
  `rdf_persistence/access/services/`; a planted call in a temp file fails it.
- [x] 2.0e The shapes copied off the event loop (DD-21: review L2 W3). Files:
  `rdf_persistence/schema/services/shacl.py` (`require_conforms` copies the shapes inside the
  worker thread), `tests/unit/schema/test_shacl.py` (the copy runs off the loop thread; the
  shapes graph is unchanged after a call).

- [x] 2.1 The port on the scope ([D-4](design.md#d-4), DEC-2, DEC-5). Layer: persistence services.
  Files: new `rdf_persistence/persistence/services/scope_guard.py`; B4's `session_scope.py`
  (`guard`, `GuardedCatalogue`, `ValueError` on both), `aggregate_reads.py` (`graphs_with`,
  `heads`), `commit_request.py` (the call before the update), `commit_state.py` (a read-only
  property only if D-4's last bullet applies). Tests: `tests/unit/persistence/test_scope_guard.py`
  (new, unit, the testkit's fake store and a recording fake guard). Test first: TC-2.1-1 red.
  Accept: table green; a guard-less session's tests green unchanged; no store call made by the
  guard (RISK-4).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1-1 | fake guard refusing b1; `get_graph(b1)` | the guard's error; no store query for b1 |
  | TC-2.1-2 | fake guard hiding graph(b1); `find(Book)` | b2, b3; the plan's hidden set holds graph(b1) |
  | TC-2.1-3 | add b4, replace b2, remove b3 in one transaction | `require_commit` gets `[b4 CREATED, b2 REPLACED, b3 REMOVED]` before any update request |
  | TC-2.1-4 | remove b1 whose dependent c1 cascades | `require_commit` gets b1 and c1 `REMOVED` |
  | TC-2.1-5 | guard refusing at commit | nothing written; the store saw no update |
  | TC-2.1-6 | `graphs_with(p)` with b1 unreadable | b1 left out |
  | TC-2.1-7 | inside `guard.trusted("x")` | no check called |
  | TC-2.1-8 | `SessionScope.of(..., guard=g, may_read=f)` | `ValueError` |

- [x] 2.2 `CallerGuard` ([D-5](design.md#d-5), DEC-4, DEC-5). Layer: access services. Files: new
  `rdf_persistence/access/services/guard.py`. Tests: `tests/unit/access/test_caller_guard.py`
  (new, unit). Test first: TC-2.2-1 red. Accept: table green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2-1 | reader; `require_commit([b4 CREATED])` | `Forbidden` |
  | TC-2.2-2 | editor with a Prohibition of `delete` on c1; `[b1 REMOVED, c1 REMOVED]` | `Forbidden` |
  | TC-2.2-3 | reviewer, assignee of b1 per `assignees`; `[b1 REPLACED]` with reviewer permitting `modify` | passes |
  | TC-2.2-4 | the same, not an assignee | `Forbidden`; `assignees` called once |
  | TC-2.2-5 | editor; `[b1 REPLACED]` | passes; `assignees` never called |
  | TC-2.2-6 | guard g; task A runs `with g.trusted("comment"): await event.wait()`; task B, started from outside the block in the same task group, reads `g.is_trusted` while A waits | A sees `True`, B sees `False`; after A leaves, `False` in both |
  | TC-2.2-7 | `CallerGuard.application(policy, app-editor)`; `require_commit([x CREATED])` | passes; for a tenant owner, `Forbidden` |
  | TC-2.2-8 | `trusted("comment")` | one span `rp.access.trusted`, attribute `rp.access.verb=comment` |

- [x] 2.3 The `guard` keyword ([D-6](design.md#d-6), DEC-2), after 2.1. Layer: persistence,
  tenancy, collaboration services. Files: `rdf_persistence/persistence/services/session.py`
  (`open_session`, `Session.__init__`), `rdf_persistence/tenancy/services/tenancy.py`
  (`tenant_session`, `application_session`, `_session`, `rename`, `_relabel_root`, the
  `assignees` reader), `rdf_persistence/collaboration/services/schema_sessions.py`
  (`open_schema_session`). Tests: `tests/unit/tenancy/test_guarded_sessions.py` (new, unit, the
  testkit's fake store, a `CallerGuard` over the toy policy). Test first: TC-2.3-1 red. Accept:
  table green; guard-less sessions' tests green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.3-1 | `tenant_session(T, editor, guard=g)`, g with a Prohibition of `read` on b1; `get_graph(b1)` | `Forbidden` |
  | TC-2.3-2 | `tenant_session(T, editor)` (no guard); `get_graph(b1)` | read; span attribute `rp.access.reach=system` |
  | TC-2.3-3 | the guarded session of TC-2.3-1 | span attribute `rp.access.reach=caller`; `session.guard is g`; `session.may_read("b1")` is `False` |
  | TC-2.3-4 | `tenant_session(T, editor, guard=g, may_read=f)` | `ValueError` |
  | TC-2.3-5 | `application_session(app-editor, guard=CallerGuard.application(...))`; add an application aggregate | committed; for a tenant owner, `Forbidden` |
  | TC-2.3-6 | `open_schema_session(..., guard=g)`; a reader adds a book | `Forbidden`; the schema invariants still apply for an editor (duplicate key → `KeyConflict`) |
  | TC-2.3-7 | `Tenancy.rename(T, "new", editor, guard=g)` with g refusing `modify` on the tenant root | `Forbidden`, label unchanged |
  | TC-2.3-8 | the `assignees` reader on b1 assigned to p1 | `frozenset({p1})`, one store query |
- [x] 2.4 Guarded sessions in the kit and the bus ([D-6](design.md#d-6), DEC-3, DEC-4), after 2.2
  and 2.3. Layer: entrypoints, services. Files: `rdf_persistence/api/entrypoints/{kit.py,router.py,
  catalogue_routes.py,sse.py}` (`guard`, `checked_session`, `caller_session`, every site of
  [D-6's table](design.md#d-6): `router.py:353`, `:377`, `:426`, `:463`, `:535`, `:568`, `:630`,
  `:715`, `:857-862`; `catalogue_routes.py:97`; `kit.py:740`, `:770`, `:801`, `:808`; `sse.py:100`;
  `ServiceKit.session`'s docstring), `rdf_persistence/api/services/aggregates.py` (`_replace_class`,
  `_transformed`, `create`, `replace`, `remove`, `write_all`, `_plan`: `may_read` → `guard`; sites
  `:98`, `:137`, `:221`, `:226`, `:268`, `:275`, `:307`, `:344`, `:388`),
  `rdf_persistence/api/services/file_removal.py` (`remove_with_files`: `may_read` → `guard`, `:48`),
  `rdf_persistence/collaboration/services/{collaboration.py,transitions.py,assignments.py,
  discussion.py}` (trusted blocks for comment, transition, assign),
  `rdf_persistence/messaging/services/messagebus.py` (`publish` runs observers in
  `trusted("observe")`; docstrings: `Work.session` is the caller's checked session), new
  `tests/unit/tooling/test_trusted_blocks.py`. Tests: that tooling test,
  `tests/unit/api/test_caller_session.py` and `tests/unit/messaging/test_checked_bus.py` (new,
  unit). Test first: TC-2.4-1 red (it commits today). Accept: table green;
  `rg "may_read=" rdf_persistence/api` finds only `sse.py:98` and `kit.py:847`, `:937` (system
  reach); `rg "kit\.session\(|self\.session\(" rdf_persistence/api` finds only `kit.py:430`;
  `ast-grep` finds `VerifiedCaller(` in `kit.py` only in `caller_of`, `require_principal` and
  `:879`, `:902` (RISK-10); the tooling test fails on a planted `.trusted(` in `api/` and passes on
  the repository; stage rule.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.4-1 | a command handler run for a reader adds a book through `work.unit_of_work()` | `Forbidden`; no book stored |
  | TC-2.4-2 | `kit.caller_session(editor, T)`; `find(Book)` with a Prohibition of `read` on b1 | b2, b3 |
  | TC-2.4-3 | agent A (`[read, annotate]`) for editor: `kit.collaboration(kit.require_aggregate(...))`; `comment(b1)`, then `collaboration.session` replaces b1 | comment stored; replace `Forbidden` (the agent survived `caller_of`) |
  | TC-2.4-4 | an observer of `Comment` that adds a summary record, after a reader-with-`annotate` comments | the summary is stored (observer in `trusted("observe")`) |
  | TC-2.4-5 | the router's listing for an editor with a Prohibition of `read` on b1, through `checked_session` | same page as before this task (b2, b3) |
  | TC-2.4-6 | the SSE replay for a reader with a Prohibition of `read` on b1 | no b1 event replayed |
  | TC-2.4-7 | `kit.session(T, editor)` | unchecked (system reach), docstring says so |
- [x] 2.5 Feature tests through the core. Layer: feature tests. Files:
  `tests/feature/core_enforcement.feature` and its steps (new), each scenario run through
  `kit.caller_session` and, where it writes, through a message-bus handler, with no REST route.
  Scenario ids (used in the scenario map; spec file and scenario name):

  | ID | Spec | Scenario |
  |---|---|---|
  | SC-A1 | `specs/rp-access` | a handler acting for a reader cannot create |
  | SC-A2 | `specs/rp-access` | a listing through a checked session |
  | SC-A3 | `specs/rp-access` | a cascade under a Prohibition |
  | SC-A4 | `specs/rp-access` | a reviewer still comments |
  | SC-A5 | `specs/rp-access` | system reach |
  | SC-S1 | `specs/rp-aggregate-store` | a hidden book through a caller's session |
  | SC-V1 | `specs/rp-service-api` | a surface without a route |
  | SC-V2 | `specs/rp-service-api` | the REST answers do not change (the existing access feature files, run unchanged) |

  Test first: SC-A1 red on a stub step. Accept: the eight green; no consumer term. (3.1 to 3.3 own
  SC-A6 to SC-A10 and SC-E1 to SC-E3; 1.5 owns SC-V3.)
- [x] 2.6 Close stage 2 (lead): `make check-all`, `make test-containers` (the session's store
  calls changed); each newly red existing test triaged into `## Delivery decisions` of design.md
  (RISK-2); scenario-map rows; review set with the security lens on D-4; PR
  (`feat!: check access in the session for a caller`, body naming the `find` and cascade
  behaviour changes); `detect_changes`.

## 3. Stage 3: conditions, agents end to end, and the stream

Wave A: 3.1 ∥ 3.2 ∥ 3.3. Wave B: 3.4. Wave C: 3.5.

- [x] 3.1 The `assignee` condition end to end ([D-9](design.md#d-9), DEC-8). Layer: collaboration
  services, feature tests. Files: `rdf_persistence/collaboration/services/{transitions.py,
  collaboration.py}` (`relations` passed), `tests/feature/assignee_condition.feature` (new), the
  toy roles in `tests/toy.py` (a `reviewer` with `relation: assignee`). Test first: "a reviewer not
  assigned may not approve" red. Accept: the rp-access scenarios of the condition green through
  REST and `kit.caller_session`; `Held-Roles` names `reviewer` only for an assignee.
- [x] 3.2 A service agent end to end ([D-3](design.md#d-3), DEC-7). Layer: feature, e2e. Files:
  `tests/feature/service_agent.feature` (new, the testkit's token signer with `act`), and in
  `tests/e2e/` one test against the identity provider the e2e lane runs, recording whether it
  issues `act` by token exchange (RISK-6) in `evidence/agent-token.md`. Test first: "an agent
  limited to reading" red. Accept: the rp-access agent scenarios green; the evidence file says yes
  or no with the provider's version.
- [x] 3.3 The stream's promises ([D-8](design.md#d-8), DEC-11). Layer: unit and feature. Files:
  `tests/unit/api/test_events_route.py` (new cases), `tests/feature/event_stream_access.feature`
  (new). Test first: "a delete of a readable aggregate discloses no content" (asserting no triple
  of the deleted book in the event body) red only if it leaks; if green at once, the test is kept
  as the pin and the report says so. Accept: the rp-events scenarios green; a revoked grant stops
  events within `access_ttl_seconds` + 1 s with a fake clock.
- [x] 3.4 Docs ([D-10](design.md#d-10), [D-11](design.md#d-11)), after 3.1 to 3.3. Files:
  `docs/modules/ROOT/pages/howto/access.adoc`,
  `docs/modules/ROOT/pages/architecture/access-control.adoc`, new
  `docs/modules/ROOT/pages/howto/enforce-access-on-a-new-surface.adoc`,
  `docs/modules/ROOT/pages/questions.adoc`, the nav file listing how-tos. Accept: the docs gate
  (`make check-docs`, run by the checker) green; the how-to holds D-11's six points; no consumer
  term.
- [x] 3.5 Close stage 3 (lead): `make check-all`; scenario-map rows; review set; PR
  (`feat!: bound service agents and assignees by the policy`, breaking since DD-38);
  `detect_changes`.

## 4. After merge

- [x] 4.1 Tell MWBv2's owner (through the owner; nothing sent without consent): `kit.caller_session`
  for any session opened for a user, the policy file's mapping form, the cascade 403, this change
  id to name (lead). Done 2026-12-06: the note was handed to the owner, who passes it on.
- [x] 4.2 Put to the owner the five changes `fine-grained-access` needs
  ([design.md](design.md#what-fine-grained-access-must-change-q-27-b-dec-10)), the re-parenting
  gap DD-38 hands it, and that B9 (`gated-sparql-graphql`, which superseded `graphql-read-api`)
  opens its GraphQL through `kit.caller_session` (lead). Done 2026-12-06: filed as #887 with the
  owner's yes.

## Open issues

- [x] B4 DEC-7, issue #864: keep `Session.add_graph`, `replace_graph` and `remove` as shorthands
  or deprecate them for `transaction()`. Not blocking: all three commit through
  `CommitRequest.send`, where the guard checks (D-4). Decided: keep them (DD-39). #865 (Transaction
  reads Session's private attributes) is B4's follow-up; stage 2 needs none of them.
- [x] `require_principal` (`kit.py:538`) serves background jobs acting for a principal and carries
  no agent, so a job a service agent starts would run with the user's full rights (fresh gate,
  run 2; RISK-10). Before stage 3 closes, either give it an `agent` parameter fed from
  `caller_of`, or state as a no-go in the access page that agent-started jobs must not use it,
  with a test that refuses one.

- [ ] Name the service agent in the commit's PROV activity (`prov:actedOnBehalfOf`): B8 needs it
  for the assistant's audit; left out here to keep the activity's shape (rabbit-hole).
- [ ] A commit-time SHACL guard: a body and a stored aggregate validate differently; decide when
  a surface writes without a body (B8 tools may).
- [ ] Relations beyond `assignee` (author, member of): only when a story needs one (R-0021).
- [ ] Split `access/services/access.py` by responsibility (P-0059): move the access-record loading
  (`load_caller_access`, `_caller_access`, `_access_mapper`, `CONSTRUCT_CALLER_ACCESS`) to its
  own module and lower the size ceiling (DD-15 raised it to 475). It touches 15 importers, the
  public surface fixture and the generated reference, so it is its own small change.
- [x] Decide whether `Assignments` (who may take the work) and `Discussion` (who sees a comment)
  count a relation role for the root's assignees: neither does (DD-35).
- [ ] `fine-grained-access` reshaped onto the point (Q-27 (b)): its owner's change, not this one.
- [ ] B9 (`gated-sparql-graphql`, which superseded `graphql-read-api`) opens its GraphQL through
  `kit.caller_session`: carried by that change.
- [ ] Whether MWBv2 opens sessions directly for users (review Q-25): decides RISK-1's weight.
- [ ] Revocation inside a long session (access read once when the session opens): revisit if B8's
  work handle keeps a session across calls.

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 1.1 ∥ [x] 1.5 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.6 · [x] 2.1 ∥ [x] 2.2 · [x] 2.3 · [x] 2.4 · [x] 2.5 · [x] 2.6 · [x] 3.1 ∥ [x] 3.2 ∥ [x] 3.3 · [x] 3.4 · [x] 3.5 · [x] 4.1 · [x] 4.2

## Verification

Each spec scenario of `specs/` maps to a test in `tests/audit/scenario-map.csv`; `make check-all`
green at each stage with every existing access test unchanged; `make test-containers` green at
stage 2; `openspec validate enforcement-in-the-core --strict` green.
