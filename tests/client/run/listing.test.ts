// A cursor-paged listing is read page by page (typed-ts-client D-3, D-6, DD-8).
// The toy gives `next_cursor` only to a summary listing, one that sends `fields`.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { paths } from "../paths.js";
import {
  ApiError,
  createRpClient,
  memberIdOf,
  orThrow,
  pages,
} from "../../fixtures/library/web/src/domain/generated/rp_client.js";

const baseUrl = process.env.RP_BASE_URL as string;
const tokens = JSON.parse(process.env.RP_TOKENS as string) as Record<string, string>;

const owner = createRpClient<paths>({ baseUrl, token: () => tokens.owner });

/** A tenant of its own with five books, two of them fiction; gives the tenant and the book ids. */
async function tenantWithFiveBooks() {
  const made = await owner.POST("/libraries", {
    body: { label: "Ghent", root: { description: "Books for all.", city: "Ghent" } },
  });
  orThrow(made);
  const t = memberIdOf(made.response);
  const ids: string[] = [];
  for (const [label, genre] of [
    ["One", "fiction"],
    ["Two", "nonfiction"],
    ["Three", "fiction"],
    ["Four", "poetry"],
    ["Five", "nonfiction"],
  ] as const) {
    const created = await owner.POST("/libraries/{t}/books", {
      params: { path: { t } },
      body: { label, genre },
    });
    orThrow(created);
    ids.push(memberIdOf(created.response));
  }
  return { t, ids };
}

test("five books are read in pages of two, two and one", async () => {
  const { t, ids } = await tenantWithFiveBooks();
  const sizes: number[] = [];
  const seen: string[] = [];
  for await (const items of pages((cursor) =>
    owner.GET("/libraries/{t}/books", {
      params: { path: { t }, query: { limit: 2, cursor, fields: ["label"] } },
    }),
  )) {
    sizes.push(items.length);
    seen.push(...items.map((book) => String(book.id)));
  }
  assert.deepEqual(sizes, [2, 2, 1], "the pages hold 2, 2 and 1 books");
  assert.equal(new Set(seen).size, 5, "no book is read twice");
  assert.deepEqual(
    seen.map((id) => id.split("/").pop()).sort(),
    [...ids].sort(),
    "the five created ids are read, once each",
  );
});

test("a filtered listing is one page of the matches", async () => {
  const { t } = await tenantWithFiveBooks();
  const sizes: number[] = [];
  for await (const items of pages((cursor) =>
    owner.GET("/libraries/{t}/books", {
      params: { path: { t }, query: { limit: 10, cursor, fields: ["label"], genre: "fiction" } },
    }),
  )) {
    sizes.push(items.length);
  }
  assert.deepEqual(sizes, [2], "the two fiction books are one page");
});

test("a refused page ends the loop with an ApiError and its problem", async () => {
  const { t } = await tenantWithFiveBooks();
  await assert.rejects(
    async () => {
      for await (const _items of pages((cursor) =>
        owner.GET("/libraries/{t}/books", {
          // a cursor the service never gave
          params: { path: { t }, query: { limit: 2, cursor: cursor ?? "forged", fields: ["label"] } },
        }),
      )) {
        // the first page is refused: nothing to read
      }
    },
    (error: unknown) => error instanceof ApiError && error.status === 400 && error.problem !== undefined,
    "a forged cursor is a 400 ApiError carrying a problem",
  );
});
