# Docs owed: graphql-read-write

Decided after the acceptance, 2026-12-27. The four stages wrote the pages of the feature (tasks 1.12,
2.13, 3.8 and 4.2). This stage searched the docs for the old wording ("read-only", `filter`, "no
mutation") and for the lists that name the toolkit's surfaces. Four pages were owed.

| Page | Owed | Type | Check | Done |
|---|---|---|---|---|
| `howto/index.adoc` | The two GraphQL guides, which no table of the index lists | How-to index | Clarity check | Yes |
| `reference/capabilities.adoc` | The row of `rp-graphql-surface`, missing | Reference | Clarity check, against the change's spec | Yes |
| `requirements/use-cases.adoc` | UC-17 and UC-23 name the HTTP API as the only way to read, change and follow aggregates | Explanation | Clarity check | Yes |
| `docs/presentations/_shared/operator.qmd` | The limits slide calls "a read-only GraphQL API" a candidate that is not built | Slide | `make slides`, and a look at the slide | Yes |

The `:page-checked:` dates of the three pages stay: rows were added, and the whole pages were not
checked against the code.

**No cold read.** No page that a reader carries out changed here. `howto/graphql.adoc` had its cold
readers in the stages (D-28, D-47), and `howto/graphql-client.adoc` has
[its transcript](client-page-transcript.md).

**Not owed.** `howto/graphql.adoc`, `howto/graphql-client.adoc`, `howto/model.adoc`,
`howto/settings.adoc`, `reference/http-api.adoc`, `reference/upgrade-notes.adoc`,
`architecture/api.adoc`, `architecture/access-control.adoc`, `questions.adoc`, `nav.adoc` and the
changelog already say what is served. The requirement "A read-only GraphQL endpoint" of
`openspec/specs/rp-graphql-surface/spec.md` is renamed by the archive. The pages under
`background/soa/` and the archived changes are records of their time.

**For the owner, nothing changed.** Section 7 of [the acceptance report](acceptance-report.md): the
twelve `api` modules and the printed schema missing from the architecture pages, the resource
limits, and `held_by` and `not_held_by`, which MCP ignores.
