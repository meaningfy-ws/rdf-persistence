<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check against develop 9e2de5aa6 (2026-12-05)

The review was pinned at `1431881bb`. Paths under `docs/modules/ROOT/pages/`.

| Item | Result | Evidence |
|---|---|---|
| F-DOC-005 (no page shows a client application) | **still open** | no `tutorials/first-react-app.adoc`, `howto/typescript-client.adoc`, `reference/typescript.adoc`; the only TypeScript block in a product page is an SSE subscription, `howto/event-driven.adoc:687-689`; `index.adoc:6` still promises TypeScript types |
| F-P4-006 (typed client, docs side) | open; code not on develop | `typed-ts-client` (B7): 4 of 22 tasks done; its task 2.4 plans G3 and G7 |
| G1 (first API over HTTP) | **done** by B15 stage 1 | `tutorials/first-api.adoc`, `examples/first-api/` |
| G2 React tutorial | open, planned by no change | B15 DEC-3 hands it to B17 |
| G3, G7 | planned by `typed-ts-client` task 2.4 | `typed-ts-client/tasks.md:209-213` |
| G8 generate-or-configure explanation | open, planned by no change | grep for `generate-and-configure` in active changes: none |
| G9 MCP | planned by `mcp-surface` tasks 2.4, 3.x | `mcp-surface/tasks.md:208-209`, `:272-273` |
| G9 collaboration routes | planned by `split-the-api-kit` | `split-the-api-kit/design.md:336-339` (`howto/serve-collaboration-routes.adoc`) |
| G9 SPARQL, GraphQL | not on develop | B9 being shaped (worktree `gated-sparql-graphql`) |
| G10 form hints | planned by `generator-boundary` task 3.4 | `generator-boundary/tasks.md:289-290` (`reference/form-hints.adoc`) |
| G10 policy file, workflow files, frames | covered today inside how-tos; B10 makes policy and workflow files generated | `howto/access.adoc:14` (roles), `howto/workflow.adoc:25` (workflow file), `howto/generate.adoc:121-122` (frames) |
| B11 React layer pages | not on develop | B11 being shaped (worktree `react-layer`) |
| Tree (B15) | stages 1 to 3 merged; stage 4 open (`:page-quadrant:` on 0 pages) | `nav.adoc`; explanation lives under `architecture/`, not `explanation/` |
| Enforcement of "page ships with code" | none exists | `docs/tools/check_docs.py:509-519` runs nine checks, none reads a change |
