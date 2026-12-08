# #982 feat: a folder of its own for the typed client (rp_client.ts)
`rp-generate` writes `rp_client.ts` beside the TypeScript of the entry that sets
`typescript-client = true`; when several entries write TypeScript, only the entry with
`toolkit-typescript = true` may set it. 0.40.0 adds `react-layer`, which writes `rp_react/` beside
it too (CHANGELOG [0.40.0], "The generator key `react-layer`").

In a layered front end that folder is often the domain layer, which every layer may import, client
components included. `rp_client.ts` is an HTTP runtime that imports `openapi-fetch`
(`rdf_persistence_generation/templates/typescript/rp_client.ts.jinja` at v0.40.0, lines 1-2); it
belongs in a server-only adapters layer. A runtime import in the generated domain folder also breaks
a `tsc --strict` check of the generated types run without the front end's `node_modules`.

**Ask:** let the entry name the folder for `rp_client.ts` (and `rp_react/`), for example
`typescript-client = "frontend/src/adapters/api/generated"`, with `rp_client.ts` importing `Problem`
from the toolkit-typescript folder as other entries' modules do. `true` keeps today's behaviour.

**Consumer meanwhile:** keeps the file where it is written and forbids importing it outside its
adapters layer by its own lint rule.

Requested for 0.41.0. Re-checked against v0.40.0: not addressed.

