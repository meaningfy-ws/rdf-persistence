# P4 Landscape

Pass question: what do comparable libraries, application platforms and W3C standards cover that
we do not? Target: a data-centric middleware on which a semi-skilled person vibe-codes a React app,
with LLM exposure through REST, MCP, gated SPARQL and GraphQL, in that order, behind one access
policy (DEC-13). Scope: D-7. Areas: D-8. Author: M4, task 2.4. Date read for every web source:
2026-12-03. The toolkit itself has no row; the lead diffs this matrix against its catalogue.

## Summary

**What the landscape covers that the target needs.** The 12 surveyed RDF libraries cover
modelling, CRUD and queries, and a little validation and identity. Almost none covers the
application areas: discussions, workflow, files, search, LLM exposure and typed clients. The
exceptions are semantic.works (JSON:API, graph ACL proxy, deltas, mu-search) and LDkit (typed
TypeScript client). Those areas are covered by the application platforms (Supabase, Directus,
Hasura, PostgREST, TerminusDB, Community Solid Server) and by W3C standards (Web Annotation, PROV-O,
LDP, SHACL). So the target's real benchmark is the platforms, not the RDF libraries.

**Top gaps to look for in the toolkit** (the lead checks each one against the catalogue):

1. **MCP under the caller's own policy.** Supabase and Directus ship an MCP server that acts with
   the connecting user's permissions. They add a read-only mode, tool groups, delete protection and
   prompt-injection guidance. MCP 2026-07-28 makes a protected server an OAuth 2.1 resource server
   with audience-bound tokens (F-P4-001 to F-P4-003).
2. **One policy compiled into every surface, applied before pagination.** Hasura uses
   ModelPermissions filters with session variables, PostgREST uses role switching plus RLS, and
   Directus uses item filters with `$CURRENT_USER`. In each, the same rule guards REST, GraphQL,
   realtime and MCP (F-P4-004, F-P4-005).
3. **Typed client generated from the model.** Supabase has `gen types typescript` and
   `createClient<Database>`, Directus ships an SDK with advanced types, and LinkML 1.12 has a
   TypeScript generator. A vibe-coder's agent depends on these types (F-P4-006).
4. **App areas with a W3C standard ready to reuse:** Web Annotation for discussions, PROV-O for
   history, and LDP non-RDF sources with ETag/If-Match for files and conditional writes
   (F-P4-007 to F-P4-011).
5. **Docs for newcomers and for agents.** The benchmark docs start a newcomer on a runnable path
   in under an hour. FastAPI generates its reference from code, and Directus, Supabase and
   TerminusDB publish `llms.txt` or a docs MCP (F-P4-018 to F-P4-020).

**Unexpected.**

- No W3C standard gives row- or class-level access control. WAC 1.0 and ACP 0.9 are Solid
  Community Group drafts and work per document. ODRL 2.2 is a Recommendation but defines no
  evaluation algorithm. The SPARQL 1.2 Protocol (WD 2026-11-20) leaves authentication to the
  implementation. "Gated SPARQL" therefore needs our own enforcement point (F-P4-013, F-P4-015).
- SHACL 1.2 moved fast: Core is a WD dated 2026-11-26, and node expressions, rules, UI and
  profiling are now separate specs. SHACL 1.2 UI is a standard route to forms (F-P4-014).
- Hydra is a Community Group draft, "not a W3C Standard". OpenAPI, which LinkML 1.12 now generates,
  is the mature contract (F-P4-012).
- Supabase Realtime does not apply RLS to DELETE events and gives no delivery guarantee. Even a
  mature platform leaks or loses on change feeds. Hasura DDN still lists event triggers as WIP
  (F-P4-005, F-P4-017).
- MCP 2026-07-28 has no protocol-level session: state goes through explicit handles, and
  authorization must be checked on every call. A unit of work across tool calls has to be designed
  on purpose (F-P4-002).

**Limits.** Platform cells come from documentation pages, not code. The libraries come from the
2026-11 survey, which covered persistence, not the app areas. Where the survey is silent on an area
it says nothing, and the cell reads `no` with note **s** (out of the library's scope by its Layers
line); only LLM exposure was re-checked online. Release pages show day and month only; where a year
is written it is inferred and marked so. Cells marked **u** are unverified and cannot alone drive a
recommendation (RISK-3).

## Feature matrix

Columns follow D-8:
1 modelling ·
2 CRUD and queries ·
3 transactions and concurrency ·
4 validation ·
5 identity and tenancy ·
6 access control ·
7 discussions and annotations ·
8 workflow and state ·
9 events and change feeds ·
10 provenance and tracing ·
11 files ·
12 search ·
13 API surfaces ·
14 LLM exposure ·
15 client types and SDK ·
16 operations ·
17 developer experience and docs.

Reading the cells:

- A cell rests on the sources named in its row's Src column, unless it has its own note.
- **u** means unverified.
- **s** means the survey is silent on the area; the cell is inferred from the library's Layers
  line on its survey page.
- For a standard, `yes` means the standard specifies the area, `partial` means it touches it, and
  `n/a` means it is out of its scope.
- For a non-RDF platform, area 13 is graded over the platform's own query language standing in
  for SPARQL.

### RDF libraries (from the survey, not re-surveyed)

