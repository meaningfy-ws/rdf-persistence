<!-- Parent EPIC: collaboration-for-clients (proposal.md). Derived 2026-12-08 on develop 0245365a0. -->

# Design: Collaboration a client can use without its own routes

## Context

Re-read on `develop` `0245365a0`; the EPIC's DEC-1 to DEC-6 stand, the goals and no-gos are its own.

- `Assignments.assign` (`collaboration/services/assignments.py`) checks `read`, then a prohibition
  of `modify`, then the version (`Conflict` hides what follows), then the workflow; an unchanged
  set returns the held version and writes nothing; only a change reaches `within_ceiling` and
  `_require_authority`, which already admits "adds only itself with a role on a leaving edge" and
  "removes only itself". `_store` writes through `replace_graph(…, version)`: a lost race is
  `Conflict`. The `PUT` route checks the stored class with `documents._require_stored` first.
- `ThreadApi` (`api/entrypoints/thread_routes.py`): `thread` reads paging with `page_request`,
  which refuses any key but `limit` and `offset`; `comment` answers `Location` = the request path.
  Each `Comment` already carries `creator` and `created` (`tests/unit/api/test_service_kit.py:677`).
- `Discussion._require_valid` accepts an audience role defined at any level
  (`discussion.py:384`); #977 (fix session) will refuse system-level ones.
- The `Identity` port has no read by id and no display name; the generated `ZitadelHuman` models
  only the email; Zitadel ids match `^[A-Za-z0-9_-]+$` and `zitadel._checked` refuses others.
- A principal IRI comes from `principal_template`, which ends in `{sub}`; no inverse exists.
- `kit.tenancy.get(tenant)` holds every grant; `tenancy.caller_access(record)` gives the whole
  tenant's access, as `release_unreadable` uses.
- `mcp_calls.served_class_of(kit, session, iri)` resolves an IRI's served class from its head
  (most specific, then name), raising `NotFound`.
- Tenant-level toolkit routes use the reserved `rp-` prefix (`rp-search`, `rp-events`, …) so no
  `rp_path` shadows them, and are mounted before the aggregate loop.
- A 404 problem carries no `detail` (`problems.problem_for`), so every 404 body is the same.

## Decisions

### D-1 Take and drop compute the set inside the toolkit (DEC-1)

`Assignments.change_self(iri, *, take: bool) -> str` checks `read` on `iri` first, reads the stored
graph, and calls `assign(iri, stored ± caller, if_version=held)`. On `Conflict` it reads again and
tries once more; a second `Conflict` propagates (409), as `_release_root` does.
`Collaboration.take` and `Collaboration.drop` hand over to it.

Routes `POST` and `DELETE {member}/assignees/self`, mounted beside the `PUT`, gate `read`, no body,
`If-Match` not read. Each calls `documents._require_stored` then `take`/`drop`, and answers as the
`PUT`: 200, the document negotiated on `Accept`, its `ETag`. Order of refusals is `assign`'s: read,
prohibition, (version), no-op, ceiling and authority. Rejected: an optional `If-Match`; it brings
back the loop #976 removes.

### D-2 The assignable read lists the tenant's granted readers (DEC-2)

`GET /{tenant_segment}/{t}/rp-assignable` (path: D-7), gate `read` on the tenant (Q-2), paged by
`limit` and `offset`, sorted by principal. A pure `assignable_principals(access, policy, tenant)`
in `assignments.py` keeps each `assignee` of a grant whose `target` is the tenant and who may `read`
the tenant under the whole-tenant access, with the sorted role names of those grants
(`tenant_roles`). The kit call `KitCollaboration.assignable(access)` reads the record once, pages,
then names the page (D-4). Items: `principal`, `tenant_roles`, `display_name` when known. It lists
candidates; `assign` still checks each. Mounted when `assignees` is not declined and a served class
follows an assignable workflow.

### D-3 The thread page names its authors and the composer's roles (DEC-3)

`ThreadPage` gains, schema-optional and always set by the routes:

- `authors`: a `PersonName` (`principal`, `display_name`) per distinct `creator` of the page's
  comments that the port names, sorted; unknown creators left out; empty when the port is unwired
  or unavailable. One port call per page.
