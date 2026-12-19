> Derives from: EPIC `fine-grained-access` (proposal.md), re-shaped 2026-12-05 onto backlog B5
> (`enforcement-in-the-core`, DEC-1, DEC-10). Decisions DEC-1 to DEC-12 are the EPIC's; D-1 to D-9
> below are the PLAN's. Owner's answers: [inputs/qa-2026-12-05.md](inputs/qa-2026-12-05.md); the
> rest are the lead's choices on the owner's "accept recommendations" (seed, 2026-11-06),
> overrulable. Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Read on `origin/develop` at `cfe2956e8` and, read only, on B5's stage-1 branch
`feat/enforcement-in-the-core-1` at `81851c041`:

- **What exists.** `AccessRules.readable_slots(caller, access, cls)`
  (`rdf_persistence/access/services/access.py:383`) always answers `None` ("every slot"). Its callers:
  `catalogue_routes.py:87` (summary and NDJSON listings, which already refuse a sort or field the
  caller may not read through `checked_sort` and `checked_fields`, `api/services/summaries.py:38-78`),
  `lookup.py:95` and `:230`. GET (plain JSON, JSON-LD, Turtle), full-body listings, members,
  referrers and writes never ask it.
- **Leaks to close.** The full-body listing's filters and sort ignore slots (`router.py:342-357`,
  `listing.py:535`); referrers name the referencing slot (`referrer_naming.py:45`) and the root's
  label (`router.py:433`).
- **Write order today.** `Aggregates.replace` (`aggregates.py:230-279`) validates the body with SHACL
  (`:468`) before it reads the stored graph (`:276`) and merges `internal` values into it
  (`_replacement`, `:429`). A body missing a required hidden slot would fail validation, so the merge
  must move before validation (D-5).
- **Versions.** The ETag is the stored version token per aggregate (`negotiation.py:139`,
  `session.py:538`): the same for every caller (DEC-12 accepts the leak).
- **Events.** SSE payloads carry no triples (`rp_provenance.py:50-76`): nothing to filter.
- **Nested parts.** Every owned part carries `rdf:type` (`documents.py:413-433`), so a node's class
  is known in the stored graph.
- **B5, as planned and as delivered.** `AccessPolicy` (B5 D-1), `CallerGuard` (D-5), the
  `ScopeGuard` port with `CommitChange` (D-4), `GuardedCatalogue` (D-4) and the policy file (D-2).
  On the stage-1 branch, `load_policy(path) -> PolicyDocument` exists
  (`access/services/policy_file.py:26`, refusals as `InvalidRoleDefinition`); `AccessPolicy` does
  not yet: B5 split its stage 1 (DD-1) and builds the policy and the guard in later stages.
- **B4.** Only stage 1 is on `develop`; `SessionScope`, `AggregateReads`, `CommitRequest` and
  `Ledger` are planned (`split-the-session/design.md:51-79`). `Ledger.collected` holds the new
  triples per root, not the changed predicates; the prior content is not kept (only its version).
- **Matrix.** `tests/unit/access/test_access_matrix.py`: 9 callers × 10 requests = 90 cells over
  `tests/fixtures/library/library.roles.yaml`, calling `AccessRules.require` directly.
- **Grants.** Written by `Tenancy.set_grants` (`tenancy/services/tenancy.py:830-855`), which
  replaces the tenant's whole `TenantAccess` record in the system database after a version check,
  and by `Tenancy.create` (the creator's grant, `:559`). No event is published for either (the relay
  never visits the system database). A `Grant` holds a role **or** a direct action
  (`rp_access.py:77-95`).
- **Write transformers** apply per class (`aggregates.py:105-151`); they run before parsing and
  decode `old` from the stored graph (`:99`).
