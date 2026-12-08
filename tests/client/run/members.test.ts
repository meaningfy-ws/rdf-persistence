// An offset-paged listing is read page by page with `offsetPages` (#989): a collection's members
// page by offset and carry no cursor, so `pages` refuses them.
import assert from "node:assert/strict";
import { test } from "node:test";

import { memberIdOf, offsetPages, orThrow } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { newTenant, owner } from "./toy.js";

test("a shelf of five books is read in member pages of two, two and one", async () => {
  const t = await newTenant();
  const books: string[] = [];
  for (const label of ["One", "Two", "Three", "Four", "Five"]) {
    const created = await owner.POST("/libraries/{t}/books", { params: { path: { t } }, body: { label } });
    orThrow(created);
    const read = await owner.GET("/libraries/{t}/books/{aggregate_id}", {
      params: { path: { t, aggregate_id: memberIdOf(created.response) } },
    });
    books.push(String(orThrow(read).id));
  }
  const shelf = await owner.POST("/libraries/{t}/shelves", {
    params: { path: { t } },
    body: { label: "Shelf", member_class: "Book", has_part: books },
  });
  orThrow(shelf);
  const aggregate_id = memberIdOf(shelf.response);

  const sizes: number[] = [];
  const seen: string[] = [];
  for await (const items of offsetPages((offset) =>
    owner.GET("/libraries/{t}/shelves/{aggregate_id}/members", {
      params: { path: { t, aggregate_id }, query: { limit: 2, offset } },
    }),
  )) {
    sizes.push(items.length);
    seen.push(...items.map((item) => (item as { id: string }).id)); // a member is any served class
  }
  assert.deepEqual(sizes, [2, 2, 1], "the pages hold 2, 2 and 1 members");
  assert.deepEqual([...seen].sort(), [...books].sort(), "every member is read, once each");
});
