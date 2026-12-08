import { createRpClient } from "./generated/rp_client.js";
import type { paths } from "./api/paths.js";

export const api = createRpClient<paths>({
  baseUrl: "/api",
  token: () => import.meta.env.VITE_RP_TOKEN,
});