| Row | Src | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| semantic.works | L1 | partial | yes | no | no | partial | partial[^sw6] | no s | no s | partial[^sw9] | partial[^sw10] | partial[^sw11] | yes[^sw12] | partial[^sw13] | no[^llm] | partial | partial | partial |
| LDkit | L2 | partial | yes | no | no s | no | no | no s | no s | no | no | no s | no s | no | no[^llm] | yes[^ld15] | no s | partial |
| neomodel | L3 | partial | yes | yes | yes | partial | partial[^nm6] | no s | no s | partial | no s | no s | no s | no | no[^llm] | no | partial | partial |
| OldMan | L4 | partial | yes | no | yes | partial | partial | no s | no s | no | no s | no s | no s | partial[^om13] | no[^llm] | partial | no | no |
| Owlready2 | L5 | partial | yes | partial | partial[^ow4] | partial | no | no s | no s | partial | no s | no s | partial u[^ow12] | partial | no[^llm] | no | partial | partial |
| Prez | L6 | partial | partial[^pz2] | no | no | no | partial | no s | no s | no | no s | no s | partial[^pz12] | partial | no[^llm] | partial | partial | partial |
| pydantic-rdf | L7 | partial | partial | no | yes | partial | no | no s | no s | no s | no s | no s | no s | partial | no[^llm] | partial | no | partial |
| rdfmapper | L8 | partial | partial | no | partial | partial | no | no s | no s | no s | no s | no s | partial | no | no[^llm] | no | no | partial |
| rdfproxy | L9 | partial | partial | no | partial | no | no | no s | no s | no s | no s | no s | no | partial | no[^llm] | partial | partial | partial |
| sparqlmodel | L10 | partial | yes | no | partial | partial | no | no s | no s | no s | no s | no s | no s | partial | no[^llm] | no | no | partial |
| SuRF | L11 | no | yes | partial | no | partial | partial | no s | no s | no s | no s | no s | no s | partial | no[^llm] | no | no | no |
| triplemodel | L12 | partial | partial | no | partial | partial | no | no s | no s | no | no s | no s | no s | no | no[^llm] | no | partial | partial |

### Application platforms

| Row | Src | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Hasura DDN v3 | H1–H5 | partial[^ha1] | yes | partial u | partial u | partial[^ha5] | yes[^ha6] | no u | no u | partial[^ha9] | no u | no u | no u | partial[^ha13] | partial[^ha14] | partial u | yes[^ha16] | yes[^ha17] |
| PostgREST (stable) | R1–R3 | partial | yes[^pr2] | partial (V1: per-request only, no ETag/If-Match)[^pr3] | partial u | partial | yes[^pr6] | no u | no u | no u[^pr9] | no u | partial[^pr11] | partial u[^pr12] | partial[^pr13] | no | no | partial[^pr16] | yes[^pr17] |
| Supabase | S1–S6 | partial | yes | partial u | partial u | partial[^sb5] | yes[^sb6] | no u | no u | partial[^sb9] | no u | yes[^sb11] | partial[^sb12] | yes[^sb13] | yes[^sb14] | yes[^sb15] | partial u | yes |
| Directus 12.7.0 | D1–D6 | partial[^di1] | yes | partial u | yes[^di4] | partial | yes[^di6] | partial[^di7] | yes[^di8] | yes[^di9] | partial[^di10] | yes[^di11] | partial[^di12] | yes[^di13] | yes[^di14] | yes[^di15] | partial[^di16] | yes |
| TerminusDB 12.0.9 | T1–T3 | partial[^te1] | yes | yes[^te3] | yes | partial u | partial[^te6] | no u | partial[^te8] | partial[^te9] | yes[^te10] | no u | partial[^te12] | partial[^te13] | partial[^te14] | partial u | partial | partial |
| Community Solid Server 7.3.1 | C1–C2 | no | partial[^cs2] | partial[^cs3] | no | yes[^cs5] | yes[^cs6] | no u | no u | yes[^cs9] | no u | partial u[^cs11] | no | partial[^cs13] | no u | partial u | partial | partial[^cs17] |

Why Community Solid Server is the one Solid/LDP server: it is the modular reference implementation
of the Solid Protocol. It implements LDP, WAC and ACP, Solid-OIDC and Solid Notifications together,
and the survey already deep-dived it at commit `628cc42` (C1), so its row re-uses that work.

### Standards

| Row | Src | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SHACL 1.0 Rec + 1.2 WD + SHACL-AF | W1, W2 | yes | partial[^sh2] | n/a | yes | n/a | n/a | n/a | partial[^sh8] | n/a | n/a | n/a | n/a | n/a | n/a | partial[^sh15] | n/a | n/a |
| LDP 1.0 | W3 | n/a | yes | partial[^ldp3] | partial[^ldp4] | n/a | n/a | n/a | n/a | n/a | n/a | yes[^ldp11] | n/a | yes | n/a | n/a | n/a | n/a |
| SPARQL 1.1 Protocol, GSP (1.2 WD) | W4, W5 | n/a | yes | no[^sp3] | n/a | partial[^sp5] | no[^sp6] | n/a | n/a | n/a | n/a | n/a | n/a | yes | n/a | n/a | n/a | n/a |
| Hydra Core (CG draft) | W6 | n/a | partial[^hy2] | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | partial[^hy12] | yes | n/a | partial | n/a | partial |
| ODRL 2.2 | W7 | n/a | n/a | n/a | n/a | partial | partial[^od6] | n/a | partial[^od8] | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| WAC 1.0 (CG draft) | W8 | n/a | n/a | n/a | n/a | partial[^wac5] | yes[^wac6] | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| ACP 0.9 (ED) | W9 | n/a | n/a | n/a | n/a | partial[^acp5] | yes[^acp6] | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| PROV-O | W10 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | yes[^prov] | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| Web Annotation model + protocol | W11, W12 | n/a | partial | partial[^wa3] | n/a | n/a | n/a | yes[^wa7] | n/a | n/a | n/a | n/a | n/a | partial[^wa13] | n/a | n/a | n/a | n/a |
| JSON-LD 1.1 Framing | W13 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | partial | n/a | yes[^jf15] | n/a | n/a |
| LinkML 1.12.1 | W14, W15 | yes | n/a | n/a | yes | partial | n/a | n/a | n/a | n/a | n/a | n/a | n/a | partial[^lm13] | n/a | yes[^lm15] | n/a | partial[^lm17] |
| MCP 2026-07-28 | W16–W18 | n/a | n/a | n/a | n/a | n/a | partial[^mcp6] | n/a | partial[^mcp8] | partial[^mcp9] | n/a | n/a | n/a | yes | yes | n/a | n/a | n/a |

