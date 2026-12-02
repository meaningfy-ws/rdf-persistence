<!-- Parents: rdf-persistence #653 (inputs/seed.md). Consumer need (D-12): mapping-workbench-v2
     #187, the prefix-map change it names, and the false `unknown_prefix` findings of its v2-05
     acceptance (archive/2026-12-01-v2-05-target-and-fragments/evidence/acceptance.md); its
     v2-06-coverage-and-checks RISK-6 waits on it. Requirements: `rp-service-api` "Trusted code acts
     as a principal without a token", "A collaboration and a session name their tenant"; `rp-access`
     (tenant-scope actions); `rp-discussion` (toolkit-written aggregates, PD-11). Builds on:
     archive/2026-11-30-member-reads-for-jobs (DEC-1), cross-aggregate-unique-keys (KeyConflict).
     Seeds: inputs/seed.md. Questions: inputs/qa.md (Q-1 to Q-14). Code facts: inputs/code-facts.md. -->

# EPIC: tenant-prefix-registry

## Appetite

**MEDIUM.** One new capability: a toolkit module with one class, a service on the collaboration,
four routes, one problem type, a testkit helper and their docs. The session, the IRI policy, the
unique keys, the gate and the dump are reused as they are. Two stages, two PRs, one release.

## Why

A consumer lets people write compact IRIs in their own text and resolves them against prefixes the
tenant chooses. Today the only prefixes it has are those of the RDF files it loaded, which bind
other names or none, and a file cannot carry aliases (one prefix per namespace per graph). The
first consumer's acceptance found 9 of 20 sampled `invalid` findings to be false `unknown_prefix`
findings, and its coverage gate waits on a fix. Every consumer with this need would build the same
store, checks and routes; the toolkit has every piece but the class.

## Solution outline

- **A toolkit module `rp_prefixes`** holds `PrefixDeclaration` (a prefix, a namespace IRI). Each
  declaration is an aggregate of the tenant's database, written only by the toolkit, its IRI minted
  by the tenant's IRI policy. A consumer imports the module by one line; it draws nothing.
- **Rules on write**: the prefix is a non-empty Turtle `PN_PREFIX`; the namespace an absolute IRI
  ending in `#` or `/`; one declaration per prefix in a tenant (a tenant-scoped unique key, safe
  under concurrent writes); aliases are kept apart. A refusal names its field.
- **A service on the collaboration**, `collaboration.prefixes`: the mapping prefix → namespace in
  one call, the entries with their versions, and declare, replace, remove. A job acting as a member
  reaches it as it reaches members today.
- **Four routes** under the reserved prefix, `…/{t}/rp-prefixes` (list, create) and
  `…/rp-prefixes/{id}` (replace, delete with `If-Match`): readers list, `modify` holders write.
- **Typed for clients**: the request, the entry, the list and the problem in the served TypeScript.
- **A testkit helper** sets a tenant's prefixes on any session, the in-memory one included.

**Proved by** (Q-14): a declaration made through the routes is in the service mapping of its tenant
and of no other; each rule refuses with its field; aliases are both stored; a reader lists and is
refused a write; replace and delete need the current version; a job reads the mapping; a test sets
prefixes with no store. Design, error matrix and tests: [`design.md`](design.md); tasks:
[`tasks.md`](tasks.md); scenarios: [`features/prefix_registry.feature`](features/prefix_registry.feature).

## Key decisions

Each decision was proposed by the planner and **decided by the owner on 2026-12-01, as
recommended**, Q-15 and Q-16 included; the gate's 8.75 with its gaps folded in was accepted
without a third run. Options and evidence: [`inputs/qa.md`](inputs/qa.md) (the question named).

- **DEC-1** (Q-1) A toolkit module `rp_prefixes`, imported by the consumer, one `PrefixDeclaration`
  aggregate per declaration in the tenant database, `rp_writes: toolkit`, path `rp-prefixes`.
  *Rejected:* the access record (not in a tenant dump; one version for all); the consumer's tenant
  root (the consumer draws); one registry aggregate (one version for all); present without an
  import (the view and the generated artefacts disagree). Evidence: `Comment`, `rp_discussion.yaml`.
- **DEC-2** (Q-2) An opaque id minted by the IRI policy; the prefix is a value a replace may change.
  *Rejected:* the prefix as the id. Evidence: `iris.py:594-606`.
