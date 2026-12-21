// The fake answers a client over the toy's paths, with no toy running (client-for-servers D-6).
import assert from "node:assert/strict";
import { test } from "node:test";

import { ApiError, createRpClient, memberIdOf, orThrow, versionOf } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { createRpFake } from "../../fixtures/library/web/src/domain/generated/rp_client_fake.js";
import type { paths } from "../paths.js";

const baseUrl = "http://fake.test";
const BOOK = "/libraries/{t}/books/{aggregate_id}" as const;
const book = { id: "b1", label: "Dune" };

/** A fake over the toy's paths and a client that sends through it. */
function setUp() {
  const fake = createRpFake<paths>({ baseUrl });
  return { fake, api: createRpClient<paths>({ baseUrl, fetch: fake.fetch }) };
}

test("a documented answer reaches the client, and the call is recorded (TC-2.1a)", async () => {
  const { fake, api } = setUp();
  fake.answer(BOOK, "get", 200, book, { version: "v1" });
  const read = await api.GET(BOOK, { params: { path: { t: "t1", aggregate_id: "b1" } } });
  assert.deepEqual(orThrow(read), book, "the answered book");
  assert.equal(versionOf(read.response), '"v1"', "the version is the quoted ETag");
  assert.equal(fake.calls.length, 1, "one call");
  assert.equal(fake.calls[0]?.method, "GET");
  assert.equal(fake.calls[0]?.template, BOOK, "the template");
  assert.deepEqual(fake.calls[0]?.params, { t: "t1", aggregate_id: "b1" }, "the path parameters");
});

test("a create answers its member id from the location (TC-2.1b)", async () => {
  const { fake, api } = setUp();
  fake.answer("/libraries/{t}/books", "post", 201, book, { location: "b9" });
  const created = await api.POST("/libraries/{t}/books", { params: { path: { t: "t1" } }, body: { label: "Dune" } });
  orThrow(created);
  assert.equal(memberIdOf(created.response), "b9");
});

test("a problem answer is an ApiError carrying it (TC-2.1c)", async () => {
  const { fake, api } = setUp();
  const problem = { type: "https://example.org/problems/conflict", title: "Conflict", status: 409 };
  fake.answer(BOOK, "put", 409, problem);
  const replaced = await api.PUT(BOOK, {
    params: { path: { t: "t1", aggregate_id: "b1" }, header: { "If-Match": '"v1"' } },
    body: { label: "Dune" },
  });
  assert.throws(
    () => orThrow(replaced),
    (error: unknown) => error instanceof ApiError && error.status === 409 && error.problem?.title === "Conflict",
    "a 409 ApiError with the problem",
  );
});

test("the answer with most literals wins, and the segment count must match (TC-2.1d)", async () => {
  const { fake, api } = setUp();
  fake.answer(BOOK, "get", 200, book);
  const none = { hidden_count: 0, limit: 10, offset: 0, referrers: [], total: 0 };
  fake.answer("/libraries/{t}/books/{aggregate_id}/referrers", "get", 200, none);
  const referrers = await api.GET("/libraries/{t}/books/{aggregate_id}/referrers", {
    params: { path: { t: "t1", aggregate_id: "b1" } },
  });
  assert.deepEqual(orThrow(referrers), none, "the longer template answers");
  assert.equal(fake.calls[0]?.template, "/libraries/{t}/books/{aggregate_id}/referrers");
});

test("a call without an answer throws naming the method and path, and is recorded (TC-2.1e)", async () => {
  const { fake, api } = setUp();
  await assert.rejects(
    api.DELETE(BOOK, { params: { path: { t: "t1", aggregate_id: "b1" }, header: { "If-Match": '"v1"' } } }),
    /DELETE \/libraries\/t1\/books\/b1/,
    "the error names the method and the path",
  );
  assert.equal(fake.calls.length, 1, "the call is recorded");
  assert.equal(fake.calls[0]?.method, "DELETE");
});