### Notes

[^llm]: No MCP or LLM surface on the survey page. A web search on 2026-12-03 for a Prez MCP server
found none; it found generic RDF MCP servers (mcp-sparql on PyPI, Rudof MCP, an "MCP-over-SPARQL"
CEUR paper with a SHACL model per project), none of them by these 12 libraries. Those results are
search snippets, not read: `unverified`.
[^sw6]: Graph-level reads, triple-pattern writes, headers from internal callers trusted (L1 "Authorization").
[^sw9]: Deltas are lossy: an in-memory bus, retry 0 (L1 "What to avoid").
[^sw10]: Only the E7 call-id trail (L1 "Feature coverage").
[^sw11]: mu-search indexes PDF and Word files through Tika; no file service was surveyed (L1 "mu-search").
[^sw12]: mu-search: Elasticsearch, one index per type per authorization group (L1 "mu-search").
[^sw13]: JSON:API only; SPARQL through the authorizing proxy; no GraphQL or MCP (L1).
[^ld15]: Typed TypeScript client, TanStack Query example (L2, U2).
[^nm6]: `db.impersonate`, Enterprise only (L3, AZ19).
[^om13]: Hydra-aware `HTTPController` (L4).
[^ow4]: OWL reasoning (HermiT, Pellet), not shape validation (L5).
[^ow12]: Survey silent. Owlready2 is believed to offer full-text search over its SQLite store; not re-checked, so `u`.
[^pz2]: Read-only API; rich queries (CQL2, property paths, facets) (L6).
[^pz12]: Regex search, CQL2 filters, facets (L6, Q19, Q14, Q15).
[^ha1]: The model is introspected from a data connector (`ddn connector introspect`, `ddn model add`) (H2).
[^ha5]: Session variables from the auth mechanism; an admin role by default (H3).
[^ha6]: ModelPermissions filter expressions (rows), TypePermissions (fields) (H3).
[^ha9]: Subscriptions yes; event triggers "WIP"; cron triggers not supported in DDN (H1, H4).
[^ha13]: GraphQL and JSON:API; no MCP named in the docs index (H1).
[^ha14]: PromptQL, "AI-powered insights", separate product; the AI overview does not say whether it obeys DDN permissions (H5).
[^ha16]: Observability, Deployment, GraphQL schema diff, API versioning sections (H1, H6).
[^ha17]: A quickstart that runs locally in Docker; a supergraph "in less than a minute" (H2; vendor claim).
[^pr2]: Tables and views, RPC, embedding, pagination and count, aggregates (R2).
[^pr3]: A Transactions reference page exists; the semantics were not read in detail.
[^pr6]: JWT role switching to a Postgres role, GRANTs, row-level security (R3).
[^pr9]: The "Listener" reference exists; it is believed to reload the schema cache, not to emit a change feed: `u`.
[^pr11]: Media type handlers; a how-to for images (R1, R2).
[^pr12]: Full-text search operators are not listed on the API index (R2); believed present in Tables and Views: `u`.
[^pr13]: REST and OpenAPI; no GraphQL or MCP (R1, R2).
[^pr16]: Observability, admin server, schema cache (R1).
[^pr17]: Docs laid out as Tutorials, How-tos, References, Explanations (R1).
[^sb5]: Auth and RLS; no tenant concept beyond policies was found.
[^sb6]: RLS on tables, on `storage.objects` and on Realtime INSERT/UPDATE (S3, S4, S5).
[^sb9]: Postgres Changes respect RLS for INSERT/UPDATE, not DELETE; no delivery guarantee; a missing policy fails silently (S4).
[^sb11]: Storage: buckets, RLS, signed URLs, image transformations, TUS resumable upload, S3 API, CDN (S5).
[^sb12]: Vector buckets with HNSW similarity search (S5); Postgres full-text search not checked.
[^sb13]: Data REST API, GraphQL API, MCP (S1).
[^sb14]: Hosted MCP server: read-only mode, `project_ref` scoping, feature groups, confirmations, prompt-injection guidance (S2).
[^sb15]: `supabase gen types typescript`, `createClient<Database>` (S6).
[^di1]: Collections and fields map to the database schema (D1).
[^di4]: Field validation by filter rules, field presets (D3).
[^di6]: Roles, additive policies (Directus 11+), item filters with `$CURRENT_USER`, field permissions (D3).
[^di7]: Comments recorded in the activity log (D4).
[^di8]: Flows (event, schedule, webhook triggers), content versioning, approval-workflow tutorial (D2).
[^di9]: Realtime subscriptions over WebSockets and GraphQL; CRUD over WebSockets (D2).
[^di10]: Activity log of every data-changing action through the platform; direct DB changes not tracked (D4).
[^di11]: Upload, access and transform files (D2).
[^di12]: A `search` query parameter; external indexes (Meilisearch, Algolia, Elasticsearch) through custom hooks (D2).
[^di13]: REST, GraphQL, MCP (D2, D5).
[^di14]: MCP under the connecting user's permissions, "Allow Deletes" off by default, AI assistant, docs MCP (D5, D6).
[^di15]: Directus SDK with advanced types (D2).
[^di16]: Migrations, environment promotion, logging (D2).
[^te1]: JSON schema language for documents; RDF triples underneath, hidden (T2).
[^te3]: Schema enforced on every transaction; immutable delta layers (T2).
[^te6]: Roles and capability actions; a built-in executor role in 12.1.0-rc2 (T3).
[^te8]: Branch, merge, diff; change requests not confirmed (T2).
[^te9]: GraphQL subscriptions (SSE) in 12.1.0-rc1, pre-release (T3).
[^te10]: Commit history, time travel, diffs at document or triple level (T2).
[^te12]: A "Search" reference page and a search capability action in 12.1 (T1, T3).
[^te13]: Document API, WOQL, GraphQL; no SPARQL (T2; survey `angles/stores.adoc`).
[^te14]: "Local MCP Server" in 12.1.0-rc1, pre-release (T3).
[^cs2]: Resource CRUD; no class-level query, filter, sort or page (C1).
[^cs3]: ETag/If-Match conditions on every store call (C1).
[^cs5]: WebID, Solid-OIDC, pods; OIDC client storage in 7.3.0 (C1, C2).
[^cs6]: WAC and ACP; PEP/PIP/PDP pipeline; a denial hides existence (C1).
[^cs9]: Solid Notifications: WebSocket, Webhook, streaming HTTP (C1).
[^cs11]: The Solid Protocol stores non-RDF resources; the survey does not state it: `u`.
[^cs13]: LDP and Solid Protocol; N3 Patch and SPARQL Update as PATCH bodies (C1).
[^cs17]: DX score C3 = 2 (C1).
[^sh2]: SHACL 1.2 SPARQL-related features and inference rules, as separate specs (W1).
[^sh8]: `sh:condition` conditional shapes (1.2 WD) can express state-dependent constraints; this is an inference (W1).
[^sh15]: SHACL 1.2 User Interfaces, a separate spec (W1).
[^ldp3]: ETag required; If-Match SHOULD; 412 or 428 (W3).
[^ldp4]: `ldp:constrainedBy` link on constraint failures (W3).
[^ldp11]: LDP Non-RDF Sources, linked to their RDF description by `describedby` (W3).
[^sp3]: Each request stands alone; no transaction across requests (W5).
[^sp5]: Dataset parameters `default-graph-uri`, `named-graph-uri`, `using-graph-uri` (W4).
[^sp6]: Authentication is left to "HTTP authentication mechanisms or other implementation-defined mechanisms"; Security appendix "TODO" (W4).
[^hy2]: Collections and PartialCollectionView paging (W6).
[^hy12]: IriTemplate for client-built search URLs (W6).
[^od6]: Permission, Prohibition, Duty, Constraint; no step-by-step evaluation algorithm (W7).
[^od8]: Duties as obligations (W7).
[^wac5]: `acl:agent`, `acl:agentClass`, `acl:agentGroup` (vcard:Group), `acl:origin` (W8).
[^wac6]: Per-resource ACL documents, inherited through `acl:default`; modes Read, Write, Append, Control; `WAC-Allow` header (W8).
[^acp5]: Agent, client, issuer and VC matchers (W9).
[^acp6]: Policies with allOf, anyOf, noneOf; deny overrides allow (W9).
[^prov]: Entity, Activity, Agent; `wasRevisionOf`, `specializationOf`; Bundles for provenance of provenance (W10).
[^wa3]: Annotation Protocol: ETag MUST on GET/HEAD, If-Match SHOULD (W12).
[^wa7]: Annotation, body, target, selectors, motivations (commenting, replying, tagging, assessing) (W11).
[^wa13]: Protocol built on LDP Basic Containers, paged as Activity Streams collections (W12).
[^jf15]: Frames shape a graph into a predictable tree; `@embed`, `@explicit`, `@omitDefault`, `@requireAll` (W13).
[^lm13]: `gen-openapi` new in 1.12.0 (OpenAPI 3.1); a GraphQL generator is listed (W14, W15).
[^lm15]: TypeScript generator listed (W15).
[^lm17]: A Documentation generator is listed (W15).
[^mcp6]: Authorization is OPTIONAL; when used, the server is an OAuth 2.1 resource server and MUST validate the token audience and must not pass tokens through; servers "MUST implement proper access controls" (W17, W18).
[^mcp8]: The Tasks extension covers long-running operations (W16).
[^mcp9]: Subscriptions utility; `notifications/tools/list_changed` (W16, W18).

