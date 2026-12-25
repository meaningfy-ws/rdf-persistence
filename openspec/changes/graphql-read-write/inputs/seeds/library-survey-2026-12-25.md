<!-- SECONDARY INPUT: the planner's survey of 2026-12-25, condensed from the session. Never
     groomed. The EPIC (../../proposal.md) is the shaped truth. -->

# How other tools derive GraphQL from a semantic model, 2026-12-25

**How it was checked.** OBG-gen: the paper, pages 1 to 16 of 30, and the repository page.
semantic-graphql: the repository page. Every other row: the tool's own documentation or a search
summary; none of them was run. A cell marked `?` was not found.

The two paper links the owner gave are one paper: Li, Hartig, Armiento, Lambrix, "Ontology-Based
GraphQL Server Generation for Data Access and Data Integration", Semantic Web Journal,
doi 10.3233/SW-233550 (the `swj3327.pdf` file is its accepted manuscript).

## Tools that go from a model to GraphQL

| Tool | Input | What it derives | Writes | Filters | State |
|---|---|---|---|---|---|
| OBG-gen (Python, Ariadne; github.com/LiUSemWeb/OBG-gen, Apache-2.0) | an ontology (TBox) and RML mappings | per concept: an object type, a filter input (`_eq`, `_in`, `_neq`, `_nin`, `_like`, `_and`, `_or`, `_not`) and a list query taking that filter; a super-concept becomes an interface; one generic resolver evaluates the filter first, to identifiers, then fetches the fields | none | typed, per concept | v1.0.0, December 2022 |
| semantic-graphql (JavaScript, MIT; github.com/dherault/semantic-graphql) | RDFS and OWL terms | object types and interfaces from classes; the user writes six resolver functions | none | none | dormant |
| HyperGraphQL (Java) | hand-written SDL with a JSON-LD context | queries over SPARQL endpoints | none | by id only | last release 2021 |
| UltraGraphQL (Java) | the schema, read from the endpoint | queries, and insert and delete per type | insert, delete | ? | last release 2021 |
| GraphQL-LD, Comunica (JavaScript) | a JSON-LD context, no schema | the query is rewritten to SPARQL | none | ? | maintained |
| Ontotext Semantic Objects (commercial) | its own object model | typed `where` and `orderBy`; create, update and delete checked by SHACL with roll-back; roles | full | typed | maintained |
| TopBraid EDG (commercial) | SHACL shapes | types per shape; create, update and delete answering a SHACL report; a dry run; a language-string type | full | typed | maintained |
| Stardog (commercial) | a GraphQL schema or none | the query is rewritten to SPARQL | none | ? | maintained |
| LinkML `gen-graphql` | a LinkML schema | SDL only; mixins and abstract classes become interfaces | no server | no server | maintained |
| shapeshift (Kotlin) | SHACL shapes | SDL | ? | ? | ? |

What none of them documents: a version check on a write (optimistic concurrency). The toolkit
has one on REST (`ETag`, `If-Match`), so it is the toolkit's to carry over.

## Techniques worth taking

1. **One generic resolver, schema from the model** (OBG-gen, TopBraid). The toolkit already does
   this (`graphql_schema.build_schema`).
2. **A typed filter input per class**, with comparison and boolean operators (OBG-gen, Ontotext,
   TopBraid), replacing the untyped `Filter {name, value}` pair.
3. **Filter first, then fetch** (OBG-gen): evaluate the filter to identifiers, then read the
   fields. The toolkit's listing already works this way.
4. **A parent class becomes an interface** (OBG-gen, semantic-graphql, LinkML `gen-graphql`), so
   a page of mixed sub-classes shows each item's own fields.
5. **Writes checked by the shapes, answering the validation report** (TopBraid, Ontotext). The
   toolkit's write services already validate against SHACL and answer a problem document.

## Python server libraries

| Library | Fit |
|---|---|
| graphql-core 3.3.2 | the base in use; builds a schema in code, which a schema built from a model at start-up needs; has `subscribe`; no batching helper |
| Ariadne 1.1.1 | schema-first, on graphql-core; accepts a ready `GraphQLSchema`; brings an ASGI app with WebSocket subscriptions and a query-cost validator; rejected once (`gated-sparql-graphql` DEC-7) |
| Strawberry | types from Python type hints: a second source of types beside LinkML; rejected once (DEC-7) |
| Graphene | code-first, slow upkeep |
| Tartiflette | dormant |
| Django Graphbox, Graphene Django CRUDDALS | Django only, not applicable |
| aiodataloader | batching for asyncio; not needed since PR #1264 batches the references itself |

Of the tools pasted: GraphQL Code Generator and quicktype can produce a typed client from a
published schema; Schemathesis can test a GraphQL endpoint from its schema; GraphQL Protect, the
routers and the gateways sit in front of a server and are an operator's choice, not the toolkit's.

## Common practice for writes, from the wider GraphQL world

An `expectedVersion` argument on a mutation; a 64-bit or arbitrary-size integer scalar; errors as
data in the mutation's payload against errors in the `errors` list; Relay cursors for paging.
