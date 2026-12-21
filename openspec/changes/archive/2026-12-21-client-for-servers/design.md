> Derives from: EPIC `client-for-servers` (proposal.md), DEC-1 to DEC-5; issues #982 to #986
> (`inputs/issues/`). Decisions D-1 to D-10 below; owner questions Q-1 to Q-7 at the end.

## Context

Anchors on `develop` 42ae138eb; "the template" is
`rdf_persistence_generation/templates/typescript/rp_client.ts.jinja`. PR #1026 (#987 to #990) is
merged, so the EPIC's "rebase on the fix session" is met; the issues' line numbers are v0.40.0's.

| Anchor | Found |
|---|---|
| template `:3`, `:8-37`, `:76-82`, `:171-201` | `Problem` from `"./rp_service"`; `RpClientOptions {baseUrl; token?; fetch?}`, `fetch` passed through (`:20`); `versionOf` throws without `ETag`; `upload`, `bytesBody` take `Blob`, no `duplex` |
| `model/rp_generation.yaml:1178-1188`; `generated/rp_generation.py:428`, `:478` | `typescript_client` is `range: boolean`; `pattern_typescript` validates `relative_path` |
| `config.py:159-195` | `_refuse_client_owner`, `_refuse_react_owner`, `_refuse_client_off_the_owner` |
| `steps.py:267-284`; `extensions/typescript.py:333-351`, `:377` | client and `rp_react/` staged in the TypeScript folder; `react_files()` copies as is; reserved names |
| `templates/typescript/rp_react/` | 5 imports of `"../rp_service"`, 7 of `"../rp_client"` |
| `pipeline.py:192-202` | a run deletes what its previous manifest listed and it no longer writes, unless edited |
| `tests/loopback.py:54-112` | sync, thread-based, `build()` in the server thread (one event loop), typed to `ToyService`, fails by `pytest.fail`; used by the client and `ui` lanes |
| `pyproject.toml:69-71`, `:95` | `testkit` extra: `testcontainers` only; uvicorn in `dev` |
| `tests/generator/integration/test_generated_artefacts.py:35`, `:176-185` | bare `tsc --noEmit --strict`, no `--target` (ES5 default), `rp_client.ts` left out |

**Finding.** The key sits on the toolkit owner when several entries write TypeScript, so the
`rp_service.ts` the client imports is always in the entry's own `typescript` folder;
`_toolkit_folder` is not needed.

## Goals / Non-Goals

**Goals.** #982 the client and React layer in a named folder; #983 a streamed raw body, also
carrying a browser's multipart upload on; #984 server options and the how-to's server section;
#985 a fake typed by `paths`; #986 the loopback launcher. Every new setting defaults to today.

**Non-Goals.** The EPIC's no-gos; a multipart stream built by the client (Q-2); an async launcher
(Q-3); a mock server.

## Decisions

### D-1

**Sides** (principle 2). `rp_client.ts`, `rp_client_fake.ts`: generated contract code from
templates, no model input. `typescript-client`: generator configuration. `serve_on_loopback`:
testkit code. No new model-derived data.

### D-2

**The key takes `true` or a folder** (DEC-1, Q-1). `typescript_client` gets `any_of: [{range:
boolean}, {range: string}]` (description, `ifabsent: "false"` kept): field `bool | str`.
`config.py` gains `_refuse_client_folder`, run before `_refuse_client_owner` and
`_refuse_react_owner`: **every** string value, the empty string included, goes through
`GenerationTarget.pattern_typescript` (one source for the pattern); its `ValueError` becomes a
`ConfigError` naming the entry and `typescript-client`. So `""` is refused as a bad path, not read
as an absent key by the truthiness of the later checks. The keys partial comes from
`make docs-reference`. If LinkML 1.12.1 does not render `bool | str` (RISK-1), the builder stops
and the lead takes a second key `typescript-client-folder` to the owner; `generated/` is never
hand-edited.

### D-3

