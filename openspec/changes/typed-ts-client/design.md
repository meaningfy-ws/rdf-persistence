> Derives from: EPIC `typed-ts-client` (proposal.md), backlog B7 of the toolkit critical review.
> Decisions DEC-1 to DEC-10 are the EPIC's ([proposal.md#key-decisions](proposal.md#key-decisions));
> D-1 to D-9 below are the PLAN's. Q-B7-1 to Q-B7-5 are answered by the developer, option (a)
> each, 2026-12-04 ([inputs/qa.md](inputs/qa.md)). Clarity gate:
> [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Re-checked on `develop` at `e9d227672` ([inputs/recheck.md](inputs/recheck.md)): the TypeScript
step writes types only; the toy's OpenAPI document is pinned as a golden
(`tests/fixtures/library/golden/openapi/openapi.json`, 123 operations). CI's `make
typecheck-openapi-ts` runs openapi-typescript 7.13.0 and `tsc --strict` on the document it dumps
live from the toy service (`Makefile:241-246`), not on the golden; `make typecheck-client` (D-7) is the
first check that reads the golden. The planner's
spike (same file, last section) settled four facts the design rests on: openapi-fetch 0.17 filters
media types by its second type parameter; a required `If-Match` is a required typed header; 85 of
the 86 schema names the document and the LinkML TypeScript share are the same type (`Page` is not);
`format: binary` renders as `string`.

Re-checked again on `develop` at `0c742fcb0` (2026-12-06), after B3, B4, B5, B10, split-the-themes
stage 1 and 0.35.0 merged, with B6 stage 1 and search stage 1 on branches; the drift is folded in as
DD-1 to DD-4 (§ Delivery decisions) and the line anchors below are the new ones. The golden
document is unchanged since `e9d227672` (74 paths, 123 operations, 117 schemas, `Page` as before);
B6's "OpenAPI split" splits code modules (`tenant_openapi.py`, `aggregate_openapi.py`), not the
document, which stays one file at the same path (B6 DD-5, on its branch). B6 stages 2 to 5 and
search stage 2 are plans; each stage's task 0 re-reads them.

## Goals / Non-Goals

**Goals:** a consumer gets a typed call for every JSON operation its service serves, with three
commands it already has or gets here; the version, the problem, paging and uploads handled by one
generated module; the toy's client compiled with negative cases and run against the served toy.

**Non-Goals:** the EPIC's no-gos; readable per-resource function names; React hooks; a published
package.

## Decisions

### D-1

**The consumer's pipeline** (DEC-1, DEC-2, DEC-4). Three commands, in this order, each rerun when its
input changes:

| Step | Command | Writes | Rerun when |
|---|---|---|---|
| 1 | `rp-generate` (with `typescript-client = true` on the entry) | the TypeScript types and `rp_client.ts` | the schema or the toolkit changes |
| 2 | `uv run rp-openapi app:app --out web/openapi.json` | the served OpenAPI document | the schema, the toolkit or `install_service`'s arguments change |
| 3 | `npx openapi-typescript web/openapi.json -o web/src/api/paths.ts` | the `paths` type | step 2's output changes |

The consumer's own front end then holds:

```ts
import { createRpClient } from "./domain/generated/rp_client";
import type { paths } from "./api/paths";
export const api = createRpClient<paths>({ baseUrl: "/api", token: () => session.accessToken });
```

The how-to (D-8) gives steps 2 and 3 as one `make` target and a CI line that fails when the
committed `paths.ts` differs from a fresh run.

### D-2

**The key `typescript-client`** (DEC-2). In `rdf_persistence_generation/model/rp_generation.yaml`,
a slot `typescript_client` beside `toolkit_typescript` (`:1162`): boolean, absent is false, title
"TypeScript client runtime", TOML key `typescript-client`, no `cli_flag` annotation (as
`toolkit_typescript`, `:1162-1171`: `cli.py:31-34` adds every flagged slot as a value option, and
the key relates entries to each other), listed in the target class's slots after
`toolkit_typescript` (`:32`). `make generate` writes it into
`GenerationTarget`. `config.py` refuses, before any step runs, in a new `_refuse_client_owner(targets,
project)` called by `_toml_entries` (`:189`) right after `_refuse_toolkit_owner` (def `:145`, call
`:207`), with `ConfigError`
(`exceptions.py:11`), in the wording of the existing refusals:

| Case | Message |
|---|---|
| key set, `typescript` absent | `<schema>: typescript-client needs typescript on the same [[tool.rp-generate]] entry in <project>` |
| two or more TypeScript entries, key on one without `toolkit-typescript` | `<schema>: typescript-client goes on the entry with toolkit-typescript = true in <project>, whose folder holds rp_service.ts` |
| key on two entries | `typescript-client is set on <a>, <b> in <project>: set it on one` |

The TypeScript step (`steps.py:267` `_write_typescript`) adds one `GeneratedFile`,
`rp_client.ts`, rendered from `templates/typescript/rp_client.ts.jinja`, when the run's target sets
the key; it is a manifest output like every other file, so `rp-generate --check` reports an edited
or missing copy. `index.ts` does not export it (an application imports it by path, and a project
that sets the key is the only one whose index would need openapi-fetch). `rp_client` becomes a
reserved module name, as `rp_service` is: a constant `CLIENT_MODULE = "rp_client"` beside
`SERVICE_MODULE` (`extensions/typescript.py:63`) joins `reserved_modules` (`:337`), so a schema
module of that name fails with the existing "reserved by the served types" message (`:372`).

### D-3

**The runtime module** (DEC-5). The template is static text but for one header line; it imports
`createClient` and its types from `openapi-fetch` and `Problem` from `./rp_service`. Its whole
public surface:

| Export | Signature (abridged) | Does |
|---|---|---|
| `JsonMedia` | `"application/json" \| "application/problem+json"` | the media filter: answers and refusals typed as JSON only (spike) |
| `RpClientOptions` | `{ baseUrl: string; token?: () => string \| undefined \| Promise<string \| undefined>; fetch?: typeof fetch }` | |
| `createRpClient` | `<Paths extends {}>(options) => Client<Paths, JsonMedia>` | `createClient<Paths, JsonMedia>({ baseUrl, fetch })`, plus one middleware: `onRequest` sets `Authorization: Bearer <token>` when `token()` gives one and the request has none |
| `ApiError` | `class extends Error { readonly status: number; readonly problem?: Problem }`, `constructor(status: number, body: unknown, message?: string)` (as shipped; amended at task 2.4b) | thrown by `orThrow`; `problem` set when the body has `type`, `title` and `status` |
| `orThrow` | `<T>(result: { data?: T; error?: unknown; response: Response }) => T` | returns `data`; on `error`, throws `ApiError(response.status, error)`; a 204 returns `undefined as T` |
| `versionOf` | `(response: Response) => string` | the `ETag` header as sent (quoted); throws `ApiError(status, undefined)` with message `no ETag on <url>` when absent |
| `memberIdOf` | `(response: Response) => string` | the last path segment of `Location`, URI-decoded; throws when absent |
| `pages` | `<T>(call: (cursor: string \| undefined) => Promise<{ data?: { items: T[]; next_cursor?: string; next_offset?: never }; error?: unknown; response: Response }>) => AsyncGenerator<T[]>` | calls with `undefined`, yields `items`, follows `next_cursor` until absent; an error throws as `orThrow` does. **Only for the cursor-paged listings whose page is `items` plus `next_cursor`** (aggregate and tenant listings, `Page`); a thread (`ThreadPage`, items in `comments`) or an assignment history (`AssignmentPage`, items in `assignments`) is offset-paged (split-the-api-kit D-8) and read call by call with `limit` and `offset`: the type of `call` refuses them at compile time, since their pages have no `items`. The golden's other pages without `items` (`CollectionPage`, `ReferrerPage`, `TransitionPage`) are refused the same way. A search page (`SearchPage`, `items` and `next_offset`, search D-1) is offset-paged too: `next_offset?: never` refuses it (DD-2), so `pages` cannot stop silently after its first page (error matrix). `LookupPage` (`items`, no cursor) is accepted and yields one page. The golden's listing pages are `allOf` `Page` plus `{items: X[]; next_cursor?}` (`BookSummaryPage`), which openapi-typescript renders as an intersection; TC-1.4-12 proves `T` infers as `X` there |
| `upload` | `(file: Blob, fileName: string, document?: object) => { body: never; bodySerializer: (body: unknown) => FormData }` | the init fragment for a multipart call: `body` is the object `{ file, fileName, document }` cast to `never` (never `undefined`: openapi-fetch runs the serializer only for a defined body, `index.mjs:50`), the serializer returns a `FormData` with parts `file` (with its name) and, when `document` is given, `document` (`JSON.stringify(document)` as a `Blob` of type `application/json`); openapi-fetch then leaves `Content-Type` to `fetch`, which sets the boundary (`index.mjs:61-62`); the one cast of `format: binary`. The create (`POST` on a file class) sends both parts; the content replace (`PUT {member}/content`, split-the-api-kit D-7) sends the parts its operation names, which task 2.0 reads: `document` is optional for that reason |
| `bytesBody` | `(bytes: Blob) => { body: never; bodySerializer: (body: unknown) => Blob; headers: { "Content-Type": string } }` | the init fragment for a raw byte body (a restore): `body` the blob, the serializer returns it, `Content-Type` the blob's type or `application/octet-stream`; a header the caller sets wins over openapi-fetch's JSON default (`index.mjs:59-68`; spike 2 in inputs/recheck.md) |

The header line is `// Generated by rp-generate (typescript-client); tested with openapi-fetch
<pin>. Do not edit.` with `<pin>` the version in `tests/client/package-lock.json`, held by one
constant `OPENAPI_FETCH_PIN` in `extensions/typescript.py` and a unit test comparing it with the
lock (D-7). The toolkit's own version is not written into the file: it would change the toy's output,
and stale every manifest, at each release bump; the wheel that wrote it is the version. No other
generated text varies, so two runs write the same bytes (PD-19).

A call site, for the record of what a consumer writes:

```ts
const created = await api.POST("/libraries/{t}/books", { params: { path: { t } }, body: draft });
orThrow(created);
const id = memberIdOf(created.response);
const read = await api.GET("/libraries/{t}/books/{aggregate_id}", { params: { path: { t, aggregate_id: id } } });
const book = orThrow(read);                       // typed as the document's Book
const version = versionOf(read.response);
orThrow(await api.PUT("/libraries/{t}/books/{aggregate_id}", {
  params: { path: { t, aggregate_id: id }, header: { "If-Match": version } },
  body: { ...book, label: "Dune Messiah" },
}));
```

### D-4

**`rp-openapi`** (DEC-4). New `rdf_persistence/api/entrypoints/openapi_dump.py`, `main(argv:
Sequence[str] | None = None) -> int`, script `rp-openapi = "rdf_persistence.api.entrypoints.
openapi_dump:main"` in `pyproject.toml` `[project.scripts]` (no extra needed). Arguments:
`<module>:<attribute>` and optional `--out <file>`. It puts the working folder first on
`sys.path` (as uvicorn does), imports the module, takes the attribute, calls its `openapi()` and
writes `json.dumps(document, indent=2)` plus a newline, the form `tests/dump_openapi.py` writes.
Exit 0 on success; 2 for a usage error (argparse); 1, with one line on stderr naming the cause, when
the module does not import (`rp-openapi: cannot import <module>: <error>`), the attribute is missing,
or it has no callable `openapi`. It imports no library module (an entrypoint of the `api` theme, no
new import-linter contract).

### D-5

**Types: one model, two renderings** (DEC-3). `tests/integration/client/test_typescript_client.py`
holds `test_each_component_is_the_linkml_type_of_its_name`: it reads the component names of the
golden document and the names `export interface|type <Name>` of only those files of the toy's
`web/src/domain/generated/` that its `index.ts` re-exports (the `export * from "./<module>"` lines;
the `values/` folder is another target's and is not re-exported there), writes
`tests/client/types/conformance.gen.ts` (git-ignored, so the `tsconfig.json` of D-7 resolves its
imports) holding `import type { components } from "../paths.js";`, `import type * as G from
"../../fixtures/library/web/src/domain/generated/index.js";` and one line
`const _<Name>: Same<components["schemas"]["<Name>"], G.<Name>> = true;` per shared name, the lines
sorted by name so two runs write the same file (`Same` is mutual assignability, the spike's `Eq`),
and runs `tsc --strict` on it. `KNOWN_DIFFERENCES =
{"Page": "items Any[] and an optional type in the component; unknown[] and no type in rp_service.ts"}`
is skipped and reported; the test fails if a known difference has become equal (the entry is stale)
or if any other name differs, naming it. The spike counted 86 shared names over the domain and
`values/` folders together; task 1.4 records the count over the re-exported files (TC-1.4-3).

### D-6

**What the run tests prove** (DEC-7, DEC-9). Node's built-in runner (`node --test`), files in
`tests/client/run/`, compiled by `tsc -p tests/client/tsconfig.json` (emitting) to
`tests/client/out/` (D-7).
The base URL and the bearer tokens come from the environment the pytest test sets
(`RP_BASE_URL`, `RP_TOKENS` as JSON `{caller: token}` for `owner`, `other`, `restorer`, D-7).
Each test creates its own tenant, so the files share the server without sharing data. One file per family:

| File | Calls (toy routes) | Proves |
|---|---|---|
| `aggregates.test.ts` | create tenant, `POST`, `GET`, `PUT` with `If-Match`, `DELETE` a book | `memberIdOf`, `versionOf`, `orThrow`, the token middleware |
| `problems.test.ts` | stale `If-Match`; `PUT` without it (sent untyped, `as never`); a missing id; `other`'s `PUT` as `reader`; a body missing `label` | `ApiError` with `status` 409, 428, 404, 403, 422 and `problem.type` the document's |
| `listing.test.ts` | five books, `GET …/books?limit=2` through `pages`; a filter `genre` | three pages of 2, 2, 1; the filter's count |
| `discussion.test.ts` | `POST …/{id}/comments` as `commenter` (DD-3), `GET …/{id}/comments` | the thread holds the comment (B6 D-7); the create's `Location` is `{member}/comments`, so the test reads the comment from the 201 body, not through `memberIdOf` |
| `assignees.test.ts` | `PUT …/{id}/assignees` with `If-Match` on a book, under the fixture's assignable review workflow (DD-3), `GET …/{id}/assignments` | a new `ETag`; the assignment listed |
| `search.test.ts` (only when search is on `develop` at task 2.0, DD-2) | the search route, call by call with `limit` and `offset` | the hits of two pages; `pages` does not accept the call (a `@ts-expect-error` line) |
| `files.test.ts` | `POST …/scans` through `upload`, `GET …/{id}/content` with `parseAs: "blob"`, `PUT …/{id}/content` through `upload` with `If-Match`, `DELETE` | the bytes read back equal the bytes sent; the file name kept; the replace gives a new `ETag` and the new bytes |
| `tenant-dump.test.ts` | `GET /libraries/{t}/dump` as blob, `POST /libraries/restore` through `bytesBody` | the restored tenant lists the same books |

### D-7

**The lane** (DEC-7). `tests/client/` is a Node project: `package.json` (private, `"type":
"module"`, devDependencies `openapi-fetch` 0.17.0, `openapi-typescript` 7.13.0, `typescript` 5.9.3,
`@types/node` at a 20.x version), `package-lock.json`, and one `tsconfig.json`: `strict`, `target`
and `module` `ES2022`, `moduleResolution` `Bundler` (no CommonJS detection for the generated files
under `tests/fixtures/`, which have no `package.json`), `rootDir` `..` (the `tests/` folder),
`outDir` `out` (`tests/client/out/`, git-ignored), `paths` mapping `openapi-fetch` to
`./node_modules/openapi-fetch`, `lib` `ES2022` and `DOM`, `types` `["node"]`, `include` the toy's
`web/src/domain/generated/**/*.ts`, `paths.ts`, `types/**/*.ts` and `run/**/*.ts`. The layout holds
because `rp_client.ts` has one value import, the bare `openapi-fetch` (its `Problem` import is
`import type`, erased), and the test files import generated modules with a `.js` suffix; at run time
Node finds `openapi-fetch` by walking up from `tests/client/out/fixtures/…` to
`tests/client/node_modules`, and `tests/client/package.json` makes the output ESM. The planner ran
this layout in a scratch copy (inputs/recheck.md, spike 2): compiled, loaded, sent. Fallback, if the
toy's full folder will not compile so: the test step copies `web/src/domain/generated/` into
`tests/client/gen/` (git-ignored) before `tsc`, and the includes name that copy.

`paths.ts` is written by `openapi-typescript` from the golden document into `tests/client/paths.ts`
(git-ignored). `Makefile`:

| Target | Does | In |
|---|---|---|
| `client-deps` | the file target `tests/client/node_modules/.package-lock.json`, rebuilt by `npm ci --prefix tests/client` only when `tests/client/package-lock.json` is newer | prerequisite of the two below |
| `typecheck-client` | `npx --prefix tests/client openapi-typescript` on the golden document to `tests/client/paths.ts`; `tsc -p tests/client/tsconfig.json --noEmit` | `check-types` |
| `test-client` | `TEST_QUEUE_LABEL=$@ $(PYTEST) $(TEST_PATH)/integration/client -m "client $(NOT_QUARANTINE)"`: through the queue prefix (`$(PYTEST)`, `Makefile:69`, PD-2) and leaving out quarantined tests (rule 14, `tests/unit/tooling/test_lanes.py:1`); added to `LANES` and to the `QUEUED_LANES` literal there (`QUEUED_LANES = [*PARALLEL_LANES, "test-containers"]`, `:558`; its test `:593`: the literal, not `PARALLEL_LANES` at `:43`), so both rules' tests cover it | `check-all` |

`tests/conftest.py` `_MARKERS_BY_DIR` (`:91-109`) gains `DirectoryMarkers("integration/client/",
("integration", "client"))` before the `integration/network/` row (`:105`), and `client` joins the
declared markers; `make test-containers` selects `(integration or e2e) and not client`
(`Makefile:262-264`), so no container lane needs Node. `develop/testing.adoc:19-21` names the new
folder and its lane.
`typecheck-ts` filters `rp_client.ts` out of `TOY_TS` (bare `npx tsc` cannot resolve openapi-fetch).
CI: a job `client` on Node 20 runs `make test-client`; `types` (already on Node 20) gains
`typecheck-client` through `check-types`. A test in `tests/unit/tooling/test_lanes.py` (the existing
file) states that both jobs set up Node before they run; it reads `ci.yaml` through
`_workflow("ci.yaml")`, since the file's `_ci_job` helper reads `nightly.yaml` (`:968-972`). After
B3 the jobs of `ci.yaml` are style, types (Node 20, `:47-57`), architecture, spec-docs-generation,
feature-shard, feature and example; `client` joins them.

**The server.** A module-scoped fixture in `tests/integration/client/conftest.py` binds a socket to
`127.0.0.1` port 0 and starts a thread that builds `ToyService()` (fakes) inside the thread, so the
fakes and the server share the thread's event loop, then runs `uvicorn.Server(uvicorn.Config(app,
log_level="warning")).serve(sockets=[sock])`; the fixture waits for `server.started` (10 s ceiling,
then fails naming the port), yields the base URL and the service, and stops the server after the
module. Tokens come from
the toy's own signing, `ToyService.bearer(sub, *global_roles)` (`tests/toy_service.py:296`, which
returns the `Authorization` header: the fixture strips its `Bearer ` prefix), for
three callers passed in `RP_TOKENS`: `owner` (creates the tenants; the toy makes a tenant's creator
`librarian`, `tenant_creator_roles=["*"]`, `tests/toy.py:254-255`), `other` (no tenant role until a
test grants it one through the grants route: `reader` for the 403 case, `commenter` for the comment)
and `restorer` (the global role `restorer`). The toy's schema gives none of what three run tests
need (`tests/fixtures/library/library.yaml:13-31`: no role carries `annotate`, the `review`
workflow is not assignable, no `tenant_restorer_roles`), and B6 keeps the toy schema as it is
(its tasks.md, stage 4 preamble). So the fixture builds the service with test-only configuration
(DD-3), through `ToyService`'s keywords: `rules=` the toy's roles plus a `commenter` (tenant level,
actions `read` and `annotate`; not `tests/toy.py:71`'s `ASSIGNED_REVIEWER`, which holds `modify`
for assignees only); `workflows=` the toy's review workflow made assignable, the precedent
`tests/unit/collaboration/assignees_world.py:146-164` (`assignable_review()`: the review workflow
with `assignable: true`, written to a folder and loaded from it), so a book, under the review
workflow, gets B6's `PUT …/assignees` (the toy schema imports `rp_workflow`, `library.yaml:43`, B6
D-7's condition); and `tenant_restorer_roles=["restorer"]` in the service's settings, through the
`ToyService` keyword B6 stage 5 adds for its TC-5.3a, or, if it adds none, a keyword of the same
name task 2.1 adds (`tests/toy_service.py:245-255` copies the settings). The Node run is one
`subprocess.run(["node", "--test", ...], timeout=120)`; its output is printed on
failure. Without `node` or `npx` on `PATH` the tests fail with "install Node 20 or later", as
`test_generated_artefacts.py:170` does. `uvicorn` joins the development group of `pyproject.toml`
(P-0008; the example already uses it).

### D-8

**Docs** (stage 2). New `howto/typescript-client.adoc` answering "How do I call the service from
TypeScript with typed calls?" (D-1's pipeline, a create-read-replace, a refusal, a page loop, an
upload, the CI freshness line), and `reference/typescript.adoc` answering "What does the generated
TypeScript hold?" (the types, `rp_service.ts`, `rp_client.ts` export by export as D-3, the key);
both questions added to `questions.adoc`. `howto/generate.adoc` gains the key's row; `develop/testing.adoc` the client lane (D-7);
`architecture/generation.adoc:469-478` (the list of configuration refusals, today four) gains the
three refusals of D-2;
`architecture/api.adoc`'s path table row "Client code" names the client. CHANGELOG: the key,
`rp-openapi`, the module.

### D-9

**Order inside the stages.** Stage 1 builds everything that needs no new route: the key, the module,
`rp-openapi`, the type lane, `make test-client` with the conformance test (so stage 1's PR runs it
in the `client` job), on the golden document as `develop` holds it when the stage starts (DD-1). Stage 2 adds the server, the
run tests (the B6 families need B6 stage 5) and the docs.

## Algorithm / approach

Each task starts from its failing test (TC tables in tasks.md). Generator tasks follow the
`toolkit-typescript` precedent (`config.py:145-187`, `steps.py:236-301`) and run `make generate` in
the builder's own worktree.

**Worked example, a stale write** (stage 2, `problems.test.ts`). Client A and client B read book
`b1`, both get `ETag: "v1"`. A replaces it with `If-Match: "v1"` → 200, `ETag: "v2"`. B replaces
with `If-Match: "v1"` → the service answers 409 `application/problem+json`, `type` the conflict IRI;
`orThrow` throws `ApiError` with `status` 409 and `problem.type` that IRI; a fresh read gives A's
label.

**Worked example, an upload** (stage 2, `files.test.ts`). `api.POST("/libraries/{t}/scans", {
params: { path: { t } }, ...upload(new Blob([bytes], { type: "application/pdf" }), "scan.pdf", {
scan_of: bookIri }) })` → openapi-fetch calls the serializer, `fetch` sets the multipart boundary →
201 with `Location`; `GET …/scans/{id}/content` with `parseAs: "blob"` gives the same bytes and
`Content-Type: application/pdf` (B6 D-9).

**Worked example, a misuse caught at compile time** (stage 1, `tests/client/types/`). `api.GET(
"/libraries/{t}/bookz", …)`, a `PUT` without `If-Match`, and a create body with `label: 3` each
carry `// @ts-expect-error`; `tsc` fails if any of them compiles.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Write a call per route in the template | Let openapi-fetch type calls from `paths` | DEC-1: the router is the source of routes |
| Edit `rp_client.ts` in a consumer | Change the template here; `rp-generate` | DEC-2; `--check` reports the edit |
| Copy a LinkML interface into the client by hand | Use the component type, or import the interface | DEC-3, AGENTS.md principle 2 |
| Add `"Page"`-like exceptions to make the check pass | Fix the generator, or ask; a new entry is a named decision | D-5 |
| Cast a file part at a call site | `upload(...)` | D-3: one cast |
| Drop `If-Match` with `as never` outside a negative test | `versionOf(read.response)` | the service refuses with 428 |
| Run the Node tests against containers | The fakes on loopback | DEC-7 |
| Import a generated module by value, or without the `.js` suffix, in `rp_client.ts` or a run test | `import type` from generated modules; `.js` suffix in tests | D-7: Node's ESM resolution at run time |
| Pin openapi-fetch in two places | `package-lock.json` and `OPENAPI_FETCH_PIN`, held equal by a test | D-3 |
| Export `rp_client` from `index.ts` | Import it by path | D-2 |

## Error matrix

| Failure mode | Detected by | Handling |
|---|---|---|
| A route the service does not serve, or a declined family | `tsc` on the consumer's code | compile error: the path is not in `paths` |
| A body or query of the wrong type; a missing required header | `tsc` | compile error |
| Refusal with a problem body | `orThrow` | `ApiError` with `status` and `problem` |
| Refusal without a problem body (a proxy's HTML 502) | `orThrow` | `ApiError` with `status`, `problem` undefined |
| Network failure | `fetch` | its `TypeError` propagates; not an `ApiError` |
| `token()` throws or rejects | the middleware | the error propagates; no request sent |
| A read without `ETag`; a create without `Location` | `versionOf`, `memberIdOf` | `ApiError` naming the URL |
| `pages` meets an error on page n | `pages` | throws as `orThrow`; pages before n were yielded |
| `pages` given a thread or assignment listing (`comments`/`assignments`, offset-paged) | `tsc`: the page type has no `items` | compile error; read those listings with `limit` and `offset` (D-3) |
| `pages` given a search listing (`items` and `next_offset`, offset-paged) | `tsc`: `next_offset?: never` in `call`'s page type (DD-2) | compile error; read it with `limit` and `offset` |
| The toy lacks a role, workflow or setting a run test needs | the fixture (DD-3) | test-only `rules=`, `workflows=`, `tenant_restorer_roles`; the toy schema unchanged |
| A content replace with a stale or missing `If-Match` | the service (split-the-api-kit D-7) | `ApiError` 409 / 428 through `orThrow` |
| The consumer's `paths.ts` older than its served document | runtime 404, 422 or a missing field | the how-to's CI line diffs a fresh run (RISK-6) |
| openapi-fetch at another major than the header's | the consumer's `tsc` | header and how-to name the tested version (RISK-1) |
| `typescript-client` without `typescript`, off the owner, or on two entries | `config.py` before any step | `ConfigError` (D-2 table) |
| `rp_client.ts` edited by hand | `rp-generate --check` | reported as edited, as any output |
| A consumer module named `rp_client` | the reserved-name check | fails naming it (D-2) |
| `rp-openapi` with a bad argument | argparse | exit 2, usage |
| `rp-openapi` on a module that does not import (a store unreachable at import) | `openapi_dump.main` | exit 1, `rp-openapi: cannot import <module>: <error>` (RISK-3) |
| `rp-openapi` on an attribute that is not an application | `openapi_dump.main` | exit 1, naming the attribute |
| A component and its LinkML interface drift | D-5's test | fails naming the type |
| A known difference becomes equal | D-5's test | fails: remove the entry |
| Node or npx missing | the integration tests, `make typecheck-client` | fails, "install Node 20 or later" |
| The toy server does not start in 10 s | the fixture | fails naming the port |
| A Node test hangs | `subprocess.run(timeout=120)` | fails with the output so far |
| `OPENAPI_FETCH_PIN` differs from the lock | unit test (D-3) | fails naming both |
| B6's upload body differs from D-3's two parts | stage 2 task 0 | `upload`'s part names follow the document; D-3 amended before briefing (RISK-4) |

## Risks / Trade-offs

Asked (R-0002): what outside this work could change, who is hurt and how badly, what we do, what we
accept.

- **RISK-1** openapi-fetch is 0.x (0.17.0) and may break its types in a minor. Likelihood medium;
  impact a consumer's front end stops compiling after it upgrades openapi-fetch, never at run time.
  Mitigation: the module's header and the how-to name the tested version; the lock pins it here;
  moving the pin is a toolkit change with its CI. Accepted.
- **RISK-2** The components and the LinkML interfaces drift (the defect class that moved the first
  consumer off openapi-typescript in 2026-11). Likelihood low (85 of 86 equal today); impact a body
  typed one way by the client and another by the application. Mitigation: D-5 fails on any drift.
- **RISK-3** A consumer's application connects to its stores at import, so `rp-openapi` fails in a
  build without them. Likelihood medium; impact the dump step fails, loudly. Mitigation: the message
  names the import error; the how-to shows a dump module that installs the service over the
  testkit fakes. Accepted.
- **RISK-4** B6 lands its upload or dump with another body shape than its design states. Likelihood
  low; impact `upload` or `bytesBody` sends what the route refuses. Mitigation: stage 2's task 0
  reads the merged document and amends D-3 and D-6 before briefing.
- **RISK-5** npm's registry is unreachable in CI. Likelihood low; impact the `client` job fails
  without a code fault. Mitigation: `npm ci` from the lock with setup-node's cache. Accepted.
- **RISK-6** A consumer's `paths.ts` lags its served document after an upgrade. Likelihood medium;
  impact calls typed against routes or bodies the service changed. Mitigation: the how-to's CI line
  (regenerate steps 2 and 3 of D-1 and fail on a diff), and the how-to's upgrade note: after a
  toolkit upgrade, rerun all three steps of D-1. The module's header carries no toolkit version
  (D-3), so the CI line is the check.
- **RISK-7** The loopback server in pytest makes the lane flaky (ports, start-up, the fakes bound to
  another event loop than uvicorn's). Likelihood low; impact a red `client` job. Mitigation: a
  socket bound before start, the service built inside the server's thread (D-7), the start
  ceiling, one server per module, the run's timeout.
- **RISK-8** B3 renames or reshapes the CI lanes before stage 2. Closed: B3 merged on 2026-12-05;
  its job and lane names are folded into D-7 (DD-4).
- **RISK-9** The review's figure (about 5,700 lines of the consumer's services replaced) overstates
  what a client replaces: the archived closure note counted the consumer's own calling layer at about
  430 lines plus tests, server side. Likelihood high; impact expectations only. Mitigation: the EPIC
  promises typed calls, not a line count; the consumer measures its own adoption. Accepted.
- **RISK-10** B6 or search lands on `develop` while stage 1 is open (DD-1). Likelihood high; impact
  a rebase over regenerated manifests and a golden with more operations and components, so the
  conformance count moves. Mitigation: after each rebase the lead runs `make generate` and `make
  typecheck-client` once; the PR states the count at its merge base. Accepted by the owner
  (2026-12-06).

## Delivery decisions

Taken before stage 1, on the re-check of 2026-12-06 against `develop` at `0c742fcb0`.

- **DD-1 (owner, 2026-12-06; changes proposal § Dependencies and D-9):** stage 1 no longer waits
  for B6 stage 3. Reason: B6 stage 3 changes the golden by two descriptions (its task 3.5); its
  files (the API route and OpenAPI modules) are not stage 1's; the golden stays one document at
  `tests/fixtures/library/golden/openapi/openapi.json`, refreshed by `make refresh-served-golden`
  (`Makefile:173-175`, B6 DD-5). Stage 1 types the golden `develop` holds; RISK-10.
- **DD-2 (lead; changes D-3's `pages` and DEC-9's run families):** search (B13) adds `SearchPage`
  (`items`, `next_offset`, offset-paged; `feat/search-1`, `rp_api_entrypoints.yaml:250-261`). The
  former `call` type accepted it, and `pages` would stop after page 1 without an error. `pages`'s
  page type gains `next_offset?: never`. TC-1.4-11 proves the refusal at the type level once
  `SearchPage` is in the golden (until then the misuse line is a hand-written page type with
  `next_offset`). Search is a run family only if it is on `develop` at task 2.0
  (`search.test.ts`, D-6). B6 DD-1 moves the search route into B6 stage 3 if search merges first.
- **DD-3 (lead; changes D-7's server and TC-2.3-1, -2, -5):** the toy has no role carrying
  `annotate`, no assignable workflow and no `tenant_restorer_roles` (`library.yaml:13-31`;
  `tests/toy.py:250-257`). The fixture supplies them as test-only configuration through
  `ToyService`'s `rules=` and `workflows=` (`tests/toy_service.py:229,239`; the assignable review
  workflow as `tests/unit/collaboration/assignees_world.py:146-164` builds it) and a
  `tenant_restorer_roles` keyword, not by editing the toy schema: that would change the golden, the
  generated TypeScript and every toy test for a client test's sake, and B6 keeps the schema as it
  is.
- **DD-4 (lead; facts only, no decision changed):** B3 is merged (RISK-8 closed; `ci.yaml` job names
  in D-7; the CI test reads `_workflow("ci.yaml")`); `QUEUED_LANES` is a literal; the scenario map
  is generated from `@pytest.mark.spec` markers (`make scenario-map`, `make check-map
  CHANGE=typed-ts-client`, `develop/testing.adoc:159-185`), not written by hand; B10 left the
  TypeScript step's behaviour and the manifest inputs as they were (`manifest.py:99-104`), and the
  new generator parts import no library module, inside its DEC-1 line; 0.35.0
  (`PrincipalIris`, the one-carrier rule) changes no TypeScript a component shares, so the
  85-of-86 count holds by inspection (task 1.4 runs it); the line anchors throughout are the new
  ones. B6's design for the content replace routes it through the same upload as the create, so
  TC-2.3-6 sends `document` unless task 2.0 reads otherwise.

Taken at stage 1's start (task 0.3, 2026-12-06), `develop` at `a24ee6f5f` (B6 stage 1, #902,
merged; it touched none of stage 1's files; D-2's anchors hold, no line drift).

- **DD-5 (owner, 2026-12-06; amends D-2):** GitNexus rates `_toml_entries` HIGH (13 symbols
  upstream through `read_targets`: every `rp-generate` run, the pytest freshness check at session
  start, the conformance helper). The owner first chose to re-plan, then chose, among three
  placements (the CLI only; the TypeScript step; the config reader), to keep
  `_refuse_client_owner` beside the existing refusals in `_toml_entries`, with an early exit: its
  first statement returns when no target sets `typescript_client`, so the path of every project
  without the key is one comparison. Task 1.1 adds TC-1.1-7: `read_targets` on the toy's and the
  example's `pyproject.toml` gives the same targets before and after the edit (`typescript_client`
  `False` on each). Rejected: the CLI only (the freshness and conformance readers would accept a
  misplaced key) and the TypeScript step (a misplaced key found after earlier steps wrote files).
