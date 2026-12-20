// A comment through the client: posted by a commenter, read back in the thread (typed-ts-client D-6, DD-3).
// The create's `Location` is `{member}/comments`, so the comment is read from the 201 body.
// Thread pages are offset-paged: read call by call, not through `pages`.
import assert from "node:assert/strict";
import { test } from "node:test";

import { orThrow } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { grantRole, other, owner, refusedWith, tenantWithBook } from "./toy.js";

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

test("a page names its authors and roles, and the thread is posted and read by the target's IRI", async () => {
  const { t, member } = await tenantWithBook();
  await grantRole(t, "other", "commenter");
  const book = orThrow(await owner.GET("/libraries/{t}/books/{aggregate_id}", { params: { path: member } }));
  const target = String(book.id);
  const byIri = "/libraries/{t}/rp-comments" as const;
  const own = "/libraries/{t}/books/{aggregate_id}/comments" as const;

  const posted = await other.POST(byIri, {
    params: { path: { t }, query: { target } },
    body: { body_value: "By IRI." },
  });
  const comment = orThrow(posted);
  assert.equal(posted.response.status, 201, "the comment is created");
  assert.ok(
    posted.response.headers.get("Location")?.endsWith(`/books/${member.aggregate_id}/comments`),
    "the Location is the member's comments path",
  );

  const page = orThrow(await other.GET(byIri, { params: { path: { t }, query: { target } } }));
  assert.deepEqual(
    (page.comments ?? []).map((held) => held.id),
    [comment.id],
    "the thread by IRI holds the comment",
  );
  assert.deepEqual(page.authors, [], "the toy wires no identity, so no author is named");
  assert.ok(page.audience_roles?.includes("commenter"), "the page lists the roles a comment may address");
  assert.ok(page.caller_roles?.includes("commenter"), "the page lists the roles the caller holds");

  const same = orThrow(await other.GET(own, { params: { path: member } }));
  assert.deepEqual(same, page, "the member route answers the same page");

  const elsewhere = await other.GET(byIri, { params: { path: { t }, query: { target: "https://example.org/nothing" } } });
  assert.throws(() => orThrow(elsewhere), refusedWith(404), "an IRI of no aggregate of the tenant is not found");
});
