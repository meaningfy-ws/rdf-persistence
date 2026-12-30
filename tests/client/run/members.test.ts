// An offset-paged listing is read page by page with `offsetPages` (#989): a collection's members
// page by offset and carry no cursor, so `pages` refuses them. The tenant listing and the referrers of
// an aggregate take only `limit` and `offset` too (#1281).
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  memberIdOf,
  offsetPages,
  orThrow,
  versionOf,
} from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { clientOf, newTenant, owner, tenantWithBook } from "./toy.js";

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

const lister = clientOf("lister"); // reads only the tenants made here, whatever the other files make

/** The names each page of `walk` holds; `afterFirst` runs once the first page is read. */
async function read(walk: AsyncGenerator<string[]>, afterFirst?: () => Promise<void>): Promise<string[][]> {
  const seen: string[][] = [];
  for await (const names of walk) {
    seen.push(names);
    if (seen.length === 1) await afterFirst?.();
  }
  return seen;
}

/** Walks a listing of `add`ed things at each size a walk can end on, and while it shrinks. */
async function walkedToItsEnd(
  walk: () => AsyncGenerator<string[]>,
  add: () => Promise<string>,
  remove: (name: string) => Promise<void>,
): Promise<void> {
  const sizes = (seen: string[][]) => seen.map((names) => names.length);
  assert.deepEqual(await read(walk()), [[]], "an empty listing is one empty page");

  const names: string[] = [];
  for (let n = 0; n < 4; n += 1) names.push(await add());
  const full = await read(walk());
  assert.deepEqual(sizes(full), [2, 2], "no page is asked after a last one that is full");
  assert.deepEqual(full.flat().sort(), [...names].sort(), "each one is read, once");

  names.push(await add());
  const short = await read(walk());
  assert.deepEqual(sizes(short), [2, 2, 1], "the last page is not full");
  assert.deepEqual(short.flat().sort(), [...names].sort(), "each one is read, once");

  const shrunk = await read(walk(), async () => {
    for (const name of names.slice(0, 3)) await remove(name);
  });
  assert.deepEqual(sizes(shrunk), [2, 0], "the walk ends when two are left of five");
}

test("the tenant listing is walked to its end by offset", async () => {
  async function* walk() {
    for await (const tenants of offsetPages((offset) =>
      lister.GET("/libraries", { params: { query: { limit: 2, offset } } }),
    )) {
      yield tenants.map((tenant) => tenant.id.split("/").pop() ?? "");
    }
  }
  const add = async () => {
    const made = await lister.POST("/libraries", {
      body: { label: "Ghent", root: { description: "Books for all.", city: "Ghent" } },
    });
    orThrow(made);
    return memberIdOf(made.response);
  };
  const remove = async (t: string) => {
    const path = { t };
    const held = await lister.GET("/libraries/{t}/grants", { params: { path } });
    orThrow(held);
    const header = { "If-Match": versionOf(held.response) };
    orThrow(await lister.DELETE("/libraries/{t}", { params: { path, header } }));
  };
  await walkedToItsEnd(walk, add, remove);
});

test("the referrers of a book are walked to their end by offset", async () => {
  const { t, member } = await tenantWithBook();
  const book = orThrow(await owner.GET("/libraries/{t}/books/{aggregate_id}", { params: { path: member } }));
  async function* walk() {
    for await (const referrers of offsetPages((offset) =>
      owner.GET("/libraries/{t}/books/{aggregate_id}/referrers", {
        params: { path: member, query: { limit: 2, offset } },
      }),
    )) {
      yield referrers.map((item) => item.referrer_id ?? "");
    }
  }
  const add = async () => {
    const made = await owner.POST("/libraries/{t}/shelves", {
      params: { path: { t } },
      body: { label: "Shelf", member_class: "Book", has_part: [String(book.id)] },
    });
    orThrow(made);
    return memberIdOf(made.response);
  };
  const remove = async (aggregate_id: string) => {
    const path = { t, aggregate_id };
    const shelf = await owner.GET("/libraries/{t}/shelves/{aggregate_id}", { params: { path } });
    orThrow(shelf);
    const header = { "If-Match": versionOf(shelf.response) };
    orThrow(await owner.DELETE("/libraries/{t}/shelves/{aggregate_id}", { params: { path, header } }));
  };
  await walkedToItsEnd(walk, add, remove);
});