## What each product or standard teaches the target

**semantic.works.** The closest RDF application platform. It turns a domain file into a zero-code
JSON:API, keeps authorization in a SPARQL proxy, and produces deltas and a per-group search index.
It shows the shape of the target. It also shows the traps: no atomicity, lossy events, and headers
trusted from internal callers (L1).

**LDkit.** A typed TypeScript client over SPARQL, which the React side of the target needs. Its
schema comes from SHACL, ShEx or a JSON-LD context, not from LinkML (L2).

**neomodel, sparqlmodel, triplemodel, pydantic-rdf, rdfmapper, SuRF, OldMan, Owlready2.** These are
reference points for persistence ergonomics only: sessions, query builders, validation on load.
None reaches the app areas 7 to 15. OldMan is the one prior JSON-LD plus Hydra HTTP layer
(L3 to L5, L7, L8, L10 to L12).

**Prez, rdfproxy.** Read-side APIs: content negotiation by profile, SHACL profiles that drive
CONSTRUCT queries, CQL2 filters, read models from Pydantic. They show how the read REST surface can
be generated from shapes (L6, L9).

**Hasura DDN.** The model comes from database introspection; permissions are filter expressions
on models plus field-level type permissions, driven by session variables. The same rule then guards
GraphQL and JSON:API. Its events are still WIP in v3, a sign that change feeds are hard even for an
API-first vendor (H1 to H4).

