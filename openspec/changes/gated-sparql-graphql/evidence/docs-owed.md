# Docs owed: gated-sparql-graphql

Inventory of 2026-12-22. The two how-tos, the settings page, the questions page, the navigation and
the GraphQL lines of the architecture pages were written in stages 1 and 2.

| Page | Owed | Type | Check |
|---|---|---|---|
| `reference/upgrade-notes.adoc` | the queries 0.42.0 ran that are now refused | Reference | clarity check |
| `howto/gated-sparql.adoc` | warning against switching it on with 0.42.0 | How-to | clarity check (see `cold-read.md`) |
| `reference/http-api.adoc` | the two routes, absent from the route list | Reference | clarity check |
| `architecture/access-control.adoc` | the allow-lists and the rewritten query | Explanation | clarity check |
| `architecture/index.adoc` | a row for the SPARQL endpoint beside GraphQL's | Explanation | clarity check |

Looked at, nothing owed: `howto/enforce-access-on-a-new-surface.adoc` already points to the SPARQL
how-to (D-11); `README.md` lists no surfaces; `requirements/use-cases.adoc` states no use case
that the change alters.