- `audience_roles`: the roles a comment may address, sorted: those defined at tenant or aggregate
  level, from `AccessPolicy.roles_at(…)` over `AccessRules.roles_at(level)`, which reads both the
  role and the relation-role tables. DEC-3 says "tenant-level"; the PLAN widens it to what the
  `POST` accepts after #977, so `audience_roles ∩ caller_roles` never drops an addressable role
  (Q-4).
- `caller_roles`: `Collaboration.roles_held(target)`, sorted.

Comments, order and `total` are unchanged.

### D-4 Display names: one batch read of the port

- Port: `display_names(account_ids: Sequence[str]) -> dict[str, str]`; unknown ids left out; no
  ids, no call; `IdentityUnavailable` as `find_by_email`; `NoIdentity` raises `IdentityNotWired`.
- `ZitadelIdentity`: one user search in the organisation with `inUserIdsQuery` (paged by
  `_search_all`). The name is `human.profile.displayName`, else `machine.name`; never `username`,
  never the email. Generated models gain `ZitadelProfile`, `ZitadelMachine`, `inUserIdsQuery`.
- `FakeIdentity(names={account_id: name})`, counted and failure-injected as its other operations;
  `identity_conformance` gains the case.
- `Iris.account_of(principal) -> str | None`: the percent-unquoted `{sub}` of a principal the
  template matches (any issuer), else `None`.
- `named_principals(identity, iris, principals) -> dict[str, str]` in `access/services/identity.py`:
  maps to account ids, drops ids that do not match `^[A-Za-z0-9_-]+$` (a foreign issuer's `sub`;
  no call when none is left), makes one port call, maps back. It answers `{}` on
  `IdentityUnavailable`, `IdentityNotWired` or an identity without `display_names` (a consumer's
  older adapter), logging one WARNING with `error.type`. Nowhere else is `IdentityNotWired` caught.

### D-5 A thread by IRI resolves the target, then runs the member code (DEC-4)

`GET` and `POST /{tenant_segment}/{t}/rp-comments?target=<iri>` (D-7), mounted before the
aggregate loop beside `rp-events`.

1. `Gate.target(action)`: a missing or repeated `target` is 400 `bad-query`; an IRI that
   `Iris.is_aggregate(tenant, iri)` refuses is 404; else `Gate.check(caller, tenant, target,
   action)`, `read` for `GET`, `annotate` for `POST`, before the body is read.
2. `served_class_of` (moved from `mcp_calls.py` to `api/entrypoints/router.py`, both callers
   importing it there) gives the class; `NotFound` for no head or no served class.
