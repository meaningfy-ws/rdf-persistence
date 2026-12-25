<!-- SECONDARY INPUT: the planner's reading of other frameworks, 2026-12-25. Never groomed. The EPIC
     (../../proposal.md) is the shaped truth. It extends library-survey-2026-12-25.md. -->

# Lessons from other GraphQL frameworks, 2026-12-25

**How it was read.** Every page listed under *Sources* was fetched and read, in the parts named
here, on 2026-12-25. Nothing was run. Each claim carries its source in square brackets. A line that
starts with *Assumed* is the planner's inference, not a source's statement.

## The lessons in short

| # | Lesson | Effect on this EPIC |
|---|---|---|
| L-1 | Every model-driven layer that writes offers an update of the named fields only; a GraphQL client never holds the whole document | **changes** DEC-2: update by named slots instead of replace |
| L-2 | Expected failures are widely modelled as data in the schema, not as entries in `errors` | **challenges** DEC-4; the owner chooses |
| L-3 | A version check on a mutation is known practice (AppSync, GitHub) | confirms DEC-2: the version is required |
| L-4 | Generic filter languages are warned against by the people who wrote them | confirms DEC-5: the listing's own conditions, no new operators |
| L-5 | A name GraphQL cannot carry is mapped by a fixed rule and can be overridden in the model; what stays ambiguous is refused | **changes** the mapping: rule, override, then stop (DEC-11) |
| L-6 | Offset pages shift when data changes; an opaque cursor does not | **changes** DEC-6: the listing's own cursor is carried through |
| L-7 | Mutations are generated for concrete classes, not for abstract ones | **adds** DEC-12 |
| L-8 | Mutation fields run in order but are no transaction | confirms: each commits alone, stated in the docs |
| L-9 | Authorisation belongs below GraphQL | confirms DEC-3 |
| L-10 | Subscriptions over server-sent events have a written protocol | **sharpens** DEC-7: follow it, do not invent a format |
| L-11 | The schema is exported as SDL by a command, and client generators read that file | confirms DEC-8 |

## 1. A schema generated from a model

- **What they do.** PostGraphile generates create, update and delete mutations for each table, and
  each can be switched off [pg-crud]. Hasura does it for tracked tables, with permissions per role
  on rows and columns [ha-perm]. Pothos's Prisma plugin defines types *from* the database models but
  lets field names and shapes differ from them [po-prisma]. TopBraid generates the types and
  mutations from SHACL shapes; its manual says a service exposing every class of a graph "would
  quickly become unusable", so the model marks shapes public, protected or private [tq-schema].
  Strawberry takes its types from Python type hints [survey]; graphql-core builds a schema from
  objects in code and prints it [gc-util].
- **The lesson.** Generation from the model is normal, and so is choosing what is exposed.
- **For this EPIC.** The toolkit already does both: it builds the schema from the model at
  start-up, for the *served* classes. Keep graphql-core (DEC-9).

## 2. Mutations: their shape

- **What they do.** PostGraphile: `updateUserById(input: {id, userPatch})` [pg-crud]. Hasura:
  `update_x_by_pk` with `_set`; it returns `null` if the row does not exist [ha-update]. TopBraid:
  `updateXY` modifies "only the values of the properties represented by the given fields"; `null` or
  an empty list deletes the values [tq-mut]. Ontotext: `update_X` changes the given properties, with
  a `replace` switch per property [onto-mut]. graphql.org returns the changed object, so that the
  client can select from it, and recommends purpose-built mutations over a generic update [gq-mut].
- **The lesson.** Each of these updates only what it is given. *Assumed:* the reason applies here
  strongly. A REST client reads the whole document and puts it back; a GraphQL client selects fields
  and does not know which it left out, so a full replace silently deletes what it did not select.
- **For this EPIC.** The draft offered replace and no partial update. That is the wrong way round
  for GraphQL. Recommended: update by named slots (left out: unchanged; `null`: cleared), built as
  read, merge, replace under the version the client read.

## 3. The error form of a mutation

- **What they do.** The `errors` array: the specification's own form [spec]; Ontotext answers a
  refused mutation there [onto-mut]; Shopify reports access and rate refusals there, with a code
  under `extensions`, and answers HTTP 200 [shopify]. Errors as data: Hot Chocolate puts typed
  `errors` on the payload and leaves all other exceptions in the array [hc]; Pothos turns the
  declared errors into a result union [po-err]; Strawberry calls a union "a good pattern", "often
  adopted with mutations" [st-err]; Ariadne's guide returns a result type with an `error` field
  [ar-mut]; Apollo reserves the array for system errors because its entries lack "a specified
  structure and strong typing" [ap-err]. TopBraid answers a validation report as a field [tq-mut].
