// The options a server sets on the client: a refusal for a network failure, a refusal for a missing token (client-for-servers D-5).
import assert from "node:assert/strict";
import { createServer } from "node:net";
import { test } from "node:test";

import { ApiError, createRpClient, orThrow } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import type { paths } from "../paths.js";
import { newTenant } from "./toy.js";

const tokens = JSON.parse(process.env.RP_TOKENS as string) as Record<string, string>;
const books = { params: { path: { t: "x" } } };

/** A loopback URL nothing listens on: a port bound, then closed. */
async function closedBaseUrl(): Promise<string> {
  const server = createServer();
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address() as { port: number };
  await new Promise((resolve) => server.close(resolve));
  return `http://127.0.0.1:${port}`;
}

test("a network failure is an ApiError 503 holding the TypeError when asked (TC-1.4a)", async () => {
  const api = createRpClient<paths>({ baseUrl: await closedBaseUrl(), networkErrorsAs: "api-error" });
  await assert.rejects(api.GET("/libraries/{t}/books", books), (error: unknown) => {
    assert.ok(error instanceof ApiError, "the failure is an ApiError");
    assert.equal(error.status, 503);
    assert.ok(error.cause instanceof TypeError, "the cause is the TypeError of fetch");
    return true;
  });
});

test("a network failure is the TypeError without the option (TC-1.4b)", async () => {
  const api = createRpClient<paths>({ baseUrl: await closedBaseUrl() });
  await assert.rejects(api.GET("/libraries/{t}/books", books), TypeError);
});

test("an aborted call stays an abort under the option (TC-1.4c)", async () => {
  const api = createRpClient<paths>({ baseUrl: await closedBaseUrl(), networkErrorsAs: "api-error" });
  await assert.rejects(api.GET("/libraries/{t}/books", { ...books, signal: AbortSignal.abort() }), (error: unknown) => {
    assert.ok(!(error instanceof ApiError), "an abort is not an ApiError");
    assert.equal((error as Error).name, "AbortError");
    return true;
  });
});

test("no token, no call, under requireToken (TC-1.4d)", async () => {
  let calls = 0;
  const api = createRpClient<paths>({
    baseUrl: "http://127.0.0.1:1",
    requireToken: true,
    token: () => undefined,
    fetch: async () => {
      calls += 1;
      return new Response("{}");
    },
  });
  await assert.rejects(api.GET("/libraries/{t}/books", books), (error: unknown) => {
    assert.ok(error instanceof ApiError, "the refusal is an ApiError");
    assert.equal(error.status, 401);
    return true;
  });
  assert.equal(calls, 0, "nothing was sent");
});

test("a token given, the call is sent under requireToken (TC-1.4e)", async () => {
  const api = createRpClient<paths>({
    baseUrl: process.env.RP_BASE_URL as string,
    requireToken: true,
    token: () => tokens.owner,
  });
  const read = await api.GET("/libraries/{t}/books", { params: { path: { t: await newTenant() } } });
  assert.equal(read.response.status, 200);
  orThrow(read);
});
