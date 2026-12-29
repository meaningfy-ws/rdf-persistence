<!-- SECONDARY INPUT: an assessment written 2026-12-27 on `develop` at 88cc73ea6, before any shaping.
     Never groomed. The EPIC (../proposal.md), once written, is the shaped truth. -->

# Can GraphQL cover everything REST offers? An assessment, 2026-12-27

## Summary

**The question.** "What would it take to fully cover current REST capabilities? Is it possible?"

**The answer.** Not in full, and it should not be tried in full. About three quarters of what is
missing can be added to GraphQL by calling service code that already exists. The rest does not fit
GraphQL: file bytes, the tenant dump and restore, the RDF representations, the streamed listing, the
public model documents, and the calls that work across tenants.

**The count.** REST offers 57 capabilities as counted here: 46 route capabilities and 11
cross-cutting behaviours. In GraphQL today:

| | Covered | Partly covered | Missing | Total |
|---|---|---|---|---|
| Routes | 5 | 4 | 37 | 46 |
| Cross-cutting behaviour | 7 | 3 | 1 | 11 |
| **All** | **12** | **7** | **38** | **57** |

The count is by capability, not by weight: the five covered routes are the core of the API (list,
read, create, delete, follow changes), with update and move partly covered.

**Three scope options** (section 6): *lean* (settle the limits and finish aggregates), *balanced*
(lean, plus everything that hangs on an aggregate: history, comments, assignments, what refers to it,
search), *full* (balanced, plus the atomic batch, tenant administration and the upload handshake).
**Recommended: balanced.** It makes a GraphQL-only client possible for everything a user does with
documents, and leaves to REST what every framework read here also leaves to a separate endpoint.

**What must come first, whatever the option:** a cap on the number of "contains" conditions, a bound
on the size of an answer, and the faults in issue 1285 that touch the write path (section 5).

**No consumer is recorded as needing any of the gaps.** The only recorded need is the owner's own
request (section 7, question 1).

## 1. How this was established

- **Routes:** the route list was printed from the test service of this branch with GraphQL, writes,
  deletes and SPARQL switched on, and compared with the golden OpenAPI document
  (`tests/fixtures/library/golden/openapi/openapi.json`, 207 operations). Both give the same routes;
  the code adds three surfaces that are not in OpenAPI (`rp-sparql`, `rp-graphql`, MCP).
- **GraphQL schema:** printed from the same service with `graphql_schema.build_schema` (1,580 lines
  of SDL). The root fields quoted below are from that print.
- **Behaviour:** read in the code. No test was run (the machine is shared).
- **Frameworks:** vendors' own pages, fetched 2026-12-27 (section 4).
- The archived changes, the spec and ADR-020 were read as claims. Where the code differs, it is said.

Paths: `E/` stands for `rdf_persistence/api/entrypoints/`, `S/` for `rdf_persistence/api/services/`.
`{t}` is a tenant, `{type}` a class's path, `{id}` an aggregate.

**Three claims of the documents that the code corrects:**

1. The no-go "no collection … call over GraphQL" (`graphql-read-write` proposal, No-gos) reads wider
   than what was built. Collection classes are ordinary GraphQL types with create, update and delete,
   and a page takes `held_by`, `not_held_by` and `deep` (`E/graphql_where.py:129-141`). What is
   missing is narrower: the mixed list of members, the collections that hold an aggregate, and the
   cascade delete.
2. "No file upload" is true, but file classes are *readable*: their metadata (name, media type,
   size, SHA-256) is a GraphQL type. They have no mutation (`E/graphql_mutations.py:89-98`).
3. The spec says GraphQL offers a move "for each concrete class a client may write"
   (`openspec/specs/rp-graphql-surface/spec.md:149-150`). REST offers a move on *every* class under
   a workflow, also one the service writes itself (`E/aggregate_routes.py:171-174`). GraphQL has no
   move for those (`E/graphql_mutations.py:59-61`). This is a gap inside the aggregate contract that
   no document names.

## 2. The REST capabilities and their GraphQL status

### 2.1 Routes

