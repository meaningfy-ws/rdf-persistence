// A tenant dumped as a blob by its librarian and restored through `bytesBody` by a restorer (typed-ts-client D-3, D-6, DD-3).
// The dump answers `application/gzip`, so the blob carries its type into the restore's `Content-Type`.
import assert from "node:assert/strict";
import { test } from "node:test";

import { bytesBody, memberIdOf, orThrow } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { clientOf, newTenant, owner } from "./toy.js";

const restorer = clientOf("restorer");

test("a tenant of two books, dumped and restored, is a new tenant listing the two books", async () => {
  const t = await newTenant();
  for (const label of ["Dune", "Emma"]) {
    orThrow(await owner.POST("/libraries/{t}/books", { params: { path: { t } }, body: { label } }));
  }
  const dump = orThrow(await owner.GET("/libraries/{t}/dump", { params: { path: { t } }, parseAs: "blob" }));
  assert.equal(dump.type, "application/gzip", "the dump's blob carries the gzip type the restore sends on");

  // The restore grants its caller the creator role in the new tenant, so the restorer may list it.
  const restored = await restorer.POST("/libraries/restore", { ...bytesBody(dump) });
  orThrow(restored);
  assert.equal(restored.response.status, 201, "the dump is restored");
  const copy = memberIdOf(restored.response);
  assert.notEqual(copy, t, "the restore makes a new tenant");

  const page = orThrow(await restorer.GET("/libraries/{t}/books", { params: { path: { t: copy } } }));
  assert.deepEqual(
    (page.items ?? []).map((book) => book.label).sort(),
    ["Dune", "Emma"],
    "the new tenant lists the same two books",
  );
});
