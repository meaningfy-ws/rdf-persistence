// Compile-time check of an `exactly_one_of` class through the typed client (#1261).
// Nothing here runs: `tsc` must accept the read as the model type, and the model value as the body.
import {
  createRpClient,
  orThrow,
  versionOf,
} from "../../fixtures/library/web/src/domain/generated/rp_client.js";
import type { GrantSet } from "../../fixtures/library/web/src/domain/generated/index.js";
import type { paths } from "../paths.js";

const api = createRpClient<paths>({ baseUrl: "http://localhost", token: () => "token" });

/** Reads the grants of the tenant `t` as the model type and sends them back unchanged. */
export async function resendGrants(t: string): Promise<GrantSet> {
  const read = await api.GET("/libraries/{t}/grants", { params: { path: { t } } });
  const grants: GrantSet = orThrow(read);
  const replaced = await api.PUT("/libraries/{t}/grants", {
    params: { path: { t }, header: { "If-Match": versionOf(read.response) } },
    body: grants,
  });
  return orThrow(replaced);
}