- **DEC-3** (Q-5) The rules are the module's slot patterns and a tenant-scoped unique key on the
  prefix. A rule of form refuses with `422 invalid-prefix-declaration`, a held prefix with `409
  prefix-taken`, both a `PrefixProblem` whose JSON key `field` (slot `problem_field`, aliased as
  `Problem`'s slots are) names `prefix_name` or `namespace_iri`; both keep their detail. A malformed
  body stays `400 invalid-body`.
  *Rejected:* the generic `400`/`409` with the field in text only.
- **DEC-4** (Q-3) Own routes under `rp-prefixes`, not the generic ones. The list is unpaged, sorted
  by prefix, each entry with its id and version. *Rejected:* the generic routes (their delete needs
  `delete`; their sub-routes mean nothing here).
- **DEC-5** (Q-4) Tenant `read` lists; tenant `modify` creates, replaces and deletes; no grant on one
  declaration is consulted; no consumer rule. *Rejected:* per-aggregate checks.
- **DEC-6** (Q-6) `collaboration.prefixes` is the one service path, access checked on each call; a
  job uses `kit.require_principal` then `kit.collaboration`. *Rejected:* a `Session` read.
- **DEC-7** (issue item 6) The request, entry, list and problem models are served technical models,
  so they are in `rp_service.ts`; since they import `rp_prefixes`, every consumer's toolkit
  TypeScript gets `rp_prefixes.ts` (Q-16).
- **DEC-8** (issue item 7) The testkit gains `declare_prefixes(session, mapping)`, writing through
  the same service core, on a fake or a real session. *Rejected:* a fake registry beside the real
  one (two behaviours).
- **DEC-9** (Q-7) The toolkit serves the mapping and never expands or compacts a CURIE for the
  consumer; merging with file declarations, and its precedence, stay with the consumer.
- **DEC-10** (Q-8) Without the module imported: no prefix routes; `collaboration.prefixes` raises
  `LookupError` naming the module. *Rejected:* an empty mapping.
- **DEC-11** (Q-10, Q-11) Two stages, one release; no wait on the sixth wave or `catalogue-port`;
  whichever merges first, the other rebases (design RISK-1, RISK-2).

## Rabbit-holes

- **`PN_PREFIX` has Unicode ranges.** One pattern, written once in the module, tested by a table of
  accepted and refused prefixes; no hand-rolled parser.
- **Making the list a listing.** Paging, filters and summaries are `catalogue-port`'s; the list here
  is one read of tens to hundreds of entries.
- **Precedence of prefixes.** Which source wins (tenant, file, default) is the consumer's question
  (DEC-9).
- **Module size.** `router.py`, `collaboration.py` and `kit.py` are over 300 lines; new code goes to
  new modules, each under 300, and the old modules grow by a few lines only.

## No-gos

- No expansion or compaction of CURIEs by the toolkit; no use of the declarations in served JSON-LD,
  Turtle, listing filters or the generated context.
- No discovery of prefixes (prefix.cc, loaded files); no change to how a loaded graph's own
  declarations are read.
- No per-declaration access; no consumer-written rule; no new action.
- No paging, filters or `GET` of one declaration; no bulk import or export route.
- No generic-route serving of the class; no change to the generic router's behaviour.
- No consumer terms in the toolkit, its tests or its docs.

---

## What Changes

- New domain module `rdf_persistence/model/rp_prefixes.yaml` (`PrefixDeclaration`), imported by
  `rp.yaml` and `rp_collaboration.yaml`; `make generate`.
- Technical models: `PrefixDeclarationBody`, `PrefixProblem`, two problem slugs
  (`rp_api_entrypoints.yaml`); `PrefixEntry`, `PrefixList` (`rp_collaboration_services.yaml`); both
  schemas import `rp_prefixes`.
- `collaboration/services/prefixes.py` (new): the service core and its access-checked face;
  `Collaboration.prefixes`.
- `api/entrypoints/prefix_routes.py` (new): the four routes and their OpenAPI entries; one call in
  `build_router`.
- `testkit/prefixes.py` (new): `declare_prefixes`.
- Docs: a how-to on the registry; the routes in `reference/http-api.adoc`.

## Capabilities

### New Capabilities

- `rp-prefix-registry`: a tenant's prefix declarations: storage, rules, access, the service read and
  the testkit helper.

### Modified Capabilities

- `rp-service-api`: the router serves a tenant's prefix declarations.

## Impact

One new toolkit module and its generated code, two technical schemas, three new modules, three
existing modules touched by a few lines (`router.py`, `collaboration.py`, `problems.py`), the toy
schema's imports and goldens, the public surface (new exports), two docs pages. No store, port,
migration or access-model change. Consumer: imports `rdf_persistence/model/rp_prefixes` in one of its
schemas, runs `make generate`, and merges `collaboration.prefixes.mapping()` into its resolution.
Every consumer, importer or not: the four served names `PrefixDeclarationBody`, `PrefixProblem`,
`PrefixEntry`, `PrefixList` become names its schemas may not declare (`typescript.py:250-264`; the
first consumer declares none), and its toolkit TypeScript gains `rp_prefixes.ts`, because served
schemas import the module (`typescript.py:337`). Owner questions Q-15, Q-16.

## As delivered

Reconciled with what was built (P-0004); decisions in `design.md` § Delivery decisions.

| Part | Delivered | PR |
|---|---|---|
| `rp_prefixes` module, `PrefixEntry`/`PrefixList`, exports | as planned; the three models exported with the module (DD-2) | #674 |
| Errors `InvalidPrefixDeclaration`, `PrefixTaken` | as planned | #674 |
| `PrefixDeclarations`, `PrefixRegistry`, `Collaboration.prefixes` | as planned; `entries()` reads IRIs, heads, then content, since `Session.find` refuses toolkit-written roots (DD-5); the registry is built per access (DD-7); ids resolved from the schema's annotations (F-6) | #674, #680 |
| `declare_prefixes` | as planned | #674 |
| Served models and kinds | as planned | #680 |
| Problems with `field` | as planned; the 422 detail names the value sent (F-4) | #680 |
| Four routes | as planned; `version_of` gives `If-Match` its current version (DD-12) | #680 |
| OpenAPI | as planned; shared 422 and 409 documented as `Problem` or `PrefixProblem` (DD-13) | #680 |
| Docs | the how-to (cold-read and revised), its question, four HTTP API rows, the `CHANGELOG.md` entry | #680 |

Differs from the shape: a body that does not parse answers **422** `invalid-body`, not 400, as
everywhere in the toolkit (DD-11; the `rp-service-api` delta corrected; for the owner to validate).
Nothing the shape promised is missing. Follow-up, not in scope: the structure debt the full review
left under the floor in `router.py` and `openapi.py` (the local `read_model` import, private helpers,
the module-imported test in three places), for `module-size-and-layers`.