**Where the client is written.** `steps.py:_client_folder(run)`: the named folder, else the
TypeScript folder. `_write_typescript` stages `client_file(service)` and `fake_file()` there and
`react_files(service_react)` in its `rp_react/`; `service` is the POSIX relative path from the
client folder to the TypeScript folder plus `/rp_service` (`./rp_service` when the same),
`service_react` the same from `rp_react/` (`../rp_service` when the same). `client_file` renders it
into line 3; `react_files` replaces the exact text `from "../rp_service"`. With `true` every byte
is as today; the manifest records the new paths and the pipeline prunes the old copies.

### D-4

**A streamed raw body** (DEC-2, Q-2).

```ts
export function bytesBody(bytes: Blob): RawBody;
export function bytesBody(stream: ReadableStream<Uint8Array>, mediaType: string, length: number): RawBody;
type RawBody = { body: never; bodySerializer: (body: unknown) => Blob | ReadableStream<Uint8Array>;
  headers: Record<string, string>; duplex?: "half" };   // widens today's type
```

A stream gives `Content-Type: mediaType`, `Content-Length: String(length)`, `duplex: "half"`; a
`Blob` today's fragment. A proxy passes a browser's multipart upload on by giving its body and
`Content-Type` (boundary included) to `bytesBody` on the upload route. `upload` keeps `Blob`.

### D-5

**Server options** (DEC-3, Q-4 to Q-6). `RpClientOptions` gains `networkErrorsAs?: "throw" |
"api-error"` (default `"throw"`) and `requireToken?: boolean` (default `false`); new
`maybeVersionOf(response): string | undefined`.

- `"api-error"`: openapi-fetch gets a `fetch` calling the given one (or `globalThis.fetch`) that
  turns a `TypeError` rejection into `new ApiError(503, undefined, "network failure: <message>",
  { cause })`; any other rejection (abort, the fake's `Error`) passes. `ApiError` gains an optional
  fourth argument `{ cause?: unknown }`, passed to `super`.
- `requireToken`: an `onRequest` middleware after the bearer one throws `new ApiError(401,
  undefined, "no token for <METHOD> <url>")` when no `Authorization` is set; nothing is sent.
- `versionOf` calls `maybeVersionOf` and throws as today. `fetch` is unchanged (Q-5); the how-to
  shows one with `cache: "no-store"`.

### D-6

**The fake** (DEC-4, Q-7). `templates/typescript/rp_client_fake.ts.jinja`, the client's header
line, no import. It uses `async` and `Promise`, which the bare ES5 check
(`test_generated_artefacts.py:35`) cannot compile, so it is left out there and from `TOY_TS`
(`Makefile:240`) as `rp_client.ts` is; `make typecheck-client` compiles it (its tsconfig targets
ES2022).

```ts
export interface RpFakeCall { method: string; template: string; params: Record<string, string>; request: Request }
export interface RpFake<Paths> {
  readonly fetch: typeof fetch;
  readonly calls: readonly RpFakeCall[];
  answer<P extends keyof Paths & string, M extends MethodOf<Paths, P>, S extends StatusOf<Paths, P, M>>(
    path: P, method: M, status: S, body: BodyOf<Paths, P, M, S>, headers?: { version?: string; location?: string }): void;
}
export function createRpFake<Paths extends {}>(options: { baseUrl: string }): RpFake<Paths>;
```

- `MethodOf`: those of `get | put | post | delete | patch` not `never`/`undefined`; `StatusOf`:
  keys of `responses`; `BodyOf`: `content["application/json"] | content["application/problem+json"]`,
  `undefined` without `content`.
- Matching: pathname less `baseUrl`'s, split on `/`; equal segment counts and equal literals; most
  literals wins; params URI-decoded; query ignored; method upper-cased.
- Answer: JSON, `application/problem+json` from status 400, else `application/json`; no body for
  `undefined`; `ETag: "<version>"`; `Location: <pathname>/<encodeURIComponent(location)>`. A later
  `answer` for the same path and method replaces the earlier.
- Each call is recorded (`request.clone()`) before matching; no match throws
  `Error("rp fake: no answer for <METHOD> <pathname>")`.

`typescript.py` gains `FAKE_MODULE = "rp_client_fake"` (reserved at `:377`) and `fake_file()`.

### D-7

**The loopback launcher** (DEC-5, Q-3). `rdf_persistence/testkit/loopback.py` (new):
`@contextmanager serve_on_loopback(build: Callable[[], A], ceiling: float = 10.0) ->
Iterator[Loopback[A]]`, `Loopback(base_url, app)` frozen. It takes `tests/loopback.py`'s body,
generic over the app; `pytest.fail` becomes `LoopbackError(RuntimeError)` (`testkit/exceptions.py`)
with today's three messages (no start on `127.0.0.1:<port>` within the ceiling; the thread raised
`<Type>: <message>`; thread `<name>` alive after stop). The three names are lazy in
`rdf_persistence.testkit`. The `testkit` extra gains `uvicorn==0.55.0`. `tests/loopback.py` keeps
its names as wrappers: `build` returns `service.app` and keeps the `ToyService` in a closure,
`shutdown` closes an `ExitStack`, a `LoopbackError` becomes `pytest.fail`.

