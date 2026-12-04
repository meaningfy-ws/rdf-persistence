# P5 Target: a data-centric middleware for vibe-coded applications

> Pass question: what must a middleware offer so that a semi-skilled person can vibe-code a React
> app on it? Written by the lead (stage C). Inputs: the catalogue (`requirements-catalogue.md`), P1
> (`p1-code-library.md`, `p1-code-api-generator.md`), P4 (`p4-landscape.md`), the docs inventory.
> Concept level only (Rabbit-holes): no API design, no slots to the letter.

## Summary

The toolkit already has most of the **storage core** a data-centric app needs: aggregates in
transactions with version tokens, tenants, role grants and prohibitions applied before paging,
Web Annotation comments and threads, workflows with guarded transitions, assignments, a PROV
activity per commit published to an SSE feed, files in a bucket, migrations at start-up, and
OpenTelemetry traces. The target model confirms it mechanically: ten of its 52 concepts are classes
the toolkit's own metamodel already defines (`prov:Agent`, `prov:Activity`, `oa:Annotation`, the
ODRL rule classes as `odrl:Set`, `rp:Workflow`, `rp:Transition`, `rp:Assignment`), and the
converter reused them by IRI rather than generating them.

What breaks the vibe-coding scenario is everything **between that core and a React app**:

1. **Only REST exists**, and half the library's collaboration has no route (comments, assignments,
   file upload and download). There is no MCP, no gated SPARQL, no GraphQL (F-P5-001, F-P5-002).
2. **The client side stops at TypeScript types**: no generated client with calls, no form or view
   schema, so the React developer hand-writes the very layer MWBv2 spends ~44k lines on (F-P5-003,
   F-P5-004).
3. **The policy is enforced at the REST gate, not at the core**: `Session` checks nothing, and the
   safe defaults live only in the API kit, so every new surface must re-implement enforcement
   (F-P5-005, building on F-P1A-002/003).
4. **LLM exposure is absent**: no MCP tools acting as the caller, no tool groups, no work handle
   across calls (F-P5-002, F-P5-006).
5. **Gaps with a W3C answer**: no anchor inside a document for a comment (Web Annotation
   selectors), no full-text or vector search, tenant creation open to any token (F-P5-007 to
   F-P5-009).

Seven stories of eight break at least once; S6 (audit) comes closest to working today.

## Target concepts (task 4.1)

The concepts are the single source in [`model/target_concepts.yaml`](model/target_concepts.yaml);
the lead writes them into [`model/target.qea`](model/target.qea) (EA-first), reads them back with
`rp-uml2linkml` into [`model/target.yaml`](model/target.yaml) and its modules, and draws
[`model/target.md`](model/target.md) with the generator's Mermaid step (LinkML-first): both
modelling paths of DEC-18 exercised on one model (D-9). **Today** says what the toolkit has at the
pin: `covered`, `partial`, `missing`.

