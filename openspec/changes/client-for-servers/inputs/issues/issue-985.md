# #985 feat: a generated TypeScript test fake for consumers of the typed client
The typed client is checked against the served document (`paths.ts`), but a consumer's unit tests
still fake the service by hand: a fake `fetch` that matches URLs and returns hand-built JSON. A hand
fake does not fail when the API changes, so it drifts silently from the document the client is
typed by. A real consumer has over two thousand lines of such tests.

The toolkit already drives its own client against the served toy (`tests/client/run/toy.ts` at
v0.40.0) but ships nothing a consumer can use in its tests; 0.40.0's `rp_react/` adds no fake.

**Ask:** a test fake generated with, or typed by, the consumer's `paths` type: given a path
template, method and status, it accepts only answers of the documented type (problem documents
included), and records the calls; ideally with the version and `Location` headers the toolkit's
routes set.

**Consumer meanwhile:** types its own fakes by `paths.ts`, so a stale fake fails `tsc`.

Requested for 0.41.0. Re-checked against v0.40.0: not addressed.