### D-8

**Docs.** `howto/typescript-client.adoc` gains "Call the client from a server" (D-4, D-5, `cache:
"no-store"`, `duplex` needs Node 18+ or a current browser, no polyfill), "Put the client in its own
folder" (D-2, D-3), "Test against the API's own types" (D-6, D-7). `make docs-reference` rewrites
the keys partial and `reference/python-api.adoc`; `develop/testing.adoc:32` names the testkit
launcher; `:page-checked:` moved where claims change.

### D-9

**Order.** If another change edits the template or `_write_typescript` before a stage starts, the
stage rebases and re-anchors D-3 to D-6.

### D-10

**Tests moved.** None: `tests/loopback.py`'s callers keep their names, and the client and `ui`
lanes prove what they proved. `EXPORTS` in `test_typescript_client_module.py` gains
`maybeVersionOf`.

## Examples

1. (D-3) `typescript = "web/src/domain/generated"`, `typescript-client =
   "web/src/adapters/api/generated"`, `react-layer = true`: `rp_client.ts` imports
   `"../../../domain/generated/rp_service"`; `rp_react/hooks.ts` imports `"../rp_client"` and
   `"../../../../domain/generated/rp_service"`.
2. (D-4) `api.POST("/libraries/{t}/scans", { params: { path: { t } }, ...bytesBody(request.body!,
   request.headers.get("Content-Type")!, Number(request.headers.get("Content-Length"))) })`.
3. (D-6) `fake.answer("/libraries/{t}/books/{aggregate_id}", "get", 200, book, { version: "v1" })`;
   `versionOf` of the read is `"\"v1\""`.

| Don't | Do instead | Why |
|---|---|---|
| buffer the stream into a `Blob` | pass it with `duplex: "half"` | #983 |
| map every rejection to 503 | only `TypeError` | an abort is the caller's |
| route by regex in the fake | segment match | no routing beyond the template |
| take a built app in the launcher | `build` in the server thread | one event loop |

## Error matrix

| Failure | Detected by | Response | Fallback |
|---|---|---|---|
| `typescript-client` not a relative path, `""` included | `_refuse_client_folder` | `ConfigError` naming entry and key, nothing written | none |
| a generated copy edited, then the folder moves | `pipeline.py:_remove_stale` | file kept, a problem line | the consumer deletes it |
| a consumer module `rp_client_fake` | reserved names | `SchemaGenerationError` | none |
| network failure, `"api-error"` | `TypeError` | `ApiError` 503 with `cause` | none |
| abort, either mode | `DOMException` | unchanged | none |
| no token, `requireToken` | middleware | `ApiError` 401, not sent | none |
| stream `length` wrong | the service | its refusal (400 or 413) | none |
| Node's `fetch` drops or rewrites the given `Content-Length` on a stream (sends it chunked) | TC-1.3e: a `node:http` loopback server in the run test records the headers it received | the task stops; the lead drops the header from the stream form and the how-to says the body goes chunked, which the service bounds by its limit | none |
| runtime without `duplex` | `TypeError` | as a network failure | the how-to's note |
| fake: no answer | the fake | `Error` naming method and path | none |
| launcher: build raises, no start, thread alive | `serve_on_loopback` | `LoopbackError` naming the cause | none |