- **DD-6 (lead, 2026-12-06):** Serena is activated on the stage worktree for wave B; wave A works
  concurrently in its own worktree (`.worktrees/typed-ts-client-1-a`, a generator input), so its
  builder reads and edits by absolute path with Read, Grep and Edit, not Serena
  (`develop/agents.adoc#serena-worktree`). Wave A's commits are cherry-picked onto
  `feat/typed-ts-client-1`.
- **DD-7 (lead, 2026-12-06; splits task 1.4 as tasks.md's open issue allows):** 1.4a holds the
  toy's key (`tests/fixtures/library/pyproject.toml`) and its regenerated `rp_client.ts`, the Node
  project, `.gitignore`, `client-deps`, `typecheck-client` in `check-types`, `misuse.ts`, and the
  three edits the key breaks at once: the `TOY_TS` filter and the two narrowed tests of "Tests moved
  or rewritten" (TC-1.4-1, -2, -7, -9, -11 to -13). 1.4b holds the lane and the conformance test:
  `test-client`, `LANES` and `QUEUED_LANES`, the `integration/client/` marker row, the
  `test-containers` deselect, `test_typescript_client.py`, `test_client_pin.py`, `testing.adoc`
  (TC-1.4-3 to -6, -8, -10). Reason: the hand-over put the filter and the two tests in 1.4b,
  which would leave the branch red between the two briefs. 1.4a's builder has the stage worktree
  to itself and runs `make generate` there for the toy's key (P-0047); the lead runs nothing
  there meanwhile. While the machine's memory is held (2026-12-06, the coordinator), builders run
  no whole-suite collection: `make scenario-map`, `make check-map` and `make check-docs` move to
  the lead at stage close.
- **DD-8 (owner, 2026-12-06; amends D-3's `pages` and TC-1.4-12, adds task 1.4c):** task 1.4a
  found that `pages` types every listing's items as `Any`. Every aggregate listing answers
  `anyOf` a full page (`allOf: [Page]` plus `items: X[]`, `openapi.py` `_page_of`) and a summary
  page (`allOf: [Page]` plus `items: XSummary[]`, `catalogue_openapi.py` `summary_page_schema`);
  `Page.items` is `Any[]`, so each page's `items` is `Any[] & X[]`, and openapi-fetch's `Readable`
  (`T extends (infer E)[] ? Readable<E>[]`, openapi-typescript-helpers) keeps only `Any`. A spike
  (`evidence/spike-pages.md`) tried four signatures: none types the items while `Page` declares
  them. The owner chose, among shipping `Any` and typing it in stage 2, a path-keyed `pages`, and
  changing the page model now, to change it now; then, given GitNexus's CRITICAL on `Page` (31
  direct, 103 upstream), the narrow form: a new LinkML class `PagePosition` (`total`, `limit`,
  `offset`, `next_cursor`; no `items`) in `rp_persistence_services.yaml`, `Page` `is_a:
  PagePosition` with its slots and `slot_usage` unchanged, so the Python `Page` keeps every field and
  no library code changes; `_page_of` and `summary_page_schema` build listing pages on
  `PagePosition`, so each declares only its own `items`. The owner accepted `_page_of`'s HIGH (5
  upstream, the router's listing routes; the edit changes only the `allOf` target). `pages` takes
  the spike's candidate 4: generic over the page `P extends { items?: readonly unknown[];
  next_cursor?: string; next_offset?: never }`, yielding `NonNullable<P["items"]>`, which gives
  `Book[] | BookSummary[]` on the books listing and still refuses pages without `items` and
  offset pages. Risk (RISK-10; the coordinator told, 2026-12-06): B6 stage 3 splits `openapi.py`
  and records this change in its hand-over; search (`SearchPage`) will likely merge first, and
  stage 1's rebase then builds `SearchPage` on `PagePosition` if it is `allOf: [Page]`.
- **DD-9 (owner, 2026-12-06; amends D-5 and DD-4, adds task 1.4d):** task 1.4b's conformance test
  runs over the files `index.ts` re-exports, `rp_service.ts` included: 86 shared names, 73 equal,
  `Page` and twelve more differing; DD-4's count of 86 held, its "85 equal by inspection" did not. A spike
  (`evidence/spike-conformance.md`) found four causes. The owner chose, among fixing three at the
  source, recording all twelve as known, and fixing only the prefix bug: (A) the document describes
  `linkml:Any` as any JSON value (an unconstrained schema, rendered `unknown`), so the LinkML
  TypeScript is unchanged and `Page` stops differing; (B) the TypeScript step renders a one-value
  constraint as its literal (`BookCollection.member_class`); (D) the document shows `version` on a
  class whose model requires it (`PrefixEntry`), after a test proves the prefix route sends it;
  (C) `Grant` and `GrantSet` are checked one way, the component assignable to the LinkML interface,
  because `exactly_one_of` narrows only the component. D-5's test gains `ONE_WAY = {"Grant": …,
  "GrantSet": …}` beside an emptied `KNOWN_DIFFERENCES`; a one-way entry that becomes equal both
  ways fails as stale. The open issue on `Page` (tasks.md) closes with (A). Delivered (lead,
  2026-12-06): 87 shared names after DD-8 (`PagePosition` added), 85 equal both ways, `Grant` and
  `GrantSet` one way, `KNOWN_DIFFERENCES` empty. (D) is the rule "a bookkeeping slot the class
  requires is shown"; it also shows `BlobEntry.modified` in the files theme's components, which no
  route serves (the served golden is unchanged by it); the lead kept the general rule over a
  narrower one, since a serialised `BlobEntry` carries `modified` as `PrefixEntry` carries
  `version`.

### Stage 1 gate findings (lead, 2026-12-06)

`make check-all` on `38131093c` (1311 s): 23 failed, 11756 passed. Accepted, all for one fixer pass:

- **G-1 (defect, from 1.4c):** the `PagePosition` component carries `additionalProperties: false`,
  so a listing page, `allOf: [PagePosition]` plus `items`, refuses its own `items`: every listing
  body violates its schema (`test_contract.py`, 16 listing routes). Fix: `PagePosition` is
  `abstract: true` in LinkML (it is never sent alone), and the component generator leaves an
  abstract class's component open (no `additionalProperties: false`), since it is only ever a base
  in an `allOf`. The contract tests are the check.
- **G-2 (stale test, DD-8):** `test_openapi.py::test_a_listing_answers_a_page_of_the_type` expects
  `allOf: [Page]`; it takes `PagePosition`.
- **G-3 (stale test, DD-9):** `test_openapi.py::test_no_bookkeeping_slot_is_in_a_component_schema`
  follows DD-9's rule (a bookkeeping slot the class requires is shown).
- **G-4 (snapshot, DD-8):** the shape snapshot gains `PagePosition`: `make refresh-snapshot`, its
  diff that one class only.
- **G-5 (placement):** `tests/unit/tooling/test_client_pin.py` imports the generator; it moves to
  `tests/generator/unit/` (the generator's pyramid), not into `TOOL_USERS`.
- **G-6 (module size):** `openapi.py` 987 lines over its ceiling 984, `steps.py` 336 over 334. The
  lead raises both ceilings to the measured size, with the reason: three and two lines of this
  stage, and B6 stage 3 splits `openapi.py`.
- **G-7 (model guard):** the guard walks `tests/client/` and flags `node_modules/**.d.ts`,
  `paths.ts` (both git-ignored) and `types/misuse.ts` as generated artefacts outside `generated/`.
  The guard leaves out the Node project `tests/client/`, which holds test code and installed
  packages, never a model.
- **G-8 (theme layout):** `rdf_persistence.api.entrypoints.openapi_dump` gets its row in `LAYOUT`.

Fix pass, as delivered (lead's decisions): G-1's rule opens every abstract class's component, so
the toy's `Format`, `FormatWrite`, `LendingItem` and `Rule` open too (an abstract class is never
sent as itself, only as a base whose subclasses add properties); the lead kept the general rule.
G-6 extended: `components.py` (321 lines, over the default 300) and `extensions/typescript.py`
(607, over 594) grew in this stage too (1.2, 1.4d, G-1); their ceilings are raised with the reason,
since splitting the generator modules is outside the stage.

`make check-all` on the branch rebased onto `d2a87a66c` (#904, #906): quality, examples, unit and
feature lanes green (11861 and 404 passed); the generator lane, which the two earlier runs never
reached, failed 2. Accepted, both stale since task 1.4a set the key on the toy and missed by
"Tests moved or rewritten":

- **G-9:** `tests/generator/integration/test_stale_toolkit_typescript.py::test_the_old_toolkit_copy_is_removed_once_the_toolkit_has_an_owner`
  copies the toy and removes its toolkit owner to simulate an older project; the key left on the
  domain entry is then refused (D-2, off the owner). Its setup drops `typescript-client` with the
  owner: a project before the owner had no key.
- **G-10:** `tests/generator/unit/test_generate_config.py::test_a_project_without_the_key_reads_as_before`
  (TC-1.1-7): its toy row expects `typescript_client` `True` on the domain entry (the toy sets it
  since 1.4a) and every other field as before; the examples remain the projects without the key.

### Stage 1 review (L2 + L3, one pass, P-0005; lead's decisions, 2026-12-06)

Nine findings. C-1 (no green `make check-all`; `test-client` never reached): the post-fix run.
Fixed now: W-2 (the "types agree" scenario amended to DD-9), W-3 (spec deltas: rp-generation's
"The components follow the LinkML types", rp-service-api's modified "The contract is published";
the tests re-marked to them), W-5 (`Makefile` `.PHONY` had `testtest-unit`, from task 1.4), S-7
(`tasks.md` trace, TC-1.4-3/-4 superseded), S-8 (`Any` asserted `unknown` in the conformance
source). Under the floor: W-4 and S-6 (the generation page and the `version` slot's description)
go to task 2.4, the docs task; S-9 (DD-8 puts `Page.items` after the inherited slots, so a listing
body's JSON keys come in another order) is harmless: JSON object key order is no part of the
contract, and TC-1.4c-2 holds the fields.

`make check-map CHANGE=typed-ts-client` lists 7 ADDED scenarios with no test, all stage 2's run
scenarios (version rules, refusals, five books in pages of two, files, dumps, assignees, comments);
every stage 1 scenario has its test. The check passes at stage 2's close.

### Stage 2 split (2026-12-06)

- **DD-10 (owner, 2026-12-06; amends D-9 and tasks.md § 2):** stage 2 splits in two. The owner
  made B7 the priority ("Prioritise b7 ASAP") and, on the coordinator's recommendation to split
  it, answered "Yes please". **Stage 2a**, now, against the routes `develop` holds: task 2.1 (the
  server and the run), task 2.2 (problems and paging) and the parts of task 2.4 that describe no
  family of B6. **Stage 2b**, after B6 stage 5 merges: task 2.0's B6 checks (the upload, content,
  dump and restore bodies, RISK-4; DD-3's assignable review and `tenant_restorer_roles`; DD-2's
  search), task 2.3, the rest of task 2.4 and task 2.5. What follows from the split, decided by
  the lead: 2.1's fixture serves `owner` and `other` in 2a and gains DD-3's test-only
  configuration (`commenter`, the assignable review, the `restorer` caller) in 2b, where the
  families that need it run; at 2a's close `make check-map CHANGE=typed-ts-client` still lists the
  four scenarios of B6's families (a file round trip, a dump restored, assignees, a comment), and
  passes at 2b's close. Reason: 2.1, 2.2 and most of 2.4 need no route of B6, so the client is
  proved against the served toy while B6 stages 3 to 5 run.
- **DD-11 (owner, 2026-12-06; amends D-3's `pages`, D-6's `listing.test.ts` row and TC-2.2-6,
  -7; adds task 2.6 to stage 2b):** task 2.2 found that only a summary listing (one given
  `fields`) is cursor-paged (`rp-service-api` "A listing pages by cursor"); the full listing
  (`router.py` `listing`, `:360-364`) pages by `offset` and never sends `next_cursor`. DD-8's
  `PagePosition` still declares `next_cursor` on the full page, so `pages` accepts a full listing,
  yields its first page and stops without an error: the silent stop DD-2 rules out for search.
  The PLAN, the scenario "five books in pages of two" and the 2a how-to assumed the full listing
  was cursor-paged. The owner chose, among taking `next_cursor` off the full page's schema (so
  `pages` refuses it at compile time), documenting the trap only, and cursor-paging full listings
  in the service, to **cursor-page full listings**; and, among a task of stage 2b and a change of
  its own, a **task of stage 2b** (task 2.6), planned and gated at 2b's start, after B6 stage 3
  has merged the router split. Until then (stage 2a): `listing.test.ts` reads the summary listing
  (`fields`), and the how-to's page loop sends `fields` and says why; the scenario keeps its
  wording, which task 2.6 proves on the full listing.
- **DD-12 (lead, 2026-12-06; as DD-6):** Serena's project is the main checkout and switching it
  needs a session handshake, so stage 2a's builders read and edit by absolute worktree path with
  Read, grep and Edit (`develop/agents.adoc#serena-worktree`). Task 2.4a ran in its own worktree
  (`rp_core.yaml` is a manifest input, so its builder ran `make generate` there); its commit was
  cherry-picked. GitNexus at 2a's start: `run_node` and `tsc` LOW; `ToyService` CRITICAL (158
  direct callers), read-only in 2a, so nothing went to the owner; a 2b edit of it (the
  `tenant_restorer_roles` keyword) goes to the owner first.

### Stage 2a gate findings (lead, 2026-12-06)

- **G-11 (stale golden, from 2.4a):** `make check-all` on `452327665`, rebased onto `a9c5299ae`
  (752 s): 1 failed, 11892 passed. `test_openapi_served.py::test_the_document_equals_the_golden_file`:
  the served `PrefixEntry` shows the `version` slot (DD-9), whose description task 2.4a changed;
  the served goldens kept the old text (the 2.4a brief named `make generate`, not the served
  goldens). Fixed by `make refresh-served-golden`, its diff that one description in
  `openapi.json` and `served_typescript/rp_service.ts`. An earlier run stopped at `check-example`:
  the toy-library example's lock records this package's dev group, so 2.1's `uvicorn` staled it
  (fixed by `uv lock --directory examples/toy-library`, as `make lock` does).
- **G-12 (a known flake, outside the change):** the post-fix run on `130224157` (1262 s, most of
  it waiting in the shared queue): 1 failed, 11892 passed,
  `tests/unit/testkit/test_test_control_shims.py::test_the_old_name_run_by_name_behaves_as_the_new_one[run_queue-args0]`
  (`'7' == '8'`: two worker counts read a moment apart under load), the follow-up stage 1's
  hand-over already names. No file of this change is involved; `check-all` stopped at the unit
  lane, so the run is repeated once on the final head.

### Stage 2a review (L1+L2 and L3+L4+L5, MEDIUM; lead's decisions, 2026-12-06)

21 findings, none Critical. The lead takes into the one fix pass those that make a proof claim
false, work around our library, leave a task's Accept unmet or lose a failure's evidence:

- **R2a-1** (L2 W1): the refusal scenario says "an `ApiError` … and a problem"; only the 404 case
  checks `problem`. Every refusal in `problems.test.ts` asserts `problem` and its `type`.
- **R2a-2** (L2 W2): `test_toy_server.py` tests the fixture, not a scenario: `spec(none=…)`.
- **R2a-3** (L2 W3, a workaround of our library): the 403 case guesses `other`'s principal IRI by
  string replace; the fixture passes each caller's principal from `principal_of` (`RP_PRINCIPALS`).
- **R2a-4** (L2 W4, L5 S9; 2.4a's Accept "included, not copied"): the how-to's refusal snippet is
  hand-written; it becomes a tagged region of `problems.test.ts`'s 409 case, included.
- **R2a-5** (L2 W5): "`pages` SHALL throw as `orThrow` does when a page is refused" has no test; a
  refused page (a cursor the service did not give: 400) is one.
- **R2a-6** (L4 W1; amends D-7's 120 s): the `node --test` timeout equals the test's own limit, so
  a hang loses node's output. The run's budget is 60 s, under the test limit, and a timeout
  prints the partial output.
- **R2a-7** (L4 W2, W3; L2 S2): a failure inside the server thread is lost and reported after 10 s
  as "did not start"; a thread still alive after its join is not reported. The fixture carries the
  thread's error to the caller and fails, naming it, when the thread outlives its join. With it,
  L4 S6's constant-against-itself assert in `test_toy_server.py` goes (same file).

Under the floor: L2 W6 (the marker "five books in pages of two" holds for the summary listing;
task 2.6 proves it on the full listing, handover.md says so); L2 S1 (one client reads twice: the
scenario's two clients are two reads of one version, which the test does); L2 S4 and L3 S4
(helpers imported from `conftest`, the pattern of `tests/integration/api`); L2 S5 (TC-2.2-7 and
the 404 overlap: the PLAN asks for them); L4 S5 (polling for the whole module: 10 ms, harmless);
L4 S6's names; L5 S7 and S8 (the subprocess wrapper and the run files' shared set-up: a refactor,
for 2b when four more run files arrive); L5 S10 (`ApiError`'s constructor in the reference: 2.4b).

- **DD-13 (owner, 2026-12-06; a second fix pass, amends R2a-4):** the cold reader judged
  `howto/typescript-client.adoc` not followable: its included regions use names defined outside
  them, it shows no install or import step, and it leaves "entry", "summary listing" and the dump
  module unexplained. The owner chose, among fixing it in 2a, shipping it and fixing it in 2.4b,
  and holding the page for 2b, to fix it in 2a: one docs builder, one more cold read, `make
  check-docs` and the client lane only (only docs and the type lane's `misuse.ts` change). The
  how-to's snippets are self-contained regions of `misuse.ts`'s correct half, compiled by the type
  lane; the refusal region moves there from `problems.test.ts` (R2a-4 asked for checked code, not
  for the run's own lines). The second cold read still found three blockers (the command names
  a `dump_app.py` the page never shows; the imports are the test fixture's paths, not the
  reader's layout; the create is not checked with `orThrow`). The owner chose, among one narrow
  pass then shipping, shipping as it is, and a full pass with a third cold read, **one narrow pass
  on the three, checked by the lead, no third cold read**; the minor gaps (a `tsconfig`, getting a
  token) go to task 2.4b. The imports are shown in the reader's layout as a plain block: a path
  of the reader's own cannot be compiled here.

### Stage 2b start (task 2.0, lead, 2026-12-07)

`develop` at `b613ccd0f` (#941). B6 stage 5 was not yet merged; its golden was read from
`refactor/split-the-api-kit-5` at `d437cf074`, and is read again at the rebase (task 2.5).

- **D-3 holds (RISK-4):** the create (`POST /libraries/{t}/scans`) and the content replace
  (`PUT {member}/content`, `If-Match`, 200) are both multipart with `file` and `document` (the
  `Scan`) required, so TC-2.3-6 sends `document`; `upload` keeps `document` optional. The restore
  (`POST /libraries/restore`, query `store`, 201) takes an `application/gzip` body; the dump
  (`GET /libraries/{t}/dump`) answers `application/gzip`, so a dump read as a blob carries its type
  into `bytesBody`. The content read answers `*/*`, read with `parseAs: "blob"`. Read again on the
  merged golden (`ea2337740`, task 2.3b): the same, but that the dump and the content read also
  list `application/json` (a refusal's media, as every route does), `store` on the restore is
  optional, and `Scan` requires `label`.
- **After 2.4b (lead):** the generated modules import one another without a suffix
  (`./rp_service`), so a reader's `tsconfig` needs `moduleResolution` `Bundler`; `NodeNext`
  refuses them (TS2835). The how-to says so; writing `.js` suffixes is a follow-up (tasks.md).
- **D-6 holds**, but for one route: the golden is served from the toy's default workflow, which is
  not assignable, so it has `GET …/assignments` and no `PUT …/assignees` (DD-14).
- **DD-3, the restorer:** neither `develop` nor B6 stage 5 gives `ToyService` a
  `tenant_restorer_roles` keyword. B6's own tests set `kit.settings.tenant_restorer_roles` after
  construction (`tests/unit/api/test_tenant_dump_routes.py:29`); the fixture does the same. So
  `ToyService` (CRITICAL) is not edited and nothing goes to the owner.
- **DD-2, search:** not on `develop` (the `search` change is open; no search route in the golden).
  No `search.test.ts`; TC-2.3-7 is struck.
- **DD-14 (lead; amends D-6's `assignees.test.ts` row):** the test widens `paths` by the one
  `PUT …/assignees` operation, its body and answer typed from the golden's components
  (`AssigneesRequest`), since the served golden has no assignable workflow. Rejected: an untyped
  call (`as never`), which proves nothing of the types; making the toy's workflow assignable, which
  changes the golden and every toy test for one client test (DD-3's reason).
- **DD-15 (lead; as DD-12):** the session's Serena reads the main checkout, so builders read and
  edit by absolute worktree path. Stage 2b runs ahead of B6 stage 5 (the coordinator,
  2026-12-07): wave B builds 2.3's comments and assignees and task 2.6 now; `files.test.ts` and
  `tenant-dump.test.ts` follow the merge.

### Task 2.6: full listings paged by cursor

Planned 2026-12-07 for DD-11 (epic-planning, PLAN part). Anchors are those of B6 stage 5
(`refactor/split-the-api-kit-5` at `d437cf074`); `git diff origin/develop` on `document_api.py`,
`catalogue_routes.py`, `cursor.py`, `list_parameters.py`, `sparql_catalogue.py`, `scope_guard.py`
and `catalogue_openapi.py` is empty, so the anchors hold on `develop` (`b613ccd0f`) and after the
rebase onto stage 5. They supersede DD-11's `router.py` `listing` `:360-364`: B6 stage 3 moved
`DocumentApi` to `document_api.py`.

**Done, and how it is checked (R-0003).** Done: a full listing (no `fields`) page that is not the
last carries `next_cursor`; `cursor=<it>` answers the next page, with `total` and `offset`; every
refusal of "A listing pages by cursor" holds for both kinds of listing, and a cursor of one kind
is refused by the other. Checked by TC-2.6-0 to -8 and -1b (tests first, red for the reason named), the
served golden refreshed, then the lead's `make check-all`. It fails if a full page skips or repeats
an aggregate across cursors, if its order or `total` differs from today's offset page, or if a
summary cursor resumes a full listing.

**How the full listing gets its position: the summary listing's keyset, in the body projection.**
Today the full branch of `DocumentApi.listing` (`document_api.py:118-122`) reads one `CONSTRUCT`
through `Session.page` → `AggregateReads.page` → `Catalogue.construct` (`aggregate_reads.py:124-126`,
`sparql_catalogue.py:98-101`) and rebuilds the order in Python (`listing_query.py` `items_of`,
`:128-146`); a `CONSTRUCT` answers triples, so it has no row order and no "one more than the page"
to tell the last page. The summary listing's keyset page already has both:
`SparqlCatalogue._summaries` and `_summary_query` (`sparql_catalogue.py:192-239`) read one root
more than `limit`, past `plan.after` through `_keyset_filter` (`:271-291`), count the matches before
the position (`_BEFORE`, `:52`) for `offset`, and give `next_after` from `_position` (`:264-268`).

1. *Services* (`sparql_catalogue.py`). `SparqlCatalogue.page`'s `BODY` branch (`:106-108`) becomes a
   keyset page: the keyed roots, `total` and `before` by one new private template `_BODY_PAGE`,
   `_SUMMARY` (`:47-50`) without its summary branch: `SELECT DISTINCT ?total ?before ?root ?key
   ?root_key WHERE { { COUNT } <_BEFORE past a position> UNION { <_KEYSET_PAGE over
   _KEYED_BY_IRI or _KEYED_BY_SLOT> } } ORDER BY $order`, filled with the same terms as
   `_summary_query` (`_keyset_filter`, `limit + 1`, offset 0 past a position), so it selects the
   count row, the before-count row and one row per root of the page plus one with its key; then
   each root's whole graph by `_graphs` (`:244-261`, the
   `GRAPH` projection's read, which leaves out the hidden graphs), and `next_after` as `_summaries`
   sets it. The builder factors what the two share (the terms and order of `_summary_query`,
   `:220-233`; the limit-plus-one split of `_summaries`, `:210-216`) into private helpers; no new
   public name. No caller reads the `BODY` branch today (text search: `catalogue_routes.py:99`
   asks `SUMMARY`, `reach_api.py:79` `GRAPH`, `lookup.py:174` `SUMMARY`), so only the listing sees
   the change. `construct`, `listing_query`, `items_of`, `total_of` and `Session.page` stay (the
   `Catalogue` protocol and `Session` are public); they lose their one library caller, a
   follow-up (tasks.md open issues).
2. *Entrypoints* (`document_api.py`). The full branch reads as the summary branch does
   (`catalogue_routes.py:123-135`): `body = plan.replaced(projection=ListProjection.BODY)`;
   `after = None if asked.cursor is None else position_after(asked.cursor, body)`
   (`cursor.py:142-151`); `answer = await session.catalogue.page(body.replaced(after=after))` in the
   checked session; items rendered by `_item` as now; `Page(..., offset=answer.offset,
   total=answer.total, next_cursor=None if answer.next_after is None else next_cursor(body,
   answer.next_after))` (`cursor.py:137-139`). The `items_of`/`total_of` import goes. Access is
   unchanged: `GuardedCatalogue.page` (`scope_guard.py:167-169`) adds the hidden graphs and shows
   each item as `construct` did (`:159-165`), and `_refuse_protected` (`:138-150`) already refuses
   a sort by a slot the caller may not read, so a cursor's `after_key` never carries an unreadable
   value (`protected_slots_read.feature`, "A filter or a sort on a protected slot is refused", REST
   row, proves the refusal today).
3. *Services* (`list_parameters.py`). `_cursor` (`:90-105`) drops the rule "a cursor pages a summary
   listing: give fields with it" (`:101-102`) and keeps "given once" and "not with `offset`"; its
   `fields` argument goes, and the module docstring (`:1-6`) says `cursor` pages any aggregate
   listing.
4. *Entrypoints* (`catalogue_openapi.py`). The `cursor` parameter's description (`:86-90`) drops
   "Only a summary listing (`fields` given) takes it". No schema changes: the full page is already
   `allOf: [PagePosition]` plus `items` (DD-8, G-1), and `PagePosition` declares `next_cursor`.
5. *Services* (`cursor.py`, `catalogue.py`): docstrings only ("the list cursor of a listing";
   `Catalogue.page` and `CataloguePage` say the body page is a keyset page with `next_after`).

**The fingerprint tells the two kinds apart without a change.** `fingerprint` (`cursor.py:110-134`)
already holds `projection` and `summary_predicates`. The full listing fingerprints its plan with
`projection` `BODY` and no summary predicates; the summary listing fingerprints `SUMMARY` and its
predicates (`catalogue_routes.py:91-94`). A summary cursor given to a full listing, or a full one
to a summary listing, fails `position_after`'s check: `400 bad-query` "the cursor belongs to
another listing or an older schema; start again without it" (`cursor.py:30`). The full listing's
JSON and JSON-LD pages share one plan, so one cursor serves both (TC-2.6-1b). `tests/unit/persistence/test_cursor.py`
already proves that a change of projection changes the fingerprint (its `body` case, `:121`).

**The 400 rules for `cursor`, after the task.** In `_cursor`: given twice; given with `offset`
(either kind of listing). In `position_after`: not base64url JSON of a `ListCursor`, another
version, a root that is no absolute IRI or a key that is no N-Triples literal (`decode`); another
fingerprint: other filters, another sort, other `fields`, another class, the other kind of listing,
or a schema change that moved a listed predicate. The stream still refuses `cursor`
(`catalogue_routes.py:55,201-203`). Removed: `cursor` without `fields`.

**`total` and `offset` on a cursor page:** as on a summary cursor page. `total` counts the whole
listing (`COUNT`); `offset` is the number of matches before the position (`_BEFORE`), so it stays
true when aggregates were created or deleted since the page before. A page without a cursor keeps
its `offset` as sent.

**Order and page boundaries.** The keyset orders by the sort key, then the root's text, the key of
an IRI or language string being its text (catalogue-port D-10); today's `PAGE_BY_SLOT` picks the
page by `MIN(?value)` over raw terms (`listing_query.py:41-47`) and `items_of` then orders the
page in Python by the same text order (`_order_key`, `:112-115`; ties by IRI, none first
ascending). Within a page the order is unchanged; which aggregates fall on a page can change only
for a sort by an IRI- or language-string-valued slot whose raw and text order differ, which is the
summary listing's order already (RISK-11).

**Files and layers.** Services: `rdf_persistence/persistence/services/sparql_catalogue.py`,
`list_parameters.py`, `cursor.py` and `catalogue.py` (docstrings). Entrypoints:
`rdf_persistence/api/entrypoints/document_api.py`, `catalogue_openapi.py`. Tests: see tasks.md
2.6. Golden: `tests/fixtures/library/golden/openapi/openapi.json` by `make refresh-served-golden`
(the `cursor` description; `tests/client/paths.ts` is git-ignored and regenerated). Docs: the
service pages that say a full listing takes no cursor. **Manifest input:**
`rdf_persistence/persistence/services/list_parameters.py` is in `library_interface.py` `READING`
(`:28`) and in `inputs` of 28 `rp-manifest.json` files; none of the other edited files is. The
task's builder works in its own worktree and runs `make generate` there (AGENTS.md guards); every
pytest session elsewhere is stale until it does.

**Impact (GitNexus, upstream, 2026-12-07).** The index was 163 commits behind `develop` while the
re-index ran (it still holds `DocumentApi` in `router.py`), so counts are of that index;
`next_cursor`, `position_after` and `fingerprint` are only called by the edit, not changed.

| Symbol | Rating | Callers (direct / total) |
|---|---|---|
| `DocumentApi.listing` (indexed at `router.py:342`) | LOW | 1 / 1 |
| `SparqlCatalogue.page` | UNKNOWN: 0 resolved, 12 call sites dropped (receiver typing); by text search 4 callers, none on `BODY` | 4 / - |
| `SparqlCatalogue._summaries` | LOW | 1 / 1 |
| `SparqlCatalogue._summary_query` | LOW | 1 / 2 |
| `_cursor` (`list_parameters.py`) | LOW | 1 / 3 |
| `shared_parameters` (`catalogue_openapi.py`) | LOW | 1 / 1 |
| `next_cursor` (called) | LOW | 1 / 3 |
| `position_after` (called) | LOW | 1 / 3 |
| `fingerprint` (unchanged) | LOW | 2 / 4 |
| `summary_listing` (read, not edited) | LOW | 1 / 2 |

None HIGH or CRITICAL. No Python signature other code imports changes (`_cursor` is private); no
settings field; the route's change is the listing's query rule and its page, as the spec delta
says.

- **RISK-11 (likelihood low, impact low):** a full listing sorted by an IRI- or
  language-string-valued slot may put an aggregate on a different page than before (see Order).
  Mitigation: the existing full-listing sort tests run in `make check-all`; a difference is a
  stale expectation only if it follows the text order, otherwise a defect.
- **RISK-12 (likelihood medium, impact low):** a full page now costs two queries (keyed roots with
  the count, then the graphs) instead of one `CONSTRUCT`. Accepted: the `GRAPH` projection and
  the members route already read this way; no time target covers the full listing (`rp-catalogue`
  "The reads meet their targets" names the summary page and the stream).
- **RISK-13 (spec coherence), closed:** `rp-catalogue` "A cursor walks a listing without
  repeating or skipping" said "a full-body listing SHALL keep its `limit` and `offset` paging
  only". Closed by the lead's D1 (a) below.
- **Lead's decisions on task 2.6 (2026-12-07).** **D1 (a):** this change carries the
  `rp-catalogue` delta (rejected: a follow-up change; the contradiction until archive).
  **D2 (a):** the 2.6 builder edits `tests/client/run/listing.test.ts` only on top of task 2.3a's
  commit `b7cf74885`, which changed it, never alongside another builder. Per D1 (a):
  `specs/rp-catalogue/spec.md` MODIFIES it (full listings keyset-paged too, `limit` and `offset`
  kept on a page without a cursor) and adds the scenario "a full-body walk sorted by a slot"
  (TC-2.6-2).

### Task 2.6 adversarial pass (lead's decisions, 2026-12-07)

Run right after task 2.6, the stage's riskiest task (`develop/agents.adoc#challenge`). Five new
classes hold (one-item pages over ties, absent, IRI, language and escaped keys; an offset page
resumed by cursor; a body walk on Fuseki, container tier).