| # | REST capability | Route | GraphQL | Evidence |
|---|---|---|---|---|
| | **Aggregates** | | | |
| 1 | List a page: filters, sort, cursor, text match | `GET /{type}` | covered | REST `E/document_api.py:106-132`; GraphQL `E/graphql_schema.py:74-76`, `E/graphql_where.py:71-113`, same listing code `E/surface_reads.py:163-175` |
| 2 | List everything as a stream (NDJSON) | `GET /{type}`, `Accept: application/x-ndjson` | missing | `E/catalogue_routes.py:184-216`; no stream in `E/graphql_*.py` |
| 3 | List summaries of chosen slots (`fields`) | `GET /{type}?fields=` | partly: the selection gives the shape, but each item is read whole | `E/catalogue_routes.py:92-134`; `E/graphql_where.py:146` skips it |
| 4 | Read one | `GET /{type}/{id}` | covered | `E/document_api.py:94-104`; `E/graphql_schema.py:68,78` |
| 5 | Create | `POST /{type}` | covered, behind `allow_writes` | `E/document_api.py:206-224`; `E/graphql_mutations.py:78`, `E/surface_writes.py:110` |
| 6 | Replace the whole document | `PUT /{type}/{id}` | partly, by decision: an update of named slots only (DEC-2) | `E/document_api.py:232-251`; `E/graphql_mutations.py:80`; `replace_aggregate` is called by MCP only (`E/mcp_writes.py:63`) |
| 7 | Delete | `DELETE /{type}/{id}` | covered, behind `allow_deletes` | `E/document_api.py:253-286`; `E/graphql_mutations.py:52-64` |
| 8 | Delete a collection with its members | `DELETE …?cascade=members` | missing | `E/reach_queries.py:118`; no argument on `delete<T>` |
| 9 | Move to a workflow state | `POST …/transitions` | partly: not for a class the service writes | `E/workflow_routes.py:136-137`, `E/aggregate_routes.py:171-174`; `E/graphql_mutations.py:59-61,81-86` |
| 10 | Read the moves made | `GET …/transitions` | missing | `E/workflow_routes.py:138` |
| | **What is around an aggregate** | | | |
| 11 | Members of a collection, of any class, with a count of hidden ones | `GET …/members` | partly: per class, with `held_by` on that class's page | `E/reach_api.py:52-101`; `E/graphql_where.py:129-141` |
| 12 | What refers to an aggregate | `GET …/referrers` | missing | `E/reach_api.py:103-140` |
| 13 | The collections that hold it | `GET …/collections` | missing | `E/reach_api.py:142-170` |
| 14 | History: who changed it and when | `GET …/history` | missing | `E/history_routes.py:58-80` |
| 15 | Read the comments on it | `GET …/comments`, `GET /{t}/rp-comments?target=` | missing | `E/thread_routes.py:132-158,234-272` |
| 16 | Comment on it, or reply | `POST …/comments`, `POST /{t}/rp-comments` | missing | `E/thread_routes.py:160-205` |
| 17 | Set its assignees | `PUT …/assignees` | missing (the current assignees are a readable field and a filter) | `E/assignee_routes.py:226-251` |
| 18 | Take it or drop it oneself | `POST`, `DELETE …/assignees/self` | missing | `E/assignee_routes.py:238-258` |
| 19 | Read the assignments made | `GET …/assignments` | missing | `E/assignee_routes.py:259-261` |
| 20 | Who can be assigned | `GET /{t}/rp-assignable` | missing | `E/assignable_routes.py:59-81` |
| | **Files** | | | |
| 21 | Upload a file with its document | `POST /{type}` (multipart) | missing | `E/file_routes.py:271` |
| 22 | Download the content | `GET …/content` | missing (the metadata is readable) | `E/file_routes.py:101-129` |
| 23 | Replace the content | `PUT …/content` (multipart) | missing | `E/file_routes.py:131-157` |
| 24 | Change the file's document | `PUT /{type}/{id}` (file class) | missing | `E/file_routes.py:159-185` |
| 25 | Delete the file and its bytes | `DELETE /{type}/{id}` (file class) | missing | `E/file_routes.py:187-211` |
| | **Tenants and administration** | | | |
| 26 | List the tenants the caller sees | `GET /{tenants}` | missing | `E/tenant_routes.py:108-124` |
| 27 | Create a tenant | `POST /{tenants}` | missing | `E/tenant_routes.py:76-86` |
| 28 | Read the tenant's root document | `GET /{tenants}/{t}` | missing: the root is not a served class | `E/tenant_routes.py:88-95`; `rdf_persistence/schema/services/schema_roots.py:119-131` |
| 29 | Replace the root document | `PUT /{tenants}/{t}` | missing | `E/tenant_routes.py:97-100` |
| 30 | Delete a tenant | `DELETE /{tenants}/{t}` | missing | `E/tenant_routes.py:134-139` |
| 31 | Read the grants | `GET /{t}/grants` | missing | `E/tenant_routes.py:141-144` |
| 32 | Set the grants | `PUT /{t}/grants` | missing | `E/tenant_routes.py:146-156` |
| 33 | Rename the tenant | `PUT /{t}/label` | missing | `E/tenant_routes.py:158-173` |
| 34 | Several writes, all or none | `POST /{t}/rp-transactions` | missing: mutations in one request each commit alone | `E/transaction_routes.py:60-92`, `E/kit_writes.py:70-91`; `E/graphql_calls.py:101-116` |
| 35 | Dump a tenant | `GET /{t}/dump` | missing | `E/tenant_dump_routes.py:43,108` |
| 36 | Restore a tenant | `POST /{tenants}/restore` | missing | `E/tenant_dump_routes.py:62,109` |
| | **Tenant-wide reads** | | | |
| 37 | Follow the tenant's changes | `GET /{t}/rp-events` (SSE) | covered: `subscription { activities }`, same feed, same resume | `E/sse.py:46-84`; `E/graphql_subscription.py:27-51`, `E/graphql_sse.py:78,107-108` |
| 38 | Look up by label, across classes | `GET /{t}/rp-lookup` | missing | `E/catalogue_routes.py:239-252` |
| 39 | Full-text search, across classes | `GET /{t}/rp-search` | missing | `E/search_routes.py:75-90` |
| | **Prefix registry** | | | |
| 40 | List the prefixes | `GET /{t}/rp-prefixes` | missing | `E/prefix_routes.py:149-153,203` |
| 41 | Declare a prefix | `POST /{t}/rp-prefixes` | missing | `E/prefix_routes.py:155-164,204` |
| 42 | Change a prefix | `PUT /{t}/rp-prefixes/{id}` | missing | `E/prefix_routes.py:166-183,205` |
| 43 | Remove a prefix | `DELETE /{t}/rp-prefixes/{id}` | missing | `E/prefix_routes.py:185-199,206` |
| | **Public model documents** (no token) | | | |
| 44 | The JSON-LD context | `GET /context.jsonld` | missing | `E/route_assembly.py:104-113` |
| 45 | The shapes | `GET /shapes.ttl` | missing | `E/route_assembly.py:122-131` |
| 46 | The workflows | `GET /workflows.json` | missing | `E/route_assembly.py:134-159` |

