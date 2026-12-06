> Derives from: EPIC `enforcement-in-the-core` (proposal.md), backlog B5 of the toolkit critical
> review. Decisions DEC-1 to DEC-13 are the EPIC's; D-1 to D-11 below are the PLAN's. The lead took
> every recommended option on the owner's "go ahead, finish" of 2026-12-04
> ([inputs/qa.md](inputs/qa.md)). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Re-checked on `develop` at `78694b38b` ([inputs/recheck.md](inputs/recheck.md)); B4's plan read on
`origin/develop` (`2efd50c73`):

- `AccessRules` (`rdf_persistence/access/services/access.py:178`) is library code already; what is
  REST-only is who calls it: `Gate.check` (`api/entrypoints/auth.py:43-57`), `ServiceKit.require*`
  and `authorise` (`kit.py:502-594`), `readable_by` (`kit.py:959`), the SSE route
  (`sse.py:77-98`). `Collaboration` and `Transitions` call it for their own verbs
  (`transitions.py:163`).
- Sessions check nothing: `Session.may_read` (a property, `session.py:692`) is only handed on, to
  the transaction (`:1462`) and the aggregate validators (`aggregate_validators.py:367`), which use
  it to stay blind, never to refuse; `find` ignores Prohibitions (`session.py:1152`); message-bus
  handlers and observers get the committing session with full reach (`messagebus.py:56-78`,
  `publish` `:192-215`, `collaboration.py:107-112`).
- Callers lose identity on the way: `Authorised` (`api/entrypoints/generated/rp_api_entrypoints.py:218`,
  from `model/technical/api/rp_api_entrypoints.yaml:49`) holds principal, access, target and global
  roles; the kit rebuilds a `VerifiedCaller` from it at `kit.py:592` (`authorise`), `:796`
  (`aggregates_with`), `:815` (`collaboration`).
- `ServiceKit.session(tenant, principal)` (`kit.py:963`) opens an unchecked session for a caller in
  eight places: `router.py:353` (`listing`), `:377` (`members`), `:426` (`referrers`), `:463`
  (`collections`), `catalogue_routes.py:97` (`page`), `kit.py:770` (`lookup`), `:801`
  (`aggregates_with`), `sse.py:100` (the replay); and one for the toolkit, `kit.py:430` (incoming
  events).