**PostgREST.** The thinnest possible middleware: the database schema is the API, and the database's
own roles and RLS are the policy. It shows how much falls out of pushing authorization down to the
store. Its docs are a clean Diátaxis example (R1 to R3).

**Supabase.** The full target shape on SQL: REST, GraphQL, an MCP server, Storage with RLS,
Realtime with RLS, and generated TypeScript types for `supabase-js`. Its MCP page is the best
available guide to exposing data to an LLM safely: read-only mode, scoping, confirmations, and
prompt injection named as the main risk (S1 to S6).

**Directus.** Covers areas no RDF tool covers: Flows (workflow), content versioning, comments and
an activity log, file transforms, realtime, and an MCP server that runs under the user's policies
with deletes off by default. Policies are additive and item filters take `$CURRENT_USER`, close to
what DEC-13's single policy needs (D1 to D6).

**TerminusDB.** The only platform here with RDF underneath. Its document API hides the triples. It
treats history as a first-class feature (commits, branches, diff, time travel) and is adding a
local MCP server and GraphQL subscriptions in 12.1. It shows provenance-by-versioning as a product
feature (T1 to T3).

**Community Solid Server.** The reference for W3C web standards on writes: LDP, ETag and If-Match on
every write, WAC and ACP, Solid Notifications, N3 Patch. It has no typed resources and no class
query, so it is a source of contracts, not a base for the target (C1, C2).

**SHACL.** The validation and shape standard. Version 1.2 (WD) adds conditional shapes, node
expressions, and separate specs for rules and for user interfaces. SHACL 1.2 UI is the standard
route from shapes to forms, which a vibe-coded React app needs (W1, W2).

**LDP.** Resource and container CRUD, ETag concurrency, constraint links, and non-RDF sources for
files. It is a W3C Recommendation that the target's REST surface can follow where it fits (W3).

**SPARQL 1.1 Protocol and Graph Store Protocol.** The query and graph-transfer protocols. Access
control is out of their scope, so "gated SPARQL" needs a policy-enforcing proxy or query rewriter of
our own. The survey's sparql-parser and `jena-fuseki-access` are examples (W4, W5; survey
`angles/authz.adoc`).

**Hydra.** Machine-readable API description in RDF, with collections, paging and IriTemplate search.
It is a Community Group draft. It is worth emitting only if Hydra clients (API Platform Admin) are
wanted (W6; survey `angles/service.adoc`).

**ODRL 2.2.** A Recommendation vocabulary for permissions, prohibitions and duties, without an
evaluation algorithm. It suits exchanging or documenting policies, not enforcing them (W7).

**WAC and ACP.** Solid drafts for per-document access control. They do not express "rows of class X
where owner = me", which the target needs (W8, W9).

**PROV-O.** The W3C vocabulary for history and tracing (generation, derivation, revisions,
attribution). The target should record provenance in it rather than in a home-grown vocabulary
(W10).

**Web Annotation.** The W3C data model and LDP-based protocol for comments, replies, tags and
assessments on any resource, with selectors for parts of a resource. It fits area 7 directly
(W11, W12).

**JSON-LD 1.1 Framing.** Shapes graph data into the tree a React component expects. It is the
standard bridge between RDF aggregates and the JSON a vibe-coder handles (W13).

**LinkML.** Version 1.12 generates OpenAPI 3.1, SHACL with `sh:sparql` rules, Pydantic,
SQLAlchemy 2, TypeScript, GraphQL and TerminusDB schemas. The target can reuse these generators
before writing its own (W14, W15).

**MCP.** The 2026-07-28 revision defines tools with input and output JSON Schemas, structured
content and untrusted annotations; OAuth 2.1 resource-server authorization with audience-bound
tokens; and no protocol-level session. Multi-call state goes through explicit handles that are
re-authorized on every call (W16 to W18).

## Docs benchmark (DEC-15)

| Docs | Structure (quadrants) | First-hour path | Reference generation | Source |
|---|---|---|---|---|
| Django 6.1 | Explicit four kinds: Tutorials, Topic guides (explanation), Reference guides, How-to guides; stated on the index and in the contributing guide | "First steps": Overview → Installation → Tutorial part 1 (requests and responses); parts 2 to 8 build one polls app | Hand-written reStructuredText with Sphinx; object entries authored as `.. class::` / `.. method::` directives; the contributing page does not mention autodoc | B1, B2 |
| FastAPI (current, version not shown) | "Learn" as a book: Python types intro → Tutorial - User Guide → Advanced User Guide → Deployment → How To - Recipes; a separate Reference | Python types intro → async → Tutorial "First Steps", each chapter a runnable file | Generated: reference pages are mkdocstrings directives (`::: fastapi.FastAPI` with a member list), so the reference comes from docstrings; site built with Zensical | B3, B4, B5 |
| Hasura DDN v3 | Introduction, Quickstart, How to build with DDN, then per-feature sections (Data Modeling, GraphQL API, Auth, ...), a Reference (Connectors, Metadata, CLI), Recipes | Quickstart: install CLI and Docker, `ddn supergraph init`, connect a sample Postgres, introspect, add models, build and run locally, query in the console, then deploy; vendor claims "less than a minute" | The CLI reference pages follow a uniform Synopsis / Examples / Options / inherited options / parent shape, typical of generated CLI docs; not stated, so `unverified`. Metadata reference: not determined | B6, B7, B8 |
| PostgREST (extra, seen in passing) | Tutorials, How-tos, References, Explanations: Diátaxis by name | Tutorial 0 "get it running", Tutorial 1 | Not determined | R1 |