Not counted, because they are other surfaces and not REST capabilities: the gated SPARQL endpoint
(`E/sparql_routes.py:69-91`), MCP (`E/mcp_server.py:74-80`), and FastAPI's own `/openapi.json` and
documentation pages. The package registers no PATCH, HEAD, OPTIONS, WebSocket or health route.

### 2.2 Cross-cutting behaviour

| # | Behaviour | REST | GraphQL | Status |
|---|---|---|---|---|
| X1 | Formats | Reads in seven forms chosen by `Accept`: JSON, JSON-LD, Turtle, N-Triples, N-Quads, TriG, RDF/XML (`rdf_persistence/core/domain/media.py:16`, `E/negotiation.py:76-103`). Writes take JSON or JSON-LD (`E/document_api.py:201-204`). | Plain JSON only, projected to typed fields (`E/surface_reads.py:101,160`). No RDF form, no `@context`. ADR-020 leaves GraphQL-LD out. | partly |
| X2 | Versions and conditional requests | `ETag` on answers; `If-Match` required on replace, delete, move and other versioned writes; it also takes `*` and a list (`E/negotiation.py:168-172,209-228`). No `If-None-Match`, no 304. | `version` field on every aggregate (`E/graphql_types.py:191`) and a required `version` argument on update, move and delete (`E/graphql_mutations.py:41`). One version only: no `*`, no list. | partly |
| X3 | Paging | `limit` (default 50, at most 200), `offset`, opaque `cursor`; the page carries `total` and `next_cursor` (`rdf_persistence/persistence/services/list_parameters.py:144-156`). | The same arguments, the same page, the same code (`E/graphql_schema.py:35-40`). A page can be shorter than asked when the request's budget of aggregates runs out (`E/graphql_calls.py:188-191`). | covered |
| X4 | Filter, sort, text match | Equal, any-of (at most 50 values), contains, absent, paths of up to 3 references, ids (at most 50), membership, `q` (`rdf_persistence/persistence/services/list_request.py:33,47`). | Typed `where` and `orderBy`, turned back into the same query pairs (`E/graphql_where.py:71-113`). GraphQL also follows references to whole aggregates, which REST does not. | covered |
| X5 | Language | No `Accept-Language`. Plain JSON keeps the language tag only on language-string slots (`S/document_render.py:59-62,86-103`). | The same values, as the scalar `LangString` (`E/graphql_types.py:50-52`). | covered |
| X6 | Errors | A problem document (RFC 9457) with an HTTP status, 19 kinds (`E/problem_kinds.py:11-37`). | A refused field is `null`, with the same problem document under `errors[].extensions.problem` (`E/graphql_routes.py:44-75`). What the GraphQL types themselves refuse (a missing required input) is a GraphQL error with no problem document (`E/graphql_bounds.py:127-145`). | partly |
| X7 | Access checks | A bearer token; a need per route; a guarded session that hides rows and slots (`E/auth.py:36-64`, `E/caller_sessions.py:32-62`). | The same gate, policy and session functions (`E/graphql_routes.py:120`, `E/surface_writes.py:86,109,206,235`). No access decision in a GraphQL module. | covered |
| X8 | What the caller may do with an aggregate | The headers `Allowed-Actions` and `Held-Roles` on a read (`E/document_api.py:101-103`). | The allowed actions are worked out and then dropped (`E/surface_reads.py:90`, `E/graphql_calls.py:163-164`); the held roles are not worked out. | missing |
| X9 | Limits on what a request costs | Body size, nodes per document, page size, value counts, 500 writes per batch. No rate limit, no time limit, no cap on the answer. | Depth 4, 10 root fields, 200 selected fields, 1,000 aggregates per request, query size (`E/graphql_bounds.py:29-34,75-97`); and REST's listing limits through the shared code. Stricter than REST. | covered |
| X10 | Record of who changed what | Every write records one activity with the caller (`rdf_persistence/persistence/services/commit_request.py:226-232`). | The same write services, so the same activity (`E/surface_writes.py:110-119`). | covered |
| X11 | A published contract | The OpenAPI document. | The schema, by introspection and by the command `rp-graphql-schema` (`E/graphql_dump.py`). | covered |

