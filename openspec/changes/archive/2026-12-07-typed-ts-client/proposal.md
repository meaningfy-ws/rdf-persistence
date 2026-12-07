<!-- Parents: backlog EPIC B7 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 6, approved by the owner 2026-12-04); the owner's
     option B (analysis/p6-generate-or-configure.md, § Owner's decision; AGENTS.md principle 2, "a
     typed client"); generator-boundary DEC-10 (the contract left to B7); split-the-api-kit DEC-6 to
     DEC-8 (the routes the client covers); reopens archive/2026-11-27-typescript-client (its DEC-5);
     capabilities rp-generation, rp-service-api ("The contract is published"). Seeds:
     inputs/seed.md, inputs/recheck.md. Questions: Q-B7-1 to Q-B7-5, answered (a) by the developer
     2026-12-04 (inputs/qa.md). -->

# EPIC: A typed TypeScript client

**Golden-thread parents:** backlog EPIC **B7** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 6), answering F-P5-003 (high, with F-P4-006) and F-P1B-020; the owner's option B, which names "a
typed client" among the generated contracts (AGENTS.md principle 2); `generator-boundary` DEC-10
(what B7 receives, and that a client part of the generator stays inside DEC-1's line);
`split-the-api-kit` DEC-6 to DEC-8 (the comment, assignee, file and dump routes); the requirement
"The contract is published" of `rp-service-api`.

**Need served (D-12):** a front end or a server-side adapter of a consumer calls every route the
service serves through typed calls, with the version headers, the problem responses and paging
handled once, instead of a hand-written service layer per page. The first consumer keeps a
hand-written layer of that kind (about 38 files and 5,700 lines by the review's count, P5 F-P5-003)
and may adopt the client page by page; its change names this change id when it does.

**The answers:** the developer answered Q-B7-1 to Q-B7-5 on 2026-12-04, option (a) each
([inputs/qa.md](inputs/qa.md)); each decision below cites its question as `(Q-B7-n (a))`.

**This reopens a closed change.** `archive/2026-11-27-typescript-client` was closed unbuilt on
2026-11-27 (its DEC-5): the calls were left to the consumer, and the developer set the rule that the
client's models come from the model, with no second source. Option B (2026-12-03) now names a typed
client among the generated contracts, so the calls half returns here (DEC-8). The rule still holds
(DEC-3, Q-B7-3 (a)): the client's types are the OpenAPI components, which the generator writes from
the same LinkML schema as the TypeScript interfaces, so both renderings come from the model; a drift
test fails the build when any component and the LinkML type of its name differ, `Page` the one
known difference, recorded with a todo.

## Appetite

**MEDIUM.** One new capability, the typed client: a runtime module the generator writes, a command
that writes the served OpenAPI document, the toy's client checked by type and run against the toy
service, and its docs. The generator gains one template and one configuration key; the library one
small command; neighbours are touched lightly. Two stages, one PR each.

## Why

The toolkit generates the TypeScript types and serves an OpenAPI document, but nothing joins them:
every client writes its own calls, its own `ETag` to `If-Match` handling, its own problem parsing,
paging and upload code (F-P5-003, F-P1B-020). A vibe-coder's agent writes that layer from scratch
for every page, and it is where versions are dropped and refusals misread. The platforms such a
developer would otherwise pick ship a typed client generated from the schema (F-P4-006). B6 has just
put every library feature behind a route in the document; this is the moment to give a client
every one of them, typed.

## Solution outline

1. **The document is the source of the calls** (DEC-1). The consumer writes its served OpenAPI
   document with `rp-openapi` (DEC-4) and renders it with openapi-typescript into a `paths` type;
   openapi-fetch makes every operation of that type a typed call, by path and method. A declined
   family or a route the service does not serve is a compile error, not a runtime 404.
2. **The toolkit's runtime module** (DEC-2, DEC-5). `rp-generate` writes `rp_client.ts` beside
   `rp_service.ts` when the entry asks for it: one function that makes a client for the consumer's
   `paths` (JSON only, bearer token), one error type carrying the `Problem`, and helpers for what a
   generic client cannot know: the version a read returned, the id a create minted, the pages of a
   listing, a multipart upload, a byte body.
3. **One model, two renderings, checked** (DEC-3). The bodies and answers are typed by the
   document's components, which the generator writes from the same LinkML schema as the TypeScript
   interfaces; a type test proves, for the toy, that each component and the interface of the same
   name are the same type.
4. **Proved against the toy** (DEC-7). The toy's client compiles strictly with negative cases, and a
   Node test drives the served toy over the in-memory fakes through every route family: tenants,
   aggregates, listings, versions, problems, comments, assignees, files, dump and restore.

The PLAN: [`design.md`](design.md) and [`tasks.md`](tasks.md).

## Key decisions

- **DEC-1 Generated from the served document, by mature tools** (Q-B7-1 (a); P-0008). The
  calls come from openapi-typescript (`paths` type) and openapi-fetch (runtime, about 6 kB, one
  dependency), the pair the developer's answer of 2026-11-06 pointed at ("generate from openapi doc")
  and the one CI already runs on the toy's document (`make typecheck-openapi-ts`). Calls are made by
  path and method, so FastAPI's default operation ids never become names. *Rejected:* hey-api
  `openapi-ts` (still 0.x at 0.99, function names from operation ids); orval (function names from
  operation ids, its own runtime and configuration, heavier); a toolkit template writing calls from
  the model (it would restate the routes the router builds at start-up, miss declined families and
  the consumer's own routes, and make us maintain a client generator).
- **DEC-2 Shipped by `rp-generate`, versioned with the wheel** (Q-B7-2 (a)). A new
  per-entry key `typescript-client` (boolean) makes `rp-generate` write `rp_client.ts` into that
  entry's TypeScript folder; it is allowed only on the entry that writes `rp_service.ts` (the one
  TypeScript entry, or the `toolkit-typescript` owner). The module comes from the installed toolkit,
  so its version is the toolkit's, recorded by the manifest, and `rp-generate --check` catches a hand
  edit. The consumer adds `openapi-fetch` to its own `package.json` at the version the module's header
  names. *Rejected:* an npm package published from this repository (a registry, a publishing
  pipeline and a second version line for about 150 lines; releases today are GitHub releases of the
  wheel); written always beside `rp_service.ts` (a consumer without openapi-fetch would stop
  compiling).
- **DEC-3 Types from the document's components, held equal to the LinkML types** (Q-B7-3 (a),
  stated explicitly by the developer). openapi-fetch types each body and answer from the components the generator writes from
  the LinkML schema; the LinkML interfaces stay the types an application names. A type test over the
  toy states, for every schema name both carry, that the two are mutually assignable; today 85 of 86
  are, and `Page` differs (inputs/recheck.md, the spike); `Page` is listed in the test as the one
  known difference, with a todo. This keeps the developer's rule of 2026-11-27 (models from the
  model, no second source) in substance: both renderings come from LinkML, and the check fails on
  any drift. *Rejected:* rewriting the `paths` type to point at the LinkML interfaces (a Node script
  of ours over openapi-typescript's `transform` hook, for no type the check does not already prove
  equal); no check.