## Test strategy

Each scenario of `specs/` is proven by a test with its `spec` marker, red first (R-0003); tasks.md
holds the cases.

| Stage | What | Tier, file | Red because |
|---|---|---|---|
| 1 | key values, refusals | generator unit, `test_generate_config.py` | a path fails the `boolean` range |
| 1 | placement, imports, pruning | generator unit, `test_typescript_client_module.py`, `test_react_layer_module.py` | written in the type folder |
| 1 | folders compile | generator integration `test_generated_artefacts.py` (bare); client lane `test_client_folder.py` (new) | `rp_client.ts` in the type folder |
| 1 | stream, options, `maybeVersionOf` | `tests/client/types/misuse.ts`; `run/files.test.ts`, `tenant-dump.test.ts`, `server.test.ts` (new) | not there |
| 2 | fake | `tests/client/types/fake-misuse.ts`, `run/fake.test.ts` (new); generator unit | no fake |
| 2 | launcher | `tests/integration/network/test_loopback_launcher.py` (new; `make test-containers`); `tests/unit/testkit/test_testkit_lazy_import.py` | no module |

CI lanes: `make test-generator`, `make test-client`, `make typecheck-client`,
`make test-containers`, unit.

## Risks / Trade-offs

R-0002's questions from this change's context.

- **RISK-1** (outside change) LinkML may not render `bool | str`: task 1.1 stops, D-2's fallback to
  the owner. Low.
- **RISK-2** (outside change) openapi-fetch 0.17.0 may not pass `duplex`: TC-1.3a fails; the
  fragment then wraps `fetch`, same API. Low.
- **RISK-3** (who is hurt) a browser caller streaming: browsers drop `Content-Length`, some lack
  `duplex`; the how-to says the stream form is for servers. Accepted.
- **RISK-4** (who is hurt) the fake catches type drift, not behaviour drift; the launcher checks
  behaviour. Accepted.
- **RISK-5** (accepted) a local 401 has `body` `undefined`.
- **RISK-6** the client and `ui` lanes over the delegating `tests/loopback.py`: `make check-all`
  runs both.

## Open questions

All answered by the owner, 2026-12-08: (a) for each, the recommendation the PLAN was built on, so
no task changes. Q-2 narrows DEC-2 and Q-3 overrules DEC-5's async launcher; the EPIC records both.

- **Q-1 (DEC-1) The folder.** (a) Relative to the `pyproject.toml` folder like `typescript`;
  `rp_react/` follows the client; `rp_service` path from the entry's own folder. (b) A separate key
  for `rp_react/`. **Rec (a)**: the layer imports `../rp_client`. D-2, D-3.
- **Q-2 (DEC-2) What streams.** (a) Only `bytesBody`; `upload` keeps `Blob`; multipart passes
  through as a raw body. (b) `upload` also streams, a multipart encoder by hand. **Rec (a)**
  (R-0021): both halves of #983 with one overload. D-4.
- **Q-3 (DEC-5) The launcher.** (a) Sync context manager over a `build` factory, `LoopbackError`.
  (b) Async, as DEC-5 says. (c) Both. **Rec (a)**: both callers are sync fixtures, and an async one
  runs in the test's loop, which a sync fixture driving Node or a browser cannot use. D-7.
- **Q-4 (DEC-3) Non-throwing `versionOf`.** (a) `maybeVersionOf`. (b) `versionOf(r, { optional:
  true })`. **Rec (a)**: one name, one return type. D-5.
- **Q-5 (DEC-3) `fetch`.** Already injectable (template `:12`, `:20`). (a) Document only. (b) A
  `cache` option. **Rec (a)**: an injected `fetch` already sets it. D-5, D-8.
- **Q-6 (DEC-3) `requireToken`'s refusal.** (a) `ApiError` 401. (b) A plain `Error`. **Rec (a)**:
  one `catch`. D-5.
- **Q-7 (DEC-4) A call without an answer.** (a) Throw, call recorded. (b) Answer 501. **Rec (a)**:
  the test fails at the unplanned call. D-6.