Patterns across the benchmark:

- Every benchmark separates the newcomer's path from the reference. The first hour ends with
  something running: Django's app, FastAPI's first endpoint, Hasura's local supergraph.
- The newcomer's path is one continuous build, not a tour of concepts.
- The code-first framework (FastAPI) generates its reference from code. The older one (Django)
  hand-writes it. The platform (Hasura) has a uniform CLI reference, probably generated (`u`).
- Agents are now a docs audience. FastAPI offers a "library-skills" install for an installed
  version (B3). Directus ships `llms.txt`, raw Markdown pages and a docs MCP server (D2, D5).
  TerminusDB's 12.1 MCP is configured from `/llms.txt` (T3). Supabase's MCP has a Docs tool group
  (S2).

## Findings

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-P4-001 | Platforms that ship MCP (Supabase, Directus) run every tool call under the connecting user's own permissions, not a service account | S2 (supabase.com/docs/guides/ai-tools/mcp, current docs, 2026-12-03); D6 (directus.com/docs/raw/guides/ai/mcp/security.md, Directus 12.x, 2026-12-03) | high | The target's MCP surface acts as the caller and goes through the same policy as REST (DEC-13); no privileged MCP identity | none: informs P5 | open |
| F-P4-002 | MCP 2026-07-28 makes a protected server an OAuth 2.1 resource server (RFC 9728 metadata, RFC 8707 audience, no token passthrough) and has no protocol session, so multi-call state needs explicit handles re-authorized per call | W17 (modelcontextprotocol.io/specification/2026-07-28/basic/authorization, 2026-12-03); W18 (…/server/tools, "Stateful Tools", 2026-12-03) | high | Build the MCP surface to the 2026-07-28 authorization profile; give each tool an `outputSchema` from the model; design any unit of work across tool calls as a handle bound to the caller | none: informs P5 | open |
| F-P4-003 | Supabase and Directus layer LLM guardrails on top of permissions: read-only mode, tool groups, project scoping, deletes off by default, confirmations; both name prompt injection as the main risk | S2; D6 (as above) | medium | Offer read-only and tool-group switches on the MCP surface, deletes off by default | none: informs P5 | open |
| F-P4-004 | Mature platforms express access control as a filter on the query, keyed on the caller (Hasura ModelPermissions with session variables, PostgREST role and RLS, Directus item filters with `$CURRENT_USER`), applied before pagination | H3 (hasura.io/docs/3.0/auth/permissions/model-permissions, DDN v3, 2026-12-03); R3 (docs.postgrest.org/en/stable/explanations/db_authz.html, 2026-12-03); D3 (directus.com/docs/raw/guides/auth/access-control.md, Directus 11+ policies, 2026-12-03); survey `angles/service.adoc:241` | high | The one policy of DEC-13 compiles into a pre-pagination filter for REST, GraphQL, gated SPARQL and MCP alike | none: informs P5 | open |
| F-P4-005 | Supabase Realtime authorizes INSERT/UPDATE per subscriber but not DELETE, gives no delivery guarantee, and fails silently when a policy is missing | S4 (supabase.com/docs/guides/realtime/postgres-changes, 2026-12-03) | medium | Filter change feeds through the same policy, decide deliberately what a delete event discloses, and state the delivery guarantee | none: informs P5 | open |
| F-P4-006 | The platforms a vibe-coder would choose ship a typed client generated from the schema (Supabase `gen types typescript` + `createClient<Database>`, Directus SDK with advanced types); LinkML 1.12 has a TypeScript generator | S6 (supabase.com/docs/guides/api/rest/generating-types, 2026-12-03); D2 (directus.com/docs/llms.txt, 2026-12-03); W15 (linkml.io/linkml/generators, 2026-12-03) | high | Generate a typed TypeScript client (types plus calls) from the LinkML model as part of the target; reuse `gen-typescript` where it fits | none: informs P5 | open |
| F-P4-007 | Files are a first-class platform area: Supabase Storage (RLS on objects, signed URLs, transforms, resumable upload) and Directus files (upload, access, transform); W3C LDP models files as Non-RDF Sources with an RDF description | S5 (supabase.com/docs/guides/storage, 2026-12-03); D2; W3 (w3.org/TR/ldp, Rec 2015-02-26, 2026-12-03) | medium | Model files as LDP Non-RDF Sources with an RDF description, stored outside the triple store, under the same policy | none: informs P5 | open |
| F-P4-008 | W3C Web Annotation (model and LDP-based protocol, Recs 2017-02-23) covers comments, replies, tags and assessments on any resource or part of one; Directus records comments in its activity log | W11 (w3.org/TR/annotation-model, 2026-12-03); W12 (w3.org/TR/annotation-protocol, 2026-12-03); D4 | medium | Use the Web Annotation model for discussions and annotations rather than a custom vocabulary | none: informs P5 | open |
| F-P4-009 | History and tracing are product features on the platforms (TerminusDB commits, diff and time travel; Directus activity log); PROV-O (Rec 2013-04-30) is the standard vocabulary, with `wasRevisionOf` for versions | T2 (terminusdb.com/docs/terminusdb-explanation, 12.x, 2026-12-03); D4; W10 (w3.org/TR/prov-o, 2026-12-03) | medium | Record provenance and revisions in PROV-O | none: informs P5 | open |
| F-P4-010 | Directus offers workflow (Flows on events, schedules and webhooks; content versioning; approval workflows by permissions); no RDF library in the survey and no W3C standard covers workflow, beyond ODRL duties | D2; W7 (w3.org/TR/odrl-model, Rec 2018-02-15, 2026-12-03); survey library pages L1 to L12 | medium | Decide in P5 whether workflow is a target concept (state on the aggregate plus event-triggered actions) or out of scope | none: informs P5 | open |
| F-P4-011 | LDP and the Web Annotation Protocol require ETags and expect If-Match on updates; Community Solid Server applies conditions on every write | W3; W12; C1 (survey `angles/service.adoc:172`) | medium | Expose ETag and If-Match on the REST surface for optimistic concurrency | none: informs P5 | open |
| F-P4-012 | Hydra Core is a Community Group draft, "not a W3C Standard", while LinkML 1.12.0 adds `gen-openapi` (OpenAPI 3.1) | W6 (hydra-cg.com/spec/latest/core, undated draft, 2026-12-03); W14 (github.com/linkml/linkml/releases, v1.12.1, 2026-12-03) | low | Make OpenAPI the primary REST contract; emit Hydra only if Hydra clients are wanted | none: informs P5 | open |
| F-P4-013 | The SPARQL Protocol leaves authentication and authorization to the implementation, so gated SPARQL needs an enforcement point of our own | W4 (w3.org/TR/sparql12-protocol, WD 2026-11-20, 2026-12-03); survey `libraries/semantic-works.adoc` (sparql-parser), `angles/authz.adoc` (`jena-fuseki-access`) | high | Gate SPARQL with a query-rewriting or dataset-restricting proxy driven by the same policy as F-P4-004 | none: informs P5 | open |
| F-P4-014 | SHACL 1.2 Core is a Working Draft (2026-11-26); node expressions, rules, UI and profiling are separate specs; SHACL 1.0 (2017) remains the Recommendation | W1 (w3.org/TR/shacl12-core, 2026-12-03); W2 (w3c.github.io/shacl/shacl-af, 2026-12-03) | info | none | none: informs P5 | open |
| F-P4-015 | No W3C or Solid standard expresses row- or class-level policies: WAC 1.0 and ACP 0.9 are per-document drafts, ODRL 2.2 has no evaluation algorithm | W7; W8 (solidproject.org/TR/wac, v1.0.0 2024-05-12, 2026-12-03); W9 (solidproject.org/TR/acp, v0.9.0 2022-05-18, 2026-12-03) | medium | Keep the policy model the target's own; use ODRL or ACP only as an exchange vocabulary if one is needed | none: informs P5 | open |
| F-P4-016 | JSON-LD 1.1 Framing (Rec 2020-07-16) shapes a graph into a predictable tree for clients | W13 (w3.org/TR/json-ld11-framing, 2026-12-03) | low | Use frames generated from the model for REST and MCP payload shape | none: informs P5 | open |
| F-P4-017 | Change feeds lag even on mature platforms: Hasura DDN lists event triggers as WIP and cron triggers as unsupported; TerminusDB's GraphQL subscriptions are only in a 12.1 pre-release | H4 (hasura.io/docs/3.0/upgrade/feature-availability/api-features, search snippet, 2026-12-03: `unverified` beyond the snippet); T3 (github.com/terminusdb/terminusdb/releases, 12.1.0-rc1, 2026-12-03) | info | none | none: informs P5 | open |
| F-P4-018 | The benchmark docs separate the newcomer's path from the reference, and the first hour ends with something running (Django's app, FastAPI's first endpoint, Hasura's local supergraph) | B1 (docs.djangoproject.com/en/stable, Django 6.1, 2026-12-03); B3 (fastapi.tiangolo.com/learn, 2026-12-03); B7 (hasura.io/docs/3.0/quickstart, DDN v3, 2026-12-03) | medium | Give the docs a first-hour tutorial that ends in a running React app on the middleware, separate from the reference | none: informs P8 docs restructure | open |
| F-P4-019 | FastAPI generates its reference from docstrings (mkdocstrings directives); Django hand-writes it in Sphinx | B5 (raw.githubusercontent.com/fastapi/fastapi/master/docs/en/docs/reference/fastapi.md, 2026-12-03); B2 (docs.djangoproject.com/en/stable/internals/contributing/writing-documentation, Django 6.1, 2026-12-03) | low | Generate the reference pages (API, model, CLI) from code and the model rather than writing them by hand | none: informs P8 | open |
| F-P4-020 | Docs now serve agents: Directus ships `llms.txt`, raw Markdown and a docs MCP; TerminusDB configures its MCP from `/llms.txt`; FastAPI offers a "library-skills" install; Supabase's MCP has a docs tool group | D2; D5 (directus.com/docs/mcp-help, search snippet: `unverified` beyond the snippet); T3; B3; S2 | medium | Publish `llms.txt` and agent-readable docs for the target, since a vibe-coder's agent reads them | none: informs P8 | open |
| F-P4-021 | Among the 12 surveyed RDF libraries only semantic.works reaches events, search and an HTTP API, and only LDkit has a typed TS client; none covers discussions, workflow, files or LLM exposure | survey `background/soa/libraries/*.adoc` (Layers lines, notable features); web search for an RDF-library MCP, 2026-12-03 (snippets only) | info | none | none: informs P5 | open |
| F-P4-022 | Supabase pairs vector storage with similarity search (HNSW, metadata filters) for AI and RAG use | S5 | low | Consider in P5 whether semantic search over the model is a target concept for LLM exposure | none: informs P5 | open |