| Package | Concept | W3C term reused | D-8 areas | Today |
|---|---|---|---|---|
| modelling | DomainModel, ModelModule | LinkML | 1 | covered (LinkML-first; EA-first one way, F-P1B-013) |
| modelling | ModelVersion, Migration | - | 1, 16 | covered (migration chain, start-up runner, P1A §16) |
| modelling | ModelDiagram | - | 1 | partial (EA in, Mermaid out; no write-back, no drift check) |
| modelling | GeneratedArtefact | - | 1, 15 | covered (classes, shapes, context, OpenAPI components, TS types) |
| resources | ldp:RDFSource, Aggregate, Part | LDP | 2 | covered |
| resources | Revision | prov:Entity | 3, 10 | covered (version token, record ETag) |
| resources | UnitOfWork | - | 3 | covered (`Session`/`Transaction`, `rp-transactions` route) |
| resources | WorkHandle | - | 3, 14 | missing |
| resources | sh:NodeShape, sh:ValidationReport | SHACL | 4 | partial (only in `api`, F-P1A-008) |
| resources | View | JSON-LD framing | 2, 13 | partial (listings, summaries; no named, framed view) |
| resources | ldp:NonRDFSource | LDP | 11 | partial (port and `StoredFile`; no upload/download route) |
| resources | SearchIndex | - | 12 | missing (contains lookup only, F-P1A-019) |
| access | prov:Agent, User | PROV-O | 5 | covered (toolkit `Principal`, JWT) |
| access | ServiceAgent (acts for a user) | - | 5, 14 | missing |
| access | Tenant, org:Membership, org:Role | ORG | 5 | covered (tenants, YAML roles, grants) |
| access | odrl:Set, Rule, Permission, Prohibition | ODRL | 6 | covered (toolkit classes; prohibition wins) |
| access | odrl:Constraint (row or property condition) | ODRL | 6 | partial (per tenant or aggregate; property level a stub, F-P1A-004) |
| access | EnforcementPoint | - | 6, 13 | partial (REST gate only; core checks none, F-P1A-003) |
| collaboration | oa:Annotation | Web Annotation | 7 | partial (library yes, no route, F-P1B-006) |
| collaboration | oa:Selector | Web Annotation | 7 | missing |
| collaboration | rp:Workflow, State, rp:Transition | - | 8 | covered (YAML workflows, move route) |
| collaboration | rp:Assignment | - | 8 | partial (library yes, no route) |
| observability | prov:Activity, prov:Entity, ChangeEvent | PROV-O | 9, 10 | covered (activity per commit, outbox, relay) |
| observability | Subscription | - | 9 | covered (SSE per tenant, cut to what the follower may read) |
| observability | Trace | - | 10, 16 | covered (OpenTelemetry spans) |
| surfaces | ApiSurface, RestSurface, Operation | OpenAPI | 13 | covered (REST, RFC 9457, OpenAPI) |
| surfaces | McpSurface, McpTool, ToolGroup | MCP | 13, 14 | missing |
| surfaces | SparqlSurface | SPARQL Protocol | 13 | missing |
| surfaces | GraphQLSurface | - | 13 | missing (in-flight `graphql-read-api`, DEC-7) |
| surfaces | ClientPackage | - | 15 | partial (types only, F-P1B-020) |
| surfaces | UiSchema | SHACL UI (WD) | 15 | missing |
| surfaces | Deployment | - | 16 | partial (settings from env, start-up; no packaged deploy) |
| surfaces | DocPage | - | 17 | partial (no quadrant or checked date, F-DOC-008) |

Every D-8 area has at least one concept (Done of 4.1).

### The model's read-back (D-9)

- `rp-uml2linkml --check` on `model/target.qea` exits 1 on three lines, kept on purpose by the lead
  (`drawn-toolkit-parent` is a failing kind, `howto/uml-to-linkml.adoc:369-372`; V3):
  `drawn-toolkit-parent` for `User`, `ServiceAgent` (→ toolkit `Principal`) and `ChangeEvent`
  (→ toolkit `Activity`). They say the toolkit already maps `prov:Agent` and `prov:Activity` to its
  own mixins; the target keeps the drawn generalisation, as a concept model should.
- The first write met four `class_iri` conflicts: the target's own `Workflow`, `Transition`,
  `Assignment` and `odrl:Policy` collided with toolkit classes (`odrl:Set` is the toolkit's
  `Policy`). They were renamed to the toolkit's IRIs: the target reuses them.
- The LinkML holds exactly the intended elements: 42 classes generated + 10 reused toolkit classes
  = the 52 concepts; 36 slots = the 51 associations less the 15 that start at a reused toolkit class.
  **Gap (F-P5-010):** a consumer model cannot add slots to a toolkit class, so the target's links
  from `oa:Annotation` (to a selector), `rp:Workflow` (to states) and the ODRL rules (to
  constraints) cannot be drawn in a consumer model today.
- Rows were written by `temp/qea/write_target.py`, each a copy of an EA-written row of MWBv2's model
  at `088c5ca7` (package, package twin, class, association, generalisation, diagram, diagram
  object), one diagram per package. The EA check by the owner is task 4.4.

## User-story walk-throughs (task 4.5)

Each step: the target concept, today's toolkit (`covered`, `partial`, `missing`), the finding.

### S1 Developer: one model gives a working API, React types and a UI schema

| Step | Target | Today | Finding |
|---|---|---|---|
| Write the model (EA or LinkML) | DomainModel, ModelDiagram | covered; EA one way | F-P1B-013 |
| Generate classes, shapes, context, OpenAPI | GeneratedArtefact | covered | - |
| Serve it with no server code | RestSurface | partial: `install_service` serves CRUD, but safe defaults need the kit, and the tutorial pins `v0.7.0` | F-P1A-002, F-DOC-003 |
| Get a typed client for React | ClientPackage | partial: types, no calls | F-P5-003 |
| Get forms and views | UiSchema | missing | F-P5-004 |

