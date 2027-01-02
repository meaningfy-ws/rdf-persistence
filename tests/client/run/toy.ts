// The served toy as the run tests reach it: a client per caller and the steps they share (typed-ts-client D-6).
// The base URL, tokens and principals come from the pytest test's environment (D-7).
import assert from "node:assert/strict";

import type { GrantSet } from "../../fixtures/library/web/src/domain/generated/index.js";
import type { paths } from "../paths.js";
import {
  ApiError,
  createRpClient,
  memberIdOf,
  orThrow,
  versionOf,
} from "../../fixtures/library/web/src/domain/generated/rp_client.js";

const baseUrl = process.env.RP_BASE_URL as string;
const tokens = JSON.parse(process.env.RP_TOKENS as string) as Record<string, string>;

/** Each caller's principal IRI, by the name the fixture gives it. */
export const principals = JSON.parse(process.env.RP_PRINCIPALS as string) as Record<string, string>;

/** The client of the caller the fixture names `caller`; `undefined` sends no token. */
export function clientOf<Paths extends {} = paths>(caller: string | undefined) {
  return createRpClient<Paths>({ baseUrl, token: () => (caller === undefined ? undefined : tokens[caller]) });
}

export const owner = clientOf("owner");
export const other = clientOf("other");
export const anonymous = clientOf(undefined);

/** The bytes as a stream of three chunks. */
export function inThreeChunks(bytes: Uint8Array): ReadableStream<Uint8Array> {
  const step = Math.ceil(bytes.length / 3);
  return new ReadableStream({
    start(controller) {
      for (let at = 0; at < bytes.length; at += step) controller.enqueue(bytes.slice(at, at + step));
      controller.close();
    },
  });
}

/** A tenant of its own, made by `owner`, who holds `librarian` in it; gives its id. */
export async function newTenant(): Promise<string> {
  const made = await owner.POST("/libraries", {
    body: { label: "Ghent", root: { description: "Books for all.", city: "Ghent" } },
  });
  orThrow(made);
  return memberIdOf(made.response);
}

/** A new tenant and one book in it, made by `owner`. */
export async function tenantWithBook(label = "Dune") {
  const t = await newTenant();
  const created = await owner.POST("/libraries/{t}/books", {
    params: { path: { t } },
    body: { label },
  });
  orThrow(created);
  return { t, member: { t, aggregate_id: memberIdOf(created.response) } };
}

/** `owner` grants the caller the fixture names `caller` the tenant role `role`, through the grants route. */
export async function grantRole(t: string, caller: string, role: string): Promise<void> {
  const held = await owner.GET("/libraries/{t}/grants", { params: { path: { t } } });
  const grants: GrantSet = orThrow(held);
  const librarian = (grants.grants ?? []).find((grant) => grant.role === "librarian");
  assert.ok(librarian, "the creator holds the librarian role in the tenant");
  const assignee = principals[caller];
  assert.ok(assignee, `the fixture gives the principal of ${caller}`);
  const granted = await owner.PUT("/libraries/{t}/grants", {
    params: { path: { t }, header: { "If-Match": versionOf(held.response) } },
    body: { grants: [...(grants.grants ?? []), { assignee, target: librarian.target, role }] },
  });
  orThrow(granted);
}

/** An `ApiError` of this status; given `kind`, its problem document has the type `.../problems/<kind>`. */
export function refusedWith(status: number, kind?: string) {
  return (error: unknown) =>
    error instanceof ApiError &&
    error.status === status &&
    (kind === undefined || error.problem?.type.endsWith(`problems/${kind}`) === true);
}