- **A-1 (defect, accepted, fixed in this stage):** a root that two typed aggregate graphs hold ends
  a keyset walk early, with no error and `total` still right: `_KEYSET_PAGE` limits (root, graph)
  rows, not roots, so `_keyset_split` takes a short page for the last. It sits in the keyset code
  the summary listing has used since its D-10; task 2.6 carries it into the full listing. Fixed
  now: the spec's "each once" would otherwise be false without an error. The red tests are the
  `xfail(strict=True)` pair `test_a_root_with_two_typed_aggregate_graphs_does_not_end_the_walk`.
- **A-2 (behaviour change, accepted):** a full listing sorted descending ordered ties by
  descending IRI (`items_of`, `reverse=True`); the keyset page orders them by ascending IRI, as
  the summary listing does. A line in the CHANGELOG.
- **A-3 (from A-1's fix, accepted):** a summary item now reads its types and summary predicates
  from every visible aggregate graph of its root, not only the graphs that matched the listing's
  type and filters: the same graphs the body projection reads (fix `e1d6ea3ea`). Hidden graphs stay
  out.

### Stage 2b review (L1, L2, L3 and L4+L5, on 2.3a and 2.6; lead's decisions, 2026-12-07)

Run while B6 stage 5 was not yet merged, on `b613ccd0f..f221f5b4a`; 2.3b and 2.4b get one L2+L3
pass after it. 25 findings, none Critical. Into the one fix pass, those that leave a proof thin,
a contract in two places, or a failure without its evidence:

- **R2b-1** (L3 W2): the cursor protocol (`position_after`, the plan after it, `next_cursor`) is
  written twice, in `document_api.listing` and `catalogue_routes.summary_listing`; one services
  helper in `cursor.py`, both call it.
- **R2b-2** (L3 S3, L4 W1): `assert answer.total is not None` in `document_api.py` and a bare
  `next(...)` in `_keyset_split` become a named error.
- **R2b-3** (L3 S4, L4 S7, L4 S4): the keyset templates take named placeholders, not `%s` in a
  fixed order; one `_keys_of(rows)` for the two key loops.
- **R2b-4** (L2 W1): the JSON-LD cursor test asserts `total`, `offset` and `next_cursor`.
- **R2b-5** (L2 W3): a hidden graph is proved out of a summary page too (`_SUMMARY`'s new filter).
- **R2b-6** (L2 S6): one full-body row in the cursor refusal table.
- **R2b-7** (L2 W2): the CHANGELOG gains a `### Fixed` line for A-1.
- **R2b-8** (L1 S1, L4 W3; documents RISK-12): a root gone between the page's two queries gives a
  short page that still carries `next_cursor`; the walk resumes correctly. Said in `_bodies`'s
  docstring and the how-to's page loop (2.4b): only an absent `next_cursor` ends a walk.
- **R2b-9** (L1 S2, L2 S8): a line in `cursor.py`'s docstring (the fingerprint leaves out the
  hidden graphs on purpose); a line in `assignees.test.ts` (drop the widening when the golden
  gains the operation).

Under the floor: L3 W1 and L5 S5 (the dead `Session.page` chain, `items_of`, `total_of`: removing
public API is outside the spec delta; the open issue in tasks.md stands); L4 W2 (a slot of mixed
datatypes: a LinkML slot has one range and SHACL refuses another, so valid data cannot reach it);
L4 S6 (the counts per page, accepted by RISK-12); L4 S8, S9, L3 S5, L2 S7 (names, test splits, a
shared registry constant, a duplicate marker); L2 W4 (task 2.6 is ticked at the close, with the
gates); L2 W5 (2.4b's docs, known).

L2+L3 on 2.3b and 2.4b (`0883d8e81..d7ca0aab3`, after B6 stage 5 merged): 9 findings, none
Critical. Fixed: **R2b-10** (W1: the dump's blob type `application/gzip` asserted before the
restore), **R2b-11** (W3: the first replace takes the create's `ETag`, the path the how-to shows),
**R2b-12** (S4: the stale replace leaves the new bytes), **R2b-13** (W2: a comment saying why the
restorer may list the tenant it restored), **R2b-14** (S6: the how-to's `tsconfig` says what to
`include`), and S7 (D-3's `ApiError` row says `readonly`, the lead). Under the floor: S5 (an
aggregate read after the delete: the content read's 404 is the TC), L3 8 (the setting is read:
TC-2.3-5's restore passes), L3 9 (helpers local to their one user).

## Open Questions

None open. The developer answered the five questions below on 2026-12-04, option (a) each
([inputs/qa.md](inputs/qa.md)); Q-B7-3 explicitly: the OpenAPI types plus the drift test against
the LinkML types, `Page` the one known difference, which keeps the rule of 2026-11-27 ("models from
the model, no second source"). Kept here as asked, for the record:

- **Q-B7-1 How are the calls generated?** (DEC-1) (a) openapi-typescript and openapi-fetch over
  the served document, path-based calls, a small toolkit module; **recommended**: mature, tiny, the
  pair CI already runs, no operation-id names needed. (b) hey-api `openapi-ts` (named functions,
  0.x, names from FastAPI's operation ids). (c) orval (named functions and its own runtime). (d) a
  toolkit template from the model (`books.create(...)`; we maintain it; routes restated).
- **Q-B7-2 Where does the client ship?** (DEC-2) (a) `rp-generate` writes `rp_client.ts` for an
  entry with `typescript-client = true`; versioned with the wheel; **recommended**: no registry, no
  second version line. (b) an npm package published from this repository at the toolkit's version.
- **Q-B7-3 Which types does the client use?** (DEC-3) (a) the document's components, with a type
  test holding each equal to the LinkML interface of the same name (`Page` the one known
  difference); **recommended**: both come from LinkML and the check fails on drift. (b) rewrite the
  `paths` type to point at the LinkML interfaces (a Node script of ours). (c) components, no check.
- **Q-B7-4 React hooks now?** (DEC-6) (a) no, B11 decides (openapi-react-query is the candidate);
  **recommended**: no story needs them before B11. (b) yes, through openapi-react-query.
- **Q-B7-5 How is the client proved?** (DEC-7) (a) a type lane plus Node tests against the toy over
  the fakes on loopback, uvicorn a new dev dependency, CI job `client`; **recommended**: proves
  headers, multipart and problems without containers. (b) the same against Fuseki in the container
  lane. (c) the type lane only.
