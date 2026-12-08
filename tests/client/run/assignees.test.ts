// Assignees set through the client, under the fixture's assignable review workflow (typed-ts-client D-6, DD-3).
import assert from "node:assert/strict";
import { test } from "node:test";

import type { components, paths } from "../paths.js";
import { orThrow, versionOf } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { clientOf, grantRole, other, owner, principals, tenantWithBook } from "./toy.js";

// DD-14: the golden is built from the toy's default workflow, which is not assignable, so `paths` has no
// `PUT …/assignees`. Widen it by that one operation: the replace's parameters and answers (a book with
// its new ETag), the body `AssigneesRequest`, both from the golden's components. Drop this widening when
// the golden gains the operation: `paths` then holds it, and `clientOf("owner")` serves it as it is.
type Member = "/libraries/{t}/books/{aggregate_id}";
type Assign = Omit<paths[Member]["put"], "requestBody"> & {
  requestBody: { content: { "application/json": components["schemas"]["AssigneesRequest"] } };
};
type Assignable = paths & { [P in `${Member}/assignees`]: { parameters: paths[Member]["parameters"]; put: Assign } };

const assigner = clientOf<Assignable>("owner");

test("assignees set with If-Match give a new ETag and are listed in the assignments", async () => {
  const { t, member } = await tenantWithBook();
  await grantRole(t, "other", "reader"); // an assignee must be one who may read the book
  const read = await owner.GET("/libraries/{t}/books/{aggregate_id}", { params: { path: member } });
  orThrow(read);
  const before = versionOf(read.response);

  const assigned = await assigner.PUT("/libraries/{t}/books/{aggregate_id}/assignees", {
    params: { path: member, header: { "If-Match": before } },
    body: { assigned_to: [principals.other] },
  });
  orThrow(assigned);
  assert.notEqual(versionOf(assigned.response), before, "the assignment gives a new ETag");

  const page = orThrow(
    await owner.GET("/libraries/{t}/books/{aggregate_id}/assignments", {
      params: { path: member, query: { limit: 10, offset: 0 } },
    }),
  );
  assert.deepEqual(
    (page.assignments ?? []).map((change) => change.assigned_principals),
    [[principals.other]],
    "the one assignment lists the principal added",
  );
});

/** A book in `in_review` and `other` a reviewer: the holder of a role on an edge that leaves the state may take it. */
async function reviewBook() {
  const { t, member } = await tenantWithBook();
  await grantRole(t, "other", "reviewer");
  const read = await owner.GET("/libraries/{t}/books/{aggregate_id}", { params: { path: member } });
  orThrow(read);
  orThrow(
    await owner.POST("/libraries/{t}/books/{aggregate_id}/transitions", {
      params: { path: member, header: { "If-Match": versionOf(read.response) } },
      body: { target_state: "in_review" },
    }),
  );
  return { t, member };
}

test("a reviewer takes a book, again keeping the ETag, then drops it, again keeping the ETag", async () => {
  const { member } = await reviewBook();

  const taken = await other.POST("/libraries/{t}/books/{aggregate_id}/assignees/self", { params: { path: member } });
  const book = orThrow(taken);
  assert.deepEqual(book.assigned_to, [principals.other], "the caller joined the set");
  const takenVersion = versionOf(taken.response);

  const again = await other.POST("/libraries/{t}/books/{aggregate_id}/assignees/self", { params: { path: member } });
  orThrow(again);
  assert.equal(versionOf(again.response), takenVersion,"a second take keeps the ETag");

  const dropped = await other.DELETE("/libraries/{t}/books/{aggregate_id}/assignees/self", {
    params: { path: member },
  });
  const left = orThrow(dropped);
  assert.deepEqual(left.assigned_to ?? [], [], "the caller left the set");
  assert.notEqual(versionOf(dropped.response), takenVersion,"the drop is a new version");

  const dropAgain = await other.DELETE("/libraries/{t}/books/{aggregate_id}/assignees/self", {
    params: { path: member },
  });
  orThrow(dropAgain);
  assert.equal(versionOf(dropAgain.response), versionOf(dropped.response), "a second drop keeps the ETag");
});

test("the assignable principals are paged, sorted by principal, with their roles and no email", async () => {
  const { t } = await tenantWithBook();
  await grantRole(t, "other", "reviewer");

  const page = orThrow(
    await owner.GET("/libraries/{t}/rp-assignable", { params: { path: { t }, query: { limit: 10, offset: 0 } } }),
  );
  const listed = page.principals.map((item) => item.principal);
  assert.deepEqual(listed, [...listed].sort(), "sorted by principal");
  assert.ok(listed.includes(principals.other as string), "the reviewer is assignable");
  const reviewer = page.principals.find((item) => item.principal === principals.other);
  assert.deepEqual(reviewer?.tenant_roles, ["reviewer"], "the roles it holds on the tenant");
  for (const item of page.principals) {
    assert.ok(item.tenant_roles !== undefined, "tenant_roles is present");
    assert.ok(!("email" in item), "no email key");
    assert.equal(item.display_name, undefined, "the toy wires no identity, so no display name");
  }

  const second = orThrow(
    await owner.GET("/libraries/{t}/rp-assignable", { params: { path: { t }, query: { limit: 1, offset: 1 } } }),
  );
  assert.deepEqual(
    second.principals.map((item) => item.principal),
    listed.slice(1, 2),
    "offset and limit page the same order",
  );
});
