// A tenant dumped as a blob by its librarian and restored through `bytesBody` by a restorer (typed-ts-client D-3, D-6, DD-3).
// The dump answers `application/gzip`, so the blob carries its type into the restore's `Content-Type`.
import assert from "node:assert/strict";
import { test } from "node:test";

import { bytesBody, memberIdOf, orThrow } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";

import type { paths } from "../paths.js";
import { createRpClient } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { clientOf, inThreeChunks, newTenant, owner } from "./toy.js";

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

test("a tenant dump restored from a stream of three chunks is a new tenant listing the two books (TC-1.3a)", async () => {
  const t = await newTenant();
  for (const label of ["Dune", "Emma"]) {
    orThrow(await owner.POST("/libraries/{t}/books", { params: { path: { t } }, body: { label } }));
  }
  const dump = orThrow(await owner.GET("/libraries/{t}/dump", { params: { path: { t } }, parseAs: "blob" }));
  const bytes = new Uint8Array(await dump.arrayBuffer());

  const restored = await restorer.POST("/libraries/restore", {
    ...bytesBody(inThreeChunks(bytes), "application/gzip", bytes.length),
  });
  orThrow(restored);
  assert.equal(restored.response.status, 201, "the dump is restored from the stream");
  const copy = memberIdOf(restored.response);
  const page = orThrow(await restorer.GET("/libraries/{t}/books", { params: { path: { t: copy } } }));
  assert.deepEqual((page.items ?? []).map((book) => book.label).sort(), ["Dune", "Emma"]);
});

test("a stream sent with its length reaches the server with that Content-Length, not chunked (TC-1.3e)", async () => {
  const received: Record<string, string | string[] | undefined>[] = [];
  const server = createServer((request, response) => {
    received.push(request.headers);
    request.resume().on("end", () => response.writeHead(201, { Location: "/libraries/x" }).end());
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  try {
    const api = createRpClient<paths>({ baseUrl: `http://127.0.0.1:${(server.address() as AddressInfo).port}` });
    await api.POST("/libraries/restore", { ...bytesBody(inThreeChunks(new Uint8Array(300)), "application/gzip", 300) });
  } finally {
    server.close();
  }
  assert.equal(received.length, 1, "the server saw the request");
  assert.equal(received[0]["content-length"], "300", "the given length is the one sent");
  assert.equal(received[0]["transfer-encoding"], undefined, "the body is not chunked");
  assert.equal(received[0]["content-type"], "application/gzip");
});
