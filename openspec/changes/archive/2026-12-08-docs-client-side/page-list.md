# Page list of docs-client-side

Part of the PLAN ([design.md](design.md) D-1, D-5, D-6 point here). Paths are under
`docs/modules/ROOT/pages/`. Gap ids are those of p8-synthesis § Docs restructure § 4.

## The frame: where client-side and configured-artefact pages go

| Kind | Nav section (`nav.adoc` title) | Path prefix |
|---|---|---|
| tutorial | `Start here` | `tutorials/` |
| how-to for a client or a surface (TypeScript, MCP, SPARQL, GraphQL, React layer) | `How-to: clients and surfaces` (new, after `How-to: set up and serve`; added by the first change that ships a page in it) | `howto/` |
| reference for a client or a configured artefact | `Reference` | `reference/` |
| explanation | `Explanation` | `architecture/` (B15 keeps explanation there) |

## The register's first rows (task 1.2)

Each row becomes one `[[page]]` table of `docs/pages-owed.toml`.

| # | path | gap | nav | change | Planned by |
|---|---|---|---|---|---|
| 1 | `howto/typescript-client.adoc` | G3 | How-to: clients and surfaces | `typed-ts-client` | its task 2.4 |
| 2 | `reference/typescript.adoc` | G7 | Reference | `typed-ts-client` | its task 2.4 |
| 3 | `howto/mcp.adoc` | G9 | How-to: clients and surfaces | `mcp-surface` | its tasks 2.4, 3.4 |
| 4 | `howto/serve-collaboration-routes.adoc` | G9 | How-to: set up and serve | `split-the-api-kit` | its tasks 4.5, 5.5 (design D-12) |
| 5 | `reference/form-hints.adoc` | G10 | Reference | `generator-boundary` | its task 3.4 |
| 6 | `tutorials/first-react-app.adoc` | G2 | Start here | `docs-client-side` | task 2.3 here |
| 7 | `architecture/generate-and-configure.adoc` | G8 | Explanation | `docs-client-side` | task 2.4 here |

## Rows other changes add (not here, DEC-6)

| Change (worktree id, assumed) | Pages to register |
|---|---|
| B9 (`gated-sparql-graphql`) | its SPARQL and GraphQL how-tos, nav `How-to: clients and surfaces` |
| B11 (`react-layer`) | its React-layer how-to and reference; its plan also updates `tutorials/first-react-app.adoc` (an edit, which the register does not check) |
| any later code EPIC an adopter uses | its pages, in its first stage |

## Outline of G2, `tutorials/first-react-app.adoc` (task 2.3)

| Section | Shows (every file by `include::example$first-api/...`) |
|---|---|
| What you build | a page in the browser that lists the books of one library and adds one |
| Before you start | the first-api project from `tutorials/first-api` part 2, serving on port 8000; Node 22 and npm |
| 0. A library to show | the service runs on in-memory fakes, so each start is empty: sign Ada's token with `sign_token.py` (it issues only `founder`, which `tenant_creator_roles` needs to create a library), create one library with the `curl` of `first-api` part 2 step 6 (linked, not copied); Ada then holds `librarian` on it (`read`, `modify`, `delete`, `administer`, `models/library.roles.yaml`), enough to list and add books. Keep `$ADA` and `$LIBRARY` |
| 1. Generate the TypeScript and the client | `pyproject.toml[tag=typescript]`; `uv run rp-generate` |
| 2. Create the web project | `web/package.json`, `web/vite.config.ts[tag=proxy]` |
| 3. Type the API | `web/package.json` scripts `gen` (B7's steps 2 and 3, linked to `howto/typescript-client.adoc`) |
| 4. Make the client | `web/src/api.ts` |
| 5. List and add books | `web/src/Books.tsx[tag=list]`, `[tag=create]` |
| 6. Run it | shell line `VITE_RP_TOKEN=$ADA VITE_RP_LIBRARY=$LIBRARY npm run dev`, open the page |
| Where next | `howto/typescript-client.adoc`, `reference/typescript.adoc`, `architecture/generate-and-configure.adoc` |

## Outline of G8, `architecture/generate-and-configure.adoc` (task 2.4)

Answers "Which artefacts are generated code, and which are model-derived data read at start-up?"
One table, one row per artefact the generator writes or the toolkit dumps, read from
`rdf_persistence_generation/steps.py` at writing time:

| Column | Holds |
|---|---|
| Artefact | file name pattern, for example `shapes.ttl` |
| Side | `contract (code)` or `behaviour (data)`, per `AGENTS.md` principle 2 |
| Form | the W3C form (SHACL, JSON-LD, ODRL vocabulary) or the language (Python, TypeScript) |
| Written by | the `rp-generate` step or `rp-openapi` |
| Read by | the compiler or type checker, or the start-up reader (function name) |
| You change it by | the schema element or annotation, with an xref to the how-to or reference |

Rows expected today plus B7 and B10: Python classes, TypeScript types, `rp_client.ts`, the OpenAPI
document, `shapes.ttl` with form hints, `context.jsonld`, `<Class>.frame.jsonld`, the policy file,
the workflow files. Prose: why the split (one paragraph from `AGENTS.md` principle 2) and what a new
artefact must state (its side).