## Sources (all read 2026-12-03 unless marked)

Survey pages (repository, read at the worktree's `HEAD`):

- L1 `docs/modules/ROOT/pages/background/soa/libraries/semantic-works.adoc`
- L2 `…/libraries/ldkit.adoc`
- L3 `…/libraries/neomodel.adoc`
- L4 `…/libraries/oldman.adoc`
- L5 `…/libraries/owlready2.adoc`
- L6 `…/libraries/prez.adoc`
- L7 `…/libraries/pydantic-rdf.adoc`
- L8 `…/libraries/rdfmapper.adoc`
- L9 `…/libraries/rdfproxy.adoc`
- L10 `…/libraries/sparqlmodel.adoc`
- L11 `…/libraries/surf.adoc`
- L12 `…/libraries/triplemodel.adoc`
- Also read: `…/soa/feature-taxonomy.adoc` (v5, coverage summary), `…/soa/catalogue.adoc`
  (headings), `…/soa/angles/service.adoc:160-189`, and grep hits in `…/soa/angles/authz.adoc` and
  `…/soa/angles/stores.adoc`.

Platforms:

- H1 https://hasura.io/docs/3.0/index/ (DDN v3.x)
- H2 https://hasura.io/docs/3.0/quickstart/
- H3 https://hasura.io/docs/3.0/auth/permissions/model-permissions (search snippet)
- H4 https://hasura.io/docs/3.0/upgrade/feature-availability/api-features (search snippet)
- H5 https://hasura.io/docs/3.0/ai/overview/
- H6 https://hasura.io/docs/3.0/graphql-api/overview/
- R1 https://docs.postgrest.org/en/stable/ (stable; version number not shown)
- R2 https://docs.postgrest.org/en/stable/references/api.html
- R3 https://docs.postgrest.org/en/stable/explanations/db_authz.html
- S1 https://supabase.com/docs (no version)
- S2 https://supabase.com/docs/guides/ai-tools/mcp
- S3 https://supabase.com/docs/guides/realtime
- S4 https://supabase.com/docs/guides/realtime/postgres-changes
- S5 https://supabase.com/docs/guides/storage
- S6 https://supabase.com/docs/guides/api/rest/generating-types
- D1 https://directus.com/docs/
- D2 https://directus.com/docs/llms.txt
- D3 https://directus.com/docs/raw/guides/auth/access-control.md
- D4 https://directus.com/docs/raw/guides/auth/accountability.md
- D5 Directus MCP pages via search (directus.io/docs/guides/ai/mcp; Directus ≥ 11.12 for MCP)
- D6 https://directus.com/docs/raw/guides/ai/mcp/security.md
- Directus version: https://github.com/directus/directus/releases (v12.7.0, 18 Nov, year inferred
  2026)
