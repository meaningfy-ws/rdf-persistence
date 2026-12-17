<!-- Parents: openspec/specs/rp-typescript-client, openspec/specs/rp-testkit, openspec/specs/rp-generation.
     Archived predecessor: archive/2026-12-07-typed-ts-client (B7). Seeds: inputs/seed.md, inputs/issues/. -->

# EPIC: The typed client in servers and in consumer tests

> **Status 2026-12-18 (portfolio review):** PLAN written, no task started (0 of 10). Its wait is
> met: the fix session W9-1 merged as #1026. The fix session for #1046, #1058 and #1059 goes first,
> because it edits the same generated client (`../README.md`, § The portfolio review).

> Shaped 2026-12-08 by the coordinator from the consumer's #982, #983, #984, #985 and #986. Every
> DEC is the coordinator's choice; the owner may overrule any at the PLAN's sign-off. Not planned:
> the PLAN is derived in its own session.

**Golden-thread parent:** `rp-typescript-client` (B7, archived 2026-12-07) and `rp-testkit`.

## Appetite

**MEDIUM** (2 stages). The generated client gains where it lives and how a server calls it (stage 1),
and what a consumer tests it with (stage 2). Nothing breaks: every new setting defaults to today's
behaviour.

## Why

B7 built the client for a browser front end. The first consumer calls it from a server (Next.js
route handlers) and tests it with hand-written fakes. So it:
- keeps the HTTP runtime in its domain folder (#982);
- buffers whole uploads in its proxy (#983);
- wraps the client for server use (#984);
- keeps over two thousand lines of fakes that drift from the API (#985);
- writes its own loopback server for integration tests (#986).

## Solution outline

- **Stage 1: a server can host the client.**
  - The generator writes `rp_client.ts` (and `rp_react/`) to a folder the entry names (#982).
  - The client takes a streamed body for uploads (#983).
  - `createRpClient` gains server options, and a how-to covers server-side use (#984).
- **Stage 2: a consumer can test against the API's own types.**
  - A fake typed by the consumer's `paths` (#985).
  - The testkit serves any `install_service` app on a loopback port (#986).

## Key decisions

- **DEC-1 (#982): the client's folder.** `typescript-client` takes either `true` (today) or a
  folder path. In the named folder, `rp_client.ts` imports `Problem` from the toolkit-typescript
  folder, as other entries' modules do. `react-layer` follows the client's folder.
- **DEC-2 (#983): streamed uploads.** `upload` and `bytesBody` also accept a `ReadableStream` with
  its media type and length, sent with `duplex: "half"`. A `Blob` keeps working.
  - Narrowed (owner, 2026-12-08, design Q-2): only `bytesBody` streams; `upload` keeps `Blob`, and
    a multipart body passes through `bytesBody` as a raw stream.
- **DEC-3 (#984): server options on `createRpClient`.**
  - `fetch` is injectable (for `cache: "no-store"`).
  - `networkErrorsAs: "api-error"` maps a network failure to an `ApiError` with status 503.
  - `requireToken: true` refuses a call without a token before sending it.
  - `versionOf` gains a non-throwing sibling.

  The how-to page `howto/typescript-client.adoc` gets a server section. This epic owns #984, not
  `docs-client-side` (B17): half of #984 is code, and B17's stage 2 is built.
- **DEC-4 (#985): a generated fake.** `rp_client_fake.ts` is generated with the client and typed by
  `paths`. Given a path template, a method and a status, it accepts only the documented answer type
  (problems included), sets the version and `Location` headers as the routes do, and records the
  calls. Tests import it; production code never does.
  - Rejected: a hand-maintained fake in the toolkit-typescript folder. It drifts, which is the
    problem being solved.
- **DEC-5 (#986): a loopback launcher in the testkit.** `rdf_persistence.testkit.serve_on_loopback(app)`
  is an async context manager. It moves `tests/integration/client/loopback.py` into the testkit, and
  uvicorn comes from the `testkit` extra.
  - Overruled (owner, 2026-12-08, design Q-3): a sync context manager over a `build` factory,
    moving the shared `tests/loopback.py`; both callers are sync fixtures.

## Rabbit-holes

- **The fix session for #987 to #990 edits `rp_client.ts.jinja` first.** Rebase on it; do not fold
  those fixes in here.
- **`duplex: "half"`** is Node and modern-browser only. The how-to says so; no polyfill.
- **The fake must not become a mock server.** It has no state between calls and no routing logic
  beyond the path template.

## No-gos

- No client for a language other than TypeScript.
- No retries or caching in the client.
- No change to the served API.
- No React-specific test helpers (`react-layer` owns its components' tests).

---

## What Changes

- Generator: a folder path for `typescript-client`; `rp_client_fake.ts`.
- `rp_client.ts.jinja`: streamed bodies and server options.
- Testkit: `serve_on_loopback`.
- Docs: the server section of the client how-to; the testkit reference.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-typescript-client`: the folder, streams, server options and the fake.
- `rp-generation`: the folder setting.
- `rp-testkit`: the loopback launcher.

## Impact

Code: `rdf_persistence_generation/config.py`, `extensions/typescript.py` and the client templates;
`rdf_persistence/testkit/`; the typed-client lane's tests. For the consumer, it retires its
wrappers, fakes and launcher.
Position: after the client fix session (#987 to #990) merges.