Not counted: **idempotency**. Neither API has it: there is no `Idempotency-Key`, POST always mints
the identifier (`S/aggregates.py:118`), and PUT never creates. CORS, compression and caching headers
are left to the consumer's application on both.

## 3. Each gap: can GraphQL express it, and what would it take

"Well" means the GraphQL form is as natural as the REST one. "With difficulty" means it can be done
but against the grain. Sizes: **small** is a field or an argument over an existing call; **medium**
is a new family of types with its parity rows; **large** needs a new write path or a new decision.

**Who needs it.** For every row below, **no consumer is recorded**. The one recorded need is the
owner's request (`graphql-read-write/inputs/qa.md:8`: "needed by the toolkit's owner … no consumer
change named"). The toolkit's own React layer and TypeScript client call REST and have no GraphQL
code (`rdf_persistence_generation/templates/typescript/rp_react/`). *Assumed*: the client that would
need these is a user interface that wants to use GraphQL alone. The last column says what such a
client would do without the capability.

### 3.1 Gaps inside the aggregate contract

| Gap (rows) | Fit | Shape | Reuses | Size | Risks | Without it |
|---|---|---|---|---|---|---|
| Move of a class the service writes (9) | well | `move<T>` also for those classes | `collaboration.transition`, as today (`E/surface_writes.py:206-212`) | small: one loop condition and parity rows | Access: none new, the edge's roles decide. Breaking: none, it adds fields | cannot move such a document over GraphQL |
| Delete a collection with its members (8) | well | `cascade: Boolean` on `delete<T>` of a collection class | `collaboration.delete_cascade` (`rdf_persistence/collaboration/services/collaboration.py:345`) | small | Cost: one request deletes many; REST has the same. Access: decided per member in the service | deletes members one by one |
| What the caller may do (X8) | well | fields `allowed_actions` and `held_roles` on every aggregate | `policy.allowed_actions`, already called (`E/surface_reads.py:90`); `guard.held` | small | Cost: held roles are one more read per aggregate, so *assumed* worth a bound or a root-only field | shows buttons the server will refuse |
| Whole replace (6) | well, but decided against | none | — | — | DEC-2 and ADR-020: a replace loses what the client did not select | sends an update that names every slot; the parity table already tests this |
| `If-Match: *` and a list of versions (X2) | well | none recommended | — | — | An unconditional write weakens the version check ADR-020 names as a reason for the contract | reads the version first |
| Summary listing (3) | with difficulty | read only the selected slots | the summary read of `E/catalogue_routes.py:115-134` | medium: the resolver would choose the read by the selection | Access: the summary path filters slots its own way, a second path to keep equal | gets the right shape at the cost of whole reads |
| Problem document for what the types refuse (X6) | with difficulty | map graphql-core's validation errors to `invalid-body` | — | medium | Breaking: changes the published error form | handles two error forms; this is normal in GraphQL |

### 3.2 What is around an aggregate

All are reads or small writes over one service object, `Collaboration`, which REST opens per request
(`E/kit.py:433`).

**Recommended shape for the reads: root query fields that take the aggregate's id**, for example
`history(id: ID!, limit: Int, offset: Int): RpHistoryPage`. Not fields nested in each aggregate type.
Reason: a nested `history` on every item of a page of 200 would run 200 store queries in one request,
and the present budget counts aggregates, not queries. Root fields are already bounded to 10 per
request (`max_root_fields`) and map one to one onto the service calls.

