<!-- Parents: backlog EPIC B5 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 4, Q-27 answered (b)); enforcement-in-the-core DEC-1,
     DEC-10 and design § "What fine-grained-access must change"; capability rp-access;
     docs/modules/ROOT/pages/architecture/access-control.adoc (D-4, D-5). Seeds: inputs/seed.md,
     inputs/qa-2026-12-05.md. -->

# EPIC: Fine-grained access: property-level access on the one policy

> **Cut and archived 2026-12-19 by owner decision** ("apply the recommended cuts and order
> changes"). Stage 3 (OpenFGA as a role source) was never started and leaves this change: its
> requirement and its tasks are in the seed `openspec/changes/openfga-role-source/inputs/seed.md`,
> to be shaped when a consumer needs roles derived from relations. Delivered: stage 1, slot rules
> and filtered reads (#930), and stage 2, writes (#994). Below, every line about OpenFGA, "three
> stages", DEC-10, DEC-11 and the fourth step of the Solution outline describes the cut stage and
> was not built; What Changes, Capabilities and Impact are as delivered. Issues #752 and #742 are
> rows of `openspec/roadmap.yaml` now.

> **Status 2026-12-18 (portfolio review):** stages 1 and 2 are delivered (#930, #994), so the
> lines below that say it has not started are out of date. Stage 3 (OpenFGA as a role source) is
> parked in the deferred pool: no consumer asks for it. It resumes when a consumer needs roles
> derived from relations. Decided by the lead on the owner's delegation, 2026-12-18 ("take
> decisions yourself"). Issues #752 and #742 are assessed here (`tasks.md` § Open issues).

> **Re-shaped 2026-12-05** (a logged event, not a silent edit). The first shape (2026-11-06) put
> OpenFGA first and the property checks in the REST code (`router.py`, `listing.py`,
> `documents.py`). The toolkit critical review's B5 (`enforcement-in-the-core`) has since put one
> decision point, `AccessPolicy`, below every surface; its Q-27 (b) and DEC-10 ask this EPIC to land
> its checks there. The owner's answers of 2026-12-05 ([inputs/qa-2026-12-05.md](inputs/qa-2026-12-05.md))
> set the new scope: property level first, OpenFGA after it, triple level deferred.
>
> **Priority:** low (owner, 2026-11-30); backlog position last (`openspec/changes/README.md`). It
> starts after B5's stage 2 is on `develop` (RISK-1 of the PLAN).

**Golden-thread parents:** backlog **B5** of the toolkit critical review
(`archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, row 4, Q-27);
`enforcement-in-the-core` DEC-1 (one `AccessPolicy`), DEC-10 (this EPIC on that point) and DEC-6
(the policy file); capability `rp-access`; `architecture/access-control.adoc` (D-4, D-5, "How
OpenFGA and ODRL would fit together"); review findings F-P1A-004 and F-P3-004 (the slot seam that
always answers "every slot").

**Need served (D-12):** no consumer has asked yet (README row 14: "no consumer need yet"). It
fills the seam every surface already reads (`readable_slots`), so B8 (MCP), B9 (gated SPARQL,
GraphQL) and B13 (search) get per-property access without code of their own.

## Appetite

**LARGE**, three stages, one PR each. Several related capabilities on one point: slot rules in
the policy file, the read filter at the guard, the write check and merge at the commit, then a
second rule engine behind the policy. No stored data migrates.

## Why

A caller who may read an aggregate reads all of it: `AccessRules.readable_slots`
(`rdf_persistence/access/services/access.py:383`) answers "every slot" and nothing protects a
property (F-P1A-004, F-P3-004). Listings, lookup and summaries already ask that seam and refuse a
sort or field the caller may not read; GET, JSON-LD and Turtle, writes and the new surfaces do not.
B5 makes `AccessPolicy` the only place a decision is made and checks reads and commits in the
session; written there, a slot rule holds on every surface at once. Written in the REST code, as
first shaped, it would be written again for MCP, SPARQL and GraphQL.

OpenFGA stays in, by the owner's choice: an alternative engine for the same decisions, for a
deployment that already runs one or later needs access that flows through relationships (D-4's
"cheap opportunity"). Fed one way from the ODRL records, it must agree with the in-process engine
on every cell of the permission matrix.

## Solution outline

1. **Slot rules in the policy file** (DEC-6, DEC-7). B5's policy file gains `slots`: per class and
   slot, the roles that may read it and the roles that may modify it. A slot not listed is open.
   `AccessPolicy.readable_slots` and a new `writable_slots` answer from it, for the roles the caller
   holds on the aggregate (B5's role resolution, Prohibitions and the agent's ceiling included).
2. **Reads filtered at the guard** (DEC-8). A guarded session drops the triples of a slot the
   caller may not read from every aggregate graph it returns, nested parts included, so plain JSON,
   JSON-LD, Turtle, listings and lookups all see the same filtered graph. A listing filter, sort or
   field on such a slot is refused in the guarded catalogue; a referrer through such a slot is left
   out.
3. **Writes checked at the commit** (DEC-9). Before the guard's commit check, a replace by a caller
   carries the stored values of the slots it may not read into the new graph; the commit check then
   refuses any change (add, change, remove) to a slot the caller may not modify.
4. **OpenFGA behind the policy** (DEC-10, DEC-11). A role-source port inside `AccessPolicy`: the
   grants of the access record are one source, an OpenFGA adapter the other, its tuples fed from
   those records. A parity test runs the permission matrix with each source.

## Key decisions

- **DEC-1** ODRL in RDF stays the record of what is allowed; a grant is an `odrl:Permission` (D-4,
  D-5). OpenFGA is fed from that record and the policy file, one way, never the other way.
- **DEC-2** The access rules stay apart from the domain model: slot rules live in the policy file,
  not as annotations on LinkML slots (open-decisions.adoc; Q-R2 (a)).
- **DEC-3** Every new access construct is declared in LinkML (`rp_access.yaml`) and generated; data
  goes through generated models (D-13; PD-24; AGENTS principle 2).
- **DEC-4** The refusal order of `rp-access` stands: inactive tenant 404, Prohibition 403, nothing
  visible 404, permitted allowed, otherwise 403; 401, 403 and 404 carry no detail. A slot rule never
  turns a 404 into a 403: the aggregate decision runs first.
- **DEC-5** Three stages, each merged to `develop` with `make check-all` green; no stage leaves a
  surface less guarded.
- **DEC-6** (Q-27 (b); B5 DEC-1, DEC-10) Every slot decision is made by `AccessPolicy`
  (`readable_slots`, `writable_slots`) and enforced at B5's guard (the session's read point, the
  guarded catalogue, the commit check). No surface computes or filters slots itself; the existing
  callers of `readable_slots` keep calling it, on the policy. Rejected: REST-side checks (written
  once per surface); pausing until B5 ends (B5 already left the seam for this).
- **DEC-7** (Q-R2 (a)) A protected slot is declared in the policy file's `slots`: `class`, `slot`,
  `read` (roles), `modify` (roles). Open by default; a listed slot is readable only by its `read`
  roles and by its `modify` roles (modify implies read, as at aggregate level), modifiable only by
  its `modify` roles. Same for every tenant of a deployment. Rejected: per-tenant ODRL grants on
  slot IRIs (more data per request, mixed with grants); slot annotations (access in the domain).
- **DEC-8** (seed Q-2, Q-R1) Property level only; triple level stays deferred (a todo). A rule names
  a slot of a class and applies wherever a node of that class (or a subclass) sits in an aggregate,
  the root or a nested part.
- **DEC-9** (Q-R3 (a)) On a replace, the core keeps the stored values of the slots the caller may
  not read; a body that names such a slot is refused (403). The commit check refuses a change to a
  slot the caller may not modify. A create may not set a slot the caller may not modify. Rejected:
  refusing every replace of an aggregate holding a hidden value (the caller could never write it).
- **DEC-10** (Q-R1 (b); lead's choice for the split, overrulable) OpenFGA sits behind a port inside
  `AccessPolicy`, chosen by a setting; the in-process grants stay the default. It answers one
  question: **which grants the caller holds (roles or direct actions), at the tenant and on which
  aggregates**, fetched once
  when the caller's access is loaded. The policy still decides everything else in process: the
  actions a role permits, Prohibitions winning, the agent's ceiling, the `assignee` condition, slot
  rules. Why this split: B5's guard decides synchronously, on access loaded once per request; a
  remote call per read would break that and its cost bound (B5 RISK-4). It is also where OpenFGA
  adds value later (roles that flow through relationships). Rejected: every decision in OpenFGA
  (remote per read; Prohibitions only as `but not`); OpenFGA as a second decision point (B5
  DEC-1); relationship-based roles in this EPIC (seed Q-7: parity only).
- **DEC-11** (seed Q-6, lead's choice, revised 2026-12-05 after the PLAN's attack) One OpenFGA
  store per tenant, created with the tenant and deleted with it. Revocations are deleted before the
  access record is stored; after it, the tenant's tuples are rebuilt from the stored record, so
  concurrent writers converge and a failure leaves fewer roles, never more. Every writer of grants
  (`set_grants`, the creator's grant at tenant creation) syncs. Rejected: one store per deployment
  (tuples of one tenant cannot be listed apart, so a rebuild cannot diff them; a reused tenant IRI
  would inherit old tuples; truncation would be shared across tenants); compiling only at start-up
  (a grant change would wait for a restart).
- **DEC-12** (Q-R4, seed Q-5) Accepted, stated in the spec and the docs: the ETag is per aggregate,
  so a change to a hidden slot changes the version a reader sees; refusing a filter, sort or field
  on a protected slot reveals that the slot exists (the schema is public), never its value.

## Rabbit-holes

- **Triple level.** Naming statements needs RDF-star or reification, each a project of its own.
  Deferred (DEC-8).
- **Per-view versions.** A version per caller's view costs a hash per read; accepted leak instead
  (DEC-12).
- **Prohibitions in OpenFGA.** No direct counterpart (only `but not`). Avoided: Prohibitions stay in
  the access record, decided in process (DEC-10).
- **Relationship-based access in OpenFGA.** Tempting once OpenFGA runs; not here (seed Q-7).
- **SPARQL per property.** A dataset cannot drop a property; `gated-sparql-graphql` refuses while
  `readable_slots` restricts a class. Not changed here.
- **Order with B4 and B5.** Stage 1 needs B5's guard (B5 stage 2), which needs B4's seam; this EPIC
  never edits their code ahead of them.

## No-gos

- Changing D-5: grants and ODRL stay one model.
- A policy language other than the ODRL subset (Rego, Cedar).
- Access decided inside the triple store.
- A user interface for policies.
- Slot rules per tenant, or on a LinkML slot annotation.
- Triple-level rules; relationship-based rules in OpenFGA.
- A second decision point, or a slot check in a surface's code (REST, SSE, MCP, SPARQL).
- Any consumer term, model or code.

---

## What Changes

- `rdf_persistence/model/rp_access.yaml`: `SlotRule` (class, slot, read roles, modify roles);
  `PolicyDocument.slots` (B5's policy file).
- `rdf_persistence/access/services/policy_file.py` (B5): loads and checks `slots` against the schema.
- `rdf_persistence/access/services/policy.py` (B5): `readable_slots` filled, new `writable_slots`.
- `rdf_persistence/access/services/guard.py` (B5 `CallerGuard`): slot filter on reads, hidden-value
  merge and slot check on commits; `rdf_persistence/persistence/services/` (B4/B5 `ScopeGuard`
  port): the points the guard needs (the graph returned, the changed predicates per root).
- `rdf_persistence/api/`: no new slot logic; the three existing `readable_slots` callers are moved
  to the policy by B5 (its task 1.4) and keep their contract.
- Docs: `howto/access.adoc` (slot rules), `architecture/access-control.adoc` (property access
  moves from deferred to implemented; OpenFGA stays deferred).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-access`: protected slots hidden and checked on every surface; slot rules in the policy file;
  the accepted disclosures (ADDED; v1's and B5's requirements unchanged).

## Impact

- Every guarded read filters triples for a class with slot rules; a class without rules costs one
  dictionary lookup. Measured on the toy library (RISK-4).
- MWBv2: nothing changes until its policy file names a slot.
