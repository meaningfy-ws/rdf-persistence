# #984 docs: calling the typed client from a server (Node, Next.js)
`howto/typescript-client.adoc` and `reference/typescript.adoc` (unchanged in 0.40.0) describe a
browser front end. A consumer that calls the service from a server needs, and today writes itself:

1. a `fetch` that sets `cache: "no-store"`, so Next.js never caches an API answer;
2. a mapping of a network failure, which the client rethrows as is and not as an `ApiError`, to a
   refusal the application shows (for example 503);
3. a refusal before the call when there is no token (the client sends the request without
   `Authorization`);
4. a choice where an answer carries no `ETag`: `versionOf` throws (`rp_client.ts.jinja` at v0.40.0,
   lines 71-78) while a consumer may need "no version".

**Ask:** a how-to section for server-side use covering 1-4; and for 2 and 3, consider options on
`createRpClient` (an `ApiError` for a network failure; refuse without a token) so each consumer does
not write the same wrapper.

**Consumer meanwhile:** one wrapper around `createRpClient` in its adapters layer, each behaviour
the toolkit should own marked with this issue.

Requested for 0.41.0. Re-checked against v0.40.0: not addressed.