- **The lesson.** For expected failures the wider practice is errors as data. The argument is typing:
  a generated client knows the shape of a payload field and not that of `extensions`.
- **For this EPIC.** The evidence does not settle it. For the array: the toolkit's reads already
  answer there with the REST problem document, whose shape is published. For the payload: a typed
  client sees a stale version or a shapes violation as a case it must handle. It is a public contract
  that is costly to turn later, so it goes to the owner.
- **A trap in either form.** An error on a non-null field sets its parent to `null`, up to the root
  [spec]. Mutation fields must be nullable, or one refusal hides the answers of the writes that
  succeeded beside it.

## 4. Optimistic concurrency on writes

- **What they do.** AWS AppSync compares versions; with its optimistic strategy it rejects the
  mutation and hands back the latest item so that the client can try again [appsync]. GitHub's
  `createCommitOnBranch` takes a required `expectedHeadOid` [github].
  The documentation read of TopBraid, Ontotext, PostGraphile and Hasura shows no version argument on
  its mutations [tq-mut] [onto-mut] [pg-crud] [ha-update].
- **The lesson.** The version is an ordinary, required argument of the mutation.
- **For this EPIC.** Required on update, delete and move, as `If-Match` is on REST. This corrects
  the survey, which could read as if no GraphQL API did this: none of the *RDF tools surveyed* does.

## 5. Typed filters and ordering

- **What they do.** Hasura generates `where` with comparison and boolean operators per column
  [ha-filter]; Ontotext and TopBraid have typed `where` and `orderBy` [onto-query] [tq-schema].
  PostGraphile's manual says adding generic filtering "is strongly discouraged", by its maintainer
  and by one of the inventors of GraphQL, because of performance problems "that are very hard for you
  to dig your way out of"; it advises few, specific, simple filters [pg-filter]. Neo4j replaced its
  `title_EQ` form with nested input objects, first deprecating the old form behind a switch
  [neo4j].
- **The lesson.** Type the filters, keep them few, use one input object per slot so that a condition
  can be added without a new name, and give the old form a deprecation period if it is in use.
- **For this EPIC.** `where` offers what a listing accepts today and nothing more. Whether `filter`
  goes at once or after one release is the owner's call, since only the owner knows who uses it.

## 6. Paging

- **What they do.** Hasura documents offset paging and paging by a key [ha-page]. Ontotext uses
  `limit` and `offset` [onto-query]; Stardog `first` and `skip` [stardog]. PostGraphile gives
  connections by default [pg-conn]. graphql.org: with offsets, pages "may become ambiguous" when
  records are added; opaque cursors are "the most powerful" [gq-page]. The Relay specification fixes
  the names `edges`, `node`, `cursor` and `pageInfo` [relay].
- **The lesson.** The cursor is the useful part; the `edges` wrapping is the convention of one
  client family.
- **For this EPIC.** REST's listing already has a `cursor` and answers `next_cursor`, and the GraphQL
  page refuses it. Carry it through as an argument and a field. No Relay shape.

## 7. Class hierarchies: interfaces and unions

- **What they do.** LinkML's own generator prints an interface for an abstract class or a mixin that
  has no mixins of its own, and otherwise a type [linkml-code]. OBG-gen makes a super-concept an
  interface [survey]. Under reasoning, a Stardog query for the parent "will act like a GraphQL
  interface" and return the sub-classes [stardog]. PostGraphile reads polymorphic types but
  generates no mutations for them "at this time" [pg-poly]. Ontotext has a delete mutation "for every
  concrete Semantic Object" and none for an abstract one [onto-mut].
- **The lesson.** Interfaces are for reading. Writing goes through the concrete class.
- **For this EPIC.** Two traps, both for the PLAN. A GraphQL type is an object or an interface, never
  both, so a *concrete* parent class needs two names; the object should keep the name clients use
  today. And an input object cannot be an interface or a union [spec], so an owned part that may be
  of several classes needs its own input form (graphql-core has the "OneOf" input object, which it
  calls experimental [gc-code]).

## 8. N+1 reads and batching

- **What they do.** The common answer is a per-request loader that collects keys and reads them
  together: graphql.org, Strawberry, Ariadne and Graphene all document it [gq-perf] [st-dl] [ar-dl]
  [gr-dl]. Some layers compile the whole query into one query to the database [gq-perf].
- **For this EPIC.** Done in PR #1264, with the same technique and no new library. Nothing to add.
  Interfaces must keep going through that batch.

## 9. Depth and cost limits

- **What they do.** graphql.org names depth, breadth, batch, rate and complexity limits and paged
  lists [gq-sec]. Hasura limits depth, nodes, rate and time per role [ha-limits]. Strawberry and
  Graphene ship a depth limiter [st-depth] [gr-val], Ariadne a cost validator [ar-cost], Pothos
  limits complexity, depth and breadth [po-cx].
