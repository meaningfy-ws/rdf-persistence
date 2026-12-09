> Derives from: EPIC `collaboration-for-clients` (proposal.md), issues #976, #978, #979 and #950's split. Decisions: DEC-1 to DEC-6 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-7 ([design.md#decisions](design.md#decisions)). Q-1 to Q-4 answered (a) each by the owner, 2026-12-08: [inputs/qa.md](inputs/qa.md#answers). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or
`uv sync` in a shared worktree; stop a process by its PID only, never `pkill -f`. Commit body
`Refs: collaboration-for-clients <task> <D-n>`. Review set for MEDIUM per `epic-delivery`; the
checker per stage; the security lens reads [D-4](design.md#d-4-display-names-one-batch-read-of-the-port)
(no email, no username) and [D-5](design.md#d-5-a-thread-by-iri-resolves-the-target-then-runs-the-member-code)
(one 404 body, the gate before the body).

**Generator inputs.** Tasks 1.1 and 2.1 edit `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`
(1.1 also `rdf_persistence/model/technical/access/rp_access_adapters.yaml`), whose generated code
every `rp-manifest.json` reads. Each such edit stops every pytest session until `make generate`
runs, so their builders work in their own worktrees and run `make generate` there; the regenerated
code goes into their commits. No other task edits a schema or a `READING` module of
`rdf_persistence_generation/library_interface.py`. Wave B of a stage starts once its wave A is
merged into the stage branch.

**Tests moved or rewritten.** None ([design.md](design.md#tests-moved-or-rewritten)). New tests go
to `tests/unit/**` (unit lane), `tests/feature/**` (feature lane: a `.feature` file and its step
module), `tests/integration/identity/**` (integration lane, Zitadel container) and
`tests/client/run/**` (client lane).

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): each new test gets
its row; each ADDED or MODIFIED scenario of `specs/` is named by at least one row. Builders list
their new test ids; the lead adds the rows in the stage's close task.

**Each stage starts** (lead): branch `feat/collaboration-for-clients-<n>` from `develop`; the
coordinator grants the reindex slot; `make reindex-graph`; GitNexus impact on the symbols the
stage edits (stage 1: `Assignments.assign`, `Collaboration`, `add_assignee_routes`, `Identity`,
`NoIdentity`, `ZitadelIdentity`, `FakeIdentity`, `Iris`; stage 2: `ThreadApi`,
`add_thread_routes`, `build_router`, `Gate`, `AccessRules`, `AccessPolicy`, `served_class_of`); a
HIGH or CRITICAL impact goes to the developer before the brief. **Each stage ends** (lead, its
close task): scenario-map rows; the CHANGELOG *Unreleased* entry; `make reindex-graph` and
`detect_changes`; `make check-all`; `make test-containers` (both stages touch adapters or their
integration tests); the review set and the checker; PR into `develop`.

## 0. Before stage 1

- [x] 0.1 PLAN derived (planner, 2026-12-08) and gated, 9.1/10 on run 2:
  [evidence/clarity-gate.md](evidence/clarity-gate.md).
- [x] 0.2 The owner answered Q-1 to Q-4 with (a) each and signed off the scenarios of `specs/`,
  2026-12-08 ([inputs/qa.md](inputs/qa.md#answers)); the proposal's DEC-2, DEC-3 and DEC-4
  re-shaped to match, logged there.
- [x] 0.3 Done 2026-12-08 (lead): #994 and #1026 merged; the re-read and RISK-5 are
  [DD-1 and DD-2](design.md#delivery-decisions). Was: `fine-grained-access` stage 2 (PR #994) merged. Then (lead): `git log` since
  `0245365a0` on `assignee_routes.py`, `thread_routes.py`, `route_assembly.py`, `auth.py`,
  `mcp_calls.py`, `collaboration.py`, `assignments.py`, `discussion.py`, `access.py`,
  `policy.py`, `identity.py`, `zitadel.py`, `iris.py`. A symbol of D-1 to D-6 that moved: its new
  home is a delivery decision in `design.md`. And re-check that `AccessPolicy.decide` still reads
  no stored data; if it does, E18 answers 404 (RISK-5). Before stage 2: #977 merged (the comment
  audience refuses system-level roles), so `audience_roles` equals what a post accepts; if not,
  stage 2 waits for it.
- [x] 0.4 Done 2026-12-08 with the owner's consent: #950's body and a comment record the split;
  item 3 is `mcp-surface` TC-3.1-9. Was: (outward-facing, DEC-5) close #950 item 1 with the note "done
  by `model-extension` stage 1 (#972)"; move item 3 to `mcp-surface` stage 3's tasks; leave item 2
  in #950. Why: DEC-5 splits #950 and nothing else records the move.

## 1. Stage 1: assignees

Wave A: 1.1. Wave B: 1.2, 1.3 (separate files). Wave C: 1.4. Wave D: 1.5.

- [x] 1.1 The models ([D-2](design.md#d-2-the-assignable-read-lists-the-tenants-granted-readers),
  [D-4](design.md#d-4-display-names-one-batch-read-of-the-port)). Layer: model. Own worktree,
  `make generate`. `rp_api_entrypoints.yaml`: `PersonName` (`principal` required, `display_name`
  optional), `AssignablePrincipal` (`is_a: PersonName`, `tenant_roles` multivalued),
  `AssignablePage` (`principals`, `total`, `limit`, `offset`, as `AssignmentPage`).
  `rp_access_adapters.yaml`: `ZitadelProfile` (`displayName`), `ZitadelMachine` (`name`),
  `ZitadelHuman.profile`, `ZitadelUser.machine`, `ZitadelQuery.inUserIdsQuery` (`userIds`, each
  with `ZitadelUser.userId`'s pattern). Test first (unit) `tests/unit/api/test_assignable_models.py`:
  an `AssignablePrincipal` without `display_name` validates; one with an `email` key is refused
  (`RpModel` forbids extras); a Zitadel user answer with `human.profile.displayName` decodes it.
  Accept: `make generate` clean; the OpenAPI golden gains the three components only.
- [x] 1.2 Display names through the port ([D-4](design.md#d-4-display-names-one-batch-read-of-the-port)).
  Layer: access services and adapters, iris, testkit. Files: `access/services/identity.py`
  (`Identity.display_names`, `NoIdentity.display_names`, `named_principals`),
  `access/adapters/zitadel.py` (`display_names`), `iris/services/iris.py` (`account_of`),
  `testkit/fake_ports.py` (`FakeIdentity` `names=`, `display_names` in `OPERATIONS`),
  `testkit/identity_conformance.py` (a case). Tests first: unit
  `tests/unit/access/test_named_principals.py` (maps back; unwired, unavailable and an object
  without the method answer `{}`; one port call for many principals; no ids, no call; a principal
  whose `sub` holds `@` or `.` is not named and, alone, makes no call);
  `tests/unit/iris/test_account_of.py` (round trip with `Iris.principal`, a quoted `sub`, a foreign
  IRI `None`); the conformance case over `FakeIdentity` (unit) and `ZitadelIdentity`
  (`tests/integration/identity/test_zitadel.py`: a person's display name, a machine's name, an
  unknown id left out, never the username). Accept: no email or username in any answer.
- [x] 1.3 Take and drop ([D-1](design.md#d-1-take-and-drop-compute-the-set-inside-the-toolkit-dec-1),
  [D-6](design.md#d-6-declined-with-their-families), DEC-1). Layer: collaboration services,
  entrypoints. Files: `assignments.py` (`change_self`), `collaboration.py` (`take`, `drop`),
  `assignee_routes.py` (`take`, `drop`, their docs, mounted beside the `PUT`, each calling
  `documents._require_stored` first), `route_assembly.py` (`_FAMILY_SEGMENTS` `"self"`). Tests
  first: unit `tests/unit/collaboration/test_collaboration_assignees.py` (extend: take, drop, take
  twice writes once, drop when absent writes nothing, a lost race retried once, two losses
  `Conflict`, a reader without an edge role refused, a prohibited `modify` refuses a drop);
  feature `tests/feature/assignee_routes.feature` with `test_assignee_routes.py` (extend: E1 to
  E10; the answer equals the `PUT`'s body and `ETag`; declined `assignees` has no `self` route and
  no `assignees/self` operation in the OpenAPI document). Accept: the `PUT`'s tests unchanged.
- [x] 1.4 The assignable read ([D-2](design.md#d-2-the-assignable-read-lists-the-tenants-granted-readers),
  [D-6](design.md#d-6-declined-with-their-families), DEC-2). Layer: collaboration services,
  entrypoints. Files: `assignments.py` (`assignable_principals`), `kit_collaboration.py`
  (`assignable`), `kit.py` (the delegate), `assignee_routes.py` (`add_assignable_route`, its docs),
  `route_assembly.py` (mounted before the aggregate loop; `_FAMILY_SEGMENTS` `"rp-assignable"`).
  Tests first: unit `tests/unit/collaboration/test_assignable_principals.py` (tenant grants only,
  roles sorted, a direct-action grant with no role, a read prohibition removes, an aggregate-level
  grant does not list); feature `tests/feature/assignable_route.feature` with
  `test_assignable_route.py` (sorted and paged, E11 to E13, names from `FakeIdentity`, none with
  `NoIdentity`, one port call per page, declined `assignees` and a schema with no assignable
  workflow have no route, no `email` key in the JSON).
- [x] 1.5 Close stage 1 (lead and a writer). `howto/serve-collaboration-routes.adoc` (§ Assignees:
  "Take or drop the work", "List who may be assigned"; § Decline a family; RISK-3's note),
  `reference/http-api.adoc`, their `:page-checked:`; extend `tests/client/run/assignees.test.ts`
  (take, drop, assignable, typed from the regenerated OpenAPI); the TypeScript and OpenAPI
  goldens; CHANGELOG *Unreleased* (Added: the routes; Changed: `Identity` gains `display_names`,
  RISK-1); scenario-map rows; the stage's end gates.

## 2. Stage 2: threads

Wave A: 2.1. Wave B: 2.2. Wave C: 2.3. Wave D: 2.4.

- [ ] 2.1 The page's fields and the addressable roles ([D-3](design.md#d-3-the-thread-page-names-its-authors-and-the-composers-roles-dec-3)).
  Layer: model, access services. Own worktree, `make generate`. Files: `rp_api_entrypoints.yaml`
  (`ThreadPage.authors` multivalued `PersonName`, `audience_roles`, `caller_roles`);
  `access/services/access.py` (`AccessRules.roles_at(*levels) -> list[str]`, sorted, reading the
  role and relation-role tables); `access/services/policy.py` (`AccessPolicy.roles_at`). Test first
  (unit) `tests/unit/access/test_roles_at.py`: each level alone, tenant and aggregate together, a
  role defined at two levels listed once, a relation role counted, system roles only when asked.
  Accept: the OpenAPI golden changes by the three properties only.
- [ ] 2.2 The enriched thread page ([D-3](design.md#d-3-the-thread-page-names-its-authors-and-the-composers-roles-dec-3), DEC-3).
  Layer: entrypoints. Files: `thread_routes.py` (`ThreadApi.thread` sets the three fields, through
  the kit's identity, iris and policy). Tests first: feature `tests/feature/thread_routes.feature`
  with `test_thread_feature.py` (extend: the worked example
  [a thread page](design.md#worked-example-a-thread-page); E14, E15; one port call per page
  whatever the number of comments; authors of the page only; a caller with no role has
  `caller_roles: []`). Accept: existing thread tests unchanged.
- [ ] 2.3 Threads by IRI ([D-5](design.md#d-5-a-thread-by-iri-resolves-the-target-then-runs-the-member-code),
  [D-6](design.md#d-6-declined-with-their-families), [D-7](design.md#d-7-reserved-paths-target-in-the-query-refines-dec-2-and-dec-4-q-1), DEC-4).
  Layer: entrypoints. Files: `auth.py` (`Gate.target`); `router.py` (`served_class_of`, moved from
  `mcp_calls.py`, which imports it from there); `thread_routes.py` (`ThreadApi.thread` takes the
  paging, `ThreadApi.comment` takes `location`, the member routes passing today's values;
  `add_target_thread_routes`, one `ThreadApi` per served class built at mount);
  `route_assembly.py` (mounted when `discussed`, before the aggregate loop beside `rp-events`;
  `_FAMILY_SEGMENTS` `"rp-comments"`). Tests first: feature
  `tests/feature/target_thread_routes.feature` with `test_target_thread_routes.py`: the by-IRI
  `GET` body equals the member route's for the same caller and paging; a post by IRI is in the
  member thread and answers `Location` of the member `comments` path; E16 to E20; E17's four causes
  answer byte-identical bodies; `annotate` refused before the body is read (a body over
  `max_body_bytes` still 403); declined `comments` has no route; a consumer route on `rp-comments`
  stops start-up with the hint (E21). Accept: the MCP tests that use `served_class_of` unchanged.
- [ ] 2.4 Close stage 2 (lead and a writer). The how-to (§ Comments: "Read the names and the
  roles", "Comment by the target's IRI"), `reference/http-api.adoc`, their `:page-checked:`;
  extend `tests/client/run/discussion.test.ts`; the goldens; CHANGELOG *Unreleased*; scenario-map
  rows; the stage's end gates. Open an issue for the React layer's discussion panel to show
  `authors` and offer `audience_roles ∩ caller_roles` (proposal, Rabbit-holes); note there that
  `creator` is already served on each comment, against `react-layer` design.md's "no author is
  served" (R-0012: the follow-up must not vanish).

## Follow-ups found in delivery (not this change)

Each is open until it is a task of another change or an issue, named here when it is (R-0012).

- [ ] F-U1 A testkit helper that creates a person in the Zitadel container, so the identity
  conformance case proves a person's display name against a real provider, not only a mock
  transport ([DD-6](design.md#delivery-decisions)). Why: a machine user's name equals its
  username, so the real-provider case cannot yet tell the two apart.
- [ ] F-U2 `change_self` retries only a lost race, not `KeyConflict`, `Refused` or `InUse`, as
  `_release_root` does (DD-9). Why: each is retried once today, for no gain.
- [ ] F-U3 `assignable_principals` and `_require_readers` honour an agent's ceiling (DD-9). Why: an
  agent principal whose ceiling lacks `read` is listed and may be assigned.
- [ ] F-U4 Ids that are not the provider's ids are dropped by the adapter, not by `ACCOUNT_ID` in
  the generic service, with a warning (DD-9 W4, S6). Why: a consumer identity with other ids gets
  no names, silently.
- [ ] F-U5 One stored read per take or drop: `change_self` and `assign` share the decided body
  (DD-9 W5). Why: up to four reads, and a rival write between two of them spends the one retry.
  Belongs with #1014.
- [ ] F-U6 Structure (DD-9 S1 to S5): `has_assignable_workflow` beside `Workflows`; the families
  export their segments; the `PUT` and take/drop handlers share their lines; `Assignable` as a
  generated model; `IdentityNotWired` logged once, not per page. Why: each was raised by the
  stage 1 review below the floor.
- [ ] F-U7 Drop the DD-14 widening at the top of `tests/client/run/assignees.test.ts`: the
  regenerated `paths` already holds `PUT …/assignees`. Why: a stale workaround reads as a live one.
- [ ] F-U8 `reference/http-api.adoc` lists the 400 a filter or sort on a slot an access rule
  protects answers (`GuardedCatalogue._refuse_protected`). Why: found by stage 1's full check of
  the page; an omission, not a wrong claim.
