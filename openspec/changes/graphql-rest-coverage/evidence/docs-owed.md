# Docs owed: graphql-rest-coverage

Decided at the acceptance, 2026-12-29. The five stages wrote the pages of the feature. This step searched
`docs/` for the pages that name GraphQL and read the lines that do, not the whole pages. One page is owed.

| Page | Owed | Type | Check | Done |
|---|---|---|---|---|
| `howto/graphql.adoc` | The eight points below | How-to | Its queries run (`test_graphql_page.py`), `make check-docs`, a cold reader on the changed sections (`cold-read.md`) | Yes, 2026-12-29 |

The points are the page gaps of the acceptance demo and one of the stage 5 review, all in
[issue 1324](https://github.com/meaningfy-ws/rdf-persistence/issues/1324). They are gaps; no false statement
was found.

1. *Assign, take and drop* (`#assign`): an example of a hand-over. `rpAssign` replaces the whole set, so the
   client sends it without itself and with the other person.
2. *List who can be assigned* (`#assignable`): `tenant_roles` lists granted roles, also one the person holds
   only once assigned.
3. *Read an aggregate as RDF* (`#rdf`): name the depth limit of 4, which refused the reader's first query.
4. The same section: a text with languages in the example.
5. The same section: which host the context address has, and the `POST` in the Python fragment.
6. The same section: a null gives no triple.
7. The same section: `__typename` of an interface gives the concrete class.
8. The names of classes and fields are public with GraphQL on, whatever is done with the OpenAPI document.
   As written this was not exact: the public address is the JSON-LD context; introspection needs a token and
   a right to read something in the tenant. The page says what the code does.

**Not owed.** In `questions.adoc`, `howto/index.adoc`, `howto/settings.adoc`, `howto/model.adoc`,
`reference/http-api.adoc`, `reference/capabilities.adoc`, `requirements/use-cases.adoc` and
`architecture/api.adoc`, no line on GraphQL was found that this change made false. The planned rows of
ADR-021 become present in the archive (`make records-flip`). The pages under `background/soa/` are records
of their time.