- **The lesson.** Depth plus breadth plus a bound on data read covers most cases; field weights come
  later.
- **For this EPIC.** The endpoint has depth, root fields, selected fields and a cap on aggregates
  read, which bounds real cost better than an estimate does (*assumed*). Mutations count under the
  root-field limit. No cost weights.

## 10. The transport of subscriptions

- **What they do.** The specification leaves the transport open, and the GraphQL over HTTP draft
  leaves subscriptions out of scope [gq-subs] [over-http]. Three written protocols exist: graphql-ws
  over WebSocket [ws]; graphql-sse over server-sent events [sse]; Apollo's multipart HTTP
  [multipart]. Strawberry offers WebSocket, and both others as an opt-in [st-subs]; Ariadne has a
  handler interface with server-sent events [ar-subs]. A browser cannot set headers on a WebSocket
  request, and CORS does not cover it, so the token travels in the first message and the origin needs
  a check of its own [st-subs].
- **The lesson.** Server-sent events fit an API that authenticates by header. In graphql-sse's
  "distinct connections" mode the operation is a normal request answered with `text/event-stream`,
  results arrive as `next` events and the end as `complete`, and *errors found before execution also
  arrive as `next` events*, not as HTTP 400 [sse]. Over HTTP/1 a browser allows six such
  connections per domain [sse].
- **For this EPIC.** Follow that mode, so that the existing `graphql-sse` client works. graphql.org
  warns that subscriptions are harder to run than queries, because state lives as long as the
  connection [gq-subs]; the toolkit's event stream already solves this part (access read again,
  bounded lifetime, resume), so the subscription must sit on it. The protocol text says nothing about
  resuming after a lost connection.

## 11. Where authorisation sits

- **What they do.** graphql.org: "delegate authorization logic to the business logic layer", or users
  "could see different data depending on which API they use" [gq-auth]. Strawberry and Pothos offer
  permission classes and scopes on fields [st-perm] [po-auth]; Hasura keeps its rules as data per
  role [ha-perm].
- **For this EPIC.** The rule is the toolkit's own already (DEC-3): no access decision in a GraphQL
  module.

## 12. Publishing the schema and generating clients

- **What they do.** PostGraphile writes the SDL to a path each time it builds the schema
  [pg-export]; Strawberry has `strawberry export-schema` [st-exp]; graphql-core has `print_schema`
  and `find_breaking_changes` [gc-util]. GraphQL Code Generator reads such a file, or an endpoint,
  and gives typed operations [codegen]; GraphQL Inspector compares two SDL files and sorts the
  differences into breaking, dangerous and safe [inspector].
- **The lesson.** A command that prints the SDL is enough; the ecosystem does the rest. A file in the
  consumer's repository makes a breaking change visible in review.
- **For this EPIC.** The command is needed. The *route* of the draft is not: code generators also
  read an endpoint through introspection. Dropped from DEC-8.

## 13. Names GraphQL cannot carry

- **What they do.** The specification allows letters, digits and underscore, not starting with a
  digit, and reserves two leading underscores [spec]. TopBraid, in order: the name given in the model
  (`graphql:name`); the local name with `-` replaced by `_`; on a clash, the namespace prefix in
  front; if there is still no valid name, the schema is rejected and the author is told to add one
  [tq-schema]. PostGraphile has a naming layer and a tag for a single rename [pg-infl]. In Hasura a
  custom name wins over the convention [ha-name]. Stardog writes `prefix_name` [stardog].
- **The lesson.** A fixed rule, an override in the model, and a clear refusal for what remains.
  Never a silent guess: a guessed name changes when the model grows.
- **For this EPIC.** DEC-11. No numbering and no automatic prefix.

## 14. Several mutations in one request

- **What they do.** Mutation fields run in order; there is "no way for GraphQL to revert the
  successful portions" [gq-mut]. Ontotext differs: all mutations of a request run in one transaction
  and roll back together [onto-mut]. TopBraid writes nothing until the request holds a `commit`
  field; without it the request is a dry run [tq-mut].
- **The lesson.** Two RDF products chose one transaction per request. It is attractive, and it is not
  what a GraphQL client expects by default.
- **For this EPIC.** Each mutation commits alone. A client that needs several writes at once has
  `rp-transactions` on REST. A transactional form would be a change of its own.

## 15. RDF prior art