- **Other reads of a session.** Besides `get_graph` and `page`: `find` and `matches` (reference
  collections' membership rules, `reference_collections.py:518`, `:566`), `root_values`,
  `root_texts` (referrer labels, `router.py:433`), `heads`, `graphs_with`.
- **Containers.** `testcontainers` is in the optional `testkit` extra (`pyproject.toml:68`); a
  service is added to
  `rdf_persistence/testkit/containers/compose.yaml` and gets a session fixture in
  `testkit/containers/fixtures.py` on the `redis` pattern (`:170-176`). No OpenFGA code or dependency
  exists.

So every name of B4 and B5 used below is **planned, not delivered**. Task 0.2 re-reads them before
the first brief (RISK-1). **Done 2026-12-06: the drift is folded into
[Delivery decisions](#delivery-decisions) DD-1 to DD-8, which override D-3 to D-6 where they
differ.**

## Goals / Non-Goals

**Goals:** slot rules in the policy file; every guarded read (GET in any format, listings, lookup,
referrers) without a slot the caller may not read, nested parts included; listing filters, sorts and
fields on such a slot refused; a replace that keeps hidden values; a commit that refuses a change to
a slot the caller may not modify; OpenFGA as an alternative role source with matrix parity; every
check at B5's point, proven through two surfaces (REST and `kit.caller_session`).

**Non-Goals:** the EPIC's no-gos; triple level; per-view versions; per-property SPARQL; roles that
flow through relationships.

## Decisions

### D-1

**Slot rules in the policy file** (DEC-3, DEC-7). Edits `rdf_persistence/model/rp_access.yaml`, a
generation input (`make generate`, tasks.md):

- New class `SlotRule` (`class_uri: rp:SlotRule`): `class_name` (string, required: a LinkML class
  name of the served schema), `slot_name` (string, required: a slot of that class),
  `reader_roles` (string, multivalued), `modifier_roles` (string, multivalued). At least one of the
  two role lists is non-empty.
- `PolicyDocument` gains `slots` (range `SlotRule`, multivalued, inlined as list).
- `load_policy` (B5's `policy_file.py`) accepts the key `slots` and refuses, with
  `InvalidRoleDefinition` naming the file: both role lists empty; the same `(class_name, slot_name)`
  twice; a role not defined in `roles` (at any level).

Policy file example (toy library):

```yaml
roles:
  - {role: librarian, level: tenant, actions: [read, modify, delete, annotate]}
  - {role: cataloguer, level: tenant, actions: [read, modify]}
  - {role: reader, level: tenant, actions: [read]}
  - {role: editor, level: aggregate, actions: [read, modify]}
  - {role: cataloguer, level: aggregate, actions: [read, modify]}
slots:
  - {class_name: Book, slot_name: published, reader_roles: [cataloguer], modifier_roles: [librarian]}
  - {class_name: Chapter, slot_name: notes, modifier_roles: [librarian]}
```

A slot rule reads: a protected slot is readable by a caller holding any of `reader_roles` or
`modifier_roles` (modify implies read, as `_IMPLY_READ` does for aggregates), modifiable only by a
caller holding one of `modifier_roles`. An empty `modifier_roles` freezes the slot for every caller
but system reach. A slot no rule names is open: aggregate access decides. **Direct-action grants**
(a grant naming an action, no role) count as no role: they open no protected slot. A protected slot
that is required can be created only by a modifier (stated in the docs; accepted).

### D-2

**Resolved against the schema** (DEC-7, DEC-8). New module
`rdf_persistence/access/services/slot_rules.py`:

- `SlotRules.of(rules: Sequence[SlotRule], view: SchemaView) -> SlotRules`, built once by
  `AccessPolicy` when the kit installs (B5 `install_service`). Each rule becomes, for the class's IRI
  **and every descendant class's IRI**, an entry `predicate IRI → (readers, modifiers)`, the
  predicate being the slot's `slot_uri` as `induced_slot` gives it for that class.
- Refused at install with `InvalidRoleDefinition` naming class and slot: an unknown class; a slot
  not among the class's induced slots; the identifier slot; a slot in a `unique_keys` entry of the
  class (a uniqueness conflict on create would reveal a hidden value's existence); a slot with an
  `ifabsent` default (the server would write it on every create, refused for non-modifiers); two
  rules that
  resolve to the same `(class IRI, predicate)` with different roles (a parent rule and a subclass
  rule on one slot: the subclass's own rule must repeat the parent's roles, or be removed).
- `SlotRules.protected(class_iri) -> Mapping[str, SlotAccess]` (empty for a class with no rule: one
  dictionary lookup); `SlotRules.any` is false when the file names no slot, so every check below
  returns at once.

### D-3

**The policy answers** (DEC-6). Edits B5's `rdf_persistence/access/services/policy.py`:

- `hidden_predicates(caller, access, class_iri, *, target_iri=None, relations=frozenset()) ->
  frozenset[str]`: the predicates of `class_iri`'s rules the caller may not read. The roles counted
  are `self.roles(caller, access, target_iri or access.tenant, relations=relations)` (B5 D-1: grants
  in scope, the agent's ceiling applied; relation roles only with `relations`), plus the caller's
  system roles. A caller whose agent's ceiling lacks `read` sees no protected slot.
- `frozen_predicates(caller, access, class_iri, *, target_iri=None, relations=frozenset())`: the
  predicates the caller may not modify (no role in `modifier_roles`, or the ceiling lacks `modify`).
- `readable_slots(caller, access, cls, *, target_iri=None) -> frozenset[str] | None` (B5 kept it
  as "always `None`"): `None` when `hidden_predicates` is empty, else the JSON names of `cls`'s
  induced slots whose predicate is not hidden. Its three callers keep their contract
  (`catalogue_routes.py:87`, `lookup.py:95`, `:230`); B5's task 1.4 already moves them onto the
  policy, so no task here edits them.
- **Listings use the tenant's roles.** Without `target_iri`, roles are those held at the tenant: a
  caller whose reading role on a slot comes only from a grant on one aggregate sees that slot in a
  GET of that aggregate but not in listings. Safe (it hides more), and the listing stays one plan.

### D-4

**Reads filtered at the guard** (DEC-6, DEC-8). B5's `ScopeGuard` port
(`persistence/services/scope_guard.py`) gains:

```python
def visible(self, root: str, graph: Graph) -> Graph: ...       # the graph without hidden slots
def refuses_predicate(self, class_iris: Iterable[str], predicate: str) -> bool: ...
```

`CallerGuard.visible(root, graph)`: when `SlotRules.any` is false, returns `graph` unchanged. Else,
for every subject typed (`rdf:type`) with a class that has rules, drop its triples whose predicate is
in `hidden_predicates(…, class_iri, target_iri=root)`; then drop every triple whose subject is no
longer reachable from `root` through the remaining triples (an owned part reached only through a
hidden slot goes with it, so Turtle and JSON-LD hold no orphan). The version and `internal` triples
are untouched.

Where it is called, only when `guard is not None and not guard.is_trusted` (B5 D-4's rule):

Every read method of the `Session` façade, one row each (0.2 re-reads the list against B4's
delivered façade and adds any new one):

| Read (B4/B5 module) | Call |
|---|---|
| `Session.get_graph` (surfaces; also `UnitOfWork`'s repository reads, `split-the-session/design.md:261`) | `guard.visible(iri, graph)` on the result |
| `Session.page` and the `GuardedCatalogue.construct` result (full-body listings, members, summaries' item graphs) | `visible` per item |
| `GuardedCatalogue.walk` and `construct`, and `Session.find` and `Session.matches` (reference collections' membership rules), before running | refuse with `BadQuery("the slot <name> cannot be used to filter or sort this listing")` when a condition's predicate, any `via` predicate or the sort predicate `refuses_predicate`: for a direct condition, hidden in **any class of the target family** (the class and every descendant: conservative, so a rule on `MarginNote.text` refuses a `Note` filter on `text`); for a `via` predicate, hidden in any class with rules |
| `Session.root_values`, `Session.root_texts` (referrer labels) | values of a hidden predicate left out (no label: the IRI is shown) |
| referrer rows (`collaboration`, `referrer_naming.py`) | leave out a referrer whose referencing predicate is hidden in the referrer's class |
| `Session.heads` | none: it returns IRIs and versions, no slot value |
| `Session.graphs_with` | none: it returns whole stored graphs, so it is never a surface source unless its caller filters; its callers' classes carry no slot rules today (DD-15) |

All slot answers on these reads use the roles the caller holds at the tenant (D-3) except
`get_graph`, which passes `target_iri=iri`. A **reference collection's membership rule** naming a
protected predicate is refused when it is written (`InvalidBody`, "a membership rule may not use a
protected slot", for every writer, whatever its roles: members are shown to callers who may not
read the slot; in `reference_collections.py` where the rule is checked today) and, as a backstop, `find` and `matches`
refuse it when run. `UnitOfWork`'s handlers act for the caller and get the filtered graph: a handler
building a domain model whose required slot is hidden gets the model's validation error (error
matrix).

**Internal reads stay whole.** The toolkit's own reads inside a checked session (write rules,
aggregate validators, the write transformers' `old` (`aggregates.py:99`, `:140-143`), the stored
read of a replace (`:276`, `:403`), `Session.completed` of D-5) read through `AggregateReads` (B4's
module below the façade), never through `Session.get_graph`; task 0.2 lists every internal caller
of `Session.get_graph` with GitNexus and 1.3 re-points them. A check that needs a hidden value must
see it; a caller must not.

Summaries project their predicates in SPARQL from `readable_slots` (`summary_predicates`), so a
hidden predicate is never fetched; the item graphs then pass `visible` too.

### D-5

**The replace keeps hidden values** (DEC-9). New on `Session` (B4's façade):

```python
async def completed(self, iri: str, body: Graph) -> Graph: ...
```

Unguarded or trusted, or `SlotRules.any` false: returns `body`. Else, in this order:

1. **The aggregate decision first** (DEC-4): `guard.require_read(iri)` and B5's `decide` for
   `modify` on `iri` (on the tenant when nothing is stored), so a caller who may not see the
   aggregate still gets 404, never a 403 from a slot.
2. Read the stored graph through `AggregateReads` (none stored: go to 4 with no stored graph).
3. **No removal of what the caller cannot see**: a stored subject that carries a hidden triple and
   is absent from `body` (a part re-minted without its id, `documents.py:301-334`, or a part
   dropped) → `Forbidden`.
4. **No hidden slot in the body**: a triple of `body` whose predicate is hidden for its subject's
   class (D-3, `target_iri=iri`) → `Forbidden`.
5. Return `body` plus the stored triples of the hidden predicates of the subjects present in
   `body`, and of the owned parts reachable only through them.

Steps 3 and 4 run on the body **as the caller sent it**, before the write transformers; the
transformers then run on the completed body, their `old` read through `AggregateReads`. A slot a
write transformer sets is a server value: protecting it makes every write by a non-modifier fail at
the commit (D-6). The docs say not to protect one (anti-pattern); it is not refused at install
because transformers register per class, not per slot (`aggregates.py:105`).

**Where it runs.** Parsing and SHACL validation run together in `_triples`
(`aggregates.py:454-469`), outside a session, and `write_all` validates in `_plan` before its
transaction. So `Aggregates.replace` and `write_all`'s replace path open the guarded session first
(as they already do for the stored read, `:276`, `:403`), parse, call `completed`, then validate the
completed graph, then stage; the version check (`planned_version`, B4) still runs at the commit,
so a hidden value that changed in between makes the commit fail with `Conflict`, as any concurrent
change does. The `internal` merge (`_replacement`, `:429`) is unchanged. The order is part of the
surface contract (B5 D-11 item 4 becomes "complete, then validate, then stage"); the how-to says so
(D-8).

**Validation never quotes a hidden value.** When `completed` added any triple, an `InvalidBody`
from validation carries no slot detail (`InvalidBody("the body does not conform")`).

### D-6

**The commit refuses changes to frozen slots** (DEC-9). B5's `CommitChange` (D-4 there) gains
`triples: Graph | None` (the root's `Ledger.collected` triples; `None` for `REMOVED`).
`CallerGuard.require_commit`, after B5's aggregate check passes and only when a class in
`triples` has rules:

- `CREATED`: a triple with a frozen predicate (D-3, `target_iri=root`) of its subject's class →
  `Forbidden`.
- `REPLACED`: read the stored graph once (`stored(root)`, a system read through `AggregateReads`,
  wired by the kit as B5 wires `assignees`); for each frozen predicate, compare the stored and new
  triples over the **union** of the stored and the new subjects of that class (a subject present on
  one side only counts as a change of each frozen predicate it holds); any difference →
  `Forbidden`. Parts carry IRIs (`documents.py:611` mints one for a part without), so subjects
  compare by IRI; no blank nodes.
- `REMOVED`: no slot check; deleting an aggregate is decided at aggregate level (`delete`).
- With a relation role (B5 D-5's second decision): recomputed with `relations={"assignee"}` as the
  aggregate check is.

This is the backstop for a surface that skips `completed`: a hidden slot is never modifiable by the
caller (readers ⊇ modifiers), so a body that drops it changes it and is refused. Nothing is
silently lost.

### D-7

**OpenFGA as a role source** (DEC-10, DEC-11). Stage 3.

- **Port.** New `RoleSource` (Protocol) in `rdf_persistence/access/services/role_source.py`:
  `async def grants(self, caller: VerifiedCaller, tenant: str) -> list[Grant]`;
  `async def revoke_absent(self, tenant: str, proposed: Sequence[Grant]) -> None`;
  `async def rebuild(self, tenant: str, read_record: Callable[[], Awaitable[TenantAccess]]) -> None`;
  `async def drop(self, tenant: str) -> None`. `RecordRoleSource` (default) returns the grants
  already in `CallerAccess`; the other three do nothing.
- **Loading.** The kit's access loader (B5's `Gate.tenant_access`, after `load_caller_access`)
  replaces `CallerAccess.grants` with `await source.grants(caller, tenant)` when the source is not
  the record. Tenant state and Prohibitions always come from the record. Decisions stay synchronous
  on the loaded access (B5 DEC-3: one load per request).
- **Adapter.** `rdf_persistence/access/adapters/openfga.py`, `OpenFgaRoleSource`, on the official
  `openfga-sdk` async client (a new dependency, pinned; P-0008). **One store per tenant** (DEC-11),
  named `rp-<sha256 hex of the tenant IRI>`, its id found by name and cached; created by `rebuild`
  when absent. The authorization model is derived at start-up from the policy file's roles
  (behaviour data, not a generated file: option B) and written to each store when it differs from
  the store's latest: types `user`, `tenant`, `aggregate`; on `tenant`, one relation `role_<name>`
  per tenant-level role and one `act_<action>` per `Action`; on `aggregate`, the same for
  aggregate-level roles and actions; each `[user]`. **Direct-action grants** map to `act_<action>`,
  role grants to `role_<name>`, so every `Grant` round-trips.
- **Ids.** `user:<b64url(principal IRI)>`, `tenant:root` (one tenant per store),
  `aggregate:<b64url(graph IRI)>`: reversible, free of `:` and `#`. An id longer than the server's
  limit (spike 3.1) makes `rebuild` raise `AccessEngineUnavailable` naming no IRI; the grant stays
  stored and ineffective (fails closed, RISK-6).
- **Fetch.** One `BatchCheck` of the tenant relations, one `ListObjects` per aggregate relation the
  model defines, all with the strongest consistency the SDK offers (spike 3.1), so a change counts at
  the next request. A `ListObjects` result at the server's maximum is logged as
  `rp.access.truncated` and used as is: fewer roles, never more. A per-tenant store makes the
  maximum per tenant, not shared.
- **Sync** (DEC-11), around every write of grants:
  1. `Tenancy.set_grants` calls `revoke_absent(tenant, proposed)` **before** the record is stored:
     tuples not derived from the proposed grants are deleted, so a revocation takes effect first.
     A later 409 from the record's version check leaves fewer roles (fails closed); the next
     `rebuild` restores them.
  2. The record is stored (version-checked, unchanged).
  3. `rebuild(tenant, read_record)`: read the **stored** record, derive the tuples, read the store's
     tuples (the whole tenant store, paged), write the missing ones and delete the extra ones, then
     re-read the record's version; if it changed meanwhile, repeat (at most 3 times, then
     `AccessEngineUnavailable`). Concurrent writers thus converge on the last stored record.
  `Tenancy.create` calls `rebuild` after it stores the creator's grant (`tenancy.py:559`); tenant
  deletion calls `drop` (deletes the store), so a reused tenant IRI starts empty.
  A failure in any step raises `AccessEngineUnavailable` (503): before step 2, nothing stored;
  after it, the grant is stored, a revocation already effective, an addition not yet (fails
  closed).
- **The error.** `AccessEngineUnavailable` (new, `rdf_persistence/core/domain/exceptions.py`,
  beside `InvalidRoleDefinition`), mapped to 503 without detail in
  `rdf_persistence/api/entrypoints/problems.py`.
- **Rebuild all.** `ServiceKit.resync_roles()` (async; the library ships no CLI of its own, and a
  consumer calls it from its start-up or a job) runs `rebuild` for every tenant; it is also the
  recovery for any 503 above.
- **Settings** (P-0009): `access_role_source` (`record` | `openfga`, default `record`) and
  `openfga_url`, in `rdf_persistence/model/technical/api/rp_api_settings.yaml` (a generation input).

### D-8

**Docs** (delivery tasks, not edited while planning).

- `user-manual/access.adoc`: the `slots` entry, how roles combine, listings use tenant roles (D-3),
  the replace that keeps hidden values, the accepted leaks (DEC-12), what not to protect (a
  server-set slot; a required one is creatable only by a modifier; membership rules on protected
  slots are refused); the OpenFGA source (one store per tenant), its limits and
  `ServiceKit.resync_roles()`.
- `architecture/access-control.adoc`: property access and OpenFGA move from deferred to built; the
  role-source split (DEC-10); its `:page-checked:` moved.
- B5's `howto/enforce-access-on-a-new-surface.adoc`: item 4 reads "complete, then validate, then
  stage"; item 6 names `readable_slots` and `visible` as built.

### D-9

**Test fixtures.** A policy file `tests/fixtures/library/library.slots.policy.yaml` (D-1's
example, with the aggregate-level `editor` and `cataloguer` roles the tests grant on one book),
used by the slot tests only; `library.roles.yaml` and the 90-cell matrix stay unchanged, so no
existing test meets a slot rule.

## Algorithm / approach

Worked example (toy library, tenant T, policy of D-1; book b1 with `published` set and one chapter
whose `notes` hold note n1):

| Caller | Call (REST or `kit.caller_session`) | Answer |
|---|---|---|
| librarian | GET b1 (JSON, JSON-LD, Turtle) | `published` and n1 present |
| reader | GET b1, any format | no `published` triple, no n1 triple (pruned with its link); ETag the same as the librarian's |
| cataloguer | GET b1 | `published` present; n1 absent |
| reader | list books, `filter published=2020` or `sort=published` | 400, "the slot published cannot be used to filter or sort this listing" |
| reader | list books, full bodies | every item without `published` and notes |
| reader | summaries `fields=published` | 400 (today's `checked_fields`, now with a real answer) |
| reader with `editor` granted on b1 | replace b1 without `published` | committed; stored `published` unchanged (D-5) |
| cataloguer | replace b1 without `published` | 403 at commit: the body removes a slot it may not modify (DD-28) |
| cataloguer | replace b1 with `published` changed | 403 at commit (frozen: modifier is librarian), nothing written |
| cataloguer | replace b1 with `published` unchanged | committed (no difference) |
| reader with `editor` granted on b1 (aggregate role) | replace b1 sending `notes` | 403 at `completed` step 4 (hidden in body) |
| the same editor | replace b1, its chapter sent without its id (re-minted) | 403 at `completed` step 3 (the stored chapter holds hidden notes) |
| outsider | replace b1 sending `notes` | 404 (`completed` step 1: the aggregate decision first) |
| cataloguer | create a book with `published` | 403 at commit |
| librarian | create a book with `published` | committed |
| librarian | change a chapter's `notes` | committed (`modifier_roles: [librarian]`) |
| a handler for the editor of b1 | replaces b1 through `work.unit_of_work()` without `completed`, dropping `notes` | 403 at commit (D-6 backstop) |
| editor of a collection | sets its membership rule to `published = 2020` | 422 (`InvalidBody`: a rule may not use a protected slot) |
| agent A (ceiling `[read]`) for librarian | GET b1 | `published` present (read implied); replace → 403 (ceiling) |
| any caller | system reach (no guard) | everything, as today |
| OpenFGA source, any matrix cell | `decide` | the same answer as the record source |

Idempotency: every slot answer is a pure function of the policy, the schema and the access loaded
once per request; a refused commit writes nothing, so a retry gives the same answer. The OpenFGA
sync converges on retry (D-7).

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Filter slots in a route, a serializer or `Documents.render` | `guard.visible` at the session | DEC-6: one point for every surface |
| Validate a replace body before `completed` | `completed`, then `require_conforms` | D-5: a required hidden slot would fail |
| Read a hidden value for a check through `Session.get_graph` | `AggregateReads` | D-4: the façade filters |
| Declare access on a LinkML slot annotation | The policy file's `slots` | DEC-2, DEC-7 |
| Protect a unique-key slot | Leave it open, or drop it from the key | D-2: a conflict reveals it |
| Protect a slot a write transformer sets | Leave server-set slots open | D-5: every non-modifier's write would fail at commit |
| Filter a membership rule on a protected slot | Use an open slot | D-4: members are shown to callers who may not read it |
| Diff OpenFGA tuples against the request's `before` | `rebuild` from the stored record | D-7: concurrent writers converge only on the stored record |
| Ask OpenFGA per read | Load roles once per request | DEC-10: the guard is synchronous |
| Write grants into OpenFGA directly | `Tenancy.set_grants` and its sync | DEC-1: one way, from the record |
| Hand-edit generated access models | `make generate` | AGENTS principle 2 |

## Error matrix

| Case | Where decided | Raises | REST answer |
|---|---|---|---|
| Caller may not read the aggregate | B5 `decide` (before any slot rule) | `NotFound` / `Forbidden` | 404 / 403 (DEC-4) |
| Hidden slot in a GET | `guard.visible` | nothing; the slot is absent | 200 |
| Filter, sort or `via` on a hidden slot | `GuardedCatalogue` | `BadQuery` | 400 |
| Summary `fields` or sort on a hidden slot | `checked_fields`, `checked_sort` | `BadQuery` | 400 |
| Replace or create of an aggregate the caller may not see or modify | `Session.completed` step 1 | `NotFound` / `Forbidden` | 404 / 403 (DEC-4) |
| Body drops or re-mints a stored part holding a hidden triple | `Session.completed` step 3 | `Forbidden` | 403 |
| Body names a hidden slot | `Session.completed` step 4 | `Forbidden` | 403 |
| Completed body fails validation | `require_conforms` after `completed` | `InvalidBody` with no slot detail | 422 |
| Hidden value changed between `completed` and the commit | B4's version check | `Conflict` | 409 |
| Membership rule names a protected slot | `reference_collections.py` (write); `find`, `matches` (run) | `InvalidBody` / `BadQuery` | 422 / 400 |
| Handler's domain model needs a hidden required slot | the model's validation in the handler | its validation error; the bus reports it | - |
| Change to a frozen slot, create setting one | `require_commit` | `Forbidden`, nothing written | 403 |
| Hidden slot dropped by a path without `completed` | `require_commit` | `Forbidden`, nothing written | 403 |
| Policy file: empty role lists, duplicate rule, undefined role | `load_policy` | `InvalidRoleDefinition` naming the file | start-up stops |
| Unknown class or slot, identifier, unique-key slot, `ifabsent` slot, conflicting parent and subclass rules | `SlotRules.of` | `InvalidRoleDefinition` naming class and slot | start-up stops |
| OpenFGA unreachable while loading access | `OpenFgaRoleSource.grants` | `AccessEngineUnavailable` | 503 (fails closed) |
| OpenFGA fails in `revoke_absent` | before the record write | `AccessEngineUnavailable`, record unchanged | 503 |
| Record's version check fails after `revoke_absent` | `set_grants` | `Conflict`; fewer roles until the next `rebuild` | 409 |
| OpenFGA fails in `rebuild`, or the record keeps changing (3 tries) | after the record write | `AccessEngineUnavailable`, grant stored, additions not yet effective | 503; `resync_roles()` or a retry repairs |
| An aggregate IRI too long for an OpenFGA id | `rebuild` | `AccessEngineUnavailable` naming no IRI | 503; that grant stays ineffective |
| `ListObjects` at the server's maximum | `OpenFgaRoleSource.grants` | nothing; `rp.access.truncated` logged | fewer roles |
| Internal check reads through the façade and misses a hidden value | 0.2 inventory, 1.3 | - | a test of 1.3 fails |
| An existing access test changes its answer | the unchanged suite (`make check-all`) | - | stage blocked; the cause fixed, never the assertion |

## Risks / Trade-offs

Asked: what outside this work could change, who is hurt and how badly, what we do, what we accept
(R-0002; owner's answers in Q-R4).

- **RISK-1** B4's and B5's seams are not delivered, and B5 already split a stage (DD-1); a name used
  here may move. Likelihood high, impact a task re-pointed. Mitigation (owner): stage 1 starts only
  after B5's stage 2 is on `develop`; 0.2 re-reads `AccessPolicy`, `CallerGuard`, `ScopeGuard`,
  `CommitChange`, `GuardedCatalogue`, `Session.get_graph`, `AggregateReads` and folds any drift into
  D-3 to D-6 before briefing.
- **RISK-2** An internal read misses a hidden value after the filter (a validator, a write rule, a
  label). Likelihood medium, impact a wrong refusal or a lost check. Mitigation: D-4's rule
  (internal reads through `AggregateReads`), the 0.2 inventory, and the whole suite unchanged with
  the slot policy off and a feature run with it on.
- **RISK-3** A path returns content that does not pass `visible` (a new read added later, a lookup
  label, a referrer). Likelihood medium, impact a hidden value revealed. Mitigation: the feature
  tests read b1 through every listed read path as a reader and assert no `published` value anywhere
  in the response; the review's security lens reads D-4's table against the code.
- **RISK-4** Filtering slows reads (owner: measure). Likelihood low (one dictionary lookup per typed
  subject; nothing when no rule). Mitigation: a timing check in 2.3 on the toy library, 200 books,
  GET and a full listing with and without the slot policy, recorded in `evidence/`; above +20 % the
  lead stops and asks.
- **RISK-5** Accepted (owner, DEC-12): the ETag changes when a hidden slot changes; a refusal reveals
  a protected slot's name.
- **RISK-6** OpenFGA limits: `ListObjects` truncates at the server's maximum (default 1000) or its
  deadline; an id has a maximum length. Likelihood low today (aggregate-level grants per caller are
  few; the store is per tenant). Impact: fewer roles (fails closed). Accepted with the log attribute
  and the 503 of D-7; the access page states the limits; spike 3.1 measures them.
- **RISK-7** Grants in the record and tuples in OpenFGA diverge (a failed write, concurrent
  writers, a manual edit of the store, a stale read). Likelihood medium, impact a role held or
  missing until repaired. Mitigation: revocations before the record, `rebuild` from the stored
  record with the version re-check, the strongest read consistency, `resync_roles()`. Residual: a
  concurrent writer's late addition stays until its own re-check (one request); accepted. The
  parity test proves the model and the sync, not a store edited by hand.
- **RISK-8** `openfga-sdk`'s async client, `BatchCheck`, its consistency option or a store's
  creation by name differs from what D-7 assumes (unverified). Likelihood medium, impact one task
  re-shaped. Mitigation: spike 3.1 before the stage-3 briefs, its result a delivery decision.
- **RISK-9** Tasks 1.1 and 3.3 edit generation inputs and stop every pytest session until
  `make generate` runs. Mitigation: their builders work in their own worktrees and run it there.
- **RISK-10** A consumer protects a slot that a write transformer sets, or that is required
  (creatable only by a modifier). Likelihood low, impact writes refused. Accepted: stated in the
  docs (D-8) and the anti-patterns; transformers cannot be checked per slot at install.

## Open Questions

None blocking. Carried as todos in [tasks.md](tasks.md#open-issues): triple level; roles that flow
through relationships in OpenFGA; per-property SPARQL (`gated-sparql-graphql`); a per-view version.

## Delivery decisions

Task 0.2 (lead, 2026-12-06) re-read B4's and B5's delivered names on `develop` at `29eeb09c3`
(after B5 stage 3, search stage 1, B6 stages 1-2 and the session parts, #907/#913). Where the
PLAN's names drifted, these decisions override D-3 to D-6; the lead's choices, overrulable.

- **DD-1 (D-3) The policy as delivered.** `AccessPolicy` is `access/services/policy.py`;
  `roles(caller, access, target_iri, *, relations)` already counts the token's system roles, but
  the agent ceiling is applied by `within_ceiling` / `_ceiling_allows`, not by `roles`: so
  `hidden_predicates` and `frozen_predicates` apply the ceiling themselves (read: any ceiling action
  implies read; modify: the ceiling holds `modify`). `readable_slots(caller, access, cls)` gains
  `*, target_iri=None`; its callers today are `catalogue_routes.py:88`, `lookup.py:91`, `:230` and
  `search.py:139` (new; its `SearchPlan.rows` come from it, so search neither matches nor answers a
  hidden slot once it is filled). No caller is edited.
- **DD-2 (D-4) Where the filter sits.** B4's `AggregateReads` is not a slot-blind layer below the
  façade: it is private to `Session`, and its `get_graph` runs `require_read`. So `visible` is
  applied in the **façade** (`persistence/services/session.py`): `get_graph`; `page`, `find` and
  `find_graphs` read through `GuardedCatalogue` (`aggregate_reads.py:130`, `:245`, `:253`) and are
  filtered there (DD-4), once. A new façade read, `Session.stored_graph(iri)`, returns
  `AggregateReads.get_graph`'s result unfiltered (the aggregate check kept): it is for the
  toolkit's own checks only (anti-pattern row: a surface never calls it). Reads inside a trusted
  block (`in_system_reach`: write guards, aggregate validators) are not filtered (B5 D-4's rule) and
  need no change.
- **DD-3 (D-4) Which internal reads move: all of them, in stage 1** (owner, 2026-12-06, on the
  HIGH impact of `Session.get_graph`: "Wait, re-point all in stage 1"). Task 1.3 re-points every
  internal `Session.get_graph` caller outside a trusted block to `stored_graph`:
  `collaboration/services/` `assignments.py:136`, `:237`, `transitions.py:123`,
  `discussion.py:248`, `reference_collections.py:324` (`_alike_nested_versions`);
  `api/services/aggregates.py:102`, `:182`, `:277`, `:308`, `:403`;
  `api/services/file_removal.py:49`; `persistence/services/mapper.py:628`
  (`UnitOfWork._stored_version_if_equal`). The `write_guards.py` callers (`_collected_or_stored`,
  `_decoded_stored`, `prepare_remove`) run inside `in_system_reach` and stay. So 1.3 is briefed
  only after B6 stage 3 (`api/`) and #862 (`mapper.py`) merge and the branch is rebased on them;
  the coordinator sets the order. No window where a replace drops a hidden value. No existing test
  or fixture has `slots` (D-9), so nothing changes for them.
- **DD-4 (D-4) The catalogue's results.** `GuardedCatalogue` (`scope_guard.py`) has `construct`,
  `page`, `lookup`, `search` and `walk`. It refuses a filter, `via` or sort predicate on a hidden
  slot in `_hiding` (D-4's family rule; the message names the slot by the rule's `slot_name`) and
  passes `construct`, `page` and `walk` results through `visible` (tenant roles, D-3), so members
  (`router.py:393`), summaries' item graphs, lookup and `kit.aggregates_with` need no `api/` edit.
  `lookup` and `search` answer IRIs only. `Session.matches` is an ASK run inside a trusted block
  (`reference_collections.py:519`): its run-time backstop is dropped; the write refusal (DD-5) and
  `find`'s refusal through the catalogue remain.
- **DD-5 (D-4) The membership-rule refusal** sits in `WriteGuards._check_collection`
  (`collaboration/services/write_guards.py:240`), where `rule_plan` already turns a bad rule into
  `InvalidBody`, not in `reference_collections.py`. It runs in a trusted block, so it asks the
  policy's protected predicates (every class with rules, any caller), not the caller's hidden ones.
- **DD-6 (D-4) Reads the table missed.** `Session.find_graphs` (`kit.aggregates_with`): filtered
  by the catalogue (DD-4). `Session.referrer_rows`: a row whose referencing predicate is hidden in the referrer's
  class is left out there (in `aggregate_reads.py`, before `referrer_naming.py` names it), so
  `persistence/services/referrers.py` is not edited. `root_values`, `root_texts`: in
  `aggregate_reads.py`. `assignees` (an access input), `loaded_graph(s)` (loaded files, no slot
  values) and the operator's `dump_tenant` (system reach): none.
- **DD-7 (tasks) 1.3 and 1.4 run one after the other.** Both edit `scope_guard.py` and
  `access/services/guard.py`; 1.4 runs after 1.3's commit. 1.3 edits `api/` and `mapper.py` only
  to re-point reads (DD-3); neither edits `sparql_catalogue.py`, `listing.py`, `referrers.py` or
  `lookup_query.py`.
- **DD-8 (D-5, D-6) For stage 2.** B4's `planned_version` does not exist: the version check is
  `Transaction.replace_graph`'s `if_version` against `AggregateReads.stored` (`transaction.py:158`)
  and `Ledger.read_at`. `CommitChange` is generated (`rp_persistence_services.yaml`, a generation
  input): adding `triples` is a schema edit, so 2.2 works in its own worktree and runs
  `make generate`. `ChangeKind.CASCADED` gets no slot check, as `REMOVED`. The `stored(root)` reader
  is wired like `assignees` (`api/entrypoints/caller_sessions.py:30-43`), an `api/` edit in stage 2.
- **DD-10 (D-2) Where the rules meet the schema.** `AccessPolicy.from_document` keeps the decoded
  `SlotRule`s; the kit has the schema view only in `api/entrypoints/kit_wiring.py`, where it
  already chains `.with_iris(iris)` on the policy. So 1.2 adds `AccessPolicy.with_slot_rules(view)`
  (resolves with `SlotRules.of`, refuses at that call, returns a new policy as `with_iris` does),
  unit-tested; the one-line call in `kit_wiring.py` lands with 1.3, which already edits `api/`
  after B6 stage 3. Until then a policy built by the kit has no slot rules (`SlotRules.any` false).
- **DD-11 (tasks) 1.3 in two parts, one PR.** To use the wait for B6 stage 3 and #862: **1.3a**
  (now) adds `visible` and `refuses_predicate` to the port and `CallerGuard`, the façade's filtered
  `get_graph`, `stored_graph`, and re-points the collaboration callers; **1.4** follows 1.3a;
  **1.3b** (after the coordinator's notice) re-points the `api/` and `mapper.py` callers and adds
  the `kit_wiring.py` call (DD-10). The stage's PR holds all three, so `develop` never has the
  filter without every internal read re-pointed (DD-3 holds). **1.3b's order** (owner, relayed by
  the coordinator, 2026-12-06, revised the same day): #862 is one PR, opened after B6 stage 3
  merges; it moves `UnitOfWork`, with `_stored_version_if_equal`, to
  `persistence/services/unit_of_work.py` and splits `listing.py`. 1.3b is briefed once B6 stage 3
  and then #862 are on `develop`, after a rebase, and edits `_stored_version_if_equal` in
  `unit_of_work.py`, not `mapper.py`.
- **DD-12 (D-4) Reads count no relation roles.** `CallerGuard.visible` is synchronous and asks
  `hidden_predicates` without `relations`: a caller whose slot role comes only from a relation
  (an assignee role) sees that slot hidden on reads. Conservative (it hides more); the commit check
  (D-6) still counts relations. Revisit if a consumer protects a slot for an assignee role.
- **DD-13 (1.3a) The policy exposes its rules to the guard.** `AccessPolicy.has_slot_rules` and
  `protected_predicates(class_iri)` are added so `CallerGuard` reads the resolved rules without
  reaching into `SlotRules`.
- **DD-9 (stage 1) Tester.** The PLAN has no `## Invariants`; stage 1 is a security boundary
  (RISK-3), so the lead asks for the adversarial tester once, right after task 1.3's commit
  (riskiest: 1.3, the read filter every surface relies on).
- **DD-14 (stage 1, step 4) Findings fixed.** Each is fixed in the one fix pass:
  - ORPHAN-LEAK (tester): `visible` drops what a hidden value reaches, even off the root's path.
  - F-1 (security W1): `collections_of` skips a collection whose rule tests a slot the caller
    may not read (`refused_slot`, per caller). DD-4's "no backstop on `matches`" did not cover
    this route, which never calls `find`.
  - F-2 (the `_keep_pointer` todo): `Transaction._keep_pointer` reads the new unfiltered
    `AggregateReads.stored_root_values`. Security W2 did not hold: `CommitRefusals` already reads
    with `guard=None`. A regression test now pins it. Surface reads stay filtered.
  - F-3 (L2+L3 W2): a policy that declares slots but was never resolved fails closed.
  - F-4 (L2+L3 W1): a kit test proves a bad slot rule stops start-up.
  - Checker: `reference_collections._collection` was a second internal `get_graph` caller DD-3
    missed. It is split by use. `delete_cascade` reads the new `_stored_collection` (a cascade
    must reach every member). `members` and nesting keep the caller's view, so a hidden
    `has_part` names no member: a stored read there would leak the slot's values.
  - Full gates: `SlotAccess` (a hand-written dataclass the model guard refuses) is replaced by
    the generated `SlotRule`. `guard.py`, `policy.py` and `aggregate_reads.py` are split by
    concern into `hidden_statements.py`, `slot_policy.py`, `agent_ceilings.py` and
    `key_reads.py`; the public API is unchanged.
- **DD-15 (stage 1) Under the floor.** Each item is recorded, not fixed:
  - L2+L3 W3: the port has overlapping methods; `refuses_predicate` is `refused_slot(...) is not
    None`. Fold it in stage 2.
  - Security W3: `Session.graphs_with` returns unfiltered graphs. Its callers' classes (Prefix,
    comments) carry no slot rules today. The docstring now says it is never a surface source, and
    D-4's row is corrected.
  - Security N1, N3: stale docstrings, fixed with F-5.
  - Security N2: a hidden part's IRI in a PUT body gets no 422, an existence oracle for IRIs, not
    values. It is stage 2's (`completed`).
  - Security N4: `collections_of` and delete's `InUse` are now tested; `graphs_with` with slot
    rules is not.
  - L2+L3 notes:
    - Lookup, referrer and member rows carry no `published` by construction (a comment in the
      feature file).
    - TC-1.4-6 and -9 are proven at the unit level.
    - `refused_slot(None)` recomputes roles per predicate (RISK-4 cost); memoise if measured.
    - `SlotRules` holds an optional view.
    - A redundant check in `_behind`.
  - 1.5: the spec's positive control is a cataloguer; the tests use the librarian, who holds the
    same reader role on `published`. Summaries prove no leak by refusing `fields=published`.
  - The tester left two cases unprobed: an untyped subject is not filtered (slot rules bind
    classes), and a `Dataset` input.

Stage 2, Prepare (lead, 2026-12-07, on `develop` at `22de20d9a`); the lead's choices, overrulable.

- **DD-16 (D-5) Where `completed` sits.** `Session.completed(iri, body)` keeps the step order and
  the stored read only; the graph work of steps 3 to 5 is a pure module beside
  `hidden_statements.py`, reached through a `ScopeGuard` method that `CallerGuard` implements, as
  `visible` is. `session.py`'s ceiling is raised by the lines `completed` adds, with that reason;
  splitting `Session` stays the follow-up in tasks.md. `guard.py` stays under 300 lines.
- **DD-17 (D-5) Step 1 reuses the commit's aggregate decision.** `completed` asks
  `require_read(iri)` (an outsider gets `NotFound`), reads the stored graph, then
  `require_commit` with one `CommitChange` without `triples` (`REPLACED`, or `CREATED` when
  nothing is stored). So a relation role counts as it does at the commit (B5 D-5), and the 404
  still comes before any 403.
- **DD-18 (D-5) `completed` runs after the write transformers.** They work on the JSON body before
  it is parsed; `completed` works on the parsed graph. Running it first would parse twice. A
  protected slot a transformer sets is refused at step 4 rather than at the commit: the same
  anti-pattern (RISK-10), the same 403.
- **DD-19 (DD-15 Security N2) A hidden part's IRI in a body.** A body subject that is stored but
  outside the caller's view (`visible`) is refused with the same `InvalidBody` a part the
  aggregate does not store gets, so both answer 422 alike: no existence oracle. TC-2.1-9.
- **DD-20 (DD-15) The `refuses_predicate` fold waits.** Its tests are in `tests/unit/access/`,
  whose assertions the stage rule keeps unchanged; the fold is a todo in tasks.md.
- **DD-21 (D-6, DD-8) Where the commit's slot check sits.** The comparison of stored and new
  triples per frozen predicate is a pure module in `access/services/`; `require_commit` calls it
  only for a `CREATED` or `REPLACED` change whose `triples` is set and holds a class with rules.
  `CommitChange.triples` follows the schema's existing `range: Any` slot. The kit wires
  `stored(root)` beside `assignees` in `caller_sessions.py`.
- **DD-22 (stage 2) Tester.** Stage 2 is the write half of a security boundary; the tester runs
  once, at Challenge, on the stage's diff (riskiest: 2.1, `completed`).
- **DD-23 (stage 2) No Serena for the builders.** 2.1 and 2.2 run in two worktrees at once and the
  session's Serena points at one project, so builders read and edit with Read and Edit on absolute
  worktree paths (`develop/agents.adoc#serena-worktree`).
- **DD-24 (2.1, 2.2) The application guard, as built.** An application guard holds no roles: on a
  replace, `completed` follows `visible` and treats every protected slot as hidden (a body that
  states one is refused, the stored values are kept); the commit's slot check skips it, as there
  are no roles to freeze against. No application class carries a slot rule today. Open to the
  owner: apply the commit check to the application guard too (every protected slot frozen).
- **DD-25 (2.1 ∥ 2.2) `guard.py` split by concern.** Merged, the two tasks put `guard.py` at 318
  lines. Its slot questions (`visible`, `visible_in_listing`, `refused_slot`, `refuses_predicate`,
  `protects`, `completed`, `has_slot_rules`, the commit's slot check) move to a mixin module that
  `CallerGuard` inherits, as `SlotQuestions` is for `AccessPolicy`; the public API is unchanged.
- **DD-27 (stage 2) Review before the full gates.** The stage's full gates wait for the
  coordinator's turn and the rebase (P-0050). The review set (L2+L3, the security lens) and the
  tester run on the branch while it waits, and the fix pass lands before the one `make check-all`
  after the rebase, which then serves as the gate after the fix pass too (T3). Reviewers do not
  flag the gate report's absence; the PR body carries it.
- **DD-28 (stage 2, step 4) Findings fixed.** One fix pass:
  - F-6 (security W1, raised to Critical: a write makes hidden content readable): a body object
    that names a stored part outside the caller's view, not reached from the root in that view, is
    refused with the same `InvalidBody` as a part the aggregate does not store. Otherwise an open
    slot pointed at a hidden part's IRI re-attaches it, and every later read shows it.
  - F-7 (L2+L3 C1): TC-2.2-4 and -7 gave the editor role the root IRI, not its graph IRI, so the
    aggregate check refused first and the slot check was never reached. The role targets
    `graph_of(B1)`, and a row where that editor changes only an open slot passes.
  - F-8 (L2+L3 W3, raised: TC-2.2-6's "zero queries" was unmet for a relation-role caller): the
    commit's slot check asks whether a class has rules before it reads the assignees.
  - F-9 (L2+L3 W2, raised: the spec's "the stored book is unchanged" was untested): the write
    feature compares the stored graph before and after as graphs.
  - The spec's first write scenario and the worked example named a cataloguer, who reads
    `published`. The requirement keeps only values the caller may not *read*, and refuses a body
    that removes a slot the caller may not *modify*, so a cataloguer's body without `published` is
    refused, as the code does. The scenario's actor is now a caller who may modify the book but not
    read `published` (the lead, wording only; the requirement is unchanged).
- **DD-29 (stage 2) Under the floor.** Each is recorded, not fixed:
  - Tester UNTYPED-CREATE and UNTYPED-BODY-PART: an untyped subject is not judged by `completed` or
    the commit check, the limit accepted in stage 1 (slot rules bind classes). A retyped stored part
    is still caught at the commit, which types each subject over stored and new (security lens N6,
    by reading; the tester's probes of it were dropped in the sort as outside the matrix). The parser types
    every part it reads; only a handler can write an untyped one. Todo in tasks.md.
  - Tester STALE-FORBIDDEN: with a stale version and a frozen value changed meanwhile, the commit's
    slot check answers 403 before the store's version check answers 409. The Error matrix row
    names 409. It needs a concurrent change by a modifier; a todo in tasks.md.
  - Security N1: a frozen slot freezes its link, not the content of a part it holds, when the part's
    class has no rule. To state in the how-to with stage 3's docs.
  - Security N2 and N3: a refusal for a dropped part holding a hidden value, and "the body does not
    conform" under a shape that couples a visible and a hidden value, each tell one bit; within
    DEC-12 (RISK-5).
  - Security N4: the application guard (DD-24), open to the owner.
  - Security N5: a `CREATED` or `REPLACED` change without `triples` is not checked; today
    `commit_request.py` always sets them.
  - L2+L3 W4: the `GuardSlots` mixin declares hooks that raise `NotImplementedError`; composition
    or an ABC when a second guard appears.
  - L2+L3 N1: the completion tests' module-wide spec marker credits refusal tests to the "keeps it"
    scenario. N2: `aggregates.py` imports `not_a_part_message` from `access`; the message could sit
    beside `InvalidBody`.
  - Close (full gates): a scenario marker cannot sit on one `pytest.param` row, so the stage 1
    scenario "a rule on a unique-key slot" marks the whole of `test_a_rule_that_cannot_hold_is_refused`
    (its four rows). `test_session_face.py`'s member count moved from 37 to 38 with `completed`, a
    deliberate public member (D-5), not an access assertion.
- **DD-30 (stage 2, checker) The how-to's step 4 fixed** (owner, 2026-12-08: "Fix now"). It told
  a new surface to validate the completed body and pass the `InvalidBody` on, whose SHACL detail
  can quote a hidden value; only the kit's own replace strips it. The step now says to answer a
  generic message after `completed` added statements. Docs only.
- **DD-26 (2.1) A guard port question.** `ScopeGuard.has_slot_rules` was added so `completed`
  costs nothing under a policy without slot rules.
