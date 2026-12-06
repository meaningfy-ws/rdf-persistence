// The refusals of the toy reach the caller as typed errors (typed-ts-client D-3, D-6).
import assert from "node:assert/strict";
import { test } from "node:test";

import type { paths } from "../paths.js";
import {
  ApiError,
  createRpClient,
  memberIdOf,
  orThrow,
  versionOf,
} from "../../fixtures/library/web/src/domain/generated/rp_client.js";

const baseUrl = process.env.RP_BASE_URL as string;
const tokens = JSON.parse(process.env.RP_TOKENS as string) as Record<string, string>;

const owner = createRpClient<paths>({ baseUrl, token: () => tokens.owner });
const other = createRpClient<paths>({ baseUrl, token: () => tokens.other });

/** A tenant of its own, and one book in it, made by `owner`. */
async function tenantWithBook(label = "Dune") {
  const made = await owner.POST("/libraries", {
    body: { label: "Ghent", root: { description: "Books for all.", city: "Ghent" } },
  });
  orThrow(made);
  const t = memberIdOf(made.response);
  const created = await owner.POST("/libraries/{t}/books", {
    params: { path: { t } },
    body: { label },
  });
  orThrow(created);
  return { t, member: { t, aggregate_id: memberIdOf(created.response) } };
}

function refusedWith(status: number) {
  return (error: unknown) => error instanceof ApiError && error.status === status;
}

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

  const lost = await owner.PUT(route, {
    params: { path: member, header: { "If-Match": versionOf(second.response) } },
    body: { label: "Second writer" },
  });
  let caught: unknown;
  try {
    orThrow(lost);
  } catch (error) {
    caught = error;
  }
  assert.ok(refusedWith(409)(caught), "the stale write is a 409 ApiError");
  const problem = (caught as ApiError).problem;
  assert.ok(problem?.type.endsWith("problems/conflict"), `the problem type is the conflict IRI: ${problem?.type}`);

  const fresh = await owner.GET(route, { params: { path: member } });
  assert.equal(orThrow(fresh).label, "First writer", "a fresh read has the first writer's label");
});

test("a replace without If-Match is a 428", async () => {
  const { member } = await tenantWithBook();
  const refused = await owner.PUT("/libraries/{t}/books/{aggregate_id}", {
    params: { path: member } as never,
    body: { label: "No version" },
  });
  assert.throws(() => orThrow(refused), refusedWith(428), "no If-Match is a 428");
});

test("a read of an id never created is a 404 with a problem", async () => {
  const { t } = await tenantWithBook();
  const gone = await owner.GET("/libraries/{t}/books/{aggregate_id}", {
    params: { path: { t, aggregate_id: "never-created" } },
  });
  assert.throws(
    () => orThrow(gone),
    (error: unknown) => refusedWith(404)(error) && (error as ApiError).problem !== undefined,
    "an unknown id is a 404 carrying a problem",
  );
});

test("a reader who replaces a book is a 403", async () => {
  const { t, member } = await tenantWithBook();
  const route = "/libraries/{t}/books/{aggregate_id}" as const;
  const held = await owner.GET("/libraries/{t}/grants", { params: { path: { t } } });
  const grants = orThrow(held);
  const librarian = (grants.grants ?? []).find((grant) => grant.role === "librarian");
  assert.ok(librarian, "the creator holds the librarian role in the tenant");
  const assignee = librarian.assignee.replace(/owner$/, "other");
  assert.notEqual(assignee, librarian.assignee, "the other caller's principal is derived from the owner's");

  const granted = await owner.PUT("/libraries/{t}/grants", {
    params: { path: { t }, header: { "If-Match": versionOf(held.response) } },
    body: { grants: [...(grants.grants ?? []), { assignee, target: librarian.target, role: "reader" }] },
  });
  orThrow(granted);

  const read = await other.GET(route, { params: { path: member } });
  const book = orThrow(read);
  const refused = await other.PUT(route, {
    params: { path: member, header: { "If-Match": versionOf(read.response) } },
    body: { label: `${book.label} (edited)` },
  });
  assert.throws(() => orThrow(refused), refusedWith(403), "a reader's replace is a 403");
});

test("a book without a label is a 422", async () => {
  const { t } = await tenantWithBook();
  const refused = await owner.POST("/libraries/{t}/books", {
    params: { path: { t } },
    body: {} as never,
  });
  assert.throws(() => orThrow(refused), refusedWith(422), "a book with no label is a 422");
});