- **DEC-4 `rp-openapi` writes the served document.** A library command, `rp-openapi
  <module>:<attribute> [--out <file>]`, imports the consumer's application as it serves, and writes
  its OpenAPI document as JSON (stdout without `--out`). *Rejected:* reading `/openapi.json` from a
  running service (needs the stores up in a build); a one-line `python -c` in the docs (shell
  quoting, no error message).
- **DEC-5 What the runtime gives, and only that.** `createRpClient`, `ApiError`, `orThrow`,
  `versionOf`, `memberIdOf`, `pages`, `upload`, `bytesBody` (design D-3). `fetch` only, ESM,
  browsers and Node 18 or later, plain JSON only, a token the caller supplies; all from the answers
  of 2026-11-06 the archived change recorded. *Rejected:* a client per resource (`books.create`),
  which only a generator over the model could write (DEC-1).
- **DEC-6 No React hooks here** (Q-B7-4 (a)). Hooks belong to the React layer B11 shapes;
  openapi-react-query (the same family, over the same client) is its candidate. *Rejected:* hooks
  now (a second dependency and a cache policy no story has asked for yet, R-0021).
- **DEC-7 Proved by type and by run, without containers** (Q-B7-5 (a)). `make
  typecheck-client` compiles the runtime, the toy's `paths` and type tests with negative cases; an
  integration test starts the toy service over the fakes on loopback (uvicorn, a new development
  dependency) and runs the Node tests against it; `make test-client` and a CI job `client` run both.
  *Rejected:* the container lane over Fuseki (a client sees nothing a store changes); a type check
  only (headers, multipart and problems unproved).