| Gap (rows) | Fit | Shape | Reuses | Size | Risks | Without it |
|---|---|---|---|---|---|---|
| History (14) | well | `history(id, limit, offset)` → activities with their generations and invalidations | `collaboration.history` (`collaboration.py:244-267`) | medium: new types, or reuse `RpActivity` of the subscription | Access: the service returns only that aggregate's parts; keep it so. Cost: paged | no "who changed this" view |
| Moves made (10), assignments made (19) | well | `transitions(id, …)`, `assignments(id, …)` | `collaboration.transitions` (`:288`), `collaboration.assignments` (`:326`) | small each, once history exists | as history | no workflow trail |
| What refers to it (12), collections that hold it (13) | well | `referrers(id, …)`, `collectionsOf(id, …)`, each item typed as `RpAggregate` so that the client can select fields | `collaboration.referrer_page` (`:160`), `collaboration.collections_of` (`:198`) | medium: the `hidden_count` and the typed items | Access: following a referrer to its aggregate must go through the same checked read as a followed reference does today. Cost: each followed item counts in the budget | cannot show "used by" |
| Members of any class (11) | well | `members(id, deep, …)` → items typed as `RpAggregate` | `collaboration.members` (`:178`) | small | as referrers | one page query per member class |
| Read comments (15) | well | `comments(target: ID!, …)` → comments with authors and audience roles | `collaboration.thread` (`:237`) | medium | **Access: comments are filtered by audience role**; the GraphQL type must not offer a second way to a comment. Cost: comment bodies are free text, so the answer-size bound matters here | no discussion in the client |
| Comment or reply (16) | well | `comment(target: ID!, input: RpCommentInput!)`, one mutation for all classes | `collaboration.comment` (`:208`) | medium | Access: the need is `annotate`, not `modify`; it must be decided by the same gate. Setting: under `allow_writes` or its own switch (question 5) | no discussion in the client |
| Set assignees (17), take or drop (18) | well | `assign<T>(id, version, assigned_to)`, `take<T>(id)`, `drop<T>(id)` for classes under an assignable workflow | `collaboration.assign` (`:295`), `.take` (`:312`), `.drop` (`:319`) | medium | Access: the service decides who may assign; the gate is `read`. Keep both | cannot hand work over |
| Who can be assigned (20) | well | `assignable(limit, offset)` | `kit.assignable` (`E/kit_collaboration.py:98-131`) | small | **Access: it lists principals and their roles**, so it exposes people; same need as REST (read the tenant) | types user ids by hand |
| Lookup (38), search (39) | well | `lookup(text, types, limit)`, `search(text, types, lang, limit, offset)` → items typed as `RpAggregate` | `kit.lookup` (`E/kit_lookup.py:40-65`), `kit.search` (`:73-111`) | medium: the items are summaries today, a typed item needs a read | Cost: search already bounds itself (8 words, a window of 1,000). Following each hit to a full aggregate adds reads, counted in the budget | no search box |

A natural fit that REST cannot offer: a hit, a referrer or a member is a typed aggregate whose fields
the client selects in the same request.

### 3.3 Files

| Gap (rows) | Fit | Shape | Reuses | Size | Risks | Without it |
|---|---|---|---|---|---|---|
| Download (22) | not at all for the bytes; well for a pointer | a field `content_url` on file types, the REST address of the content | none; the address is the route's | small | Access: the address must give no access by itself; the REST route still checks the token | builds the address by convention |
| Upload and replace content (21, 23) | with difficulty | (a) the multipart extension to GraphQL, or (b) a mutation that answers an upload address, then an upload to REST | `kit.upload` (`E/kit_files.py:71`) for (a) | large for (a): a second request format, CSRF exposure, streaming through the GraphQL body limits. (b) is small, but it is REST with a detour | Cost and security: see section 4 | uploads over REST, which is what every framework read advises |
| Change the file's document (24) | well | `update<T>` for file classes | `kit.change_document` (`E/kit_files.py:119`) | medium: a second write call behind the same mutation shape | Access: same need (`modify`) | changes metadata over REST |
| Delete a file (25) | well | `delete<T>` for file classes | `kit.remove_with_files` (`E/kit_files.py:172`) | small | Data loss: the bytes go too; same as REST, same `allow_deletes` | deletes over REST |

### 3.4 Batch, dump and restore

| Gap (rows) | Fit | Shape | Reuses | Size | Risks | Without it |
|---|---|---|---|---|---|---|
| Atomic batch (34) | with difficulty | `transaction(operations: [RpOperation!]!)`, each operation a one-of input over the per-class create, update and delete inputs | `write_planned` → `aggregates.write_all` (`E/kit_writes.py:70-91`, `S/aggregates.py:266`) | large: REST's batch *replaces*, GraphQL *updates named slots*, so the merge must run inside the one transaction; the one-of input roughly doubles the input types; every operation needs its parity rows | Cost: up to 500 writes in one request against a budget of 1,000 aggregates. Breaking: none. Semantics: a client may expect several mutation fields to be atomic; they are not, and this would add a second, different form | uses `rp-transactions` on REST, as the present docs say |
| Dump (35), restore (36) | not at all | — | — | — | A gzipped archive of up to 1 GiB in a JSON answer is not workable; restore creates a tenant, so it is also across tenants | REST |
| Streamed listing (2) | not at all in the present transport | — | — | — | GraphQL's incremental delivery is not in `graphql-core`'s stable API (*not verified*) | pages by cursor, which is covered |

### 3.5 Administration

The GraphQL endpoint lives inside one tenant (`/{tenants}/{t}/rp-graphql`), and "one request stays
inside one tenant" is recorded in ADR-020. So administration splits in two.

| Gap (rows) | Fit | Shape | Reuses | Size | Risks | Without it |
|---|---|---|---|---|---|---|
| Inside one tenant: grants (31, 32), rename (33), root document (28, 29), delete the tenant (30) | well | `grants`, `setGrants(version, input)`, `renameTenant(version, label)`, `tenant`, `updateTenant`, `deleteTenant(version)` | `tenancy.records.get`, `kit.set_grants` (`E/kit.py:446`), `tenancy.rename`, `tenancy.delete` (`rdf_persistence/tenancy/services/tenancy.py:275,294`) | medium each, large together: the tenant root is deliberately not a served class today | **Access: the highest risk in this report.** These need `administer`. An endpoint that is switched on for readers would carry the calls that change who may read. It needs a switch of its own, and the schema would show administration types to every caller who can introspect | administers over REST |
| Prefix registry (40–43) | well | a small CRUD on `RpPrefix` | `collaboration.prefixes` (`rdf_persistence/prefixes/services/prefixes.py:220-247`) | small to medium | Access: `modify` on the tenant; low | REST |
| Across tenants: list (26), create (27), restore (36) | not at all in the present endpoint | would need a second endpoint above the tenants | `tenancy.records.visible_tenants`, `tenancy.create` | large, and an architecture decision | It reverses a recorded consequence of ADR-020 | REST |

