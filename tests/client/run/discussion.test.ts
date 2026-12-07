// A comment through the client: posted by a commenter, read back in the thread (typed-ts-client D-6, DD-3).
// The create's `Location` is `{member}/comments`, so the comment is read from the 201 body.
// Thread pages are offset-paged: read call by call, not through `pages`.
import assert from "node:assert/strict";
import { test } from "node:test";

import { orThrow } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { grantRole, other, owner, tenantWithBook } from "./toy.js";

test("a commenter's comment is answered with a 201 and held in the thread", async () => {
  const { t, member } = await tenantWithBook();
  await grantRole(t, "other", "commenter");
  const route = "/libraries/{t}/books/{aggregate_id}/comments" as const;

  const posted = await other.POST(route, {
    params: { path: member },
    body: { body_value: "A classic." },
  });
  const comment = orThrow(posted);
  assert.equal(posted.response.status, 201, "the comment is created");
  assert.equal(comment.body_value, "A classic.", "the 201 body is the comment sent");

  const thread = orThrow(await owner.GET(route, { params: { path: member, query: { limit: 10, offset: 0 } } }));
  assert.deepEqual(
    (thread.comments ?? []).map((held) => held.id),
    [comment.id],
    "the thread holds the comment, once",
  );
});