### S2 Author: submits a document with an attached file in their organisation's space

| Step | Target | Today | Finding |
|---|---|---|---|
| Sign in, land in the tenant | User, Tenant, org:Membership | covered | - |
| Upload the file | ldp:NonRDFSource | missing route (port exists) | F-P5-001 |
| Create the document aggregate pointing at the file, in one unit of work | Aggregate, UnitOfWork | covered (`rp-transactions`) | - |
| Validate against the shape, see why if refused | sh:ValidationReport | covered at REST (pyshacl in `api`) | F-P1A-008 |

### S3 Reviewer: comments on a paragraph, replies in a thread

| Step | Target | Today | Finding |
|---|---|---|---|
| Post a comment on the document | oa:Annotation | partial: `Collaboration.comment` has no route | F-P5-001 |
| Anchor it to paragraph 2 | oa:Selector | missing | F-P5-007 |
| Reply in the thread, see only what my roles allow | oa:Annotation repliesTo | partial: `thread` filters by audience, no route | F-P5-001 |

### S4 Reviewer: approves or rejects, only while open and only if assigned

| Step | Target | Today | Finding |
|---|---|---|---|
| Be assigned as reviewer | rp:Assignment | partial: no route | F-P5-001 |
| Move to approved or rejected | rp:Transition, State | covered: move route, edge roles | - |
| "Only if assigned" as a rule | odrl:Constraint | partial: edge roles, no "assignee of this aggregate" condition | F-P5-011 |
| Route gate weaker than the operation | EnforcementPoint | partial: route asks `read`, library checks the edge | F-P1B-011 |

### S5 Author: sees status change live, searches by text

| Step | Target | Today | Finding |
|---|---|---|---|
| Follow changes live, cut to what I may read | Subscription, ChangeEvent | covered: SSE with resume | - |
| What a delete event discloses | Subscription | unverified at the pin; P4 shows platforms leak here | F-P4-005 |
| Search documents by words in their text | SearchIndex | missing: contains lookup on labels | F-P5-008 |

### S6 Admin: sees who did what and when, and exports it

| Step | Target | Today | Finding |
|---|---|---|---|
| Read the history of a document | prov:Activity, Revision | partial: move history and event stream; no general provenance read | F-P5-012 |
| Query the audit across documents | SparqlSurface | missing | F-P5-002 |
| Export | Deployment | partial: tenant dump exists, no route | F-P5-001 |

### S7 Reviewer: asks an assistant "what is pending for me?"

| Step | Target | Today | Finding |
|---|---|---|---|
| The assistant connects as me | McpSurface, ServiceAgent | missing | F-P5-002, F-P5-006 |
| It calls a tool that lists my assigned, open reviews | McpTool, View | missing (no MCP; no assignment route) | F-P5-002 |
| It sees only what I may see | EnforcementPoint | partial: enforcement is in the REST gate, not reusable by a new surface | F-P5-005 |

### S8 Developer: adds a field without breaking stored data or the running app

| Step | Target | Today | Finding |
|---|---|---|---|
| Change the model, regenerate | ModelVersion, GeneratedArtefact | covered | - |
| Migrate stored data at start-up, tenant by tenant | Migration | covered; a failing tenant set aside | - |
| The React app picks up the new field | ClientPackage, UiSchema | partial: types regenerate; forms are hand-written | F-P5-004 |

### Through the API surfaces in DEC-13's order

| Surface | What the stories need | Today | Break |
|---|---|---|---|
| REST | all CRUD, files, comments, assignments, moves, events | most CRUD, moves, SSE | comments, assignments, files, dump have no route (F-P5-001) |
| MCP | S7 | none | F-P5-002 |
| Gated SPARQL | S6 audit queries | none; no W3C standard gates it, own enforcement needed (F-P4-013) | F-P5-002 |
| GraphQL | none of the eight strictly; read convenience | none; in-flight change | F-P5-002 |