### 3.6 Formats and documents

| Gap (rows) | Fit | Why |
|---|---|---|
| RDF representations and JSON-LD bodies (X1) | not at all as typed data; with difficulty as a text field `rdf(format:)` | ADR-020 already decides: "A client that thinks in RDF terms uses the gated SPARQL endpoint". A text field would bypass the typed contract |
| Context, shapes, workflows (44–46) | not needed | They are public files with no token. GraphQL's counterpart of the contract is its schema. A client that wants the workflow's edges for one aggregate is better served by `allowed_actions` (3.1) |

## 4. How comparable frameworks treat the hard ones

The archived lessons (`graphql-read-write/inputs/seeds/framework-lessons-2026-12-25.md`) already
cover mutation shapes, error forms, versions, filters, paging, limits on depth, subscriptions and
transactions; L-8 and its section 14 stand (mutation fields are no transaction; Ontotext and TopBraid
chose otherwise). What follows is new and was read on 2026-12-27. The quotations came through a fetch
tool that summarises, so the wording should be checked against the page before it is cited in a
record.

**File transfer.** All sources point the same way: keep the bytes out of GraphQL.

- graphql.org: "The most secure and scalable approach is to avoid uploading files through GraphQL
  entirely"; it names CSRF, leaked streams and oversized payloads as the risks of multipart.
  <https://graphql.org/learn/file-uploads>
- Hot Chocolate implements multipart uploads and still advises a mutation that authorises, then an
  upload to a dedicated address; for downloads, "serve files through a different HTTP endpoint" and
  give its URL as a field.
  <https://chillicream.com/docs/hotchocolate/v15/server/files>
- Strapi, a generated GraphQL beside REST: "The GraphQL API does not support media upload", use the
  REST upload; metadata can be changed by mutation. <https://docs.strapi.io/cms/api/graphql>
- Shopify: `stagedUploadsCreate` answers upload targets, the client uploads there, then names the
  result in a second mutation.
  <https://shopify.dev/docs/api/admin-graphql/latest/mutations/stagedUploadsCreate>
- *Lesson:* a `content_url` field and metadata mutations; the bytes stay on REST.

**Bulk work.**

- Hasura runs the mutation fields of one request "sequentially in a single transaction" and rolls
  all back on a failure. <https://hasura.io/docs/2.0/mutations/postgres/multiple-mutations/>
- Shopify does large volumes outside the request: a staged JSONL file run by
  `bulkOperationRunMutation`, each line "validated and executed independently", so not atomic.
  <https://shopify.dev/docs/api/usage/bulk-operations/imports>
- Hasura lists its database dump as a separate API beside GraphQL.
  <https://hasura.io/docs/2.0/api-reference/metadata-api/index/>
- *Lesson:* an atomic batch in GraphQL exists (Hasura, Ontotext) but only as that product's stated
  rule for every request. Nobody read here offers both forms. Dumps are a separate endpoint.

**History.**

- TopBraid EDG gives change history a GraphQL schema of its own beside the data schema.
  <https://docs.topquadrant.com/8.4/graphql/queries.html>
- Hygraph has a system field `history` on each model, with the revision and its date.
  <https://hygraph.com/docs/api-reference/schema/system-fields>
- GitHub serves its audit log over GraphQL, in part: "you can't retrieve Git events using the GraphQL
  API. To retrieve Git events, use the REST API instead".
  <https://docs.github.com/en/enterprise-cloud@latest/organizations/keeping-your-organization-secure/managing-security-settings-for-your-organization/reviewing-the-audit-log-for-your-organization>
- *Lesson:* history over GraphQL is established, as a read-only, paged read.

**Administration.**

- Hasura: a separate endpoint, "primarily intended to be used as an `admin` API", which can be
  switched off. <https://hasura.io/docs/2.0/api-reference/metadata-api/index/>
- Ontotext Semantic Objects, the closest RDF neighbour: schema and access administration sit on REST
  paths beside `/graphql`, and access data is hidden from GraphQL by default.
  <https://platform.ontotext.com/semantic-objects/5.1/administration.html>
- *Lesson:* the model-driven and RDF products keep administration off the data schema.

**Size of an answer and number of conditions.**

- Ontotext bounds the objects a query may return (`graphql.query.maxObjectsReturned`), estimated
  before it runs. <https://platform.ontotext.com/semantic-objects/5.1/administration.html>
- Shopify: "Requests return an error if an input array exceeds 250 items".
  <https://shopify.dev/docs/api/usage/limits>
