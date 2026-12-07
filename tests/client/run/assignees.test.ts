// Assignees set through the client, under the fixture's assignable review workflow (typed-ts-client D-6, DD-3).
import assert from "node:assert/strict";
import { test } from "node:test";

import type { components, paths } from "../paths.js";
import { orThrow, versionOf } from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import { clientOf, grantRole, owner, principals, tenantWithBook } from "./toy.js";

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