| Tool | What it does | Taken or left |
|---|---|---|
| GraphQL-LD, Comunica | a query plus a JSON-LD context becomes SPARQL; no schema [gqlld] | left: a client that sends its own query shape is served by the gated SPARQL endpoint |
| HyperGraphQL | read interface over linked data services; answers JSON-LD [hgql] (README only; its documentation site did not answer) | left |
| Stardog | GraphQL translated to SPARQL; a default schema generated once, *not* refreshed when the source schema changes [stardog] | warning: ours is built at each start-up, keep that |
| Ontotext Semantic Objects | typed queries and mutations, SHACL checks, one transaction per request [onto-mut] [onto-query] | the closest neighbour; typed `where`, concrete-only writes taken |
| TopBraid | SHACL to GraphQL, mutations, validation report, dry run [tq-mut] [tq-schema] | the naming order and update semantics taken; dry run left, nobody asked |

## Sources

All read 2026-12-25.

| Key | Page |
|---|---|
| ap-err | https://www.apollographql.com/docs/graphos/schema-design/guides/errors-as-data-explained |
| appsync | https://docs.aws.amazon.com/appsync/latest/devguide/conflict-detection-and-resolution.html |
| ar-cost | https://ariadnegraphql.org/server/Extensions/query-validators |
| ar-dl | https://ariadnegraphql.org/server/Docs/dataloaders |
| ar-mut | https://ariadnegraphql.org/server/Docs/mutations |
| ar-subs | https://ariadnegraphql.org/server/Docs/subscription-handlers |
| codegen | https://the-guild.dev/graphql/codegen/docs/getting-started |
| gc-code | graphql-core as installed in this repository, `graphql/type/definition.py` |
| gc-util | https://graphql-core-3.readthedocs.io/en/latest/modules/utilities.html |
| github | https://docs.github.com/en/graphql/reference/commits (input `CreateCommitOnBranchInput`) |
| gq-auth, gq-mut, gq-page, gq-perf, gq-sec, gq-subs | https://graphql.org/learn/ followed by authorization, mutations, pagination, performance, security, subscriptions |
| gqlld | https://comunica.dev/docs/query/advanced/graphql_ld/ and https://comunica.github.io/Article-ISWC2018-Demo-GraphQlLD/ |
| gr-dl, gr-val | https://docs.graphene-python.org/en/latest/execution/ followed by dataloader, queryvalidation |
| ha-filter, ha-page, ha-update, ha-limits, ha-name, ha-perm | https://hasura.io/docs/2.0/ followed by queries/postgres/filters/index, queries/postgres/pagination, mutations/postgres/update, security/api-limits, schema/postgres/naming-convention, auth/authorization/permissions |
| hc | https://chillicream.com/docs/hotchocolate/v15/defining-a-schema/mutations |
| hgql | the README of github.com/hypergraphql/hypergraphql |
| inspector | https://the-guild.dev/graphql/inspector/docs/commands/diff |
| linkml-code | LinkML as installed in this repository, `linkml/generators/graphqlgen.py` |
| multipart | https://www.apollographql.com/docs/graphos/routing/operations/subscriptions/multipart-protocol |
| neo4j | https://neo4j.com/docs/graphql/current/migration/ |
| onto-mut, onto-query | https://platform.ontotext.com/semantic-objects/tutorials/ followed by graphql-mutation.html, graphql-query.html |
| over-http | https://github.com/graphql/graphql-over-http (`spec/GraphQLOverHTTP.md`) |
| pg-conn, pg-crud, pg-export, pg-filter, pg-infl, pg-poly | https://postgraphile.org/postgraphile/next/ followed by connections, crud-mutations, exporting-schema, filtering, inflection, polymorphism |
| po-auth, po-cx, po-err, po-prisma | https://pothos-graphql.dev/docs/plugins/ followed by scope-auth, complexity, errors, prisma |
| relay | https://relay.dev/graphql/connections.htm |
| shopify | https://shopify.dev/docs/api/usage/response-codes |
| spec | https://spec.graphql.org/October2021/ |
| sse | https://github.com/enisdenjo/graphql-sse (`PROTOCOL.md`) |
| st-depth, st-dl, st-err, st-exp, st-perm, st-subs | https://strawberry.rocks/docs/ followed by extensions/query-depth-limiter, guides/dataloaders, guides/errors, guides/schema-export, guides/permissions, general/subscriptions |
| stardog | https://docs.stardog.com/query-stardog/graphql |
| survey | `library-survey-2026-12-25.md`, beside this file |
| tq-mut, tq-schema | https://www.topquadrant.com/doc/8.4/graphql/ followed by mutations.html, schema.html |
| ws | https://github.com/enisdenjo/graphql-ws (`PROTOCOL.md`) |

**Not verified.** Prisma's own server tools were read only through Pothos. HyperGraphQL was read only
through its README. No framework was run, so no behaviour here is confirmed by a test.