- GitHub: page sizes of 1 to 100, at most 500,000 nodes per call, a 10-second limit.
  <https://docs.github.com/en/graphql/overview/rate-limits-and-query-limits-for-the-graphql-api>
- AWS AppSync: 5 MB per answer of a resolver, 30 seconds.
  <https://docs.aws.amazon.com/general/latest/gr/appsync.html>
- *Lesson:* the common bounds are page size, object count, request size and time. A bound on the
  bytes of an answer is rarer (AppSync). Only Shopify states a cap on the length of an input list;
  no page read caps the number of filter conditions as such.

## 5. The limits to settle first

Each new family in section 3 adds free text to answers (comments, history) or a new list argument.
So the two open limits grow with the scope. Both are recorded in
`graphql-read-write/evidence/acceptance-report.md`, section 7, and in issue 1285.

**1. No cap on the number of "contains" conditions.** Confirmed in the code: the listing caps values
per any-of (50), ids (50) and path length (3) (`rdf_persistence/persistence/services/list_request.py:33,47`,
`list_parameters.py:29`), and nothing caps the contains texts or the slots of `q_in`. Issue 1285
measured 1,000 texts in 6.8 KB taking about 5 seconds in memory. It affects REST and GraphQL alike,
for a caller who may read the tenant.
*Proposed:* one cap in the shared listing, beside `MAX_VALUES`, so that both APIs refuse alike. Its
value is a decision; reusing 50 is the obvious candidate (*assumed*, not measured). It is a new
refusal on REST, so it needs an upgrade note.

**2. No bound on the size of a GraphQL answer.** Confirmed: the bounds are depth, root fields, 200
selected fields and 1,000 aggregates (`E/graphql_bounds.py:29-34`), and none on bytes; REST has none
either, but a REST answer is one document or one page. The gated SPARQL endpoint already has the
pattern: `max_result_bytes`, 10 MiB by default (`S/gated_sparql.py:86,165`).
*Proposed:* the same setting for GraphQL, checked on the serialised answer and on each subscription
message.

**3. Issue 1285.** Open, with findings of four stages, none critical. The ones that matter before
the surface grows:

- *Write path, read in the code and not reproduced:* a class with two unrelated served ancestors
  could be created through one and updated as the other (`E/graphql_mutations.py:89-98`); a stored
  move is reported as refused when the read after it fails; a part class with no writable slot may
  give an empty input type, which stops the start-up.
- *Event stream, shared with `rp-events`:* the lifetime is not checked while missed events are
  replayed; a busy tenant with hidden changes can keep a stream silent for longer than the
  keep-alive.
- *Copies that each new family would multiply:* "which reference may a filter cross" exists three
  times; "a stored aggregate as JSON with its class and version" three times; the rule for write
  forms three times. `tests/parity_world.py` has 997 lines, and every family of section 3 adds rows
  to it.
- The rest (names, test helpers, how-to wording) can wait.

*Proposed:* a stage 0 that settles limits 1 and 2 and the first three groups above, before any new
field.

## 6. Verdict and scope options

**Is full coverage possible?** No. Four things cannot be carried by a GraphQL answer, which is one
JSON document: file bytes, the tenant archive, the RDF representations and the streamed listing. And
three calls work above a tenant, where the endpoint does not live. Everything else can be added: 30 of the 38 missing capabilities (4 of them only as a pointer or a
handshake that ends on REST) and 4 of the 7 partly covered ones. For each the service call exists
already: nothing in section 3 needs a new store query or a new access rule.

**Is it sensible?** In part. What a user does *with documents* belongs in a serious second API, and
GraphQL does some of it better than REST (a search hit or a referrer with its fields in one request).
Administration and bulk work do not gain from GraphQL, carry the highest access risk, and are kept on
a separate endpoint by every comparable product read.

**What should stay REST only, and why:**

| Stays on REST | Why |
|---|---|
| File bytes, up and down (21–23) | binary streams; every source advises against GraphQL for them; GraphQL gives the address |
| Dump and restore (35, 36) | a streamed archive of up to 1 GiB; restore works across tenants |
| RDF representations, JSON-LD bodies (X1) | decided in ADR-020; the SPARQL endpoint serves this client |
| Streamed listing (2) | no stable streaming in the transport; the cursor covers the need |
| Public model documents (44–46) | public files; GraphQL's contract is its schema |
| List and create tenants (26, 27) | above the tenant; ADR-020 keeps a request inside one |
| Whole replace, `If-Match: *` (6, X2) | decided against, to prevent loss by omission |
| Tenant administration and grants (28–33), unless the owner chooses *full* | highest access risk, no gain, and the products read keep it apart |
| Atomic batch (34), unless the owner chooses *full* | a second, different transaction rule beside "each mutation commits alone" |

**The options.** No time estimates are given; sizes are those of section 3.