- **DEC-8 Reopens `typescript-client`.** The archived change's DEC-5 (closed unbuilt, 2026-11-27,
  "the calls half is the consumer's own") is reversed by option B; its accepted answers (`fetch`,
  plain JSON, ESM, an iterator over pages) stand, its "versioned package" becomes DEC-2. Its spec
  delta was never merged; this change adds the capability anew.
- **DEC-9 Coverage is every JSON operation of the document.** Every operation is callable by
  construction; the run tests call at least one route of each family (design D-6). An answer the
  client cannot type as JSON (the event stream, Turtle and the other RDF media, NDJSON listings) is
  left to `fetch` or `EventSource`; a byte answer (file content, a dump) is read with `parseAs:
  "blob"`. An offset-paged listing (a thread, an assignment history, a search) is read call by call
  with `limit` and `offset`, not through `pages` (design DD-2); search joins the run families when it
  is on `develop` at stage 2. *Rejected:* typing the RDF media (a JSON-LD library in the browser, the archived
  change's rabbit-hole).
- **DEC-10 Opt-in, not breaking.** Without `typescript-client` nothing a consumer generates changes.
  The first consumer adopts the client page by page or not at all; this change edits nothing of it.

## Rabbit-holes

- **Naming calls.** Readable function names need operation ids the router sets; path-based calls
  need none. Not here.
- **A second type source.** The components and the LinkML interfaces must not drift; the check is
  the fence (DEC-3), not a mapper.
- **Binary parts.** openapi-typescript renders `format: binary` as `string`; the `upload` and
  `bytesBody` helpers hold the one cast, so no call site does (design D-3).
- **The browser's CORS.** A browser on another origin needs the deployment's CORS settings; the
  client does nothing about it.
- **Build order.** Stage 1 now; stage 2 after B6 stage 5 (Dependencies below).

## No-gos

- No React hooks, components, forms or stores (B11).
- No login flow, token storage or refresh: the caller supplies the token.
- No JSON-LD processing, Turtle or other RDF parsing in the client; no typed event stream.
- No npm package, no publishing to a registry.
- No change to the OpenAPI document, the routes, the operation ids or the generated types, but
  what DEC-3's check finds and the stage fixes, each named in the PR.
- No client in another language.
- No edit to the first consumer, and no consumer term in package code, tests or pages.

## Dependencies and position

Seventh in the backlog's order, made the priority by the owner on 2026-12-06. Merged on `develop`
before each stage:

- **Stage 1:** nothing left. B10 (`generator-boundary`, `library_interface.py`) merged on
  2026-12-05. The wait for B6 stage 3 is dropped (owner, 2026-12-06, design DD-1): B6 stage 3
  changes the golden document by two descriptions only and shares no file with stage 1; the stage
  rebases over B6 and search as they merge and re-runs `make typecheck-client`.
- **Stage 2:** B6 stage 5 (files and dump; stage 4 brings comments and assignees). B3
  (`faster-tests-and-ci-lanes`) merged on 2026-12-05.

B11 (React layer) and B17 (the first React tutorial, G2) build on this change.

---

## What Changes

- `rdf_persistence_generation/model/rp_generation.yaml`: the per-entry key `typescript-client`
  (generated config); `rdf_persistence_generation/config.py`: its refusals.
- New `rdf_persistence_generation/templates/typescript/rp_client.ts.jinja`; the TypeScript step
  writes `rp_client.ts` for an entry with the key.
- New `rdf_persistence/api/entrypoints/openapi_dump.py` and the script `rp-openapi` in
  `pyproject.toml`.
- The toy: its domain entry sets `typescript-client = true`; `web/src/domain/generated/rp_client.ts`
  (generated).
- New `tests/client/` (a Node project: `package.json`, `package-lock.json`, `tsconfig.json`, the
  type tests and the run tests); new `tests/integration/client/test_typescript_client.py`;
  `uvicorn` in the development group.
- `Makefile`: `typecheck-client` (in `check-types`), `test-client` (in `check-all`); `typecheck-ts`
  leaves `rp_client.ts` out. CI: a job `client`.
- Docs: new `howto/typescript-client.adoc` and `reference/typescript.adoc` (G3 and G7 of the
  review's docs plan), `questions.adoc`, `howto/generate.adoc` (the key), `architecture/api.adoc`
  (the client row of the path table); `CHANGELOG.md`.

## Capabilities

### New Capabilities

- `rp-typescript-client`: the generated client runtime, the served document it is built from, the
  rules it keeps (versions, problems, paging, uploads) and how it is proved.

### Modified Capabilities

- `rp-generation`: ADDED "A TypeScript target may hold the client runtime"; ADDED "The components
  follow the LinkML types" (stage 1, DD-9, G-1).
- `rp-service-api`: MODIFIED "The contract is published" (stage 1, DD-8, DD-9: listing pages on
  `PagePosition`; a bookkeeping slot a class requires is documented); MODIFIED "A listing pages by
  cursor" and "The contract shows summaries, cursors, the stream and the lookup" (stage 2b, task
  2.6, DD-11: a full listing pages by cursor too).
- `rp-catalogue`: MODIFIED "A cursor walks a listing without repeating or skipping" (stage 2b, task
  2.6, DD-11, RISK-13).

## Impact

`rdf_persistence_generation/{model/rp_generation.yaml, config.py, steps.py,
extensions/typescript.py, templates/typescript/}` and what `make generate` writes from them (every
`rp-manifest.json`); `rdf_persistence/api/entrypoints/openapi_dump.py`; `pyproject.toml`,
`uv.lock` (uvicorn, dev only); `tests/fixtures/library/pyproject.toml` and its regenerated
TypeScript; `tests/client/`, `tests/integration/client/`, `tests/generator/unit/`,
`tests/unit/api/`; `Makefile`; `.github/workflows/ci.yaml`; `tests/audit/scenario-map.csv`; the
docs above. Node becomes part of one more lane (the toolkit's CI already runs Node for
`check-types`). A consumer is unchanged unless it sets the key.

Added in stage 1 by the owner's decisions DD-8 and DD-9, which every consumer sees: the abstract
`PagePosition` in `rp_persistence_services.yaml` (`Page` extends it; its Python fields unchanged)
and listing pages built on it in the served document (`api/entrypoints/openapi.py`,
`catalogue_openapi.py`); `rdf_persistence_generation/components.py` (`Any` unconstrained, a
required bookkeeping slot documented, abstract components open) and the TypeScript step (a slot
fixed to one string typed as its literal).

## Reconciliation (final)

| Shaped | Delivered | PR |
|---|---|---|
| The key `typescript-client` and its refusals (DEC-2, D-2) | as shaped; the refusal returns at once without the key (DD-5) | #911 |
| `rp_client.ts` (DEC-5, D-3) | as shaped; `pages` generic over the page, typed items (DD-8) | #911 |
| `rp-openapi` (DEC-4, D-4) | as shaped; any import failure is exit 1 | #911 |
| Types: components with a drift test, `Page` the one known difference (DEC-3, D-5) | no known difference left: the document changed to agree (DD-9); `Grant`, `GrantSet` checked one way | #911 |
| Not shaped: the listing pages' base | `PagePosition` (DD-8), so `pages` can type items | #911 |
| The type lane and CI job `client` (DEC-7, D-7) | as shaped | #911 |
| The run tests against the served toy (DEC-7, D-6) | split in two (DD-10): server, run, problems and paging in 2a; B6's families (comments, assignees, files, tenant dump and restore) in 2b, on the loopback toy | #925, #952 |
| Docs (D-8) | as shaped, with stage 1's review items W-4 and S-6; B6's families in 2b | #925, #952 |
| Not shaped: full listings by cursor (DD-11, RISK-13) | a full listing pages by cursor through one `cursor_page`; A-1 fixed (a keyset page counted graphs, not roots) | #952 |

Shaped and not delivered: none. Left as follow-ups, outside B7, in [`tasks.md`](tasks.md) §
Open issues: readable call names, React hooks (B11), a one-command `rp-openapi` mode, NodeNext
import suffixes, a bare `next(...)` in `_counted_roots`, listing paths with no library caller.
