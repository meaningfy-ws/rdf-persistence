# #983 feat: typed-client helpers for a streamed request body
`upload` and `bytesBody` take a `Blob` (`rp_client.ts.jinja` at v0.40.0, lines 113-143). A
server-side adapter that proxies a browser upload (for example a Next.js route handler in front of
the API) passes the incoming `ReadableStream` on with its `Content-Type` and `Content-Length` and
`duplex: "half"`, so a large file is not held in memory by the proxy. Turning the stream into a
`Blob` buffers the whole file in the proxy, on top of the service's own parsing cost
(`howto/serve-collaboration-routes.adoc` at v0.40.0, § "Upload and replace": about 8.5 times the
file while parsed).

**Ask:** a helper, or a documented pattern, that takes a `ReadableStream` with its media type and
length, both as a raw body and as the `file` part of the multipart shape `upload` builds.

**Consumer meanwhile:** a marked patch in its upload adapters that passes the stream to
openapi-fetch itself, removed when this ships.

Requested for 0.41.0. Re-checked against v0.40.0: not addressed.