| | Lean | Balanced (recommended) | Full |
|---|---|---|---|
| Stage 0: limits and issue 1285 (section 5) | yes | yes | yes |
| Stage 1: finish aggregates: move for service-written classes, cascade delete, `allowed_actions` and `held_roles`, `content_url`, update and delete of file documents | yes | yes | yes |
| Stage 2: reads around an aggregate: history, moves and assignments made, referrers, collections, members, comments, who can be assigned | — | yes | yes |
| Stage 3: lookup and search with typed hits | — | yes | yes |
| Stage 4: collaboration writes: comment, assign, take, drop | — | yes | yes |
| Stage 5: prefix registry | — | — | yes |
| Stage 6: atomic batch mutation | — | — | yes |
| Stage 7: administration inside a tenant, behind a switch of its own, after an architecture change | — | — | yes |
| Stage 8: upload handshake (a mutation that answers the REST upload address) | — | — | yes |
| Route capabilities then covered or partly covered, of 46 (9 today) | 13 | 25 | 38 |
| Still REST only | all of collaboration, search, administration, batch, bytes | administration, prefixes, batch, bytes, archives, RDF, public documents | bytes themselves, archives, RDF, streamed listing, public documents, list and create tenants |

In every option the parity table (`tests/feature/graphql_parity.feature`) gains the rows of what is
added, and the same rule holds as before: no access, validation or version decision in a GraphQL
module.

**Recommendation: balanced.** Reasons:

1. It is the smallest scope with which a client can do everything a user does with documents over
   GraphQL alone, except sending and fetching bytes.
2. Every item reuses one existing service call, so the risk is in the shape and the limits, not in
   new logic.
3. It stops where the comparable products stop.
4. *Full* adds the three items with the worst ratio: the batch (large, and a second transaction
   rule), administration (highest access risk) and the upload handshake (REST with a detour). None
   has a known user. Each can be a later change when a client asks.

If the owner wants the least commitment until a client is named, *lean* is sound: it closes the gaps
inside the contract that ADR-020 already promises.

## 7. Questions only the owner can answer

1. **Who will use GraphQL first?** No consumer need is recorded for any gap; the generated React
   layer uses REST. *Recommendation:* name the client, or confirm that this is the toolkit's own
   need as for `graphql-read-write`. If no client is named, choose *lean* now and *balanced* when
   one is.
2. **Which scope: lean, balanced or full?** *Recommendation:* balanced.
3. **May the list of "stays on REST" be recorded as a decision?** ADR-020 says GraphQL is "a full
   API for aggregates"; comments, history and search stretch that wording, and administration
   leaves it. *Recommendation:* a small architecture change first, as was done before
   `graphql-read-write`, which widens ADR-020 to "aggregates and what hangs on them" and records
   what stays on REST. The fit check refused a development change that edits `architecture/` last
   time (`graphql-read-write/inputs/qa.md:10-22`).
4. **May the cap on "contains" conditions also refuse REST requests that pass today?**
   *Recommendation:* yes, with an upgrade note; the limit is useless if only one API has it.
5. **Do comments and assignments need a switch of their own, or do they come with `allow_writes`?**
   *Recommendation:* with `allow_writes`. They change no document, and a third switch is one more
   thing to get wrong. Administration, if ever added, gets its own.
6. **Is an atomic batch over GraphQL wanted at all?** *Recommendation:* no, until a client asks;
   keep the sentence of the docs that sends such a client to `rp-transactions`.

Not an owner question, for the shaper: root query fields by id, as recommended in 3.2, or fields
nested in each type.

## 8. What could not be verified

- **Nothing was run as a test.** Behaviour is read from the code. The schema and the route list were
  printed with the main checkout's Python environment (3.13) on this branch's code, because this
  worktree has no environment and `uv sync` was not allowed.
- **The golden OpenAPI document** dates from 2026-12-21. Its paths match the routes printed from the
  code today; its parameters and schemas were not compared one by one.
- **Not traced:** whether the limit on nodes per document applies to GraphQL writes; whether a
  GraphQL update and a REST replace record the same kind of activity (the parity table says so);
  the default size limit of a file class; the answers of `assignees/self`; whether FastAPI adds HEAD
  or range handling by itself.
- **The shapes in section 3 are sketches.** No type was written or printed. In particular, how a
  lookup hit (a summary today) becomes a typed aggregate, and the cost of the one-of input for a
  batch, are estimates from reading.
- **Sizes are judgements**, not measurements, and assume the present code structure.
- **Frameworks:** nothing was run. Quotations came through a summarising fetch. Not found or not
  readable: Hasura's own guidance on uploads, PostGraphile on uploads and limits, Directus's
  GraphQL pages, AppSync's own page on pre-signed uploads, TopBraid on file import and
  administration, Stardog on bulk and administration, the GraphQL-over-HTTP draft. Whether
  `graphql-core` has stable incremental delivery was not checked.
- **Other work in flight** was not read: pull requests 1041, 1200, 1210, 1211 and 1262 were out of
  bounds. By title, 1262 changes OpenAPI components; it may shift what "the generated OpenAPI
  document" says.
- **The consumer's repository** was not read, so "no consumer is recorded" means recorded *in this
  repository*.
- **A change folder without a proposal:** no repository check was run on this folder; a check may
  refuse it until the shaper writes `proposal.md`.