- B4 delivers `SessionScope` (`persistence/services/session_scope.py`) as the one object through
  which every store call, listing and commit request passes, with no check (B4 DEC-6, design § "The
  seam for B5"). This PLAN uses its points by name: `scope.graph(iri)`, `scope.catalogue`, the line
  before `scope.update(request_text(...))` in `CommitRequest.send`, and the raw paths
  `scope.query`, `rows`, `ask`, `update`, `put_graph`.
- Theme order (`.importlinter:49-60`): `persistence` is below `access`. The session cannot import
  the policy; it holds a port that `access` implements, as `WriteGuard` is today
  (`persistence/services/session.py:583`, implemented in `collaboration/services/write_guards.py`;
  in `persistence/services/guard_port.py` after B4's stage 2).

## Goals / Non-Goals

**Goals:** one decision point every surface asks; a session opened for a caller checks every read
naming an aggregate, every listing and every commit; service agents bounded by their user; an
`assignee` condition; delete events and revocation stated; SHACL in the library; a written contract
for B8, B9, B13 and `fine-grained-access`; REST no less guarded at any stage.

**Non-Goals:** the EPIC's no-gos; new surfaces; per-property decisions; splitting `access.py`.

## Decisions

### D-1

**`AccessPolicy`** (DEC-1). New module `rdf_persistence/access/services/policy.py`.

- `AccessPolicy(document: PolicyDocument, iris: Iris = DEFAULT_IRIS)`; builds one `AccessRules`
  from `document.roles` (its rule table, unchanged) and a map `agent IRI → set[Action]` from
  `document.agents`. `AccessPolicy.rules` returns that `AccessRules` (the kit's `rules` property
  keeps answering it, for consumers who call it today).
- `decide(caller, access, target_iri, action, *, relations=frozenset()) -> None`: (1)
  `AccessRules.require(caller, access, target_iri, action)` with the relation roles of D-9
  counted when `"assignee" in relations`; (2) when `caller.agent` is set: an agent the document
  does not name raises `Forbidden("the agent may not act for users")`; an action its ceiling does
  not allow (the same `read` implication as `_allows`) raises `Forbidden`. Step 1 runs first, so a
  target the user cannot see stays 404.
- `decide_application(caller, action)`: `AccessRules.require_application`, then step 2.
- `may(...) -> bool` (as `AccessRules.may`, through `decide`); `allowed_actions(...)` and
  `roles(caller, access, target_iri, *, relations=frozenset())` as `AccessRules`'s, with step 2
  removing what the ceiling forbids and D-9's roles counted only with `relations`.
- `visible_graphs(caller, access) -> Visibility`: a frozen dataclass `Visibility(tenant_readable:
  bool, hidden: frozenset[str])`; `tenant_readable` is `may(caller, access, access.tenant, READ)`,
  `hidden` is `AccessRules.hidden_graphs`. The pre-paging filter for listings and, later, gated
  SPARQL (DEC-12). Behaviour, not data: not a LinkML model (P-0007 covers data).
- `holds_relation_role(caller, access, target_iri) -> bool`: true when a grant of the caller in
  scope names a role with `relation` (D-9), so the guard reads assignees only then.
- `readable_slots(caller, access, cls) -> frozenset[str] | None`: moved from
  `AccessRules.readable_slots` (`access.py:365-375`), still `None`; `AccessRules.readable_slots`
  delegates to nothing and is removed, its three callers (`catalogue_routes.py:87`,
  `lookup.py:95`, `:230`) call the policy (DEC-10).

### D-2

**The policy file** (DEC-6, DEC-7, DEC-8). Edits `rdf_persistence/model/rp_access.yaml` (a
generation input: `make generate` guard, tasks.md).

- New class `PolicyDocument` (`class_uri: rp:PolicyDocument`; `odrl:Set` is already the toolkit's
  `Policy`): slots `roles` (range `RoleDefinition`, multivalued, inlined as list) and `agents`
  (range `AgentCeiling`, multivalued, inlined as list).
- New class `AgentCeiling` (`rp:AgentCeiling`): `agent` (range `uri`, required) and the existing
  `actions` (required).
- `RoleDefinition` gains `relation` (range new enum `RelationCondition`, one value `assignee`,
  `meaning: rp:assigneeOf`), optional.
- New module `rdf_persistence/access/services/policy_file.py`: `load_policy(path) ->
  PolicyDocument`, reading with `read_yaml` as `load_role_definitions` does. A list → roles only
  (each entry through `_definition`, today's checks); a mapping → `PolicyDocument.model_validate`,
  then each role through the same checks. Refused with `InvalidRoleDefinition` naming the file:
  a mapping key other than `roles`, `agents`; a role with `relation` whose actions include `read`
  (DEC-8); an agent named twice; anything `load_role_definitions` refuses today.
  `load_role_definitions(path)` stays and returns `load_policy(path).roles`.
- `install_service(rules=...)` (`service.py:205`) accepts a `Path` (now through `load_policy`), an
  `AccessRules` (wrapped as a policy with no agents) or an `AccessPolicy`.

### D-3

**The caller's agent** (DEC-7). Edits `rdf_persistence/model/technical/access/rp_access_services.yaml`
(renamed `rp_access_callers.yaml` by `module-size-and-layers` DEC-15 if that lands first; a
generation input).

- `VerifiedCaller` gains `agent` (range `uri`, optional): the principal IRI of the service agent
  acting for `principal`.
- `JwksTokenVerifier` (`access/adapters/jwks.py:134`): when the claims hold `act`, an object with a
  string `sub`, `agent = self._principal(act["sub"])` (the same minting as the user,
  `{issuer}/users/{sub}`). `act` that is not an object, has no usable `sub`, or holds a nested
  `act` (a delegation chain) raises `InvalidToken` (401). Global roles stay the user's.
- `Authorised` (`rdf_persistence/model/technical/api/rp_api_entrypoints.yaml:49`, a generation
  input) gains `agent` (range `uri`, optional), so the agent survives the kit's round trips.
  `Gate.authorised` (`auth.py:73-81`) copies `caller.agent`; the three places that rebuild a caller
  from an `Authorised` (`kit.py:592` `authorise`, `:796` `aggregates_with`, `:815`
  `collaboration`) pass `agent=checked.agent`, through one new helper
  `ServiceKit.caller_of(checked) -> VerifiedCaller`, so no fourth place can forget it.
  `require_principal` (`kit.py:538`) and the toolkit's own callers (`:879`, `:902`) carry no agent.

### D-4

**The port on the scope** (DEC-2, DEC-5). New module
`rdf_persistence/persistence/services/scope_guard.py`:

```python
class ChangeKind(StrEnum): CREATED = "created"; REPLACED = "replaced"; REMOVED = "removed"

@dataclass(frozen=True)
class CommitChange:
    root: str
    kind: ChangeKind

class ScopeGuard(Protocol):
    def require_read(self, iri: str) -> None: ...        # NotFound | Forbidden
    def may_read(self, iri: str) -> bool: ...
    def hidden(self) -> frozenset[str]: ...              # graphs left out before paging
    async def require_commit(self, changes: Sequence[CommitChange]) -> None: ...
    def trusted(self, verb: str) -> AbstractContextManager[None]: ...
    @property
    def is_trusted(self) -> bool: ...
```

`CommitChange` holds two strings for one call, not stored or sent: a dataclass beside the port, as
`GuardContext` is. Where B4's points call it, only when `scope.guard is not None and not
scope.guard.is_trusted`:

| Point (B4 module) | Check |
|---|---|
| `SessionScope.graph(iri)` (`session_scope.py`) | `guard.require_read(iri)` before the IRI policy test; so every read naming an aggregate and every add, replace, remove (each claims through it) is refused for an aggregate the caller cannot read |
| `SessionScope.of(..., catalogue)` | wraps the catalogue in `GuardedCatalogue` (same module): `walk` and `construct` add `guard.hidden()` to the plan's hidden graphs (`ListPlan.hidden_graphs`, `listing.py:336-340`). No tenant check here: the toolkit's own `find` calls (write rules, validators) run for callers whose grant is per aggregate; who may list the tenant is decided when the session opens (`kit.caller_session` checks the tenant action, the REST gate the route's) |
| `CommitRequest.send` (`commit_request.py`), before `scope.update(request_text(...))`, after the cascade and the refusals | `await guard.require_commit(changes)`: one `CommitChange` per root of the ledger: `REMOVED` for `removed_graphs()`, `CREATED` for a root with no prior version in `Ledger.changes`, else `REPLACED` |
| `AggregateReads.graphs_with`, `heads` (`aggregate_reads.py`) | results filtered by `guard.may_read` |
| `scope.query`, `rows`, `ask`, `update`, `put_graph` | none: system paths after a checked entry point (key duplicates, named file keys, referrer rows for refusals, outbox, markers) |

- `SessionScope` gains `guard: ScopeGuard | None`; `SessionScope.of(..., guard=None)`. When `guard`
  is set, `scope.may_read` is `guard.may_read`; passing both `guard` and `may_read` raises
  `ValueError` (one source of the read predicate).
- If B4's `Ledger` does not expose the prior version per root, the builder adds a read-only
  property to `commit_state.py` (B4 RISK-5: the seam is a module boundary B5 may extend).

### D-5

**`CallerGuard`** (DEC-2, DEC-4, DEC-5). New module `rdf_persistence/access/services/guard.py`;
implements `ScopeGuard` for one caller in one tenant (or the application).

- `CallerGuard(policy, caller, access, *, assignees=None)`; `CallerGuard.application(policy,
  caller)` for an application session (`decide_application` for every check, no hidden graphs).
- `require_read(iri)` → `policy.decide(caller, access, iri, READ)`; `may_read` → `policy.may`; `hidden()` → `policy.visible_graphs(...).hidden`.
- `require_commit(changes)`: `CREATED` → `decide(access.tenant, MODIFY)` (`modify` at tenant scope
  creates, `rp_access.yaml` `Action.modify`); `REPLACED` → `decide(root, MODIFY)`; `REMOVED` →
  `decide(root, DELETE)`. On `Forbidden` for `REPLACED` or `REMOVED`, when
  `policy.holds_relation_role(caller, access, root)` and `assignees` is set: `await assignees(root)`; if `caller.principal` is
  among them, decide again with `relations={"assignee"}`. The first refusal is raised, naming
  nothing hidden.
- `trusted(verb)`: a context manager that adds this guard's `id` to a `ContextVar[frozenset[int]]`
  for the block and opens span `rp.access.trusted` with attribute `rp.access.verb=verb`;
  `is_trusted` reads it. A task-local mark: a coroutine started outside the block is not trusted;
  a task spawned inside it inherits the copy (the verbs spawn none; TC-2.2-6 pins the first).
- `assignees(root)`: built by `Tenancy` from the session: one `SELECT` of `v.WORKFLOW_ASSIGNEES`
  in the root's graph through `scope.rows` (a system read).

### D-6

**Where guards are passed** (DEC-2, DEC-3, DEC-4).

- `open_session`, `Session.__init__`, `Tenancy.tenant_session`, `Tenancy.application_session`,
  `open_schema_session` gain keyword `guard: ScopeGuard | None = None`, last but one before
  `catalogue` where both exist; documented "the caller's check; none: system reach, every read and
  write allowed". A session without a guard sets span attribute `rp.access.reach=system`, with one
  `rp.access.reach=caller`. `Session.guard` is a read-only property returning `scope.guard` (how
  the verbs below reach `trusted`, never through a private attribute).
- `Tenancy.tenant_session`, `application_session` and `rename` (`tenancy.py:757`, through
  `_relabel_root` `:787-791`) keep `may_read` and gain `guard`; giving both raises `ValueError`.
- New on `ServiceKit`: `guard(caller, access) -> CallerGuard` (with `assignees` wired);
  `checked_session(caller, access)`: `tenancy.tenant_session(access.tenant,
  Principal(id=caller.principal), guard=self.guard(caller, access))`, for access already loaded;
  `caller_session(caller, tenant_id, action=Action.READ)`: an async context manager that runs
  `gate.tenant_access(caller, tenant_id, action)` (one access query), then `checked_session`;
  `caller_of(checked) -> VerifiedCaller` (D-3). `readable_by` becomes
  `self.guard(caller, access).may_read` and stays public.
- **Signature changes** (API-kit services, named in the CHANGELOG): in
  `rdf_persistence/api/services/aggregates.py`, `Aggregates._replace_class` (`:80`),
  `_transformed` (`:108`), `create` (`:196`), `replace` (`:230`), `remove` (`:281`), `write_all`
  (`:311`) and `_plan` (`:360`) replace `may_read: Callable[[str], bool] | None` by
  `guard: ScopeGuard | None`; so does `remove_with_files` (`api/services/file_removal.py:21`).
- **Every site**, before → after:

| Site | Today | After |
|---|---|---|
| `aggregates.py:98`, `:137`, `:226`, `:275`, `:307`, `:344` | `tenant_session(..., may_read=may_read)` | `tenant_session(..., guard=guard)` |
| `aggregates.py:221`, `:268`, `:388` | `may_read=may_read` passed to `_transformed` / `_replace_class` / `_plan` | `guard=guard` |
| `file_removal.py:48` | `tenant_session(..., may_read=may_read)` | `guard=guard` |
| `router.py:535`, `:568`, `:630`, `:715` | `may_read=...readable_by(caller, access)` to the aggregate services and `remove_with_files` | `guard=...guard(caller, access)` |
| `kit.py:740` (`remove_with_files` call) | `may_read=may_read` | `guard=guard` (`ServiceKit.remove_with_files` `:702` takes `guard`) |
| `router.py:857-862` → `tenancy.py:784`, `:791` (`Tenancy.rename`, `_relabel_root`) | `may_read=...readable_by(caller, access)` | `guard=self._kit.guard(caller, access)`; `rename` and `_relabel_root` take `guard` beside `may_read` |
| `sse.py:98` | `may_read=readable_by(access)` to the event stream | unchanged in form, now the policy (D-8) |
| `router.py:353`, `:377`, `:426`, `:463`; `catalogue_routes.py:97`; `kit.py:770`, `:801`; `sse.py:100` | `kit.session(tenant, caller.principal)` (unchecked) | `kit.checked_session(caller, access)` |
| `kit.py:430` (incoming events) | `self.session(tenant, toolkit)` | unchanged: system reach |
| `kit.py:847` (`release_assignees`), `:937` (`release_assignees_everywhere`) | `may_read=lambda _iri: True` / `may_read` | unchanged: system reach |

- **`ServiceKit.session`** (`kit.py:963`) stays public as the system-reach call, its docstring
  saying so ("no access is checked; for trusted code; a caller's session is `checked_session`");
  after this EPIC no toolkit code opens it for a caller (`rg "kit\.session\(|self\.session\("
  rdf_persistence/api` finds only `kit.py:430`).
- `ServiceKit.collaboration(authorised)` (`kit.py:808`) opens its session through
  `checked_session(self.caller_of(authorised), authorised.caller_access)`; `Collaboration.session`
  returns that guarded session, so message-bus handlers (`Work.session`, `Work.unit_of_work`) are
  checked. Its docstring loses "full reach".
- **Toolkit verbs** write in a trusted block: `Collaboration.comment` (through `discussion.py`),
  `Transitions.transition` and `Assignments.assign` wrap their write in
  `session.guard.trusted("<verb>")` when the session has a guard, after their own decision on the
  policy.
- **Observers** (`MessageBus.publish`, `messagebus.py:192`) run after a commit is stored, on the
  committing session; they react to a fact, not to a caller's request, and their writes
  (projections, follow-up records) were never the caller's. They run inside
  `session.guard.trusted("observe")` when the session has a guard: their reads and writes keep
  today's reach. Command handlers (`MessageBus.handle`) stay checked.
- A tooling test (`tests/unit/tooling/test_trusted_blocks.py`) fails when `.trusted(` is called
  outside `rdf_persistence/collaboration/services/` and `rdf_persistence/messaging/services/messagebus.py`.
- **System reach, named and unchanged:** `ServiceKit.release_assignees` (`kit.py:822`, its session
  at `:846`) and `release_assignees_everywhere` (`:895`, session at `:936`), so
  `Assignments.release_unreadable` runs in system reach only (no trusted block); the incoming
  events' publication (`kit.py:422-466`); `ServiceKit.session`; migrations
  (`migrations.py:523`, `:543`; `migration_runner.py:300`); the relay; the tenant sweep
  (`tenancy/services/tenant_sweep.py:114`, `:115`, `:147`); the IRI policy guard
  (`tenancy/services/iri_policy_guard.py:78`, `:106`); `Tenancy.create` and `Tenancy`'s store calls
  (`tenancy.py:414`, `:739`); `load_caller_access` (`access.py:155`).

### D-7

**SHACL in the library** (DEC-9). `git mv rdf_persistence/api/services/shacl.py
rdf_persistence/schema/services/shacl.py` (no `api` import in it; `schema` is below `api`). Moved
there from `documents.py:731-742` and `_messages`: `require_conforms(graph, shapes) -> None`
(async, runs `validate_warm` in a thread, raises `InvalidBody` with the slots named, as today).
`Documents.validate` calls it. `core/domain/sparql_parsing.py:12-13` names
`schema.services.shacl`. `tests/unit/api/test_shacl.py` moves to `tests/unit/schema/test_shacl.py`
unchanged but its import; it still runs in the unit lane and proves the warm-up and lock rules.

### D-8

**Events** (DEC-11). The SSE route (`sse.py:98`) passes `may_read=self._kit.readable_by(...)` (D-6,
now the policy), and its replay opens `kit.checked_session(caller, access)` (`sse.py:100`, D-6). `visible_part` (`provenance/services/visible_part.py:20-30`) already drops an
invalidation whose entity the follower may not read; `readable_by` decides on the IRI, which stays
decidable after the delete (`AccessRules._scope` tests the IRI's form, not its existence). No code
change beyond D-6; new tests and spec scenarios pin: a delete of a readable aggregate reaches the
follower carrying the activity with the invalidated entity's IRI and no triple of its content; a
delete of a hidden one does not; a revoked grant stops events within `access_ttl_seconds`
(F-P1B-023, F-P3-012).

### D-9

**The `assignee` condition** (DEC-8). `AccessRules` keeps relation roles apart: a role definition
with `relation: assignee` is left out of `_permits` and kept in `_relation_permits`; `require`,
`roles` and `allowed_actions` take `relations: frozenset[str] = frozenset()` and count
`_relation_permits` only when `"assignee" in relations`. Callers that hold the root:
`Transitions.transition` (`transitions.py:163`) and `Collaboration.roles_held` pass
`relations={"assignee"}` when the caller is among the root's assignees (read from the root the
move or the read loads, `v.WORKFLOW_ASSIGNEES`), so a
workflow edge naming the role allows the move only to an assignee. The guard's commit check uses
D-5's second decision.

### D-10

**Docs** (delivery tasks, not edited while shaping).

- `user-manual/access.adoc`: the policy file's mapping form (the preview of
  [inputs/qa.md](inputs/qa.md#q-b5-5-what-is-the-one-policy-file)), `agents`, `relation: assignee`,
  system reach and `kit.caller_session`.
- `architecture/access-control.adoc`: the decision point and the check at the scope (one diagram:
  surface → `Gate` → `AccessPolicy` ← `CallerGuard` ← `SessionScope`).
- New `howto/enforce-access-on-a-new-surface.adoc` answering "How does a new surface enforce
  access?", added to `questions.adoc`: the contract below.
- `CHANGELOG` by release-please from the `feat` commits; the behaviour change of
  [What Changes](proposal.md#what-changes) in the body.

### D-11

**The contract for later surfaces** (DEC-12). What B6, B8, B9 and B13 build on, written into the
how-to of D-10:

1. Verify the token with the kit's verifier; a missing or refused token is the surface's 401
   (`InvalidToken`); the core never sees an unverified caller.
2. Open `kit.caller_session(caller, tenant_id, action)` (or `kit.collaboration(...)` for the verbs);
   read, list and write through it. Never `tenancy.tenant_session` without `guard` for a caller.
3. Map the core's refusals as REST does (`problems.py`): `NotFound` → not found, `Forbidden` →
   denied, `InvalidBody` → invalid, `Conflict` → conflict.
4. Validate a body with `require_conforms` before staging it (D-7).
5. A surface that cannot go through the session (gated SPARQL, B9) takes
   `policy.visible_graphs(caller, access)` and restricts its dataset to the tenant's graphs minus
   `hidden`, refusing when `tenant_readable` is false.
6. Per-property filtering comes from `policy.readable_slots` once `fine-grained-access` fills it.

## What `fine-grained-access` must change (Q-27 (b), DEC-10)

Not edited here; the lead asks its owner. Its folder holds a proposal, a seed and an `rp-access`
delta, no PLAN.

1. *Impact* and *What Changes*: replace `entrypoints/router.py`, `services/listing.py`,
   `services/documents.py` with `AccessPolicy.readable_slots` (`access/services/policy.py`), the
   guard's read point (`SessionScope.graph` and the mapper's frame) and the commit check
   (`CallerGuard.require_commit`); fix its stale paths (`services/access.py` →
   `rdf_persistence/access/services/access.py`).
2. Its "decision-engine port" (OpenFGA) is `AccessPolicy`'s rule table behind a port, not a second
   point; its stage 1 (the engine swap per aggregate) plugs in under `decide`.
3. Its write rule ("writes to protected properties are checked") extends `require_commit` with the
   properties a `REPLACED` change touches, which needs the changed predicates per root from B4's
   `Ledger` (`collected`).
4. Its scenarios are proven through at least two surfaces (REST and `kit.caller_session`), and its
   refusal order (its DEC-4) is the core's.
5. Its listing filters refuse in the `GuardedCatalogue`, not in the router.

## Algorithm / approach

Worked example, one caller through the core (toy library, tenant T; `editor` at tenant level with
`[read, modify, delete]`; `reviewer` at tenant level with `[annotate]` and `relation: assignee`):

| Caller | Call through `kit.caller_session` | Answer |
|---|---|---|
| editor, no Prohibition | `get_graph(b1)`; `replace_graph(b1, …)` | read; committed |
| editor, Prohibition of `read` on b1 | `get_graph(b1)` | `Forbidden` |
| editor, Prohibition of `read` on b1 | `find(Book)` | b2, b3 only (b1 left out before paging) |
| editor, Prohibition of `delete` on comment c1 of b1 | `remove(b1)` (cascade removes c1) | `Forbidden`, nothing removed (DEC-5) |
| reader (`[read]`) | `add_graph(new book)` | `Forbidden` at commit, nothing written |
| outsider, no grant | `get_graph(b1)` | `NotFound` (at the gate, before the session) |
| reviewer, assignee of b1 | `transition(b1, approved)` on an edge naming `reviewer` | moved |
| reviewer, not assignee of b1 | the same | `Forbidden` |
| agent A for editor, ceiling `[read]` | `get_graph(b1)` | read |
| agent A for editor, ceiling `[read]` | `replace_graph(b1, …)` | `Forbidden` (ceiling) |
| agent Z (not in the policy) for editor | `get_graph(b1)` | `Forbidden` |
| a message-bus handler for the reader | `work.unit_of_work()` adds a book | `Forbidden` at commit |
| the relay, system reach | reads the outbox | allowed (no guard) |

Worked example, an agent through a collaboration (the same tenant; agent A's ceiling
`[read, annotate]`; its token `sub: u-editor`, `act: {sub: a}`):

1. `Gate.caller` → `VerifiedCaller(principal=…/users/u-editor, global_roles=[…], agent=…/users/a)`.
2. `kit.require_aggregate(...)` → `Authorised(..., agent=…/users/a)` (D-3; today the agent would
   be dropped here).
3. `kit.collaboration(authorised)` → `caller_of(authorised)` keeps the agent → `checked_session`
   with `CallerGuard(policy, caller, access)`.
4. `collaboration.comment(b1, …)`: `decide(b1, ANNOTATE)` → editor allowed, ceiling lists
   `annotate` → the comment is written in `trusted("comment")`.
5. A bus handler of the same command calls `work.unit_of_work()` and replaces b1:
   `require_commit([b1 REPLACED])` → `decide(b1, MODIFY)` → ceiling lacks `modify` → `Forbidden`,
   nothing written.
6. The observer of the stored comment (a projection) writes a summary record inside
   `trusted("observe")` → written (D-6).

Idempotency: every check is a pure function of the policy, the caller and the access loaded once
per session; a refused commit writes nothing (the check runs before the update request), so a
retry gives the same answer. Revocation within a session: the access is read once when the
session opens; a grant revoked during a session counts at its next session (as `kit.authorise`
today), and within `access_ttl_seconds` for a stream.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Call `AccessRules.require` from a surface | `AccessPolicy.decide`, or a guarded session | DEC-1: one point; the agent ceiling lives only there |
| Import `access` from `persistence` | The `ScopeGuard` port in `persistence` | Theme order, `.importlinter:49-60` |
| Open `tenant_session` without `guard` for a caller | `kit.caller_session` | DEC-2: no guard is system reach |
| Call `.trusted(` outside the toolkit's verbs and the bus's observers | Decide on the policy; let the guard check | DEC-4; the tooling test fails |
| Build a `VerifiedCaller` from an `Authorised` by hand | `ServiceKit.caller_of` | D-3: the agent is dropped otherwise |
| Open `kit.session` for a caller | `kit.checked_session` | D-6: `kit.session` is system reach |
| Grant `read` by a relation role | Grant `read` by a plain role | DEC-8: listings filter before paging |
| Re-read the access record inside the session | Reuse the gate's `CallerAccess` | DEC-3: one query per request |
| Read a private attribute of `Session` or `Transaction` | B4's scope and ledger | B4: "what B5 must not need" |
| Hand-edit generated access models | `make generate` | AGENTS principle 2 |

## Error matrix

The answers a surface maps (REST: `problems.py`). Unauthenticated calls never reach the core.

| Case | Where decided | Core raises | REST answer |
|---|---|---|---|
| No or refused token; malformed `act` claim | surface (`Gate.caller`, verifier) | - (`InvalidToken`) | 401 |
| Tenant not active, or caller sees nothing of tenant or aggregate | `AccessPolicy.decide` (gate early, guard again) | `NotFound` | 404 |
| Prohibition of the action (or of `read`) | `decide` | `Forbidden` | 403 |
| Visible but action not permitted | `decide` | `Forbidden` | 403 |
| Agent not named in the policy | `decide`, after the user's step | `Forbidden` | 403 |
| Agent ceiling lacks the action, user allowed | `decide` | `Forbidden` | 403 |
| User refused, agent allowed | `decide` step 1 | the user's (`NotFound` or `Forbidden`) | 404 or 403 |
| Commit creates without tenant `modify` | `require_commit` | `Forbidden`, nothing written | 403 |
| Cascade touches a root under a Prohibition of `delete` | `require_commit` | `Forbidden`, nothing written | 403 |
| Relation role, caller not an assignee | `require_commit` / `Transitions` | `Forbidden` | 403 |
| Opening a checked session on a tenant the caller cannot see | `kit.caller_session` (the gate's `tenant_access`) | `NotFound` | 404 |
| Toolkit code in a checked session reads a hidden aggregate | `scope.graph` | `NotFound` when the aggregate is outside the caller's grants (a per-aggregate grant, D-4; same as the row above); `Forbidden` when a Prohibition of `read` hides it; code that tests `may_read` first (`aggregate_validators.py:367`) is unchanged | 404 or 403 as today's refusal order; stage-2 suite triage (RISK-2) |
| An observer writes after a checked commit | `MessageBus.publish`, `trusted("observe")` | nothing: written as today | - |
| An agent's `Authorised` rebuilt into a caller | `ServiceKit.caller_of` | the agent kept; its ceiling applies | 403 when beyond the ceiling |
| Bus handler of a refused caller writes | `require_commit` | `Forbidden`; the command fails, the bus reports it as today | - |
| `guard` and `may_read` both given | `SessionScope.of` | `ValueError` | - (programming error) |
| Policy file: unknown key, relation on `read`, agent twice | `load_policy` | `InvalidRoleDefinition` naming the file | start-up stops |
| Body violates the shapes | `require_conforms` | `InvalidBody` | 422 |
| `.trusted(` outside the verbs | `test_trusted_blocks.py` | - | CI red |
| A REST access test changes its answer | the unchanged suite (`make check-all`) | - | stage blocked; the cause fixed, never the assertion |
| Seam lacks prior versions in `Ledger` | builder of 2.1 | - | read-only property added (D-4) |

## Risks / Trade-offs

Asked: what outside this work could change, who is hurt and how badly, what we do, what we
accept (R-0002).

- **RISK-1** A consumer (MWBv2) opens `tenant_session` itself for a caller and stays unchecked.
  Likelihood medium (Q-25 unverified), impact high for its tenants. Mitigation: the how-to and the
  access page say "no guard is system reach"; the span attribute `rp.access.reach=system` makes it
  visible in traces; MWBv2's change names this id. Accepted: a required guard was rejected (DEC-2).
- **RISK-2** The commit check refuses a write REST allowed (a cascade root, a collection whose
  membership changes, a dependent record). Likelihood medium, impact a 403 a user did not get
  before. Mitigation: the whole suite runs unchanged at stage 2; each newly failing test is a
  finding triaged by the lead into `## Delivery decisions` (fix the check, or accept the stricter
  answer as a recorded behaviour change); never an assertion edited to pass.
- **RISK-3** The guard is bypassed through a trusted block or a raw path. Likelihood low, impact
  high. Mitigation: the tooling test pins where `.trusted(` stands; the raw paths are listed in D-4
  and serve invariants only; the review set's security lens reads D-4's table against the code.
- **RISK-4** A check per `scope.graph` call slows reads. Likelihood low: in-memory set tests on
  access loaded once. Mitigation: a unit test bounds the guard to no store call; the stage-2 lead
  compares `make check-all` time with stage 1's.
- **RISK-5** B4's delivered seam differs from its plan (a renamed point, no prior version per
  root). Likelihood medium, impact one task re-pointed. Mitigation: 0.2 re-reads B4's delivered
  modules and folds a drift into D-4 before briefing.
- **RISK-6** Identity providers differ on token exchange (`act` support). Likelihood medium, impact
  no agent for that provider. Mitigation: `act` is RFC 8693 and Zitadel, the toolkit's provider,
  issues it (unverified: 3.2 checks it and records the result); without it an agent cannot act,
  which is the safe failure.
- **RISK-7** Tasks 1.1 and 1.2 edit generation inputs and stop every pytest session until
  `make generate` runs. Mitigation: their builders work in their own worktrees and run it there.
- **RISK-8** `fine-grained-access`'s owner does not reshape it. Impact: its checks land REST-side
  and B9's GraphQL misses them. Mitigation: the report names its five changes; B9 depends on this
  point, not on that change.
- **RISK-9** Observers in a trusted block let a consumer's observer write what the caller could
  not. Likelihood medium (an observer is consumer code), impact medium: an observer reacts to a
  stored fact and runs today with full reach, so nothing widens; checking it as the user would
  instead break every projection a refused caller triggers. Accepted; the access page says
  observers run in system reach and must not act on a caller's request. Checked by TC-2.4-4.
- **RISK-10** A path drops the agent and the user's full rights apply (the agent acts with more
  than its ceiling). Likelihood medium before D-3 (three places today), impact high. Mitigation:
  `Authorised.agent`, one `caller_of`, the anti-pattern row, TC-2.4-3 through `kit.collaboration`,
  and an `ast-grep` check in 2.4's acceptance that `VerifiedCaller(` is built in `kit.py` only by
  `caller_of`, `require_principal` and the toolkit's own callers (`:879`, `:902`).

## Open Questions

None open: Q-20, Q-21, Q-27 and Q-B5-1 to Q-B5-7 are answered by the lead's choice
([inputs/qa.md](inputs/qa.md)), overrulable by the owner. Carried as todos in
[tasks.md](tasks.md#open-issues): the agent in provenance (B8), a commit-time shape guard,
relations beyond `assignee`.

## Delivery decisions

Stage 1 (lead, 2026-12-05):

- **DD-1 Stage 1 split** (owner, 2026-12-05). The stage-start impact rated `AccessRules` HIGH (17
  direct callers), `load_role_definitions` HIGH (4) and `ServiceKit.collaboration` CRITICAL (11
  or more). The owner chose to stop before 1.3 and 1.4: the stage-1 PR carries 1.1, 1.2 and 1.5;
  1.3 and 1.4 start only on the owner's go, as their own stage (see `handover.md`).
- **DD-2 Review set** (owner, 2026-12-05). P-0005: each stage gets one L2+L3 pass and the
  checker; the full review (L1, L2, L3 apart, L4+L5 together) runs once at the end of the epic.
- **DD-3 Drift folded in (RISK-5, 0.2).** The callers model is already
  `model/technical/access/rp_access_callers.yaml` (module-size-and-layers DEC-15). The kit's
  `VerifiedCaller` rebuild sites are now `kit.py:589` (`authorise`), `:804` (`aggregates_with`),
  `:823` (`collaboration`), not `:592`, `:796`, `:815`; the toolkit's own `:887`, `:910`.
  The old `api/services/shacl.py` had more importers than D-7 lists (four tests, the generator's
  `testkit/conformance.py`, `.importlinter`, `architecture/index.adoc`); `testkit/guards.py` had
  none. B4's seam (stage 2) is not delivered yet; D-4's table is re-read at stage 2's start.
- **DD-4 One `agent` slot.** `rp_access.yaml` defines `agent` once, optional, required on
  `AgentCeiling` through `slot_usage`; `VerifiedCaller` and `Authorised` reuse it (a second
  definition in `rp_access_callers.yaml` clashed with the imported one; lead-fixed).
- **DD-5 `Documents._check` removed.** `require_conforms` copies the shapes as `_check` did; the
  two tests that called `_check` (`tests/unit/schema/test_shacl.py`,
  `tests/unit/package/sparql_threads.py`) call `validate_warm` on a copy instead, their
  assertions unchanged.
- **DD-6 For 1.3: relation roles and implied read.** Every action but `read` implies `read` at
  its scope (`_IMPLY_READ`, PD-9); `load_policy` refuses only an explicit `read` on a relation
  role. 1.3 must keep `_relation_permits` out of every read decision (`may`, `hidden_graphs`,
  `visible_graphs`), or a relation role would reveal what DEC-8 hides.
- **DD-7 Public names.** `AgentCeiling`, `PolicyDocument`, `RelationCondition` join
  `rdf_persistence`'s public surface (the regenerated library fixture imports them from there).
- **DD-8 No review, merge without CI** (owner, 2026-12-05, in the session: "skip the review, just
  merge when green"; "merge it admin skip cis"). Stage 1's PR merges on the local `make check-all`
  (R-0001) with admin rights, without the L2+L3 pass and the checker of DD-2; the epic-end full
  review covers this stage's diff. This narrows `epic-delivery`'s "merge only on green CI" for
  this PR only.
- **DD-9 Gate fixes after `make check-all`** (fix pass, T3): `jwks.py` was over 300 lines, so the
  `act` and roles claim helpers moved to `access/adapters/jwt_claims.py`; `layout_table.py` and
  `.test_durations` follow the moved and new modules.

Stage 1, part two (lead, 2026-12-05, branch `feat/enforcement-in-the-core-1b`):

- **DD-10 TC-1.3-6's reviewer also reads.** Under DD-6 a principal holding only a relation role
  sees nothing of the aggregate, so `decide(b1, ANNOTATE)` would be `NotFound`, not the
  `Forbidden` the table expects. The row's reviewer holds `reader` and `reviewer` on T; a new row
  TC-1.3-6b pins the reviewer-only case (`NotFound`, even with `relations={"assignee"}`).
- **DD-11 `readable_slots` leaves `AccessRules` in 1.4, not 1.3.** Its three callers
  (`catalogue_routes.py:88`, `lookup.py:91`, `:226`) reach the policy only in 1.4; 1.3 adds
  `AccessPolicy.readable_slots` and 1.4 removes the old one with them.
- **DD-12 1.4's files, drift (RISK-5).** `api/entrypoints/router.py` (six calls: `:330`, `:332`,
  `:342`, `:385`, `:734`, `:746`) and `tenancy/services/tenancy.py:898` (the tenant listing's
  `allowed_actions`) also decide on `AccessRules`; they join 1.4, as its acceptance `rg` requires.
  `grant_report.py` and `workflows.py` only validate role names (`defines`, `undefined_roles`) and
  keep `AccessRules` (through `policy.rules`).
- **DD-13 `kit.py`'s size ceiling** (owner's go, 2026-12-05). `kit.py` is at its ceiling (1012);
  `caller_of` replaces three hand-built callers, and the ceiling rises by the net lines it adds
  rather than splitting the kit in this task.
- **DD-14 1.4 approved** (owner, 2026-12-05, this session), with the visible change that a token
  whose agent the policy does not name is refused (403, DEC-7).
- **DD-15 `access.py`'s ceiling rises to 475** (lead). The relation keyword on four signatures,
  the relation permits and a helper that keeps `roles` at Xenon rank B take 33 lines over the
  ceiling (442). Moving the access-record loading
  out (`load_caller_access` and its query, about 80 lines) would touch 15 importers, the public
  surface and the generated reference, outside 1.3; it is a todo in tasks.md. 1.4 lowers the
  ceiling by what removing `readable_slots` frees (1.4: 462).
- **DD-16 One test removed with its method** (1.4, DD-11). `test_access_rules.py::
  test_a_caller_may_read_every_slot_until_fine_grained_access_narrows_them` called the removed
  `AccessRules.readable_slots`; TC-1.3-8 (`test_policy.py::
  test_readable_slots_is_none_until_fine_grained_access`) proves the same on the policy. The one
  exception to tasks.md's "no test is removed"; no assertion was edited.
- **DD-17 What 1.4 added to the policy and the kit.** `AccessPolicy` gained `from_rules`,
  `with_rules`, `with_iris` and `prohibits`; `ServiceKit` holds `policy`, its `rules` is a property
  whose setter keeps the agent ceilings (tests swap the table). `ServiceKit(rules=...)` takes an
  `AccessRules` or an `AccessPolicy`, so consumers that build the kit keep working. `roles_held`
  delegates to `Transitions.roles_held`, which reads the root's assignees only when
  `holds_relation_role` is true (`collaboration.py` stays under its ceiling). `kit.py`'s ceiling is
  1028 (DD-13). The D-9 tests were written after the code; the builder proved them by breaking
  `Transitions._relations` and seeing both assignee rows fail.
- **Under the floor (1.4):** the hidden-graphs list is rebuilt as
  `sorted(policy.visible_graphs(...).hidden)` at each caller (a helper would remove the
  repetition); whether `Assignments` (taking the work) and `Discussion` (comment audiences) count
  the relation role is open (D-9 names only the transition edge and `roles_held`): a todo in
  tasks.md.
- **DD-18 Review L2-W1 promoted to Critical, fixed in this stage** (lead). A workflow move
  (`Transitions.transition`) and taking or dropping work (`Assignments`) decide on `read` and the
  user's roles only, so an agent with ceiling `[read]` could move or take work: against "a
  service agent acts with at most its user's rights". Stage 2 does not close it, since these verbs
  write in a trusted block after their own decision (D-6). Fix: `AccessPolicy` makes its ceiling
  check public (`within_ceiling(caller, action)`); a move and a change of assignees need `modify`
  in the agent's ceiling, a move with a comment also `annotate`. Users without an agent are
  unchanged.
- **Under the floor (review of stage 1 part two, `result: lenses=L2,L3 critical=0 warning=4
  suggestion=5`, accepted=1):** L2-W2 (DD-6 pinned only at `decide(READ)`, not at
  `allowed_actions`, implied read, `visible_graphs`, `roles`); L2-W3 (the application ceiling test
  has no positive row; the "any ceiling action implies read" branch is untested; asserts without
  messages); L3-S1 (`from_rules` bypasses `__init__`; the `kit.rules` setter is a test seam);
  L3-S2 (the sorted hidden list, DD-17); L3-S3 (`relations` on `allowed_actions` has no caller);
  L3-S4 (1.4's acceptance `rg` is not an automated check). L2-S1 lead-fixed in tasks.md. All
  go to the epic-end full review (DD-2).
- **DD-19 `Visibility` is a LinkML model** (lead; gate fix after `make check-all`, T3). D-1 called
  it behaviour, not data, and 1.3 wrote it as a dataclass; the model guard
  (`test_model_guard.py`) refused it: a bool and a list of graph IRIs is data, and P-0007 (hard)
  wins over D-1's line. It is now class `Visibility` (`tenant_readable`, `hidden`) in
  `model/technical/access/rp_access_callers.yaml`, generated beside `CallerAccess`; `hidden` is a
  sorted list, so the callers no longer sort it (L3-S2 closed). TC-1.3-7's test builds the
  expected value with the model's keywords; its assertion is the same.
- **Checker (stage 1 part two):** `result: checker items=6 met=5 unmet=1`. Unmet: the scenario
  "never more than the user" (an agent whose ceiling allows `modify`, acting for a `reader`, is
  refused a replace) has no test of its own; the marked test proves the user-first order on other
  rows. The owner chose to add the row (2026-12-05): `test_policy.py`, "agent allowed modify,
  for a reader: the user's forbidden". Also after the last `make check-all`, the served TypeScript
  golden gained the generated `Visibility` interface (`make refresh-served-golden`, DD-19).

Critical fix before stage 2 (lead, 2026-12-05, branch `fix/tenant-creation-ceiling`):

- **DD-20 Tenant creation is bounded by the agent's ceiling** (owner, 2026-12-05: the next task,
  before stage 2; [evidence/stage-1-review.md](evidence/stage-1-review.md) finding 1, L2 Critical).
  `ServiceKit.require_tenant_creator` called `AccessRules.require_tenant_creation` and never the
  ceiling, so a token whose agent the policy does not name, or one limited to `read`, created a
  tenant when its user held a creator role: against rp-access's "a service agent acts with at most
  its user's rights" and the 0.33.0 CHANGELOG's "on every route". Fix: `AccessPolicy.
  decide_tenant_creation(caller, creator_roles)` runs the user's rule, then `within_ceiling(caller,
  Action.MODIFY)` (`modify` at tenant scope creates, D-5); the kit calls it. Task 1.4's acceptance
  `rg` gains `require_tenant_creation`; re-run, it finds calls only in `policy.py`. CHANGELOG:
  a security fix under Fixed. Its own PR; `make test-containers` runs in its gates (review L2 W4:
  stage 1 changed `jwks.py` and `jwt_claims.py` without it).
- **DD-21 Stage-1 review warnings** (owner, 2026-12-05). Stage 2 takes, before 2.2 (the guard
  builds on them): L3 W2 (`AccessPolicy` takes its `AccessRules` injected, gains `from_document`;
  `from_rules` and `with_rules` stop going round `__init__`), L45 W1 (relations typed by
  `RelationCondition`, not `frozenset[str]`; one meaning per `ASSIGNEE` name), L45 W2 (`act.sub`
  holds the pattern `sub` holds, through a generated `ActorClaim` model), L1 S1 (a tooling test
  that fails on `.rules.require`, `.rules.may`, `.rules.require_tenant_creation` and the other
  1.4 names outside `access/services/`; it automates 1.4's `rg`, closing L3-S4) and L2 W3
  (`require_conforms` copies the shapes inside the worker thread again, with a test that pins
  it). L2 W2 goes to task 3.1; L45 W3 and every other suggestion to the epic-end full review.
- **DD-22 A cascade checks every part** (owner, 2026-12-05). D-4 stands as written: each owned
  part a removal cascades to is claimed through `SessionScope.graph` (`require_read`) and
  committed as `REMOVED` (`decide(part, DELETE)`). A part the caller may not read or delete
  blocks the whole's removal, the refusal naming nothing hidden. No trusted path in the cascade.
- **DD-23 0.2, D-4 against B4's code (RISK-5), first reading** (lead). `Ledger` keeps no prior
  version inside `changes`; the kinds come from `Ledger.read_at[graph]` (`None` for an add:
  `CREATED`) and `Ledger.removed_graphs()` (`REMOVED`), else `REPLACED`, so `commit_state.py`
  needs no new property. `CommitRequest.send` (`commit_request.py:79`) claims cascaded parts at
  `:86` and sends at `:133`: `require_commit` goes just before `:133`. `SessionScope` is a frozen
  dataclass whose `of` takes `may_read` and `catalogue` (`session_scope.py:66`);
  `AggregateReads.heads` (`:180`) and `graphs_with` (`:203`) exist as D-4 names them;
  `AggregateReads.find` / `find_graphs` walk `scope.catalogue`, so `GuardedCatalogue` covers them.
  `CommitChange` and `ChangeKind` are LinkML (DD-19, P-0007), a generation input. Stage 2's lead
  finishes 0.2 (the D-6 site table's line numbers) before briefing 2.1.

Stage 2 (lead, 2026-12-05, branch `feat/enforcement-in-the-core-2`):

- **DD-24 Stage 2 runs in the session of the fix** (owner, 2026-12-05: "implement next stage now
  here"), not a fresh one. Serena's `activate_project` needs a session id this harness does not
  give, so builders and reviewers do not use Serena: they read and edit with absolute worktree
  paths (`agents.adoc#serena-worktree`). Each wave-A builder has its own worktree, since 2.0a,
  2.0c and 2.1 edit generation inputs.
- **DD-25 D-4's `CommitChange` and `ChangeKind` are LinkML** (DD-19, P-0007): in
  `model/technical/persistence/rp_persistence_services.yaml`, generated beside the persistence
  services' other models; `scope_guard.py` holds only the `ScopeGuard` protocol.
- **DD-26 0.2 closed: D-6 against the code** (lead; [evidence/stage-2-d6-sites.md](evidence/stage-2-d6-sites.md)
  holds the corrected sites, which briefs cite instead of D-6's line numbers). Decided on what
  changed: `Aggregates.read` (`aggregates.py:193`, unchecked today, reached by the GET read, the
  version reader and the re-read after a transition) takes `guard` like its siblings and its three
  router callers pass `guard(caller, access)`; `Tenancy.vet_root` stays system reach (a validator's
  read of the root a checked replace is writing, as D-4's "system paths after a checked entry
  point"); `ServiceKit.collaboration` passes `guard` where `_collaboration` passes `may_read` today
  (same effect as D-6's `checked_session`); `ServiceKit.application_session` joins the named
  system reach (incoming events only); `release_assignees_everywhere` opens no session of its own
  any more (D-6's `:937` row is void); D-6's "`tenancy.py:739`" means `Tenancy`'s own system
  sessions (`get`, `_records`, `:955`), which stay system reach; D-8's "`self._kit.readable_by`"
  is `sse.py`'s local closure over `kit.policy.may` (`:89`), already the policy. The `rg` of
  2.4's acceptance names `kit.py:440`, not `:430`.
- **DD-27 What 2.1 built beyond D-4's words** (lead, accepting the builder's report).
  `GuardedCatalogue` adds the hidden graphs to `page` and `lookup` too, not only `walk` and
  `construct` (a guarded catalogue that let a page through would leak; `LookupPlan` has the slot).
  `require_commit` runs before the served command is spent, so a refused commit spends none.
  `SessionScope.checking` is the guard unless absent or trusted. With a guard the cascade's
  `may_read` (it veils a hidden part's name, PD-10) is the guard's. Test-first lapse: the tests
  were written after the code; the builder proved TC-2.1-1, -3, -4, -5 by disabling each check
  and seeing them fail (as DD-17); -2, -6, -7, -8 were not probed. The test helper `guarded()`
  rebuilds a session's private parts; 2.3 replaces it with the `guard` keyword.
- **DD-28 Go on 2.3 and 2.4 at CRITICAL impact** (owner, 2026-12-05). The stage-start impact
  rates `Tenancy.tenant_session` (14 direct callers, 35 flows) and `open_session` (36 flows)
  CRITICAL; the owner chose to deliver 2.3 and 2.4 in this stage as planned (D-6), the REST
  answers held unchanged by the existing feature tests and each newly red test triaged (RISK-2).
- **DD-29 What 2.2 built, and a leak it showed** (lead). `require_commit` raises
  `Forbidden("<action> is not permitted")`, chained from the first refusal and naming no IRI (a
  relation role makes nothing visible, so a `NotFound` there becomes `Forbidden`); `require_read`
  keeps the policy's `NotFound`/`Forbidden`, so a direct read of a hidden aggregate is still 404.
  The span attribute `rp.access.verb` is a new `LogContext` slot `access_verb` (LinkML,
  `rp_core_adapters.yaml`). The retry with the assignee condition follows `Forbidden` only, as D-5
  words it. Leak: `AccessRules.require` names the target in its `NotFound` ("nothing of <iri> is
  visible"), and the cascade claims each part through `scope.graph` (`commit_request.py:90`), so
  under a guard a hidden part's IRI would reach the caller, against DD-22 and PD-10. Fix (2.3's
  second round): under a guard, a refusal on a cascaded part is raised as `Forbidden` naming
  the removed root the part came from (`Cascade.named`), never the part; a test pins it. Since
  DD-31 the cascade reads its parts in system reach (`cascaded_graph`), so no read of a part can
  refuse: the `try/except` that converted one was removed (review L23-W1).
- **DD-30 No size ceiling rises in stage 2** (lead). `kit.py` (1028), `router.py` (1174),
  `aggregates.py` (472), `assignments.py` (325), `discussion.py` (320), `messagebus.py` (327)
  and `session.py` sit at their ceilings. Where a task must add lines, its builder moves one
  cohesive block into a part the module composes (P-0059), the direction B6 split-the-api-kit
  takes, and names it in its report; 2.3 did so (`store_wiring.py`, `session_span`). A ceiling a
  task frees is lowered to the new count.
- **DD-31 RISK-2 triage of 2.4** (owner on the cascade, 2026-12-06; lead on the rest, by the
  stage rule "REST answers unchanged"). Nine existing tests went red, three classes:
  - *Cascaded delete* (`test_dependent_delete_route.py`, 3; 204/409 → 403). DD-22 is superseded:
    a cascaded part needs no grant of its own, the whole's `delete` is enough (DEC-2 of the
    dependent-delete change stands), but an explicit Prohibition of `delete` on the part still
    refuses (SC-A3). The cascade claims parts without the read check; the commit gives each
    cascaded part a `CASCADED` change, which the guard refuses only on `policy.prohibits(...,
    DELETE)`, naming nothing (DD-29's veil stays).
  - *Write rules and validators* (`test_write_rule_hidden_referrers.py`, 2; 409 → 204, 422 → 200:
    an integrity regression). The toolkit's own rule and validator reads judge integrity, not
    what the caller sees: they read in system reach, as before the stage; their refusals keep
    today's veil.
  - *Collections' `hidden_count`* (`test_collections_of_route.py`, 4; 1 → 0). The count of holders
    the reader may not see is kept as today; the holders stay unshown.
  The comment and transition routes' reds (11) cleared with 2.4b's trusted blocks.
- **DD-32 How DD-31 was built** (lead, accepting the fix pass). A cascaded part is claimed
  through `session_scope.cascaded_graph` (no read check); the dependent records a removal drops
  are found by one `SELECT` before `require_commit` and marked `CASCADED`; the commit diagnosis
  reads unguarded, so a read-banned part still gives the in-use 409. `CallerGuard` refuses a
  `CASCADED` change only on an explicit Prohibition of `delete` (on the part's graph or the
  tenant), not through `policy.prohibits`, which counts a `read` ban as a ban on every action
  implying read and would have refused the "unreadable part" rows. Write rules
  (`WriteGuards.prepare`, `prepare_remove`) and the collections' holder count run in the
  session's trusted block (`toolkit_writes.in_system_reach`, inside the fence). DD-29's leak test
  now pins a guard refusing a cascaded part (no part IRI named). Lead-fixed: `guard.py` compared
  `ChangeKind` with `is`, never true for the generated model's string values, so a create was
  decided on the new root, not the tenant (D-5); now `==`. TC-2.4-3 and TC-2.4-5/-6 pin existing
  behaviour (passed on first run).
- **DD-33 Authority for the rest of this epic** (owner, 2026-12-06: "When in doubt, act as you
  will recommend, i trust you. Drive results, don't ask."). The lead decides open questions by its
  own recommendation, records each here, and shows them all at the end (R-0007); it pushes each
  stage's PR and has the coordinator merge it on green local gates (`make check-all`, plus
  `make check-spec` on the rebased head), showing the PR text in its report instead of asking
  first. Limits kept: nothing destructive beyond the normal git flow, nothing outside the
  repository, no release (the coordinator proposes releases to the owner); it ends with this
  EPIC.
- **DD-34 Stage 2's challenge: gates and review** (lead, under DD-33). `make check-all` on
  `9646c96ce`: 9 unit tests red, all gates the task gate misses or intended changes to record:
  the model guard (the moved `CollectionCheck`, review C1), two layout rows, the telemetry alias
  count (`rp.access.verb`), B4's recorded `Session`/`open_session` face (`guard`, `assignees`), and
  the relay's TC-35 (the new `rp.session` span ends in error without `rp.tenant.id`: the span
  carries the tenant). Review `result: lenses=L2,L3 critical=1 warning=5 suggestion=6` and
  `result: lenses=L1 critical=0 warning=5 suggestion=5`. Fixed in this stage (one fix pass,
  then the full gates once more): L23-C1; L1-W3 (a per-aggregate grantee's guarded session lists
  the whole tenant: a guarded listing whose caller may not read the tenant is refused); L1-W4
  (a guarded removal's `InUse` defaults its veil to the guard's `may_read`); L1-W2/L23-W2 (the
  fence names `in_system_reach` and `cascaded_graph`, matches `.trusted` as an attribute, and
  allows named files only); L23-W3 (the guard's untested branches); L23-W4 (TC-2.4-5/-6 pin the
  checked session); L23-W5 (the release test's marker); L23-W1/L1-S3 (the dead cascade veil
  goes; DD-29's veil is the guard's nameless refusal); L1-S1/L23-S6 (`guard` required on the
  aggregate services; `session.py`'s ceiling to its count); L23-S2, S3, S4/L1-S2, S1.
  **Under the floor:** L1-W1 (a part re-pointed to a whole the caller may delete is deleted with
  it: today's behaviour under DEC-2; todo for the epic-end review and `fine-grained-access`);
  L1-W5 (`load_graph`, `mark_relayed`, `mark_failed` on a caller's session are reachable from
  consumer code only, not caller data: named in 3.4's docs); L1-S4, L1-S5 (docs, 3.4); L23-S5
  (Prohibition matching belongs in `AccessRules`: epic-end review); the collection-rule count
  oracle (pre-existing, DD-31 keeps it).
- **DD-35 `Assignments` and `Discussion` count no relation role** (lead, under DD-33; the DD-17
  todo). Who may take the work cannot depend on being its assignee (circular); who sees a comment
  has no story that asks for the assignee condition (R-0021). D-9 stays the transition edge and
  `roles_held`. Stage 3 starts now on `feat/enforcement-in-the-core-3`, cut from stage 2's head,
  its PR opened after stage 2 merges (owner: "do more in parallel").
- **DD-36 How the fix pass built L1-W3, and two calls on its way** (lead, under DD-33). A guarded
  enumeration (a list plan with no `iris`, or any lookup by text, whose plan has no `iris`
  field) outside a trusted block calls `ScopeGuard.require_listing`,
  which refuses with a nameless `Forbidden` when the tenant is not readable. A plan that names its
  IRIs is no enumeration: it keeps the IRIs the guard's `may_read` allows, so the members route
  (`router.py:393`) still serves a per-aggregate reader and its own pre-filter is no longer
  load-bearing. The `rp.session` span only groups: it sets no error status and names no tenant,
  like the write spans (`reference/telemetry.adoc`); the failure is on the span of the work that
  failed. `ServiceKit.remove_with_files` keeps `guard=None` as its default (public API); the
  service functions require `guard`. T1: the part-1 builder ran whole unit folders by hand;
  re-briefed, no re-run needed (`make check-all` follows).
- **DD-37 No coordinator at stage 2's close** (lead, under DD-33, 2026-12-06). The rdf-persistence
  coordinator session had ended, and no listed session coordinates this repository. The lead takes
  the slot's purpose itself: it runs `make reindex` only when no other `gitnexus analyze` runs on
  the machine, and it merges its own stage PRs on green local gates, as DD-33 lets the coordinator
  do. The first stage-2 `make check-all` was cut by the tool's 30-minute background limit, not by
  a failure; long gates now start with the longest limit. `detect_changes` against develop rates
  the stage CRITICAL (167 symbols, 299 flows: every read, listing, commit and move route), which is
  the stage's intent (D-4: the check sits under every surface); the full gates cover those flows,
  so the lead proceeds and reports it to the owner rather than asking (DD-33).
- **DD-38 Stage 3's review and the epic-end review, triaged** (lead, under DD-33, 2026-12-06).
  Results: `L1,L2 critical=0 warning=4 suggestion=3`; `L3,L4,L5 critical=0 warning=6
  suggestion=11`; `epic-end L1,L2 critical=0 warning=4 suggestion=3`. No Critical, but the lead
  accepts into the fix pass what bears on the epic's risk or is cheap and real:
  `require_principal` takes `agent` as a required keyword (both runs and the epic-end review: a
  forgotten agent fell back to the user's full rights, RISK-10), so stage 3 is breaking; `held`
  answers an application guard instead of asserting; the event-stream revoke gets a positive
  control, the observer pin a refusal, the e2e test restores Zitadel's impersonation setting;
  the docs' old `require_principal` examples, the tenant `Held-Roles` claim and the Zitadel steps;
  the delta gains tenant creation bounded by the ceiling (#855) and the ceiling tests the rows a
  mutation of `_ceiling_allows` survived; a token without `act` carries no ceiling (docs).
  Under the floor: L1-W1 (re-pointing a part at a whole the caller may delete launders the part's
  delete; needs `modify` on the part, follows DEC-2; to `fine-grained-access`); the assignee test
  in three places (`relations_for`, follow-up) and `Collaboration.roles_held` beside `held`;
  `kit.rules` and `AccessPolicy.rules` still hand out the ceiling-free API (follow-up: narrow
  them or add `decide_verb`); no contract for "never `kit.session` for a caller"; L23-S5 (three
  copies of Prohibition matching); `test_assignee_condition`'s per-step event loops; naming and
  sentinel-timeout suggestions; no route-level pin for an agent creating a tenant.
- **DD-39 The session's write shorthands stay** (lead, under DD-33, 2026-12-06; #864, B4 DEC-7).
  `Session.add_graph`, `replace_graph` and `remove` are kept as shorthands for a transaction of
  one change: all three commit through `CommitRequest.send`, where the guard checks, so access
  does not depend on the choice, and deprecating them would break consumers for no gain in
  safety. #864 is closed with this decision.
- **Under the floor (wave A):** `AccessPolicy.with_rules` returns a plain `AccessPolicy` (no
  subclass exists); 2.0a's `with_rules` test passes an equal rule table, so it proves the ceilings
  survive, not that the tables are not mixed up.
