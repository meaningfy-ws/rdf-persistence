// The refusals of the toy reach the caller as typed errors (typed-ts-client D-3, D-6).
import assert from "node:assert/strict";
import { test } from "node:test";

import { ApiError, orThrow, versionOf } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { grantRole, other, owner, refusedWith, tenantWithBook } from "./toy.js";

// #990: a refusal whose body is not a full problem, as a proxy or a gateway sends
test("a refusal keeps its body whatever its shape, and an empty one still throws", () => {
  const proxy = { title: "Bad Gateway", detail: "upstream closed" };
  assert.throws(
    () => orThrow({ error: proxy, response: new Response(null, { status: 502 }) }),
    (error: unknown) =>
      error instanceof ApiError && error.status === 502 && error.body === proxy && error.problem === undefined,
    "the partial body is kept as body, and is no problem",
  );
  assert.throws(
    () => orThrow({ error: undefined, response: new Response(null, { status: 503 }) }),
    (error: unknown) => error instanceof ApiError && error.status === 503 && error.body === undefined,
    "an empty refusal body is still a refusal",
  );
  assert.equal(
    orThrow({ data: undefined, response: new Response(null, { status: 204 }) }),
    undefined,
    "a 204 gives undefined",
  );
});

test("a write with a stale version is a 409 and the first writer's label stands", async () => {
  const { member } = await tenantWithBook();
  const route = "/libraries/{t}/books/{aggregate_id}" as const;
  const first = await owner.GET(route, { params: { path: member } });
  const second = await owner.GET(route, { params: { path: member } });
  orThrow(first);
  orThrow(second);

  const won = await owner.PUT(route, {
    params: { path: member, header: { "If-Match": versionOf(first.response) } },
    body: { label: "First writer" },
  });
  orThrow(won);

  await assert.rejects(
    async () =>
      orThrow(
        await owner.PUT(route, {
          params: { path: member, header: { "If-Match": versionOf(second.response) } },
          body: { label: "Second writer" },
        }),
      ),
    refusedWith(409, "conflict"),
    "the stale write is a 409 conflict problem",
  );

  const fresh = await owner.GET(route, { params: { path: member } });
  assert.equal(orThrow(fresh).label, "First writer", "a fresh read has the first writer's label");
});

test("a replace without If-Match is a 428", async () => {
  const { member } = await tenantWithBook();
  const refused = await owner.PUT("/libraries/{t}/books/{aggregate_id}", {
    params: { path: member } as never,
    body: { label: "No version" },
  });
  assert.throws(() => orThrow(refused), refusedWith(428, "precondition-required"), "no If-Match is a 428 problem");
});

test("a read of an id never created is a 404 with a problem", async () => {
  const { t } = await tenantWithBook();
  const gone = await owner.GET("/libraries/{t}/books/{aggregate_id}", {
    params: { path: { t, aggregate_id: "never-created" } },
  });
  assert.throws(() => orThrow(gone), refusedWith(404, "not-found"), "an unknown id is a 404 problem");
});

test("a reader who replaces a book is a 403", async () => {
  const { t, member } = await tenantWithBook();
  const route = "/libraries/{t}/books/{aggregate_id}" as const;
  await grantRole(t, "other", "reader");

  const read = await other.GET(route, { params: { path: member } });
  const book = orThrow(read);
  const refused = await other.PUT(route, {
    params: { path: member, header: { "If-Match": versionOf(read.response) } },
    body: { label: `${book.label} (edited)` },
  });
  assert.throws(() => orThrow(refused), refusedWith(403, "forbidden"), "a reader's replace is a 403 problem");
});

test("a book without a label is a 422", async () => {
  const { t } = await tenantWithBook();
  const refused = await owner.POST("/libraries/{t}/books", {
    params: { path: { t } },
    body: {} as never,
  });
  assert.throws(() => orThrow(refused), refusedWith(422, "invalid-body"), "a book with no label is a 422 problem");
});
