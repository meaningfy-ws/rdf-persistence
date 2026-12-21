// A scan's file through the client: uploaded, read as a blob, replaced and deleted (typed-ts-client D-3, D-6).
// The create and the replace are multipart with `file` and `document` (the `Scan`) both required (task 2.0).
import assert from "node:assert/strict";
import { test } from "node:test";

import { bytesBody, memberIdOf, orThrow, upload, versionOf } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { inThreeChunks, owner, refusedWith, tenantWithBook } from "./toy.js";

const PDF = "application/pdf";
const content = "/libraries/{t}/scans/{aggregate_id}/content" as const;

function bytesOf(size: number, seed: number): Uint8Array<ArrayBuffer> {
  const bytes = new Uint8Array(size);
  bytes.forEach((_, i) => (bytes[i] = (i * 7 + seed) % 256));
  return bytes;
}

/** A book and a scan of it, uploaded by `owner`: the scan's path, its document and the bytes sent. */
async function scannedBook() {
  const { t, member: book } = await tenantWithBook();
  const read = orThrow(await owner.GET("/libraries/{t}/books/{aggregate_id}", { params: { path: book } }));
  const document = { label: "Dune, scanned", scan_of: read.id };
  const sent = bytesOf(256, 1);
  const created = await owner.POST("/libraries/{t}/scans", {
    params: { path: { t } },
    ...upload(new Blob([sent], { type: PDF }), "scan.pdf", document),
  });
  orThrow(created);
  assert.equal(created.response.status, 201, "the scan is created");
  return { scan: { t, aggregate_id: memberIdOf(created.response) }, document, sent, etag: versionOf(created.response) };
}

async function contentOf(scan: { t: string; aggregate_id: string }) {
  const read = await owner.GET(content, { params: { path: scan }, parseAs: "blob" });
  return { blob: orThrow(read), type: read.response.headers.get("Content-Type") };
}

test("a scan uploaded is read back as the same bytes, typed application/pdf", async () => {
  const { scan, sent } = await scannedBook();
  const { blob, type } = await contentOf(scan);
  assert.deepEqual(new Uint8Array(await blob.arrayBuffer()), sent, "the content read is the bytes sent");
  assert.equal(type, PDF, "the content is served as the media type it was sent in");
});

test("a browser's multipart body passed on as a stream creates the scan with the same bytes (TC-1.3b)", async () => {
  const { t, member: book } = await tenantWithBook();
  const read = orThrow(await owner.GET("/libraries/{t}/books/{aggregate_id}", { params: { path: book } }));
  const sent = bytesOf(256, 5);
  const boundary = "rp-boundary-1";
  const encoder = new TextEncoder();
  const head = encoder.encode(
    `--${boundary}\r\nContent-Disposition: form-data; name="file"; filename="scan.pdf"\r\nContent-Type: ${PDF}\r\n\r\n`,
  );
  const tail = encoder.encode(
    `\r\n--${boundary}\r\nContent-Disposition: form-data; name="document"\r\nContent-Type: application/json\r\n\r\n` +
      `${JSON.stringify({ label: "Dune, streamed", scan_of: read.id })}\r\n--${boundary}--\r\n`,
  );
  const body = new Uint8Array([...head, ...sent, ...tail]);

  const created = await owner.POST("/libraries/{t}/scans", {
    params: { path: { t } },
    ...bytesBody(inThreeChunks(body), `multipart/form-data; boundary=${boundary}`, body.length),
  });
  orThrow(created);
  assert.equal(created.response.status, 201, "the scan is created from the stream");
  const { blob } = await contentOf({ t, aggregate_id: memberIdOf(created.response) });
  assert.deepEqual(new Uint8Array(await blob.arrayBuffer()), sent, "the content read is the 256 bytes sent");
});

test("a scan deleted with its ETag answers 204, and its content is then a 404", async () => {
  const { scan } = await scannedBook();
  const read = await owner.GET("/libraries/{t}/scans/{aggregate_id}", { params: { path: scan } });
  orThrow(read);
  const deleted = await owner.DELETE("/libraries/{t}/scans/{aggregate_id}", {
    params: { path: scan, header: { "If-Match": versionOf(read.response) } },
  });
  orThrow(deleted);
  assert.equal(deleted.response.status, 204, "the scan is deleted");
  await assert.rejects(contentOf(scan), refusedWith(404), "a deleted scan has no content");
});

test("a replace with the create's ETag gives a new one and new bytes; with the old ETag it is a 409", async () => {
  const { scan, document, etag: before } = await scannedBook();
  const replacement = bytesOf(128, 2);
  const replace = (ifMatch: string, bytes: Uint8Array<ArrayBuffer>) =>
    owner.PUT(content, {
      params: { path: scan, header: { "If-Match": ifMatch } },
      ...upload(new Blob([bytes], { type: PDF }), "scan.pdf", document),
    });

  const replaced = await replace(before, replacement);
  orThrow(replaced);
  assert.equal(replaced.response.status, 200, "the content is replaced");
  assert.notEqual(versionOf(replaced.response), before, "the replace gives a new ETag");
  const { blob } = await contentOf(scan);
  assert.deepEqual(new Uint8Array(await blob.arrayBuffer()), replacement, "the content read is the new bytes");

  const stale = bytesOf(64, 3);
  await assert.rejects(async () => orThrow(await replace(before, stale)), refusedWith(409), "a stale replace is refused");
  const after = await contentOf(scan);
  assert.deepEqual(new Uint8Array(await after.blob.arrayBuffer()), replacement, "a stale replace leaves the new bytes");
});