3. That class's `ThreadApi` (built once per class at mount) runs. `ThreadApi.thread` takes the
   paging as an argument (the by-IRI route reads it with `target` removed); `ThreadApi.comment`
   takes `location` (the by-IRI route passes the target's member `comments` path, from
   `iris.aggregate_id_of` and the class's `rp_path`). The member routes pass what they compute today.

Every 404 is the standard `not-found` problem. A 403 comes from the policy alone, as on the member
route; it depends on grants, not on what is stored, so it is no oracle today (Q-3; RISK-5 re-checks
it after #994).

### D-6 Declined with their families

`assignees` declines `assignees/self` and `rp-assignable`; `comments` declines `rp-comments`.
`_FAMILY_SEGMENTS` gains `"self"`, `"rp-assignable"` (→ `assignees`) and `"rp-comments"`
(→ `comments`).

### D-7 Reserved paths, target in the query (refines DEC-2 and DEC-4; Q-1)

`{t}/rp-comments` and `{t}/rp-assignable`, not `{t}/comments`: a consumer class at `rp_path`
`comments` would clash. The `POST` takes `?target=` so `annotate` is checked before the body is
read (B5 DEC-3). The owner chose this (Q-1 a); DEC-2 and DEC-4 now say it.

## Algorithm / approach

### Worked example: take, then take again

b1 in `in_review`, assignees `{p2}`, version `v7`; p1 holds `reviewer` on an edge leaving
`in_review`. `POST …/b1/assignees/self`: `assign(b1, [p1, p2], if_version=v7)` stores `v8` with an
`Assignment` adding p1; 200, `ETag: "v8"`. Again: wanted equals stored, `assign` returns `v8`,
nothing written; 200, `ETag: "v8"`.

### Worked example: a race

p1's take reads `v7`; p3's `PUT` stores `v8` first. `assign` raises `Conflict`; `change_self` reads
`v8` (`{p3}`) and stores `{p1, p3}` as `v9`. Two losses in a row: 409.

### Worked example: a thread page

c1 and c3 by p1, c2 by p2; the port names p1 "Ada" and not p2. `authors = [{p1, "Ada"}]`, one call.
Roles: `librarian`, `reviewer` at tenant level, `owner` at aggregate level:
`audience_roles = ["librarian", "owner", "reviewer"]`. The caller holds `reviewer`:
`caller_roles = ["reviewer"]`. Port down: `authors = []`, the rest unchanged, 200.

### Anti-patterns

- A name read per comment, or names cached across requests (RISK-2).
- `username` or `email` as a fallback name (no-go).
- A by-IRI route with its own copy of the member checks; it resolves, then calls the member code.
- A 404 that says why (class, "not served", "not stored").

## Error matrix

| # | Route | Condition | Answer | Stored |
|---|---|---|---|---|
| E1 | take, drop | sees b1, may not read it | 403 | nothing |
| E2 | take, drop | sees nothing of b1, b1 not stored, or of another class | 404 | nothing |
| E3 | take | no role on a leaving edge, no `modify` | 403 | nothing |
| E4 | take, drop | `modify` prohibited (checked before the no-op) | 403 | nothing |
| E5 | take, drop | already in (out of) the set | 200, version unchanged | nothing |
| E6 | take, drop | lost the race twice | 409 | nothing |
| E7 | take, drop | an agent without `modify` in its ceiling, the set changing | 403 (a no-op is E5) | nothing |
| E8 | take, drop | `If-Match` sent | ignored | as without |
| E9 | take, drop | `Accept` names no representation | 406 before any write | nothing |
| E10 | take, drop | workflow not assignable | no route | nothing |
| E11 | rp-assignable | may not read the tenant | 403 or 404 as the tenant gate | none |
| E12 | rp-assignable | port unwired, down, or principal unknown | 200, no `display_name` | none |
| E13 | rp-assignable | bad or extra query key | 400 | none |
| E14 | thread page | port unwired, down, or an adapter without the method | 200, `authors: []` | none |
| E15 | thread page | a creator unknown, or of another issuer (sub not an id) | 200, not in `authors`; no call if none left | none |
| E16 | rp-comments | `target` missing or repeated | 400 | nothing |
| E17 | rp-comments | not a tenant aggregate IRI, not stored, no served class, or unseen | 404, one body | nothing |
| E18 | rp-comments GET | sees, may not read | 403 | none |
| E19 | rp-comments POST | may not `annotate` | 403, body not read | nothing |
| E20 | rp-comments POST | body errors, as the member route | 415, 422 or 404 | nothing |
| E21 | install | a consumer route repeats a new route | start-up `ValueError` with the hint | n/a |

## Risks / Trade-offs

- **RISK-1 A consumer's own `Identity` lacks `display_names`.** Medium likelihood; every thread read
  would fail. Mitigated by D-4's fallback and a CHANGELOG line.
- **RISK-2 A slow provider slows each thread page.** Low; one call per page under the adapter's
  timeout, then no names. Accepted: no cache in this EPIC.
- **RISK-3 A display name typed as an email.** Low; the toolkit never sends the email field.
  Accepted, noted in the how-to.
- **RISK-4 `rp-assignable` shows the tenant's members to its readers.** It is what an assigning
  screen needs, without email. Gate `read`, the owner's Q-2 (a).
- **RISK-5 `fine-grained-access` s2 (#994) moves symbols or makes `decide` read stored data.**
  High likelihood of moves. Task 0.3 re-reads the symbols and re-checks that the by-IRI 403 still
  depends on grants alone; if not, E18 becomes 404 (a delivery decision recorded here).
- **RISK-6 A foreign principal shares a `sub` with a provider account.** Very low (Zitadel ids are
  unique); a wrong name. Accepted.

## Tests moved or rewritten

None. Existing assignee and thread tests run unchanged in their lanes and still prove the `PUT`,
the `assignments` read and the member thread routes; the goldens change by addition only.

## Open Questions

None. Q-1 to Q-4 answered (a) each, 2026-12-08 ([inputs/qa.md](inputs/qa.md#answers)).

## Delivery decisions

### Stage 1

- **DD-1 Re-read of task 0.3** (lead, 2026-12-08, on `develop` `42ae138eb`). Since `0245365a0`
  the files of D-1 to D-6 changed in `access.py` and `policy.py` (`grantable`, #1026), `auth.py`,
  `kit.py` (`authorise_related`), `discussion.py` (audience refused unless `grantable`; relations
  read for `annotate`) and `mcp_calls.py` (MCP listings). No symbol of D-1 to D-6 moved:
  `served_class_of` is still in `mcp_calls.py`, `Assignments.assign`, `Collaboration`, the
  assignee routes, `Identity`, `ZitadelIdentity`, `FakeIdentity` and `Iris` are unchanged. #977's
  condition for stage 2 is met: `Discussion._require_valid` refuses a role that is not
  `grantable`, so D-3's `audience_roles` reads `roles_at` at tenant and aggregate level, as planned.
- **DD-2 RISK-5 re-checked: E18 stays 403.** `Gate.check` on an aggregate now decides through
  `CallerGuard.decide`, which reads the root's assignees when a grant of the caller names a
  relation role. A root that is not stored, or one the caller is not assigned to, gives the same
  empty relations, so the decision still depends on the grants and on the caller's own assignment
  only, not on what else is stored: no oracle. D-5 and E18 stand.
- **DD-3 Builders work without Serena.** Serena is pinned to the main checkout and each builder
  has its own worktree off the stage branch (`.worktrees/cfc1-<task>`), so builders read with Read
  and Grep and edit with Edit on absolute worktree paths (`develop/agents.adoc#serena-worktree`).
  The lead commits each builder's diff in its worktree and merges it into the stage branch.
- **DD-4 The OpenAPI golden gains the new components with the route, not the model.** The served
  OpenAPI document holds only the components a mounted route references, so task 1.1 changed
  `openapi-components.json` and the TypeScript golden only; `AssignablePage` and its parts enter
  the OpenAPI golden in task 1.4, with `rp-assignable`. Task 1.1's generated `shapes.ttl` diff is
  ordering plus the three new shapes (graph diff: 0 triples removed, 142 added).
- **DD-5 `iris.py`'s size ceiling rises by 15 lines for `account_of`.** D-4 puts the inverse of
  `Iris.principal` on `Iris`; it needs named `issuer` and `sub` groups in the principal pattern.
  `iris.py` was at its ceiling (785), so the ceiling moves to 800 with its reason, as the guard's
  other entries do. Rejected: a sibling module for one inverse of a method that stays on `Iris`.
- **DD-6 The person name is proved against Zitadel by a unit test.** The testkit can create only
  machine users in the Zitadel container, whose name equals the username; so the integration
  conformance case proves a machine's name and an unknown id left out, and
  `tests/unit/access/test_zitadel.py` proves `human.profile.displayName` over a mock transport and
  that the username is never used. A testkit helper that creates a person is a follow-up, not this
  stage.
- **DD-7 Task 1.3 as built.** Size ceilings: `assignments.py` 325 → 350 (`change_self`),
  `collaboration.py` 353 → 367 (`take`, `drop`). E6 (two lost races) is proved at unit tier, the
  409 being the existing `Conflict` mapping; E7 (an agent's ceiling) by the `PUT`'s ceiling test,
  the check being `assign`'s; E2's "another class" by `_require_stored`, shared with the `PUT`. The
  lost-race unit tests interleave a rival write through a marked `# X2` spy. The feature toy gains
  an `annotator` role (annotate only) so a caller can see a book without reading it (E1).
  Trigger T1 on 1.3: its builder waited on the gate with a `sleep` loop. The gate's outcome is not
  in doubt (exit 0 after the fixes) and `make check-all` re-runs every test before the PR; the
  common brief now names the sleep loop explicitly.
- **DD-8 Review of stage 1: accepted findings** (one fix pass, one fixer, security first).
  - F-1 (L2 Critical; with L4 W3) RISK-1 held only for an adapter that does not subclass
    `Identity`: one that does inherits the `Protocol`'s `...` body, answers `None`, and the page
    answers 500. `named_principals` treats an answer that is not a mapping, or a missing method
    (looked up by the port's own name, no free string), as no names: one warning, `{}`; a test with
    an `Identity` subclass.
  - F-2 (L2 Warning, re-labelled Critical: an error-matrix row fails) A Zitadel 404 on the user
    search is `NotFound`, so `rp-assignable` answers 404 instead of E12's 200 without names (and
    stage 2's thread page would too). `ZitadelIdentity.display_names` answers `IdentityUnavailable`
    for it.
  - F-3 (L3 W1, re-labelled Critical: a served contract that fails its own shape, cheap now and
    breaking after a release) `person_principal` gives `PersonName.principal` a second predicate:
    the served context maps `principal` to `rp:principal` while the shape requires
    `rp:personPrincipal`. `PersonName` reuses the slot `principal`; `person_principal` goes.
  - F-4 (L5 W2, re-labelled Critical: the size guard's list only shrinks, and task 1.4 passed its
    brief's stop) `assignee_routes.py` (304) and `route_assembly.py` (303) gained ceiling entries.
    The tenant-level `rp-assignable` route moves to its own `assignable_routes.py`; both entries
    go, each module back to 300 lines or fewer. DD-7's `assignments.py` ceiling is 378 after task
    1.4 (+28, `assignable_principals`).
  - F-5 (L2 Warnings, re-labelled Critical: the strict `make check-map` in `make check-all` and
    `make check-map CHANGE=` fail on them) the marker of `test_named_principals.py` names a scenario
    as its requirement; "take work without reading the set" has no marking test.
- **DD-9 Under the floor** (not fixed in this stage):
  - L2 `change_self` retries `Conflict`'s subclasses (`KeyConflict`, `Refused`, `InUse`) once:
    no data is lost, the second try refuses again; `_release_root` separates them. Follow-up.
  - L2 the lost-race spy injects a rival write: `# X3` describes it better than `# X2`.
  - L2 the unit refusals of `change_self` repeat `assign`'s (E2 to E4) at feature tier.
  - L1 an agent principal whose ceiling lacks `read` is listed as assignable, as `_require_readers`
    already accepts assigning it: a gap this stage repeats, not widens; noted in the how-to.
  - L4 W4 `ACCOUNT_ID` in the generic service is Zitadel's pattern: D-4 chose it; a consumer
    identity with other ids gets no names, silently. Follow-up with S6 (the adapter's
    `ValidationError` on a bad id, unreachable through `named_principals`).
  - L5 W5 `change_self` decides `read` and reads the stored graph again inside `assign`: up to four
    reads; belongs with #1014 (no assignee read on a read check).
  - L3 S1 `has_assignable_workflow` lives in `openapi_components.py`; S2 `_FAMILY_SEGMENTS` repeats
    the route literals; S3 the shared lines of the `PUT` and take/drop handlers; S4 the
    `Assignable` `NamedTuple` crosses to the kit; S5 a kit with `NoIdentity` logs a WARNING per
    page.
- **DD-10 The fix pass as done.** F-1, F-2, F-3 and F-5 fixed, each with its failing case first.
  F-4 in part: `assignable_routes.py` holds the `rp-assignable` route (80 lines) and
  `assignee_routes.py` (250) left the ceilings; `route_assembly.py` keeps an entry at 303 (+3 the
  mount), since 10 changed lines reach 301 at best and the cut that frees the lines is F-U6 (the
  families export their segments). Not a second fix pass. `FAMILY = "assignees"` stands in both
  route modules, as the `route-parts` contract forbids sibling imports. F-3's regenerated shapes:
  18 triples changed, all `rp:personPrincipal` to `rp:principal` on `PersonName` and
  `AssignablePrincipal`; the OpenAPI golden gains `"format": "uri"` on both.
- **DD-11 The stage check.** The checker passed every code, test, decision and scenario item and
  agreed with each re-label of DD-8 and with DD-9; its one unmet item, both pages'
  `:page-checked:`, was task 1.5's own open part, done by checking both pages in full
  (`0ac0727fc`), not a second fix pass. The cold reader's five findings on the new how-to text
  were fixed (`68af98eec`); its findings on older sections stay as they are.
- **DD-12 The full gates' five failures** (`make check-all` on `27dccca2b`, rebased on develop
  `de74dfe5c`: unit lane 5 failed, 5314 passed; feature, generator and UI lanes passed). Each is
  a repo-wide guard no task's narrow checks ran: (1) the API kit's recorded face lacks
  `ServiceKit.assignable`; (2) the model guard refuses the hand-written `Assignable` `NamedTuple`
  (DD-9 S4 was a gate failure, not a suggestion): it becomes a LinkML class in
  `rp_collaboration_services.yaml`; (3) the OpenAPI route table of `test_openapi.py` lacks the
  three new routes; (4) the refusal-problem test finds a resource's create operation as "the one
  `POST` of its tag", and the take route is a second `POST` on the tag: the test finds the create
  by its path. One fixer, its own worktree (a generator input), then the unit lane again only.
  That rerun (`make test-unit`, 12835 passed) found two more of the same kind, outside
  `make check-all`'s unit selection: the shape snapshot lacked the four new classes, and
  `FakeIdentity`'s recorded face lacked `display_names`; both recorded by the same fixer.
- **DD-13 The container lane is red on develop, not by this stage.** `make test-containers`:
  424 passed, 41 errors, all at setup in `tests/integration/store/test_collaboration.py` (33) and
  `test_referenced_removal.py` (8): their `rules` fixture appends a tenant-level `reviewer` to the
  toy's `library.roles.yaml`, which since `9a18fc792` (develop, before this stage's base) defines
  one itself, assignee-bound; the policy file refuses the duplicate (`InvalidRoleDefinition`).
  This stage touches neither file. The adapter it changed, `zitadel.py`, passes its integration
  tests. Taken to the owner, not fixed here.
- **DD-14 DD-13 is fixed in stage 2 (lead, 2026-12-20).** The owner rules no follow-up an owner
  blocker (DEC-18), and stage 2 must run `make test-containers` green to merge, so the two `rules`
  fixtures stop appending a `reviewer` the toy roles file already defines (one fixer, a test-only
  change, first task of the stage). Undo: revert that commit; the lane reads red as in DD-13.
  The fixtures were already clean on develop (`e5d5851fe`), so no edit was needed; DD-13's red
  lane was verified green on 2026-12-20 (`test_collaboration.py` 33 and `test_referenced_removal.py`
  8 passed).
- **DD-15 Task 2.3's deviations (2026-12-20).** (1) `Gate.target` also answers 404 for the tenant
  root and an access-record IRI (`aggregate_id_of(target)` is `None`), not only for an IRI that
  `Iris.is_aggregate` refuses; neither is a thread target. (2) `api/services/paging.py` re-exports
  `ListRequest`, because a route module may not import `persistence.services`, even under
  `TYPE_CHECKING` (`split-the-api-kit` D-4). (3) `route_assembly.py` gained `thread_apis` and
  `add_member_thread_routes` to keep `build_router` under the Xenon rank; `add_thread_routes` takes
  a `ThreadApi`, built once per class before the aggregate loop; `_FAMILY_SEGMENTS` is in
  `route_checks.py`, not `route_assembly.py`.
- **DD-16 The stage 2 review and check (lead, 2026-12-20).** One review run (correctness and
  design), no Critical. Under the floor (no fix): E17's byte-identical 404 rests on `problem_for`
  dropping the 404 detail; a read-prohibited aggregate answers 403 where an unknown IRI answers
  404 (library behaviour, as the member route); a double head read, an inconsistent kit/gate
  parameter and a call to the private `_require_stored`. The checker passed 2.1 to 2.3 and asked
  for the 2.4 items: the tick (done), the React-layer follow-up (comment on #1008, which already
  asks for the panel and depends on this stage; it records that `creator` is served on each
  comment) and the end gates (PR body). A late find of the full gate: `AssignablePrincipal` was
  `is_a PersonName`, so `ThreadPage.authors` became a union with a `type` key; it now declares
  its three slots itself, `authors` is a plain `PersonName` list, and the goldens were refreshed.
