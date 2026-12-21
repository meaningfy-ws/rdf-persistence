// The client's version rules and token middleware against the toy (typed-ts-client D-6).
import assert from "node:assert/strict";
import { test } from "node:test";

import { ApiError, maybeVersionOf, memberIdOf, orThrow, versionOf } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { anonymous, newTenant, owner, refusedWith, tenantWithBook } from "./toy.js";

test("an owner creates, reads, replaces and deletes a book", async () => {
  const t = await newTenant();
  const path = { t };

  const created = await owner.POST("/libraries/{t}/books", {
    params: { path },
    body: { label: "Dune" },
  });
  orThrow(created);
  const aggregate_id = memberIdOf(created.response);
  const member = { t, aggregate_id };

  const read = await owner.GET("/libraries/{t}/books/{aggregate_id}", { params: { path: member } });
  const book = orThrow(read);
  assert.equal(book.label, "Dune", "the read gives the label that was created");

  const replaced = await owner.PUT("/libraries/{t}/books/{aggregate_id}", {
    params: { path: member, header: { "If-Match": versionOf(read.response) } },
    body: { label: "Dune Messiah" },
  });
  orThrow(replaced);

  const again = await owner.GET("/libraries/{t}/books/{aggregate_id}", { params: { path: member } });
  assert.equal(orThrow(again).label, "Dune Messiah", "the read after the replace has the new label");

  const deleted = await owner.DELETE("/libraries/{t}/books/{aggregate_id}", {
    params: { path: member, header: { "If-Match": versionOf(again.response) } },
  });
  orThrow(deleted);

  const gone = await owner.GET("/libraries/{t}/books/{aggregate_id}", { params: { path: member } });
  assert.throws(() => orThrow(gone), refusedWith(404), "the read after the delete is a 404");
});

test("a listing carries no version: maybeVersionOf gives undefined, versionOf throws (TC-1.4f)", async () => {
  const { t } = await tenantWithBook();
  const listed = await owner.GET("/libraries/{t}/books", { params: { path: { t } } });
  assert.equal(maybeVersionOf(listed.response), undefined);
  assert.throws(() => versionOf(listed.response), ApiError);
});

test("a request with no token is a 401", async () => {
  const refused = await anonymous.POST("/libraries", {
    body: { label: "Ghent", root: { description: "Books for all.", city: "Ghent" } },
  });
  assert.throws(() => orThrow(refused), refusedWith(401), "no token is refused with a 401");
});
