<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check of B7's findings on develop (e9d227672, 2026-12-04)

The review was pinned at `1431881bb`. Read by the planner; no test, `make` target or re-index run
(three delivery sessions share the machine).

| Finding | State | Evidence today | Note |
|---|---|---|---|
| F-P5-003 | open | `rdf_persistence_generation/templates/typescript/module.ts.jinja` (27 lines) and `index.ts.jinja` (4) render interfaces, unions and enums only; `extensions/typescript.py` (594 lines) has no client symbol | no call, no runtime, no hook |
| F-P4-006 | open | same evidence | same work as F-P5-003 |
| F-P1B-020 | open | same evidence; the only `package.json` in the repository is `docs/package.json` (Antora) | no Node project for clients |

## Facts that shape the plan, found in the re-check

- **The toy's OpenAPI document already goes through openapi-typescript in CI.** `make
  typecheck-openapi-ts` (`Makefile:227-233`, part of `check-types`, CI job "types" with Node 20,
  `.github/workflows/ci.yaml:46-56`) dumps the toy service's document (`tests/dump_openapi.py`), runs
  `openapi-typescript@7.13.0` on it and `tsc --strict` on the result.
- **The served document is pinned.** `tests/fixtures/library/golden/openapi/openapi.json` (OpenAPI
  3.1.0, 74 paths, 123 operations, 117 component schemas), refreshed by `make` target at
  `Makefile:160` (`RP_REFRESH_GOLDEN=1 … test_openapi_served.py`).
- **Operation ids are FastAPI's defaults** (`read_libraries__t__books__aggregate_id__get`): a
  generator that names functions after them gives unreadable names.
- **The document states the rules a client must keep.** A replace declares `If-Match` as a required
  header parameter; reads answer `ETag`, `Allowed-Actions`, `Held-Roles`; a create answers 201 with
  `ETag` and `Location`; every refusal is `application/problem+json` (`Problem`); listings take
  `limit`, `offset`, `cursor` and answer a `Page` with `next_cursor`. Reads also offer JSON-LD,
  Turtle and other RDF media; listings `application/x-ndjson`.
- **JSON is the default representation** (`rdf_persistence/api/entrypoints/negotiation.py:3`); the
  `ETag` is quoted and goes back unchanged in `If-Match`.
- **The toy's TypeScript.** `tests/fixtures/library/pyproject.toml:5-8`: the domain entry writes
  `web/src/domain/generated` and owns the toolkit's TypeScript (`toolkit-typescript = true`), so
  `rp_service.ts` (with `Problem`, `Page`) is written there.
- **The toy service runs over fakes.** `tests/toy_service.py:206` `ToyService` defaults to the
  in-memory store and file store; `examples/toy-library/app.py` serves over the fakes with uvicorn.
  `uvicorn` is not a dependency of the toolkit (`uv.lock` has none); the example adds it.
- **A loopback server in tests has a precedent**: `tests/integration/network/`
  (`develop/testing.adoc:17-18`), and pytest already drives Node: `tests/generator/integration/
  test_generated_artefacts.py:31,148-166` runs `tsc` through `npx` and fails, naming Node, when
  `npx` is missing.
- **Releases are GitHub releases** of the wheel (`.github/workflows/release.yaml:65`, `gh release
  upload`); nothing is published to npm.
- **Not yet on develop:** B6 (`split-the-api-kit`, the comment, assignee, file and dump routes and
  the multipart upload) and B10 (`generator-boundary`, `library_interface.py`). Both are shaped
  and merged as plans only.

## The planner's spike (scratchpad, outside the repository)

Run on 2026-12-04 in the session's scratch folder with `openapi-fetch@0.17.0`,
`openapi-typescript@7.13.0` and `typescript@5.9.3` over the golden document and a copy of the
toy's `web/src/domain/generated/` (no repository file written or run). Results:

| Probe | Result |
|---|---|
| `createClient<paths, "application/json" \| "application/problem+json">` | accepted: openapi-fetch 0.17 takes the media filter as its second type parameter (`index.d.mts:254`) |
| `GET /libraries/{t}/books/{aggregate_id}` with that filter | `data` is assignable to the LinkML `Book`, `error` to the LinkML `Problem` |
| `PUT` of a book without `params.header["If-Match"]` | a compile error (`@ts-expect-error` held) |
| mutual assignability of each of the 86 schema names the document and the toy's LinkML TypeScript share | 85 identical; **`Page` differs** (`items: Any[]` and an optional `type` in the component, `items: unknown[]` and no `type` in `rp_service.ts`) |
| 31 schema names only in the document | the `<Class>Summary` and `<Class>SummaryPage` components; the LinkML TypeScript has no such interface |
| `{type: string, format: binary}` (a multipart file part, an octet-stream answer) | rendered as `string`; openapi-typescript 7.13's CLI has no flag to make it `Blob` |
| spike 2, after the reviewer's attack: a scratch tree `tests/client/` (`"type": "module"`, `node_modules`) and `tests/fixtures/gen/rp_client.ts` (value import `openapi-fetch` only, `import type` from `./rp_service`), one `tsconfig.json` with `module` `ES2022`, `moduleResolution` `Bundler`, `rootDir` `..`, `outDir` `out`, `paths` for openapi-fetch; a `node:test` file importing `../../fixtures/gen/rp_client.js` | compiled (bar the scratch copy's missing `@types/node` and sibling modules), loaded as ESM from `tests/client/out/`, `openapi-fetch` resolved by walking up to `tests/client/node_modules`; a `bytesBody`-style init sent 2 bytes with `Content-Type: application/gzip` (the caller's header wins over the JSON default, `openapi-fetch/dist/index.mjs:59-68`; the serializer runs only for a defined body, `:50`) |
| registry versions (`npm view`) | openapi-fetch 0.17.0 (one dependency, `openapi-typescript-helpers`); openapi-react-query 0.5.4; @hey-api/openapi-ts 0.99.0 (still 0.x); orval 8.51.0 |
