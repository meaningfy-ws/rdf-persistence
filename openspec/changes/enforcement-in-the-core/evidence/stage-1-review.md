# Stage 1 review (DD-8): held with split-the-session's epic-end review, 2026-12-05

DD-8 merged stage 1 (#838, #845) without its review: "the epic-end full review covers this
stage's diff". The owner asked for it now. Four read-only reviewer runs, one per lens group of the
full set (L1, L2, L3, L4+L5), over `a53034197^1..a53034197` and `b2872508d^1..b2872508d`, read
at `develop` `b2872508d`. Nothing here is fixed or accepted yet: this change's lead and the owner
decide each finding. The split-the-session lead verified finding 1 in the code.

Results: `L1: critical=0 warning=1 suggestion=2`, `L2: critical=1 warning=3 suggestion=3`,
`L3: critical=0 warning=2 suggestion=4`, `L4+L5: critical=0 warning=3 suggestion=6`.

## 1. Tenant creation is not bounded by the agent's ceiling (L2 Critical; L1 W1; L3 W1)

`ServiceKit.require_tenant_creator` (`api/entrypoints/kit.py:622`), behind `Gate.tenant_creation`
(`auth.py:84-93`) and `POST /{tenant_segment}`, calls `AccessRules.require_tenant_creation` and
never `AccessPolicy.within_ceiling`. A token whose `act` names an agent the policy does not list,
or one with a `[read]` ceiling, creates a tenant when its user holds a creator role. The CHANGELOG
("on every route"), the upgrade notes and rp-access's SHALL ("A service agent acts with at most
its user's rights") say otherwise. No test covers it; task 1.4's `rg` pattern lacks
`require_tenant_creation`. Proposed fix (reviewers agree): `AccessPolicy.decide_tenant_creation
(caller, creator_roles)` running the user's rule, then `within_ceiling(caller, Action.MODIFY)`;
the kit calls it; tests for an unlisted and a read-only agent; widen the `rg`. Verified by the
split-the-session lead: `kit.py:622` reads `self.rules.require_tenant_creation(caller, ...)`.

**Owner's decision (2026-12-05):** this change's next task, before its stage 2: recorded in its
design.md and fixed by its lead, with the CHANGELOG's "on every route" made true.

## Warnings

- L2 W2: `router.py:331-333` sets `Held-Roles` / `Allowed-Actions` from `policy.roles` /
  `allowed_actions` without `relations`, so REST never reports a relation role, even for the
  assignee; the only test goes through `Collaboration.roles_held`. Owed to task 3.1, or record it.
- L2 W3: `schema/services/shacl.py:145-147` `require_conforms` copies the shapes on the event loop
  (`scratch += shapes`) before the worker thread; the old `Documents._check` copied inside the
  thread. A synchronous copy per request; no test pins the thread or the unchanged shapes.
- L2 W4: no green `make check-all` is on record for the merged tree of either PR (#838's lanes ran
  before its rebase; #845's one run ended red and only the fixed file re-ran); adapters changed
  (`jwks.py`, `jwt_claims.py`) without `make test-containers`. Note: split-the-session's
  `make check-all` on `49e480ec8` (which contains both) is green.
- L3 W2: `AccessPolicy.__init__` builds its own `AccessRules`, so `from_rules` and `with_rules`
  go round it with `cls.__new__` / `copy.copy` (root cause of the recorded L3-S1); inject the
  rules and add `from_document`. L1 notes the risk: a new field left unset by `from_rules` could
  fail open on unnamed agents.
- L45 W1: relations typed `frozenset[str]` with `ASSIGNEE = RelationCondition.ASSIGNEE.value`
  where the generated enum exists; `{"assigned"}` type-checks and silently never counts.
  `access.ASSIGNEE` and `vocabulary.ASSIGNEE` share a name with two meanings.
- L45 W2: `jwt_claims.py:24-27` parses `act` as a raw mapping; `act.sub` skips the pattern
  `JwtClaims` enforces on `sub` (`" a"` accepted). A generated `ActorClaim` model.
- L45 W3: `policy_file.py:21-23`, `:50-51` restate the model's field names as strings.

## Suggestions

- L1 S1: the ceiling is opt-in per verb (how finding 1 and DD-18 arose); a tooling test that
  fails on `.rules.require`, `.rules.may`, `.rules.require_tenant_creation` outside
  `access/services/`. L1 S2: agent IRIs are minted under the verifier's issuer; say so in the
  access page, refuse a foreign `act.iss` if several issuers come.
- L2 S5: `test_service_kit.py:965-973` maps "an agent limited to reading" but makes no replace.
  L2 S6: `load_role_definitions` drops a policy file's `agents` silently. L2 S7:
  `require_conforms`' warmed-shapes precondition is a docstring only.
- L3 S3: `caller_of` beside `Gate.authorised`. L3 S4: a `Protocol` for the policy (stage 2).
  L3 S5 / L45 S3: `AccessPolicy.defines`. L3 S6: `visible_graphs` calls
  `AccessRules.hidden_graphs` on the class, not the instance.
- L45 S1: one entry check in `policy_file.py`. S2: `policy=` keyword and `InvalidPolicyFile`.
  S4: `hidden or []` at four call sites; `tenant_readable` computed and unread. S5:
  `AccessPolicy.relations_of` before stage 2 copies `_relations`. S6: one `AccessPolicy.of`;
  validate the file through `PolicyDocument`.