## Findings

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-P5-001 | Half the library's collaboration has no REST route: comments, threads, assignments, file upload and download, tenant dump and restore, so S2, S3, S4 and S6 break at the REST surface | `p1-code-api-generator.md` endpoint map and "Library capabilities no route reaches" (`collaboration.py:197-290`, `kit.py:614-1001`); F-P1B-006 | critical | Generate routes for every library capability the model declares (comments, assignments, files), under the same gate | low: MWBv2 has its own file and review routes (`mwb2/entrypoints/files.py`, `review.py`), which it could drop | open |
| F-P5-002 | Only REST exists: no MCP, gated SPARQL or GraphQL surface, so S6's cross-document audit and S7's assistant cannot be built | `router.py:1134-1171` adds none (P1B §13); P4 F-P4-001, F-P4-013 | critical | Add the surfaces in DEC-13's order, each through one shared enforcement point (F-P5-005) | none: additive | open |
| F-P5-003 | The generated client is types only: no HTTP calls, no React hooks, so a vibe-coder's agent writes the client by hand | `templates/typescript/module.ts.jinja:1-27` (P1B §15); F-P1B-020; P4 F-P4-006 | high | Generate a typed TypeScript client (calls plus types) from the model and the OpenAPI document | medium: MWBv2's `frontend/src/services` (38 files, 5,652 lines, `temp/lead-p6-notes.md`) would be replaced | open |
| F-P5-004 | No form or view schema is generated, so every list, detail and form page is hand-written | P1B §15 (no UI artefact); MWBv2 `frontend/src/app` 270 files, 26,510 hand-written lines at `3adb83ce` (`temp/lead-p6-notes.md`); P4 F-P4-014 (SHACL 1.2 UI) | high | Generate a UI schema from the shapes and let a generic React layer render it; decided in P6 | high: MWBv2's pages would move to the generic layer over time | open |
| F-P5-005 | Enforcement lives in the REST gate, not at the core: `Session` and `UnitOfWork` check nothing and the safe defaults are wired only by the API kit, so each new surface must re-implement enforcement | F-P1A-002, F-P1A-003 (`P1A` §6); `auth.py:26-103` `Gate` (P1B §6) | critical | Move enforcement into one point below all surfaces (the policy compiled into a pre-paging filter and a pre-commit check), with safe defaults in the library | medium: MWBv2 consumer routes that call `kit.require*` keep working; direct `open_session` users change | open |
| F-P5-006 | No agent can act for a user with the user's rights at most: there is no service-agent or acting-for concept | P1A §5 (principals from JWT only); P4 F-P4-001, F-P4-003 | high | Add a service agent bound to the user it acts for, its rights the intersection | none: additive | open |
| F-P5-007 | A comment cannot be anchored to a part of a document: no Web Annotation selector | P1A §7 (`Collaboration.comment` targets an aggregate); P4 F-P4-008; target model gap F-P5-010 | medium | Support `oa:Selector` (text position and quote) on comments | none: additive | open |
| F-P5-008 | No full-text or vector search: lookup is `contains` over labels and marked slots | `lookup_query.py:72` (P1A §12); F-P1A-019; P4 F-P4-022 | medium | Add a search index port (text first, vector later) queried through views under the policy | none: additive | open |
| F-P5-009 | Any caller with a valid token can create a tenant (a database and a bucket); no requirement says who may | F-P1B-005 (high, owner 2026-12-03); F-P3-005 | high | Make tenant creation a policy rule, closed by default | low: MWBv2 sets its rule once | open |
| F-P5-010 | A consumer model cannot add links to a toolkit class (15 of the target's 51 associations start at one), so extending annotations, workflows or rules needs a toolkit change | `model/target.uml-report.txt` (`not-generated` lines); the slot count in "The model's read-back" | medium | Let a consumer extend a toolkit class by a declared mixin or slot set, or move such links into the toolkit | none | open |
| F-P5-011 | "Only the assignee of this aggregate" cannot be a rule: grants are per tenant or aggregate and edge roles per workflow, with no condition on the caller's relation to the resource | P1A §6 and §8 (`AccessRules`, `Transitions.transition`); target concept `odrl:Constraint` | medium | Add relation-based constraints (assignee, author, member of) to rules | low | open |
| F-P5-012 | No general provenance read: only move history and the live stream reach a client | P1B §10 ("No route reads provenance beyond the move history and the event stream") | medium | Serve the PROV activities of an aggregate as a view, and through gated SPARQL | none: additive | open |