- T1 https://terminusdb.com/docs/
- T2 https://terminusdb.com/docs/terminusdb-explanation/
- T3 https://github.com/terminusdb/terminusdb/releases (stable v12.0.9, 28 Oct; 12.1.0-rc5, 25 Nov;
  years inferred 2026)
- C1 survey `angles/service.adoc` and `angles/authz.adoc` (CSS commit `628cc42`)
- C2 https://github.com/CommunitySolidServer/CommunitySolidServer/releases (v7.3.1, 03 Dec, year
  inferred 2026)

Standards:

- W1 https://www.w3.org/TR/shacl12-core/ (WD 2026-11-26)
- W2 https://w3c.github.io/shacl/shacl-af/ (CG draft; SHACL-AF WG Note 2017-06-08)
- W3 https://www.w3.org/TR/ldp/ (Rec 2015-02-26)
- W4 https://www.w3.org/TR/sparql12-protocol/ (WD 2026-11-20; SPARQL 1.1 Protocol Rec 2013)
- W5 https://www.w3.org/TR/sparql11-http-rdf-update/ (GSP Rec 2013-03-21)
- W6 https://www.hydra-cg.com/spec/latest/core/ (CG draft, undated)
- W7 https://www.w3.org/TR/odrl-model/ (ODRL 2.2 Rec 2018-02-15)
- W8 https://solidproject.org/TR/wac (v1.0.0, 2024-05-12, Draft CG Report)
- W9 https://solidproject.org/TR/acp (v0.9.0, 2022-05-18, Editor's Draft)
- W10 https://www.w3.org/TR/prov-o/ (Rec 2013-04-30)
- W11 https://www.w3.org/TR/annotation-model/ (Rec 2017-02-23)
- W12 https://www.w3.org/TR/annotation-protocol/ (Rec 2017-02-23)
- W13 https://www.w3.org/TR/json-ld11-framing/ (Rec 2020-07-16)
- W14 https://github.com/linkml/linkml/releases (v1.12.1, 13 Oct, year inferred 2026)
- W15 https://linkml.io/linkml/generators/index.html
- W16 https://modelcontextprotocol.io/specification/latest (revision 2026-07-28)
- W17 https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization
- W18 https://modelcontextprotocol.io/specification/2026-07-28/server/tools

Docs benchmark:

- B1 https://docs.djangoproject.com/en/stable/ (Django 6.1)
- B2 https://docs.djangoproject.com/en/stable/internals/contributing/writing-documentation/
- B3 https://fastapi.tiangolo.com/learn/
- B4 https://fastapi.tiangolo.com/reference/
- B5 https://raw.githubusercontent.com/fastapi/fastapi/master/docs/en/docs/reference/fastapi.md
- B6 https://hasura.io/docs/3.0/reference/overview/
- B7 https://hasura.io/docs/3.0/quickstart/
- B8 https://hasura.io/docs/3.0/reference/cli/commands/ddn_supergraph_build_local
