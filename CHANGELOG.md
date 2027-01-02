# Changelog

All notable changes to **RDF Persistence** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

What each version asks of you beyond regenerating is in the upgrade notes,
`docs/modules/ROOT/pages/reference/upgrade-notes.adoc`.

## [Unreleased]

### Added
- **A file callback learns what the change left behind, and a removal calls its own**
  (`file-hooks`). `FileCommit.previous` is the file aggregate as it was before a replacement or a
  document change. `install_service` takes `after_removal`, keyed as `after_commit`, whose callbacks
  are called once a file's removal is committed, with the new change `remove` (`FileChange.REMOVE`)
  and the removed aggregate as `previous`. See `howto/serve-collaboration-routes.adoc`.
- **A fill hook fills a file's fields from its bytes** (`file-hooks`). `rp_derived` on a file class
  names the filled slots, and `install_service` takes `file_fills`, one `FileFill` for each such
  class, whose answer is stored in the upload's own commit. A document that names a filled slot is
  refused with `422`, so a client that sends back a whole document must drop these slots first; the
  typed client does not say so. A served file class that already inherits `rp_derived` from an
  ancestor it shares with a client-written root does not start until it has a hook; the error names
  the class and the slots. See `howto/serve-collaboration-routes.adoc` and the upgrade notes.

### Fixed
- **A grant read through the typed client is assignable to the generated `Grant` type** (#1261), and so
  is any class with `exactly_one_of`. In the OpenAPI components each `oneOf` branch now gives its slots
  their type and bars the slots only the other branches name, as the generated TypeScript does; a
  subclass now carries its parent's rule. What the service accepts is unchanged. Two things no longer
  compile, for a grant and for your own classes with `exactly_one_of`: a read of `.role` or `.action`
  straight off an answer, also after `orThrow` and from paged items, and a typed body whose `role` may
  be `undefined` or that has both `role` and `action`. Take the answer as the generated type first, or
  test with `in`; see the upgrade notes.
- **The event stream goes on while the message broker is down** (#125). A commit reaches the open
  streams of the process, over `rp-events` and the GraphQL subscription, though it cannot be published
  yet; the broker gets it when it is back, and the stream does not get it again.
- **Open event streams end when a signal stops the service** (#125). At SIGINT or SIGTERM the service ends them
  before the server's own handler runs, so uvicorn no longer waits for each stream's lifetime.

## [0.45.0] - 2027-01-02

### Changed
- **BREAKING: the activity of a comment is kept with the comment activities whatever its class**
  (`comment-activity-graph`): `oa:Annotation`, or the class IRI of any class of your schema below the
  toolkit's `Comment`. A part of a record that names no class, or one the running schema does not
  know, counts as the part of a comment. The layout version is 5, and the service migrates each database at its first start, and an older dump
  when it restores it. Stop every old instance before you start a new one, and do not upgrade by a
  rolling deployment. An earlier version refuses a dump made at 5. `open_session` and `Session` take
  the optional keyword `comment_classes`, for an application that opens a session itself. See
  `reference/upgrade-notes.adoc`, also for the way back.
- **The event stream, the history and the referrers know a comment by what its record says**, whether
  the record names a class below `Comment` with a class IRI of its own, no class, one the schema does
  not know, or several. See `reference/upgrade-notes.adoc`.
- **A client of the event stream or of a history can receive a plain `Activity`** in place of a
  command, over the HTTP API and GraphQL. It does when the command posted, changed, answered or names a
  comment that the caller's thread does not show, or that is deleted. The plain `Activity` tells of the
  other aggregates the commit changed. See `reference/upgrade-notes.adoc`.
- **A client can receive a workflow move with no `transition_comment`**, in the list of moves, the
  history and the event stream, over the HTTP API and GraphQL: when the caller's thread does not show
  the move's comment, or it is removed.
- **`Collaboration.history`, `transitions` and `comment` raise `NotFound`** for the IRI of a comment
  that the caller's thread does not show.
- **Gated SPARQL offers a record's own graph**: a second graph that an import lists for a record is in
  no dataset. See the upgrade notes and `howto/gated-sparql.adoc`.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.45.0).

## [0.44.0] - 2026-12-30

### Added
- **GraphQL writes files' documents, collections with their members and service-written classes**
  (`graphql-rest-coverage`). `delete<T>` of a collection class takes `cascade`, which deletes its
  members too, with the same check of each. A file class gets `update<T>` and `delete<T>` of its
  document behind the two switches of 0.43.0, and `content_url`, the HTTP API's address of its
  content, which grants no access by itself. A class the service writes itself gets its `move<T>`
  when it is under a workflow. See `howto/graphql.adoc`.
- **Every aggregate answers `allowed_actions` and `held_roles` over GraphQL**
  (`graphql-rest-coverage`), equal to the two headers of the HTTP API.
- **`rp-graphql-schema` takes `--declined-route` and `--declined-file-class`**
  (`graphql-rest-coverage`), each repeatable, so a service that declines a route family or a file
  class prints the schema it serves. The schema has no field for what is declined.
- **GraphQL reads what stands around an aggregate** (`graphql-rest-coverage`): its transitions,
  assignments, history, referrers, collections, members and comments, in the root fields
  `rpTransitions`, `rpAssignments`, `rpHistory`, `rpReferrers`, `rpCollections`, `rpMembers` and
  `rpComments`, each with the rights of the HTTP API's route. `RpActivity` also has `started_at` and
  `service_agent`, and `RpChange` has `at` and `ended_version`.
  These names and those of their `Rp…` types are now reserved; see the upgrade notes and
  `howto/graphql.adoc`.
- **GraphQL comments, replies and assigns** (`graphql-rest-coverage`). With `graphql.allow_writes` on,
  `rpComment` stores a comment or a reply, and `rpAssign`, `rpTake` and `rpDrop` change who works on
  an aggregate, each where the HTTP API has the route and with its check, activity and problem;
  `rpAssignable` lists who can be assigned. The five names and those of their `Rp…` types are now
  reserved; see the upgrade notes and `howto/graphql.adoc`.
- **GraphQL looks up and searches across classes** (`graphql-rest-coverage`). `rpLookup` finds
  aggregates by label and `rpSearch` by text, with the hits, order, limits and refusals of the HTTP
  API's `rp-lookup` and `rp-search`; a hit leads to its aggregate in `aggregate`. The two names and
  those of their `Rp…` types are now reserved; see the upgrade notes and `howto/graphql.adoc`.
- **An aggregate read over GraphQL can be read as RDF** (`graphql-rest-coverage`). With GraphQL on,
  `GET /graphql-context.jsonld` serves the JSON-LD context of the GraphQL names, without a token. If
  each object selects `__typename`, and `id` where its type has one, the aggregate gives only triples
  that the HTTP API's JSON-LD holds, within the few limits the page names. See the upgrade notes and
  `howto/graphql.adoc`.
- **`rp-assignable` and the thread pages carry `caller`**, the principal of who asks (#1273).
- **The same pages carry `names_read`**, false when the identity provider could not be asked (#1274).
- **A migration step can insert into a sibling graph** (`comment-activity-graph`), with the optional
  field `insert_into_sibling`. `migration_request`, `migrate_database` and `migrate_dataset` take an
  optional `registry`, the IRI of the database's registry graph, which `Tenancy.registry_of` gives. An
  application that calls them itself for the database of a tenant or of the application should pass it.
  See `reference/migration-files.adoc`.

### Changed
- **BREAKING: what an activity record says about the toolkit's comments is kept in a graph of its own**
  (`comment-activity-graph`). The layout version is 4, and the service migrates each database at its
  first start. Stop every old instance before you start a new one, and do not upgrade by a rolling
  deployment: an earlier version must not write to a migrated database. An earlier version refuses a
  dump made at 4. A custom IRI policy under which the new graph's IRI can meet another graph is refused
  at start-up. Before you upgrade, count the parts that have no class, dump every tenant and copy the
  triple store and the object store together. The upgrade notes have the count, the order of the steps
  and the two ways back. The new graph is not in the dataset of gated SPARQL. Check saved queries that
  ask for the activities on these comments, or for the comment of a move: such a query gets no row and
  no error.
- **A SPARQL file takes its registered media type from its extension** (#1277). On a file class with
  `rp_media_type_from_extension: true`, an upload named `.rq` or `.sparql` is stored and served as
  `application/sparql-query`, and one named `.ru` as `application/sparql-update`; both were
  `application/octet-stream`. A file already stored keeps its type until its bytes are replaced. A
  file validator of yours that compares the media type now sees the new one. See
  `howto/serve-collaboration-routes.adoc`.
- **BREAKING: with GraphQL on, `allowed_actions`, `held_roles` and `content_url` are reserved, and the
  new `rp…` fields and `Rp…` types** (`graphql-rest-coverage`). A slot of a served aggregate class whose
  GraphQL name is one of the first three stops the start-up, and so does a class whose GraphQL names
  meet one of the others. State another name with the annotation `rp_graphql_name`, on the slot or on
  the class. See the upgrade notes.
- **BREAKING: GraphQL offers `move<T>` only where the HTTP API offers the move**
  (`graphql-rest-coverage`). A class whose move the HTTP API does not offer loses its `move<T>`; see
  the upgrade notes.
- **BREAKING: an aggregate no longer has the fields `created`, `modified`, `creator` and `contributor`
  over GraphQL** (`graphql-rest-coverage`). They never had a value; a query that names one is refused.
  `rpHistory` answers who changed an aggregate and when, and `orderBy` still takes `created` and
  `modified`. See the upgrade notes.
- **BREAKING: the generator refuses a comment class served at a path** (#1324). A model accepted before
  may now be refused: `rp-generate` and `rp-generate --check` end with an error (rule E9) for a class
  below the toolkit's `Comment`, at any depth or through a mixin, that has an `rp_path` or is below a
  class that has one. Declare it with `rp_extends: Comment`, the class IRI `oa:Annotation` and no
  `rp_path`, and use the comment routes. Only one class may extend `Comment`: put the slots of all your
  comment classes in it, as optional slots. A class of the application database is not affected.
  See the upgrade notes and `howto/extend-a-toolkit-class.adoc`.
- **BREAKING: the generator refuses a served class, `Comment` or its extension that holds a comment in
  its body** (#1324). A model accepted before may now be refused: `rp-generate` and
  `rp-generate --check` end with an error (rule E10) when a class the tenant's routes serve, or
  `Comment` or its extension, has an owned slot whose value is the toolkit's `Comment` or a class
  below it, itself or in a part at any depth. Refer to the comment with a slot that is not owned, or
  drop the slot and use the comment routes. A class of the application database is not affected. The
  toolkit does not migrate stored data. See the upgrade notes and
  `howto/extend-a-toolkit-class.adoc`.
- **BREAKING: GraphQL refuses an update or a create whose document is larger than the HTTP API takes**
  (#1324). An application with documents over `max_body_bytes` (1 MiB by default) sees new refusals: an
  `update<T>` that leaves the document over it, however small the change, is refused with 413
  (`payload-too-large`) and stores nothing. An update that brings the document back under the limit is
  accepted. A `create<T>` is refused alike, which only a request that repeats a variable can meet. The
  HTTP API and the MCP tools, which take whole documents, do not change. See the upgrade notes and
  `howto/graphql.adoc`.

### Fixed
- **A stored commit whose confirmation cannot be read is no longer reported as a store fault**
  (`confirm-stored-write`). After a store fault the session reads the confirmation once more. When
  that fails too, it raises `CommitUnconfirmed`, a `StoreUnavailable`: the change may be stored, so
  read before sending it again. See `howto/store-and-read.adoc`.
- **A stored move whose answer cannot be read is no longer reported as refused**
  (`graphql-rest-coverage`). GraphQL answers it as applied, with the id and the new version; the MCP
  move tool answers an error that says the move is stored, with both in its member `applied`.
- **GraphQL creates and updates a class below two served classes through the same one a read
  names** (`graphql-rest-coverage`). Its create was refused before.
- **A part with nothing a client can send no longer stops the GraphQL schema**
  (`graphql-rest-coverage`): its slot is left out of the inputs.
- **A file's document nested past the JSON parser is refused with 422** (#1280), at an upload, a
  replacement of the content and a change of the document. It was answered 500.
- **An events stream ends at its lifetime while it sends what a follower missed, and hidden
  activities no longer hold back its keep-alives** (#1285). It sends one missed activity at least,
  if the follower may see any, and the follower resumes with its last id.
- **The event stream follows a comment's audience**, in `rp-events` and in the GraphQL subscription:
  a follower gets the part of an event about a comment when the comment's thread shows it to them, and
  the rest of the event as usual. The removal of a comment reaches nobody, and neither does the part
  about a class below `Comment` with a class IRI of its own. To let followers learn of a removal, see
  `howto/discussion.adoc`.
- **Whoever may modify an aggregate may assign it**, also when `modify` comes only from a role held
  as an assignee.
- **`rp-openapi` and `rp-graphql-schema` say in one line that the `--out` file cannot be written**
  (#1285) and exit 1. They stopped with a traceback.
- **An assignee sees the comments addressed to a role it holds only as an assignee**
  (`graphql-rest-coverage`), on the aggregates assigned to it and on no other, over the HTTP API and
  GraphQL: in the thread, when it replies, and among the referrers, whose hidden count drops by them.
- **A refused GraphQL mutation can no longer make the service answer past `graphql.max_result_bytes`**
  (`graphql-rest-coverage`). Its problem repeated what the client sent, once for each field. When the
  answer of a mutation is over the limit, a refusal in it keeps its status and loses its detail.
- **The record `internal error answered` carries no stored value, over REST, GraphQL and MCP**, and
  neither do the records of an unexpected failure in an MCP call, of the relay, of an event received
  or skipped, of a message-bus observer or queued command, of an `on_commit` hook or `after_commit`
  callback, of a rule's refusal answered as an internal error, of a cut NDJSON stream, of the release
  of assignees and of the start-up check of the grants. Where the text of the error, or of one it
  came from, can quote one, the record has `error.type` and no traceback; a `StoredDataInvalid` is
  now such an error. A cut stream then ends with a `StoredDataInvalid` that names no value.
  `rp.error.detail`, here and in the record of an event that cannot be decoded, gives the type of a
  validation fault where its message can quote the value; for an unexpected failure over MCP it
  gives the type of the error behind the one named, if that is the one that can quote a value. For a
  GraphQL error the toolkit does not map, it names the field that failed, or says that an argument
  or a directive did. A stored literal that does not parse as its datatype is now a
  `StoredDataInvalid`, answered and logged as other invalid stored data: over MCP, a read of such
  data is a tool error with the problem, no longer a protocol error. For the RDF library's own
  logger, see `howto/observability.adoc`.
- **The testkit's Zitadel no longer starts before its Postgres accepts connections** (#1343). The
  health check of Postgres asks over TCP, so it does not pass during the first start's set-up.
- **A whole number of 10^21 or more, or of -10^21 or less, is accepted in an integer field** (#1285),
  as a bare number in plain JSON and in JSON-LD, so a body read from the service can be sent back. It
  was refused as not an integer. In JSON-LD this holds for a field written under its own name, not
  under a full or compact IRI.
- **The error that ends a GraphQL subscription names the field as the client did** (#1285): its `path`
  holds the client's alias. It held the name of the field.
- **An `id` of `null`, or one that is not text, is refused with a detail that says what to send**
  (#1285), over the HTTP API, MCP and GraphQL. It is still 422 `invalid-body`; the detail was the
  text of the JSON-LD library's error.
- **`offsetPages` of `rp_client.ts` walks the tenant listing and the referrers of an aggregate**
  (#1281), with no cast. The compiler refused both. It still refuses an aggregate listing, which takes
  a cursor, and calls that compiled keep their types. Code that passes `offsetPages` around as a value,
  instead of calling it, may need an arrow function: `(call) => offsetPages(call)`. The documentation
  said that `pages` walks the tenant listing: it compiles, but stops after the first page, so use
  `offsetPages` there. See `howto/typescript-client.adoc`.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.44.0).

## [0.43.0] - 2026-12-28

### Security
- **An aggregate the caller is banned from no longer shows through its second graph** (#1193).
  Reads hid a banned graph, not its root, so a root that also had another typed aggregate graph, as
  an import can bring, was still listed, its second graph was still in the dataset of gated SPARQL,
  and it still took a place on a lookup or search page. The root's own graph now decides in all
  four.

### Added
- **GraphQL can change aggregates** (`graphql-read-write`). Two settings, both off by default:
  `graphql.allow_writes` adds `create`, `update` and `move` mutations for each class a client may
  write, `graphql.allow_deletes` adds `delete`. A mutation is the HTTP API's write: the same access
  check, version rule, shapes, activity and problem. An update names only the slots to change, and
  `null` clears one. With a setting on, the request body of a mutation may be as large as one of the
  HTTP API, and `graphql.max_query_bytes` then bounds its query text alone; for a query or a
  subscription it bounds the query text and the `variables`. With both off, the schema has no
  `Mutation` type. See `howto/graphql.adoc`.
- **GraphQL can follow changes** (`graphql-read-write`). The schema has one subscription,
  `activities`, answered as server-sent events on the same route (`Accept: text/event-stream`, 406
  without it). It needs `read` on the tenant and no new setting. Each message holds what the caller
  may read at that moment, `Last-Event-ID` resumes and the `sse` settings bound a stream. A query or
  a mutation is answered as events when `Accept` ranks them above JSON. See `howto/graphql.adoc`.
- **New command `rp-graphql-schema <module>:<kit> [--out <file>]`** (`graphql-read-write`). It prints
  the GraphQL schema a service serves, without serving it, so a client can be generated from the
  file; it needs the `graphql` extra. See `howto/graphql-client.adoc`, which generates and compiles a
  TypeScript client.
- **Five new conformance cases: an adapter of your own that passed before may now fail**
  (`assurance-retrofit` stage 4). They check promises the ports already made.
  - `testkit.store_conformance`, on `Store.query_within`: `a_scoped_read_names_a_graph` (no graph is
    a `ValueError` whose message contains `graphs`), `a_scoped_read_sees_only_the_named_graphs` and
    `a_scoped_read_past_the_byte_limit_is_refused` (`QueryRefused` past `max_bytes`).
  - `testkit.file_store_conformance`, on `FileStore.write_from` and `read_into`:
    `a_streamed_blob_comes_back_byte_for_byte` and `streaming_a_missing_blob_is_not_found`
    (`NotFound`).

### Changed
- **New runtime dependency: `icontract==2.7.3`** (`assurance-retrofit`). Four rules are now also
  checked while the library runs, on the methods that decide them: a change to be committed carries
  the version read, a prohibition wins and what is not permitted is denied, a service agent does only
  what the policy lists for it, and a tenant restored under a new id holds only its own graphs. A
  correct call behaves as before. A broken rule is a defect in the toolkit: it raises
  `icontract.ViolationError` (an `AssertionError`), which a service answers 500.
- **BREAKING: a listing takes at most 50 contains texts** (`graphql-request-limits`). An HTTP listing
  with more `<slot>~=` parameters, over all its slots, answers 400 `bad-query`, and the MCP tool
  `list_aggregates` refuses the same. A GraphQL query is refused when its pages together carry more.
  The new setting `limits.max_contains` raises the number.
- **BREAKING: a GraphQL answer holds at most 10 MiB** (`graphql-request-limits`), the new setting
  `graphql.max_result_bytes`. A query over it answers 400. A mutation that was applied is answered
  with its `id` and `version` and an error that says so, also when its answer fails for another reason
  (`graphql-applied-answer`). A subscription's message over it carries the problem, and the stream
  goes on.
- **BREAKING: the prefix registry has a theme of its own** (`themes-follow-features` stage 1), with
  no alias at the old path; no behaviour changes. Regenerate once.
  - `rdf_persistence.collaboration.services.toolkit_writes` →
    `rdf_persistence.persistence.services.toolkit_writes`.
  - `rdf_persistence.collaboration.services.discussion.decode_typed` →
    `rdf_persistence.persistence.services.typed_decoding.decode_typed`.
  - `rdf_persistence.collaboration.services.prefixes` → `rdf_persistence.prefixes.services.prefixes`.
  - The `rp_prefixes` domain classes (`PrefixDeclaration`):
    `rdf_persistence.collaboration.domain.generated.rp_prefixes` →
    `rdf_persistence.prefixes.domain.generated.rp_prefixes`.
  - `PrefixEntry` and `PrefixList`:
    `rdf_persistence.collaboration.services.generated.rp_collaboration_services` →
    `rdf_persistence.prefixes.services.generated.rp_prefixes_services`.
- **BREAKING: discussion and workflow have themes of their own** (`themes-follow-features` stage 2),
  with no alias at the old path; no behaviour changes. Regenerate once.
  - `rdf_persistence.collaboration.services.{discussion,comment_checks,comment_fields,comment_visibility}`
    → `rdf_persistence.discussion.services.{…}`, the same module names.
  - `rdf_persistence.collaboration.services.{workflows,workflow_checks,workflow_guard,workflow_states,transitions,assignments,assignee_release}`
    → `rdf_persistence.workflow.services.{…}`, the same module names. `assignments` logs under its
    new name, `rdf_persistence.workflow.services.assignments`: move a log filter that names the old
    one.
  - The `rp_discussion` domain classes (`Comment`, `PostComment`, `Anchor` and the others):
    `rdf_persistence.collaboration.domain.generated.rp_discussion` →
    `rdf_persistence.discussion.domain.generated.rp_discussion`.
  - The `rp_workflow` domain classes (`Workflow`, `Transition`, `Assignment` and the others):
    `rdf_persistence.collaboration.domain.generated.rp_workflow` →
    `rdf_persistence.workflow.domain.generated.rp_workflow`.
  - `Assignable`:
    `rdf_persistence.collaboration.services.generated.rp_collaboration_services` →
    `rdf_persistence.workflow.services.generated.rp_workflow_services`.
- **BREAKING: the reference collections have a theme of their own** (`themes-follow-features`
  stage 3), with no alias at the old path; no behaviour changes. Regenerate once.
  - `rdf_persistence.collaboration.services.{reference_collections,collection_cascade,collection_check,collection_guard,collection_reads,collection_rules,collection_shape,nesting_walk,member_sources}`
    → `rdf_persistence.reference_collections.services.{…}`, the same module names.
  - The `rp_collections` domain classes (`ReferenceCollection`, `MembershipRule` and the others):
    `rdf_persistence.collaboration.domain.generated.rp_collections` →
    `rdf_persistence.reference_collections.domain.generated.rp_collections`.
  - `MemberList`:
    `rdf_persistence.collaboration.services.generated.rp_collaboration_services` →
    `rdf_persistence.reference_collections.services.generated.rp_reference_collections_services`.
  - `rdf_persistence.collaboration.domain` and `rdf_persistence/model/rp_collaboration.yaml` are
    removed.
- **Public types now name their arguments, so your type check may report new errors**
  (`architecture-records-adoption`); no behaviour changes.
  - `dict[str, Any]`: `Documents.context`, `.body_class`, `.expand`, `.plain_body`, `.frame`,
    `.framed_body`; `summaries.summary_frame` (in and out); the `options` of `jsonld.expand`,
    `.to_rdf`, `.from_rdf`, `.frame`; the return of `jsonld.dataset_of`.
  - The same, on the collaborators behind `Documents`: `DocumentScope.context`, `.frames`,
    `.summary_frames` (`dict[str, dict[str, Any]]` for the last two), `BodyParser.framed_body`,
    `Renderer.frame`, `PlainBodies.body_class`, `.expand`, `.plain_body`.
  - `tenancy_wiring.wire_parts` takes `grant_validators` and `root_validators` as
    `Sequence[Callable[..., None]]`.
  - `KitParts.chains`, `.dependence`, `.wholes`, `.write_set`.
  - Generator, `dict[str, Any]`: testkit `Conformance.class_accepts`, `.shapes_accept`, `.public`,
    `roundtrip.public_projection`, `.internal_values`; `jsonld_context.frame_json` (return);
    `SplitPydanticGenerator.generate_module_import` (`context`). In `asciidoc.roles`, `part_map`,
    `role_transitions`, `roles` and `workflow` name their `dict` and `list` arguments'
    types; `ToolkitContextGenerator.end_schema` takes `*args: Any, **kwargs: Any`.
  - `jsonld.triples_of` takes `dict[str, Any] | list[Any]`; `yaml_files.read_mapping` returns
    `dict[Any, Any]`; `EventHub.subscribe` gives an `asyncio.Queue[Any]`;
    `testkit.model_shape.model_schema_diff` takes `components: Mapping[str, Mapping[str, Any]]`.
  - `ServiceKit.chains`, `.dependence`, `.wholes`, `.write_set`.
  - Newly annotated: `sweep_tenant(clock: Clock)`, `SessionScope.ask(**terms: SparqlTerm)`, the
    `Gate` methods `.token`, `.tenant_creation`, `.tenant_restore`, `.tenant`, `.aggregate`
    (`Callable[..., Awaitable[...]]`) and `.target` (`Any`).
- **Ruled and `deep` collection filters are joined too** (`listing-query-cost` stage 4, #963).
  `held_by` and `not_held_by` on a collection with a rule, or read with `deep`, no longer resolve the
  members first and write their IRIs into the query; only a `has_part` holding a plain literal still
  does. The answers are the same, with the exception stage 1 names. `MemberJoin` and `MemberSource`
  carry the rules and the structure.
- **Listing-query costs, measured** (`listing-query-cost` stage 3, #971). No code change: the stream
  of all summaries is within its budget. The `not_held_by` page and the first referrers page, at
  10,000, can still take over 300 ms.
- **A collection filter is joined inside the listing query** (`listing-query-cost` stage 1, #963).
  `held_by` and `not_held_by` on a collection with no rule, read without `deep`, no longer resolve
  the members first and write their IRIs into the query. The answers are the same, with one
  exception: an imported member whose IRI the IRI policy does not mint is now held by the listing,
  though `members` does not list it. `ListPlan` gains `held_join` and `excluded_join`.
- **Referrers and refused removals do less work** (`listing-query-cost` stage 2, #252); the answers
  are the same. A referrers page builds only its own items (new `Collaboration.referrer_page`), and
  a refused removal of many roots reads their referrers twice, not once per root.
- **Deep module paths moved, with no alias at the old path** (`oversized-modules` stage 1); no
  behaviour changes.
  - `rdf_persistence.api.entrypoints.problems` → `rdf_persistence.api.entrypoints.problem_kinds`:
    `INVALID_TOKEN`, `FORBIDDEN`, `NOT_FOUND`, `CONFLICT`, `KEY_CONFLICT`, `REFUSED`, `IN_USE`,
    `PRECONDITION_REQUIRED`, `INVALID_BODY`, `NOT_ACCEPTABLE`, `UNSUPPORTED_MEDIA_TYPE`, `BAD_QUERY`,
    `UNAVAILABLE`, `TENANT_BEHIND`, `PAYLOAD_TOO_LARGE`, `METHOD_NOT_ALLOWED`, `INTERNAL_ERROR`,
    `INVALID_PREFIX_DECLARATION`, `PREFIX_TAKEN`, `KINDS`, `ERROR_KINDS`, `kind_of`, `status_kind`.
    Some of these names are still bound in `problems` because it uses them: import them from
    `problem_kinds`.
  - `rdf_persistence.api.entrypoints.kit_wiring.KitParts` →
    `rdf_persistence.api.entrypoints.kit_parts.KitParts`.
- **`Aggregates` is split into parts** (`oversized-modules` stage 2); no behaviour changes, and no
  public name moves. Its private helpers now live beside it in `rdf_persistence.api.services`, in
  `stored_classes`, `write_transforms`, `written_triples` and `write_planning`.
- **A deep module path moved, with no alias at the old path** (`oversized-modules` stage 3):
  `rdf_persistence.persistence.services.session.open_session` →
  `rdf_persistence.persistence.services.session_open.open_session`. The root name
  `rdf_persistence.open_session` is unchanged.
- **BREAKING: `Session` no longer has the outbox methods** (`oversized-modules` stage 3). Read them
  through `Session.outbox`; arguments, answers and exceptions are unchanged.
  - `session.activities(...)` → `session.outbox.activities(...)`
  - `session.history(...)` → `session.outbox.history(...)`
  - `session.pending_activities()` → `session.outbox.pending_activities()`
  - `session.relayed_since(...)` → `session.outbox.relayed_since(...)`
  - `session.mark_relayed(iri)` → `session.outbox.mark_relayed(iri)`
  - `session.mark_failed(iri)` → `session.outbox.mark_failed(iri)`
  - `session.activity_iri(command_id)` → `session.outbox.activity_iri(command_id)`
  - `session.is_recorded(activity_iri)` → `session.outbox.is_recorded(activity_iri)`
- **The `ServiceKit` delegates' docstrings are their first sentence** (`oversized-modules` stage 4);
  the full text is on the part methods; no behaviour changes.
- **BREAKING: a GraphQL page takes typed arguments, and `filter` is removed** (`graphql-read-write`
  stage 1). `where`, `ids`, `held_by`, `not_held_by`, `deep`, `q`, `q_in`, `orderBy` and `cursor` ask
  what the HTTP listing asks, and a page answers `next_cursor`. The upgrade notes, "0.43.0", show
  each `filter` entry as its new argument.
  - A field typed by a class with subclasses returns an interface, so a fragment reads a subclass's
    own fields, and `__typename` is the aggregate's own class.
  - A hyphen in a name becomes `_`; the new annotation `rp_graphql_name` states another name.
  - A caller whose only right is on one aggregate now reads it; the request was refused before.
  - An item deleted while its page is read is left out of the page.
- **BREAKING: an integer slot is a `BigInt` in the GraphQL schema**, no longer an `Int` (#1252). It
  is still a plain JSON number, now of any size: a value beyond 32 bits was answered as
  `Internal error`. Regenerate the types of a GraphQL client. A served class named `BigInt` now stops
  the start-up. `total`, `limit` and `offset` stay `Int`.
- **One GraphQL request reads up to 1000 aggregates by default**, no longer 200
  (`graphql.max_aggregates`, #1250), so a full page of 200 keeps its references. The maximum stays
  1000; a service that sets the value keeps its own.
- **GraphQL reads the references of a page together** (#1251), in two queries for up to 200 of them,
  no longer two for each. The access check of each aggregate is unchanged. New:
  `Session.get_graphs(iris)`, `get_graph` for many aggregates in one query.

### Fixed
- **Gated SPARQL refuses an answer Fuseki cut short at the timeout** (#1198). Fuseki had already
  sent its 200, so the client got part of the rows as a success. It now gets the same refusal as any
  query past its time.
- **Gated SPARQL reads a compressed store answer** (#1199). When the store, or a proxy before it,
  compressed its answer, the body was decoded twice and every query failed.
- **An upload whose media type no header can carry is refused with `422`** (#1112, F6): a character
  above U+00FF in the `file` part's media type was stored, and every download then answered 500.
- **An identity provider that answers without `keys` is unavailable** (#1235, F8): the token
  verifier raised a `KeyError`, answered as 500.
- **A media type that ends in a space is stored without it** (#1256): the space was stored, and the
  HTTP server refuses such a header on the download.
- **A key set that cannot be read leaves the identity provider unavailable** (#1257): one nested too
  deeply raised `RecursionError`, and a discovered `jwks_uri` that is no URL raised
  `httpx.InvalidURL`.
- **The OpenAPI document keeps a model of your own routes that has a component's name** (#1258): a
  model named `Problem`, `Comment` or like an aggregate class was replaced by the toolkit's schema.
  It is now listed under its name with its module (`my_app__routes__Problem`). The type name changes
  on the affected routes, so regenerate a client generated from the document.
- **A contains filter through a reference matches the referenced aggregate only**
  (`graphql-read-write`). On Fuseki, `written_by.label~=herb` also listed books by other authors as
  soon as one author's label held the text, and for a caller with a hidden aggregate it could leave
  out books that match. The in-memory store answered correctly.
- **A GraphQL page item carries the version of the document beside it** (`graphql-read-write`). An
  item written while the page was read could carry the newer version, so a client that sent it back
  would have overwritten that write.
- **A JSON-LD document the service itself wrote fits the limit it was accepted under**
  (`graphql-read-write`). Its generated `@context` and its typed literals counted towards
  `limits.max_document_nodes`, so a `PUT` of an aggregate's own JSON-LD could be refused near the
  limit. A `@context` of the client's own still counts.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.43.0).

## [0.42.1] - 2026-12-22

### Security
- **Gated SPARQL checks against allow-lists** (`gated-sparql-graphql`). In 0.42.0 a caller of
  `rp-sparql` (off by default) could read values the model hides through Jena property functions
  (`rdfs:member`) and GeoSPARQL predicates: leave it off until you run this fix. Now a query names
  only the predicates the model serves and the provenance graph's; store-extension IRIs
  (GeoSPARQL's and `rdfs:member` included) and functions other than the XSD casts are refused; the
  store is sent only the query the toolkit writes again from the checked parts, never the client's
  text. **Some queries 0.42.0 accepted are now refused:** a predicate the model does not serve, any
  GeoSPARQL IRI, a function named by an IRI other than an XSD cast, a non-ASCII or backslashed name
  (upgrade notes).

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.42.1).

## [0.42.0] - 2026-12-22

### ⚠ BREAKING
- **`feat!`: the service names move from `rdf_persistence` to `rdf_persistence.api`** (`public-faces`
  stage 1, #860, #782, #946's name list). The root `rdf_persistence` lists the library names only;
  the 21 service names are on the service face and importing one from the root raises
  `ImportError`, with no alias. Before `from rdf_persistence import install_service`, after
  `from rdf_persistence.api import install_service`; the same for `Authorised`, `LabelUpdate`,
  `MemberPage`, `Problem`, `ProblemKind`, `ReferrerPage`, `TenantCreate`, `WriteBatch`,
  `WriteBatchResult`, `WriteOperation`, `WriteResult`, `SseSettings`, `ToolkitSettings`,
  `ServiceKit`, `install_mcp`, `limited_body`, `expected_version`, `matched_version`,
  `remove_with_files` and `settings_from_env`. The generator imports a consumer's technical
  classes from the face that exports them, so regenerate generated code (DEC-9); the testkit no
  longer imports the service face.
- **`rules` is optional on `install_service`** (`public-faces` stage 2, DEC-5). Left out, the
  creator role (`settings.creator_role`) holds every action on its tenant and start-up logs one
  warning; a first project needs no roles file. Rules you pass, an `AccessPolicy` or a path are
  used as before. The first-api example and tutorial lose their role step.
- **`feat!`: file uploads and content stream, and the file routes are bounded** (`file-routes-per-class`
  stage 3, #947, #948). `FileStore` gains `write_from(bucket, key, source)` and `read_into(bucket,
  key, sink)`: an adapter of your own must implement both. `kit.content` takes a binary `sink` and
  answers `(media_type, name, version)`, not the bytes; `kit.upload` takes `bytes` or an async
  iterator of `bytes`; `kit.restore_tenant` takes `store: str | None = None`. A `quoted-printable`
  file part is refused. The upload's memory no longer grows with the file; a cancelled or dropped
  request releases its blob and buffer; the download header and the blob delete are shared;
  `KitWrites.write_all` and the transaction route write through one `write_planned`. Migration and
  the restorer's agent ceiling: upgrade notes, `reference/upgrade-notes.adoc#unreleased`.
- **`feat!`: `Tenancy` takes two bundles, not eight session keywords; its access records are
  public** (`split-the-themes` task 2.5, D-9, DEC-12, DEC-17). `Tenancy(...)` loses `clock`,
  `listings`, `guards`, `on_commit`, `limits`, `removals`, `dependent_records` and `dependence`
  (each now raises `TypeError`) and takes `invariants: SessionInvariants` and
  `sessions: TenantSessionOptions` (new root name). `SessionInvariants` is now defined in
  `rdf_persistence.persistence.services.session_scope`; the root name is unchanged. Its `keys` must
  be empty or the schema's own, else `ValueError`. `Tenancy` drops the delegates `get`,
  `tenant_of`, `access_records`, `set_grants`, `tenants`, `visible_tenants`, `caller_access` and
  `database_names`; call them on the new public `tenancy.records`. Migration:
  before `Tenancy(store, files, settings, ..., clock=c, on_commit=h, removals=r, dependence=d)`,
  after `Tenancy(store, files, settings, ..., invariants=SessionInvariants(removals=r,
  dependence=d), sessions=TenantSessionOptions(clock=c, on_commit=h))`; before
  `await tenancy.get(iri)`, after `await tenancy.records.get(iri)`; same for the other seven.
- **A write body's reference names a stored aggregate of its slot's class** (#932; how-to
  `howto/store-and-read.adoc#dependent-parts`, rule `reference/rules-and-checks.adoc`). On create,
  replace and the transaction routes, a value of a slot whose range is a tenant aggregate class that
  names no stored aggregate, an aggregate of another class (a class derived from the range is
  fine) or one the caller may not read answers 422 `invalid-body` naming the slot, with the same
  detail for all three, so the answer is no existence oracle; nothing is stored. The slot's tenant
  root takes the tenant root's IRI only, no longer the tenant's access-record IRI. A dependent part
  whose whole is missing answers 422 `invalid-body` naming the pointer slot, no longer 404
  `not-found` (the whole is a value of the body, not the target of the URL); the OpenAPI document
  is unchanged, as it already listed the 422 on create and replace, so there is nothing to
  regenerate. The document body of a file upload is checked too. A target a concurrent commit
  deletes between the check and the commit makes the write answer 409 `conflict`, also for the
  whole of a dependent part. Pre-1.0: a minor bump. Cost: a write that carries references costs
  one batched store read (per transaction batch), plus one presence guard per distinct stored
  target inside the commit's existing guarded update, which adds no query; none for a slot
  ranging over the tenant root. A target the same commit writes counts, in any order; one it
  removes, directly or through the cascade of a delete, does not (upgrade notes).

### Added
- **Gated SPARQL: an endpoint per tenant that answers only from the graphs the caller may read**
  (`gated-sparql-graphql`, stage 1). Off by default (`ToolkitSettings.sparql.enabled`); at
  `{tenant_segment}/{t}/rp-sparql`, SPARQL 1.1 Protocol `GET` and `POST`, `SELECT`, `ASK` and
  `CONSTRUCT` only, for a caller who may read the whole tenant (an agent within its ceiling
  included). The store is given a dataset of the readable aggregate graphs, never the registry; a
  checked subset refuses updates, `DESCRIBE`, `FROM`, `SERVICE`, variable predicates, negated and
  zero-length paths, internal predicates, store-extension IRIs, `BASE`, and any text its parser and
  the store would read differently or it cannot check; timeout, answer size, query size, graph count and concurrency are bounded by the `sparql` settings. New port method
  `Store.query_within` (see Changed); `QueryRefused`; `HttpAdapter.stream_bytes`; `kit.sparql`.
  Documented in the how-to "Let an administrator query a tenant in SPARQL"
  (`howto/gated-sparql.adoc`).
- **GraphQL: a read-only endpoint per tenant, built from the model** (`gated-sparql-graphql`,
  stage 2). Off by default (`ToolkitSettings.graphql.enabled`) and needs the new extra
  `rdf-persistence[graphql]`; `POST {tenant_segment}/{t}/rp-graphql`, with no mutation and no
  subscription. Every aggregate is read through the caller's checked session, a failing field
  carries the HTTP API's problem, and depth, root fields, aggregates read and body size are bounded
  by the `graphql` settings. Documented in the how-to "Read aggregates over GraphQL"
  (`howto/graphql.adoc`).
- **A schema can extend the toolkit's `Comment` with slots of its own** (`model-extension` stage 3,
  D-7 to D-10). `RpAnnotation` gains `rp_extensible` (set on `Comment`) and `rp_extends`; a class
  with `rp_extends: Comment`, `is_a: Comment` and `class_uri: oa:Annotation` adds optional slots, and
  `rp-generate` checks it by the rules E1 to E8 (`[extension] <Class>: E<n> ...`). The extension's
  closed shape stands for `Comment`'s in the generated `shapes.ttl`, so one shape targets
  `oa:Annotation`. `Collaboration.comment` takes `fields`, and so does the body of `POST
  {member}/comments` (`CommentRequest.fields`); the thread reads and dumps each comment as its own
  class, and a comment stored before the extension reads with its own slots empty. A toolkit or
  unknown key, or `fields` with no extension, is refused by name (422). `rp-uml2linkml` reports a
  link drawn from a toolkit class as `toolkit-link-not-generated`, which does not change the exit.
  Guide: `howto/extend-a-toolkit-class.adoc`.
- **The React layer hands an app its client, a refresh helper, and a live stream that backs off**
  (`react-layer-follow-ups`, stage 1, #1012, #1017, #1018). `useRpClient()` returns the typed client
  the provider was given and `useRefresh()` rereads a class or one member, so an app builds no second
  client and copies no key. After a failure the live stream waits 2, 4, 8, 16, 32 and then 60 seconds
  before it tries again, and refreshes once when it reopens. A refusal reads the same on every screen.
- **The React layer names referrers and references, downloads a file, and shows who wrote a comment**
  (`react-layer-follow-ups`, stage 2, #1008, #1009, #1011). The delete dialog names the aggregates in
  the way by their label, and a reference shows its target's label. With a `content` route a detail
  offers Download. Each comment shows its author's name, its time, its audience and its references,
  and the composer lets the caller pick the audience roles and add references. The `referrers` and
  `content` routes are optional in `defineResources`.
- **A consumer tests against the API's own types** (`client-for-servers`, stage 2, #985, #986;
  how-to `howto/typescript-client.adoc#test`). With `typescript-client` set, `rp_client_fake.ts` is
  written beside the client: `createRpFake<paths>` answers by path, method and status, records
  each call, and refuses at compile time a path, status or body the API does not have.
  `rdf_persistence.testkit` gains `serve_on_loopback`, `Loopback` and `LoopbackError` to serve an
  application on a loopback port (the `testkit` extra now carries `uvicorn`).
- **`GET {member}/history`: the activities that changed an aggregate** (`model-extension` stage 2,
  D-6). `Session.history` and `Collaboration.history` read them oldest first, paged; the route
  answers a `HistoryPage` on every served root, under `read`, and `declined_routes` cannot decline
  it. An activity its class refuses is skipped and logged at `WARNING`. Guide:
  `howto/serve-collaboration-routes.adoc#history`.
- **`feat`: the delete of a root takes the marked dependents with it** (`delete-with-referenced`,
  #967). A slot of a dependent class marked `rp_delete_with_referenced: true` makes a delete of the
  root it names remove the records that name it, in the same commit, under the caller's rights: a
  delete right on each of them, else 403. An unmarked referrer still refuses with 409 `in-use`. The
  generator refuses a misplaced mark (rules G1 to G4); `DependenceLink` gains `swept_pointers` and
  `swept_classes`; the OpenAPI document lists the 413 on the delete of the classes a mark ranges
  over. See `howto/model.adoc#delete-with-referenced`.
- **A server can host the typed TypeScript client** (`client-for-servers`, stage 1, #982, #983,
  #984; how-to `howto/typescript-client.adoc#server`). `typescript-client` takes `true` or a
  relative folder: the client and `rp_react/` are then written there and import `rp_service` from
  the TypeScript folder. `bytesBody` takes a stream with its media type and length. `RpClientOptions`
  gains `networkErrorsAs: "api-error"` (a network failure becomes `ApiError` 503 with its `cause`)
  and `requireToken` (a call without a token is refused as `ApiError` 401, nothing sent);
  `maybeVersionOf` returns `undefined` where `versionOf` throws. Every default is today's
  behaviour.
- **A listing searches a text in several string slots: `q` and `q_in`** (`search-in-list-screens`,
  stage 1, #992, #880; how-to `howto/summaries-lookup-and-streams.adoc#list-screen`). A listing route
  with a `~` (contains) parameter takes `q=<text>` and `q_in=<slot>,<slot>` (a list or repeated):
  a row matches when the text is in any of the slots, counted once, sorted and paged as any
  listing; a slot that cannot be searched or read, or a `q` or `q_in` that cannot be read, is
  `400 bad-query`. The OpenAPI document offers both. `q` and `q_in` are now reserved parameter
  names: a listable slot with such a name is warned at generation (rename it).
- **A thread page names its authors and roles** (`collaboration-for-clients`, stage 2;
  how-to `howto/serve-collaboration-routes.adoc`). `ThreadPage` gains `authors` (a `PersonName` for
  each distinct creator on the page that the identity port names, one port call per page, empty
  when the port is unwired or down), `audience_roles` (the roles a comment may address, from
  `AccessRules.roles_at` and `AccessPolicy.roles_at`) and `caller_roles`. No email is part of it.
- **A thread by the target's IRI** (`collaboration-for-clients`, stage 2). `GET` and `POST
  {tenant_segment}/{t}/rp-comments?target=<iri>` read and post the thread of an aggregate known by
  its IRI, with the checks, paging, page and refusals of its member `comments` routes; a `POST`
  answers `Location` of the target's own `comments` path. A missing or repeated `target` is 400;
  four causes of not found answer one 404. Declining `comments` declines both routes; a consumer
  route on `rp-comments` stops start-up with the hint. `Gate.target`; `served_class_of` now lives
  in `entrypoints.router`.
- **Take or drop an aggregate in one request** (`collaboration-for-clients`, stage 1, #976;
  how-to `howto/serve-collaboration-routes.adoc`). `POST` and `DELETE {member}/assignees/self` add
  or remove the caller from the assignee set without a body or an `If-Match`, and answer as the
  `PUT`: the document and its `ETag`. Taking twice, or dropping when absent, writes nothing and
  keeps the version; a lost race is retried once, then 409. `Assignments.change_self`,
  `Collaboration.take` and `Collaboration.drop` serve them; declining `assignees` declines both.
- **The principals a tenant may assign** (`collaboration-for-clients`, stage 1). `GET
  {tenant_segment}/{t}/rp-assignable` (gate `read` on the tenant, paged by `limit` and `offset`)
  answers an `AssignablePage`: each grantee of the tenant who may read it, sorted by principal,
  with its `tenant_roles` and a `display_name` when the identity provider knows one; never an
  email or a username. `ServiceKit.assignable`; new models `PersonName`, `AssignablePrincipal`,
  `AssignablePage`. Mounted beside an assignable workflow, declined with `assignees`.
- **Display names through the identity port.** `Identity.display_names(account_ids)` answers the
  names of many accounts in one call; `ZitadelIdentity` reads a person's display name, else a
  service account's name; `FakeIdentity(names=...)`; `Iris.account_of(principal)`, the inverse
  of `Iris.principal`; `named_principals(identity, iris, principals)` answers no names, with one
  warning, when the provider is down, not wired, or lacks the method.
- **A listing filters by the collections that hold its aggregates** (#771, `listing-queries`
  DEC-5 to DEC-7, DEC-10). When the service has reference collections, every class listing (full,
  summary, NDJSON stream and by cursor) takes `held_by=<collection>` and
  `not_held_by=<collection>`, each an IRI given once, and `deep=true|false` to include the
  sub-collections' members. The members are those the members route lists for the caller; a
  collection that names nothing or that the caller cannot see answers 404, one they may not read
  403, and an IRI that is not a reference collection 400. A cursor stays valid when the members
  change between pages. The three names are now reserved over HTTP: a slot named `held_by`,
  `not_held_by` or `deep` can no longer be filtered on by an HTTP listing (`Session.find` still
  can). The OpenAPI document declares the three parameters when a served class is a collection.
- **The first React tutorial ends on the React layer** (#1020; tutorial
  `tutorials/first-react-app.adoc`, steps 7 to 9). The first-api example sets `react-layer = true`
  and gains a second Vite entry, `web/layer.html` and `web/src/layer.tsx`, which mounts
  `RpLayerProvider` with a `ResourceList` and a `ResourceForm` of `Book`; its `package.json` adds
  the layer's pinned packages and `@types/n3`, and its `tsconfig.json` adds `DOM.Iterable`. The
  how-to `howto/react-layer.adoc` points a project started from nothing to the tutorial for the
  bundler, `index.html`, the packages and the first token.
- **A file class sets its own byte limit** (`file-routes-per-class`, stage 1; how-to
  `howto/files.adoc`). The class annotation `rp_max_file_bytes` (a positive integer, on a class
  that is or derives from `StoredFile`; the generator refuses it elsewhere) bounds one upload of
  that class, and a class without it takes the one of its `is_a` parent, else the `max_file_bytes`
  setting, which stays the cap. `FileClasses.limit_of(cls)` answers it and `ServiceKit.file_classes`
  holds it; an upload over the limit answers 413 before its body is read.
- **A consumer can decline the file routes of named classes.** `install_service` takes
  `declined_file_classes`: the upload, content read, content replace, delete and document change of
  each named class are not mounted, and the other file classes keep theirs. A name that is not a
  file class, or the option together with `declined_routes={"files"}`, is a `ValueError`. A
  consumer route that takes a declined route's place is served; one that clashes with a mounted
  file route fails at start-up and the message names `declined_file_classes`. `build_router` now
  returns `Assembly(router, file_routes)`.
- **A file's document is changed without its bytes.** `PUT {member}` on a file class takes the
  document and its `ETag`, keeps `sha256`, `byte_size`, `file_key`, `media_type`, `file_name` and
  the upload fields, and answers the new `ETag`; a document naming `sha256` is refused with 422.
  `ServiceKit.change_document` serves it.
- **A file class checks, loads and reports its files** (`file-routes-per-class`, stage 2; how-tos
  `howto/files.adoc`, `howto/serve-collaboration-routes.adoc`). The class tags
  `rp_media_type_from_extension` (the stored media type comes from the file name's extension) and
  `rp_load_as_graph` (an RDF file's bytes become the aggregate's graph; a bad file is 422, an
  unsupported media type 415) are allowed on file classes only. `install_service` takes
  `file_validators` (rules that see the bytes before they are stored; a refusal is 422, nothing is
  put) and `after_commit` (callbacks after a file commit; a failing one is logged, the answer is
  unchanged). An aggregate validator, a delete validator and a write transformer read a stored
  file through `reader.file_content`.

### Changed
- **`Store` gains `query_within(dataset, sparql, *, graphs, accept, timeout_seconds, max_bytes)`**
  (`gated-sparql-graphql`, stage 1, DEC-12). A `Store` of your own must implement it to type-check;
  the toolkit's `SparqlProtocolStore`, `ToolkitStore`, `TracedStore` and `FakeStore` already do.
- **A bare string as `declined_routes` is refused by name** (`review-floor-sweep-two`, #949). A
  non-empty string used to fail naming its first letter; it now fails saying it is a string, not
  names. The empty string is still accepted.
- **The React layer's query keys are internal, and each write refreshes what it can change**
  (`react-layer-follow-ups`, stage 1, #1012, #1015, #1022). The keys keep their shape but are no
  longer part of what an app may copy: use `useRefresh()`. A comment rereads that member and its
  thread, not the lists; a create rereads the lists; a delete rereads every read but the behaviour
  files. The detail shows a workflow state by its name, not its CURIE or IRI.
- **Four generator modules are packages** (`generator-layers`, stage 1). `checks/hard.py`,
  `checks/boundary.py`, `steps.py` and `lock.py` of `rdf_persistence_generation` became
  `checks/hard/`, `checks/boundary/`, `steps/` and `lock/`; the public functions moved to their
  parts (`steps.order.STEPS`, `checks.hard.check.hard_problems`, `lock.summary.merged`), and
  `generate` takes its options as one `RunOptions`. No generated file changes.
- **Four more generator modules are packages** (`generator-layers`, stage 2).
  `extensions/pydantic_split.py`, `extensions/typescript.py`, `extensions/asciidoc.py` and
  `components.py` became `extensions/pydantic_split/`, `extensions/typescript/`,
  `extensions/asciidoc/` and `components/`; each renderer is the `render` function of its package
  (`extensions.typescript.render.render`, `components.render.render`, and so on).
  `ToolkitTypescriptGenerator(source_folder=…)` takes the folder at construction and raises
  `TypeError` without it. No generated file changes.
- **A file replacement takes one session.** A bytes replace opens one tenant session, where it
  opened two, and checks the stored class and writes inside it.
- **`lift_fixed_routes` finds the toolkit's own routes by identity**, not by equality, so a
  consumer route equal to the toolkit's first route no longer moves the splice point.
- **A generic write takes fewer store round trips** (`robustness-at-run-time`, stage 2). A replace
  opens one tenant session and reads the stored aggregate once before the write (was up to four
  sessions and three reads); a create with a write transformer opens one session (was two); a
  batch on the transaction route opens one session for the whole request (was seven for the
  measured batch). The stored-file class is looked up once when the routes are installed, not per
  batch, and `TenantApi` builds its `TransactionApi` once.
- **A replace of a missing aggregate answers 404 before 422** (`robustness-at-run-time` DD-15;
  upgrade note in `reference/upgrade-notes.adoc`). The stored aggregate is read before the body is
  parsed, so a replace naming an aggregate that does not exist, or one of another class, is refused
  as not found even when its body is also invalid.
- **`Identity` gains `display_names`.** A consumer's own identity adapter without it still serves
  every page, without names, and logs one warning per page; add the method to show names.
- **The mapper, the listings and the SPARQL catalogue are split further by concern** (#920,
  #921). `Mapper` delegates to `graph_writer`, `graph_reader` and `schema_lookup`, and
  `GeneratedModels` and `generated_models_of` live in `generated_models`; the condition patterns
  move to `listing_conditions`; the catalogue's query texts move to `catalogue_queries`. Every
  public name stays importable from `mapper`, `listing` and `sparql_catalogue` (all under
  `rdf_persistence.persistence.services`); behaviour is unchanged. `SessionScope.rows` uses the
  shared `result_rows` (#922), and `search_query` fills its registry terms with
  `v.registry_terms` (#923). `Transaction` takes the session's parts as one `SessionParts`
  (`Transaction(parts, session, served=None, readable=None)`), which builds its ledger, cascade
  and commit request, and the ledger's require, allow and absence guards move to `ledger_guards`;
  `Ledger` keeps every method (#914).
- **`JwksTokenVerifier` makes one connection attempt by default** (`robustness-at-run-time` full
  review R-31). A refresh of a stale key set holds the lock every authenticated request waits on,
  and 0.41.0's connect retries made that wait about three times longer when the identity provider
  does not answer. Without `http=` the verifier no longer retries; pass `HttpSettings` to retry.
- **Tenancy and migrations hold their face and parts** (`split-the-themes`, stage 2). `Tenancy`
  keeps every public member, and each public name of `tenancy`, `tenant_dump`, `migration_runner`
  and `migrations` stays importable from its module; nothing to migrate. The code moved to these
  modules (under `rdf_persistence.tenancy.services`, unless named):
  - `tenancy.<name>` → `tenant_routing.<name>` for `DEFAULT_STORE`, `store_name_in`;
    `access_records.<name>` for `ASK_RECORDS`, `CONSTRUCT_RECORDS`, `RECORD_DESCRIPTION`;
    `tenant_resources.MAX_TENANT_CLASH_DRAWS`; `tenant_roots.ID_SLOT`
  - `Tenancy`'s bodies → the parts `TenantSessions`, `TenantRouting`, `AccessRecords`,
    `ApplicationDatabase`, `TenantRoots`, `TenantResources`, `TenantLifecycle`, `TenantRestore`
    (one module each, `tenant_sessions` … `tenant_restore`)
  - `tenant_dump.FORMAT_VERSION` → `dump_checks.FORMAT_VERSION`, with the dump's checks
  - `migration_runner`'s migration of one database → `database_migration.DatabaseMigration`
  - `rdf_persistence.migrations.services.migrations.<name>` →
    `rdf_persistence.migrations.services.migration_stamps.<name>` for `stamp_problems`, `stamps`,
    `stamp_if_none`, `SELECT_STAMPS`, `INSERT_STAMP`; the grant steps → `grant_operations`; the
    request's step operations → `step_operations`
- **Iris, schema, SPARQL and access hold their face and parts** (`split-the-themes`, stage 3,
  #1097). Every name that `rdf_persistence` exports is still importable from it; behaviour is
  unchanged. Import paths that break, with no re-export:
  - `rdf_persistence.iris.services.iris.<name>` → `iri_policy.<name>` for `DEFAULT_ALPHABET`,
    `effective_policy`, `iri_template_variables`, `policy_differences`
  - `rdf_persistence.access.services.access.<name>` → `caller_access.<name>` for
    `CONSTRUCT_CALLER_ACCESS`, `load_caller_access`; `policy_file.load_role_definitions`
  - `rdf_persistence.core.domain.sparql.<name>` → `sparql_check.<name>` for `CODEPOINT_ESCAPE`,
    `MAX_TRIPLE_PATTERNS`, `checked_group`; `sparql_patterns.<name>` for `absent_patterns`,
    `contains_patterns`, `hop_patterns`, `match_patterns`, `no_value_patterns`,
    `optional_value_patterns`, `order_by`, `value_patterns`, `value_variables`
  - `rdf_persistence.schema.services.schema_structure.<name>` (under `rdf_persistence.schema.services`):
    - → `schema_annotations` for `ACTIVITY`, `FIELD_NAME`, `FIELD_NAME_SLOT`, `TRUE_TEXT`,
      `annotation`, `annotation_text`, `field_name`, `flag`, `is_bookkeeping`, `is_client_written`,
      `is_internal`, `is_owned`, `is_python_name`, `is_tenant_root`, `json_name`,
      `refuses_deletion`, `slot_field`, `workflow_name_of`
    - → `schema_families` for `ANY_CLASS_URI`, `RESERVED`, `WRITE_SUFFIX`, `client_written_roots`,
      `concrete_class_names`, `concrete_members`, `dependence_links`, `derived_slots`, `family`,
      `family_kinds`, `family_listable_slots`, `held_members`, `inherited_pointer`, `is_held`,
      `listable_slots`, `own_pointer`, `write_form`, `write_set`
    - → `schema_roots` for `KEBAB_BOUNDARY`, `STORED_FILE_CLASS_URI`, `aggregate_roots`,
      `database_of`, `database_roots`, `in_system_database`, `iri_type_of`, `is_scoped`,
      `is_service_written`, `is_stored_file`, `is_toolkit_written`, `kebab_case`, `keyed_roots`,
      `owned_classes`, `owned_slots`, `root_classes`, `served_roots`, `stored_file_class`,
      `unique_keys_of`
    - → `schema_slots` for `LABEL_PREDICATES`, `URI_TYPES`, `datatype_of`, `declared_slot_names`,
      `declared_slots`, `holds_iri`, `holds_lang_string`, `holds_owned_part`, `holds_text`,
      `is_lang_range`, `label_slots`
  - `rdf_persistence.schema.services.vocabulary.<name>` → `template_terms.<name>` for
    `key_branch_terms`, `key_held_terms`, `listing_terms`, `owner_terms`, `registry_terms`,
    `stamp_guard_terms`
- **The commit-side rules hold their face and parts, under one keyed registry**
  (`split-the-themes`, stage 4a, #1103, #1108). Every name that `rdf_persistence` exports is still
  importable from it; rule order and messages are unchanged. Import paths that break, with no
  re-export (under `rdf_persistence.collaboration.services`):
  - `aggregate_validators.<name>` → `rule_types.<name>` for `Decode`, `DeleteSelection`,
    `Selection`, `WriteTransformer`; `rule_runs.<name>` for `run_aggregate_validators`,
    `run_delete_validators`; `write_transformers.<name>` for `WriteTransformers`,
    `run_write_transformers`; `aggregate_reader.root_types`
  - `reference_collections.<name>` → `collection_shape.<name>` for `COLLECTION_MIXIN`, `Held`,
    `accepted_members`, `collection_class`, `collection_classes`, `decode_collection`,
    `member_class_iris`, `members_outside_types`, `outside_member_class`
- **Collaboration and the message bus hold their face and parts, and one module mints activity
  ids** (`split-the-themes`, stage 4b). `Workflows`, `Assignments`, `Discussion`, `Collaboration`
  and `MessageBus` keep every public member, and every name that `rdf_persistence` exports is still
  importable from it (`state_iri`, `state_name` and `Work` now load from their new modules).
  Import paths that break, with no re-export (under `rdf_persistence.collaboration.services`
  unless named):
  - `workflows.<name>` → `workflow_states.<name>` for `state_iri`, `state_name`, `current_state`,
    `assignees_of`, `with_root_values`; `Workflows` and `load_workflow` stay on `workflows`. The
    state guards (`Object`, the six refusal messages, `_values` … `_kept_assignees`) → `workflow_guard`
    and the definition checks → `workflow_checks`
  - `discussion.visible` → `comment_visibility.visible`; `discussion.moment_of` →
    `rdf_persistence.provenance.services.activity_reads.moment_of`; the comment checks →
    `comment_checks.CommentChecks`
  - `Collaboration._listed`, `_require_readable`, `_require_names` →
    `referrer_reads.ReferrerReads.listed`, `require_readable`, `require_names`
  - `rdf_persistence.messaging.services.messagebus.Work` → `bus_work.Work`; `_Run`, `_run` and
    `_depth` → `bus_work.Run`, `current_run` and `publish_depth`
  - `Assignments._unreadable`, `_release_root` → `assignee_release.AssigneeRelease.unreadable`,
    `release_root`
  - Activity ids are minted in one place: `rdf_persistence.provenance.services.provenance.new_activity_id`,
    `is_activity_id` and `ID_PREFIX` → `provenance.services.activity_ids` (with the new
    `new_activity(cls, **slots)`); `persistence.services.decoding.decode_activity` →
    `provenance.services.activity_reads.decode_activity` (`decoding` keeps `error_text`);
    `collaboration.services.aggregate_activities` is gone: `activities_about` and `activity_record`
    → `provenance.services.activity_reads`, `assignment_record` →
    `collaboration.services.assignee_release`
  - The `urn:uuid:` prefix is one constant, `rdf_persistence.iris.domain.layout.URN_UUID`;
    `iri_policy.PROVISIONAL_PREFIX` is removed. A commit that serves no command now draws its
    activity UUID through `new_activity_id`; the ids it produces are unchanged.
- **The roles a caller holds on an aggregate** (`roles_held`, behind the Held-Roles header) now
  count a relation role from the same assignee read the access gate uses, so they no longer leave
  it out when a slot rule hides the assignees slot from the caller (#1021).

### Deprecated
- **`ServiceKit.authorise`** (#1010). It is synchronous and cannot read an aggregate's assignees, so
  a role that holds only for assignees never counts and a caller using it refuses an assignee the
  policy allows. It now warns with a `DeprecationWarning` and is removed in a later major release;
  call `await kit.authorise_related(checked, iri, action)`, which takes the same arguments. The
  toolkit's listing filter by collection membership already does.

### Fixed
- A tenant restore no longer scans the restored data for application classes on the event loop,
  so a large restore does not stall other requests (`robustness-at-run-time` R-29).
- NDJSON stream lines also escape U+0085 (NEL), on which Python's `str.splitlines` splits a line,
  besides U+2028 and U+2029 (`robustness-at-run-time` R-30).
- **One commit may add aggregates and a reference collection naming them** (#1034). A collection
  written in the same commit as its members, before or after them, was refused as naming aggregates
  that are not stored. A member now counts when it is stored or the commit writes it, whatever the
  order, and checked the same way (class, tenant, nesting); a member of the wrong class is still
  refused, and a stored member the same commit removes no longer counts.
- The store collaboration and referenced-removal integration tests run again: their fixtures
  added a tenant `reviewer` role that the toy roles file now defines itself, so loading the roles
  failed. The fixtures' role is now `annotator`, with the same actions (#1038).
- `rp-generate --check` reports a file added by hand to a generated folder, for example in
  `rp_react/`, as a stray file and fails naming it (#1007). It looks one level deep in each folder
  that holds a recorded output, and leaves out bytecode, git-ignored files and a target's
  migrations folder. The test-session freshness guard does not stop on a stray file.
- **A malformed item id no longer breaks a list** (#1019). `itemId` threw on a malformed
  percent-escape and unmounted the whole list; it now keeps the raw segment. The toy web app
  revokes the object URL of a scan's content when the page leaves it.
- **An unknown viewer name warns, and unserved moves are not called closed** (#1023). A viewer name
  that is neither registered nor one of the layer's now draws one console warning, as an unknown
  editor does. When the service serves no moves, the workflow panel shows the history only,
  without "No move is open to you."
- **The reference picker waits for a pause in typing** (#1016). It sent one listing request per
  keystroke and emptied its suggestions on each; it now asks after a 300 ms pause and keeps the
  suggestions it shows until the next answer arrives.
- **A create form no longer shows the tracking fields** (#1062). The shapes' form hints now mark
  the bookkeeping slots (`created`, `modified`, `creator`, `contributor`) read-only, as the OpenAPI
  components already did, so `ResourceForm` leaves them out of a create and shows them read-only on
  an edit. Regenerate to get the new hints.
- **A list's Created and Modified columns show the commit times** (#1061). A plain listing leaves
  the graph stamps out, so these columns were always empty. A `ResourceList` that shows `created`
  or `modified` now asks for its shown columns with `fields`, and the service adds the stamps; any
  other list sends the same request as before. `useResourceList` takes `fields`. The stamps show only when named in `columns`; in that mode a read-only column is left
  out of `fields` and shows empty.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.42.0).

## [0.41.0] - 2026-12-09

### Added
- **Writes keep hidden slots and refuse frozen ones** (`fine-grained-access`, stage 2; how-to
  `howto/access.adoc`). A replace by a caller who may not read a protected slot keeps its stored
  value: `Session.completed(iri, body)` decides the aggregate first (404 before 403), then adds
  the stored hidden statements; a body that names a hidden slot, or drops or re-mints a part
  holding one, is refused (`Forbidden`, 403), and a body that names a hidden part, as a subject or
  through an open slot, gets the same `InvalidBody` (422) as a part the aggregate does not store.
  `Aggregates.replace` and `write_all` now parse, complete, then validate; a validation failure
  after completion carries no slot detail. The commit refuses (`Forbidden`, nothing written) a
  created or replaced aggregate that writes or changes a slot the caller may not modify, whatever
  surface or handler made it: `CommitChange` gains `triples` (the generated `change_triples`),
  and the kit's caller guard reads the stored graph for the comparison. Measured read cost of the
  slot filter: at most +9 % (`openspec/changes/archive/2026-12-19-fine-grained-access/evidence/read-cost.md`).
- **Anchored comments** (`model-extension`, stage 1; how-to `howto/discussion.adoc#anchor`).
  `Comment` gains `anchor`, a Web Annotation specific resource (`Anchor`: `has_source`,
  `anchored_property`, `has_selector`; `TextQuoteSelector`, `TextPositionSelector`), exported from
  `rdf_persistence`. `Discussion.comment` and `Collaboration.comment` take `anchor=`; the body of
  `POST {member}/comments` (`CommentRequest`) takes an optional `anchor`, stored and answered with
  the comment. An anchor on a reply, a source that is no part of the target, a selector without a
  property or a property with no text, positions the wrong way round and a blank quote are refused
  (`InvalidBody`, 422). The quote is never compared with the text, and the check reads only what
  the caller may read. The metamodel stays at version 3 (an added optional slot).
- **A comment committed with its aggregate** (`model-extension`, stage 1; #762; how-to
  `howto/discussion.adoc#in-your-commit`). `Discussion.comment` and `Collaboration.comment` take
  `transaction=`, a transaction of the caller's session, and `UnitOfWork.commit` takes
  `also=`, a step awaited inside its transaction: the aggregate and its comments are stored both
  or neither. `Transaction` gains `collected_triples` and `removes`. A comment on a target the
  transaction removes is refused (`NotFound`); the caller needs `annotate` on the target and the
  right to create in the tenant; `also` with `batches=True` is a `ValueError`; no route takes it.
- **The files' W3C mappings in the reference** (`model-extension`, stage 1). `rp_files` maps
  `StoredFile` and its slots to `ldp`, `dcat`, `spdx` and `prov` terms, and the model reference
  shows a "W3C mappings" row for every class and slot that has one (the existing `Principal` and
  `rp_core` mappings included). No stored predicate changes.
- **The React layer renders lists, details and forms from the shapes** (react-layer stage 2).
  `rp_react/` now also holds `RpLayerProvider` and the data hooks (`useResourceList`,
  `useResource`, the create, replace, remove, move and comment mutations), `FieldInput` with the
  application's renderer overrides by key, editor or viewer hint, and the components
  `ResourceForm`, `ResourceList`, `ResourceDetail`, `Transitions` and `Discussion`, with
  `useLiveRefresh` over the tenant's event stream. A form checks the shape's constraints before
  it sends; edits and deletes send `If-Match`; a comment shows its text only (the service serves
  no author or time).
- **The MCP read tools** (`mcp-surface`, stage 2). `list_tenants` pages the tenants the caller may
  read, the agent's ceiling cutting their actions; `describe_class` answers a served class's
  description, workflow states and body schema to any verified caller; `list_aggregates` pages a
  class's aggregates with REST's list query, hidden aggregates left out before paging (an
  assistant can list what is assigned to its user in a workflow state); `lookup` finds aggregates
  by text. A page holds at most `settings.mcp.max_page` items. `DocumentApi.json_page` is the one
  JSON page both REST's listing and MCP read. Documented in the how-to "Let a user's assistant
  use your service over MCP".
- **The MCP write and delete tools, and the agent in the audit** (`mcp-surface`, stage 3).
  `create_aggregate`, `replace_aggregate` and `move_aggregate` are listed only when
  `settings.mcp.allow_writes` is set, and `delete_aggregate` only when `allow_deletes` is set; each
  runs through the core's access check, cut by the agent's ceiling. Every commit of a checked
  session now records the service agent: `Activity.service_agent`, and a PROV delegation naming the
  user (`completed(agent=)`, `activity_triples(principal=)`). `ScopeGuard.agent` is new, `None` for
  other implementations. Documented in the same how-to.
- **A web app built on the React layer, proved in the browser** (react-layer stage 3; reference
  `reference/react-layer.adoc`, how-to `howto/react-layer.adoc`). The toy library's app
  (`tests/fixtures/library/web/src/app/`) lists, shows, creates, edits and deletes every served
  class, moves a book through its review, comments, refreshes live, and adds its own pages for
  assignees, a file upload and a tenant export. Six journeys drive it in Chromium (the `ui` lane:
  `make ui-browsers` once, then `make test-ui`, which builds the app with `make build-web`), each
  ending in an axe accessibility check. The new pages document the layer's public API, the named
  exports of `rp_react/index.ts`, and what an application writes around it.
- **`ServiceKit.authorise_related(checked, iri, action)`**, async, beside `authorise`: it decides
  with the caller's relations to `iri`, so a role that holds only for an aggregate's assignees
  counts for an assignee. `authorise` stays synchronous and does not count such a role.
- **A first React page, typed against the generated client** (`docs-client-side`, stage 2;
  tutorial `tutorials/first-react-app.adoc`). The first-api example gains `web/`, a Vite and React
  project that lists and adds books through `rp_client.ts`; `make check-example` gains the step
  `web` (`npm ci`, `npm run gen`, `npm run typecheck`) for an example that holds `web/package.json`,
  and the example jobs, at the PR and nightly at the pinned release, set up Node 22. The
  typecheck catches a body field of the wrong type or a missing required one, not an unknown one.
- **Which generated artefacts are code and which are data** (`docs-client-side`, stage 2;
  explanation `architecture/generate-and-configure.adoc`): one row per file `rp-generate` or
  `rp-openapi` writes, with its side, form, reader and the page that says how to change it.

### Changed
- **Compact IRIs are expanded on write** (`model-extension`, stage 1; how-to
  `howto/store-and-read.adoc#compact-iris`). `Mapper` takes `expand_iri`, and `Mapper.expanded`
  applies it to the IRI slots of a root and its owned parts; `UnitOfWork.commit` expands each dirty
  root first, and the service kit passes the generated context's expansion. **Behaviour change:** a
  `prefix:local` in an IRI slot, which a Python writer used to see stored as the IRI `<ex:a>`, is
  stored as the full IRI when the prefix is declared. Ids, enums, the string arguments of the
  toolkit's verbs and `add_graph` are not expanded; a `Mapper` built without `expand_iri` is
  unchanged. Values already stored as `<ex:a>` are rewritten by the SPARQL `UPDATE` of the how-to.
- **The OpenAPI `Comment` component shows its bookkeeping slots read-only** (react-layer DD-13).
  For a class with `rp_writes: toolkit`, the generated `Comment` schema now declares its optional
  slots `created`, `modified`, `creator` and `contributor` read-only, matching what
  `POST …/comments` answers.
- **An optional field is absent, not null, in the served OpenAPI** (#987). The routes dump with
  `exclude_none`, so the wire never sends `null` for an optional field; the document now says so.
  A component's property that is not required and was `anyOf [X, null]` (a registered refusal
  problem, or another Pydantic-built component) is described as `X`, like the LinkML TypeScript
  writes it. **Typed-client users** see `T` instead of `T | null` for such a field; a required
  property keeps its `null`.
- **A member page carries no cursor; `offsetPages` walks it** (#989; how-to
  `howto/typescript-client.adoc#paging`). The members route pages by offset and never set the
  `next_cursor` that `MemberPage` inherited from `Page`, so `pages` stopped after the first page.
  `MemberPage` is no longer a `Page`: it holds `items`, `total`, `limit`, `offset` and
  `hidden_count`, and no `next_cursor`, in Python, the served OpenAPI and TypeScript. `pages` now
  refuses at compile time a page whose type has no `next_cursor`; the new `offsetPages` of
  `rp_client.ts` walks an offset-paged page of `items` until `total`. A Python `isinstance(page,
  Page)` on a member page is now false.
- **A walk is typed by whether it asks for `fields`** (#988; how-to
  `howto/typescript-client.adoc#paging`). A listing answers whole items or, with `fields`,
  summaries, and `pages` yielded `Item[] | ItemSummary[]` for either walk. `pages` now has two
  overloads: `pages(call)` yields the whole items, and `pages(call, fields)`, whose call passes
  `fields` on as its query's `fields`, yields the summaries. A walk that wrote `fields` into the
  query of a one-argument call now gets whole-item types: pass the fields as the second argument.
- **`ApiError` keeps any refusal body; `orThrow` throws on every refusal** (#990; reference
  `reference/typescript.adoc`). `ApiError` gains `body`, the parsed refusal body whatever its shape
  (a proxy's `{title, detail}`, or `undefined` when empty); `problem` is still set only for a full
  problem document. `orThrow` branches on `response.ok`, so a refusal with an empty body, which it
  used to return as success, now throws.
- **A comment's audience names only roles a tenant can grant** (#977; how-to
  `howto/discussion.adoc`). `Collaboration.comment`, and so `POST {member}/comments`, refuses an
  audience role the roles file defines at system level only (an `admin`), with the same
  `UnknownRole` (422) as an undefined one, and stores nothing; a role defined at tenant or
  aggregate level is accepted as before. `AccessRules` and `AccessPolicy` gain `grantable(role)`.
  **Behaviour change:** a caller that posted with a system-level role as audience is now refused;
  comments stored earlier keep their audience.
- **The dump-restore how-to points at the routes** (#981; `howto/dump-restore.adoc#routing`). § 2
  said the toolkit has no HTTP route for a dump or a restore; it now names the `tenant-dump`
  routes and keeps the Python calls for a consumer that declines the family.

### Fixed
- **The React layer's query keys carry the path parameters** (react-layer DD-14 C1). An app that
  moved from one tenant to another in one `QueryClient` showed the first tenant's list, member and
  comments under the second's address until the refetch landed. Each key now ends with the
  provider's `params`; a `["rp", "<class>"]` invalidation still matches them.
- **The live refresh no longer rereads the behaviour files** (DD-14 C2). Each event refetched
  `shapes.ttl`, `context.jsonld` and `workflows.json`, and a transient failure turned an open form
  into "The service's model could not be read."
- **An assignee may take the actions its relation role permits** (react-layer DD-12 B). A role
  held only for an aggregate's assignees counted on the read (`Allowed-Actions`) but not on the
  write: the route gate, `Discussion.comment` and the transaction routes' modify and delete now
  decide with the caller's relations, so an assigned reviewer who may `annotate` can post a
  comment (it was answered 403). A non-assignee is refused as before. This widens access only for a
  role that carries a relation, as `rp-access` already said.
- **The React layer's workflow panel offers the moves again** (DD-12 A). The service serves the
  state compacted, as `review:draft`, and the panel matched no edge, so it offered no move to
  anyone; it now reads the state after the last `/`, `#` or `:`.
- **An open edit form keeps the version it opened with** (DD-12 C). A live refresh could move the
  form onto a newer version, so a stale save overwrote another person's save unseen; it is now
  refused as changed, with Reload.
- **The history shows each move's comment** (DD-12 D), found in the member's thread, since a stored
  move carries only the comment's IRI.
- **A move can carry an optional comment** (DD-12 E): every move offers a comment box, required
  only on an edge that says so.
- **A request schema no longer offers the slots the toolkit fills** (#933). The write form of a
  class, in the OpenAPI document and in the typed TypeScript client, leaves out the
  `toolkit_filled` slots (`was_associated_with`, `started_at_time`, `ended_at_time`,
  `generations`, `invalidations` on a root that is an activity) as it leaves out the `internal`
  ones; the read form keeps them. Not breaking: the service already refused a value in these
  slots with 422, so no working client sent one. A consumer that commits a client generated from
  the OpenAPI document regenerates it once.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.41.0).

## [0.40.0] - 2026-12-08

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.40.0).

### ⚠ BREAKING
- **A repeated equality filter on an HTTP listing matches any of its values** (#879,
  `listing-queries` DEC-1). `authors=Herbert&authors=Joyce` now lists the books by either author,
  no longer only those by both. At most 50 distinct values per parameter; more answer 400
  `bad-query`. `Session.find` with a list of values, and a collection's rule, still need every
  value. An HTTP listing can no longer ask for an aggregate holding two values of one slot; in a
  service, `Session.find` with a list still does (upgrade notes).
- **The typed TypeScript client types an equality filter parameter as an array** (DEC-1): a
  listing call passes `genre: ["fiction"]`, no longer `genre: "fiction"`.

### Added
- **A service publishes its behaviour data** (react-layer). `GET /shapes.ttl` serves the SHACL
  shapes the service validates with, and `GET /workflows.json` a `ServedWorkflows` body (the
  workflows, and which served class follows each, with `moves_served`), both public like
  `GET /context.jsonld`. `install_service(publish_behaviour=False)` drops both. Every service's
  OpenAPI document gains the two operations and the `ServedWorkflows`, `ServedWorkflowClass`,
  `Workflow` and `WorkflowTransition` components: a consumer that commits a `paths.ts` generated
  from it regenerates it once.
- **The generator key `react-layer`** on the `[[tool.rp-generate]]` entry that writes
  `rp_client.ts` writes the generic React layer's folder `rp_react/` beside it (this release: the
  shape reader `shapes.ts`); refused without `typescript-client` on the same entry. Without the key
  nothing changes.
- **Two form hints in the shapes**: `rp:references <class>` on a property that points at another
  aggregate (never `sh:class`, which would validate), and the read-only hint widened to the
  `internal` slots and, on a class under a workflow, its state and assignee slots. Neither
  validates; every consumer's shapes change once on regeneration.
- **Listings sort by creation and modification time** (#881, `listing-queries` DEC-3). Every
  listing (full, summary, NDJSON stream and by cursor) takes `sort=created`, `-created`,
  `modified` and `-modified`: the times the aggregate was first and last committed, read where
  the session already stamps them. An aggregate never changed since its creation sorts by its
  creation under `modified`. A summary listing shows them when `fields` names them, as ISO 8601
  date-times (no `modified` on a never-changed aggregate). A listable slot of the same name keeps
  its meaning. They are not filters, and full documents do not carry them (DEC-4).
- The OpenAPI document declares equality filter parameters as repeatable, the four sort keys and
  the two optional summary properties.
- **An MCP surface for a user's assistant** (`mcp-surface`, stage 1). `install_mcp(app, kit,
  verifier=…)`, with the optional extra `rdf-persistence[mcp]`, serves the kit's schema over MCP
  at `settings.mcp.path`. The endpoint is an OAuth resource server of its own: a call needs a
  bearer token for `settings.mcp.resource`, and a call without one is answered 401 with the RFC
  9728 metadata address, which is served without a token. Every call acts through an agent, the
  token's `act` agent or `settings.mcp.agent`, whose ceiling the policy file must hold; start-up
  refuses the HTTP API's own verifier. This stage serves the `read_aggregate` tool, checked as the
  REST read is; a refused call carries REST's problem. New settings group `mcp`;
  `JwksTokenVerifier.audience`; `AccessPolicy.names_agent`.
- **Search by words over REST and the kit** (`search`, stage 2, D-6, D-8). `GET
  /{tenant_segment}/{t}/rp-search?text=…` (with `type`, `lang`, `limit`, `offset`) answers a
  `SearchPage`, JSON only: the aggregates whose search slots hold every word, labels holding them
  first, `next_offset` while a further match follows inside the first 1,000, never a total.
  `ServiceKit.search(tenant, caller, text, types, *, lang, limit, offset)` answers the same.
  Documented in the how-to "Search by words in text". A perf guard keeps a two-word search across
  every class within 1.5 times its first median on the 1,226 fixture.
- **Docs for a coding agent** (`docs-generated-reference` stage 2). `llms.txt` at the repository
  root indexes the docs in the llmstxt.org form, generated from the nav by `make docs-reference`;
  the page "For coding agents" lists what to read first and the seven rules an agent follows in an
  application built on the toolkit.

### Changed
- **Every operation's description opens with what the caller needs** (`docs-generated-reference`
  D-5): `Needs: read on it.`, `Needs: a token.`, `Needs: nothing.` and so on, built from the same
  value as the route's gate, so the document and the check agree. A service's own OpenAPI golden or
  snapshot changes once (upgrade notes). The routes table of the HTTP API page is generated from
  the served document; what the old table said beyond it is now in the operations' descriptions.
- The checks that walk the tests' and docs' code skip `node_modules`, and the docs check's
  consumer-term scan also reads `.ts` and `.tsx` files (react-layer).

### Fixed
- The write-cost perf test times SHACL validation again: its spy patches `validate_warm` in
  `rdf_persistence.schema.services.shacl`, where #838 moved it, and checks each write was
  validated at least once (#966).
- The `run_queue` shim test no longer compares two worker counts read a moment apart from the
  machine's free memory; it checks that both names print a count, and it is out of quarantine
  (#945).

## [0.39.0] - 2026-12-07

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.39.0).

### Added
- **An optional pointer from a dependent part to its whole** (#909). `rp-uml2linkml` converts an
  «own graph» composition with `0..1` on the whole's end into an optional pointer, and
  `rp-generate` accepts an `rp_dependent_on` slot that is not required. A part stored with no
  pointer stands alone: no whole is checked and no cascade reaches it. The pointer stays fixed: a
  replace from none to one or from one to none is a `Conflict`, as a change of whole already was.
  `DependenceLink.pointer_optional` carries it.

### Fixed
- `rp-generate` refuses two `[[tool.rp-generate]]` entries that name the same `package` before
  any step runs, naming the package, both schema files and the project file. They used to
  overwrite each other's `rp-manifest.json` and fail later with an unrelated missing-module
  error (#760).

## [0.38.0] - 2026-12-07

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.38.0).

### Added
- **Threads, comments and assignees over REST** (`split-the-api-kit`, stage 4; how-to
  `howto/serve-collaboration-routes.adoc`):
  - `GET` and `POST {member}/comments` on every served root class when the schema imports
    `rp_discussion`: the caller's page of the thread (`ThreadPage`, oldest first, `limit` and
    `offset`), and a new comment (`CommentRequest`, gated on `annotate`, 201 with the comment).
  - `PUT {member}/assignees` (`AssigneesRequest`, `If-Match`) on a class whose workflow is
    assignable, and `GET {member}/assignments` (`AssignmentPage`) on a class under any workflow.
  - `install_service(..., declined_routes=...)` takes `comments`, `assignees`, `files` and
    `tenant-dump`; a declined family has no route and no operation. Another name raises
    `ValueError`. A consumer route that repeats a route of a family it did not decline stops
    start-up, naming `declined_routes`.
  - The served OpenAPI document gains these operations and the components `Comment`,
    `CommentRequest`, `Motivation`, `ThreadPage`, `AssigneesRequest`, `Assignment` and
    `AssignmentPage`; nothing else in it changes.
  - `api.services.paging` re-exports `page_request` for the route modules, which import no
    library service directly (the `toolkit-route-modules` contract).
- `AccessPolicy.decide_verb(caller, access, iri, action)`: the caller may read `iri`, the agent's
  ceiling allows `action` and no Prohibition forbids it, in one call; the workflow move uses it
  (#894). A tooling test now fails on toolkit code outside `access/services` that calls
  `within_ceiling` or `prohibits` by hand; the assignment verbs are its one allowed site, since
  their version and body checks must keep answering before the ceiling.
- `AccessPolicy.defines(role)` (#894).
- `AccessRules.prohibited_targets(caller, access, action, *, implied)`: the one place a Prohibition
  is matched (#896).
- **File content, tenant dump and restore over REST** (`split-the-api-kit`, stage 5; how-to
  `howto/serve-collaboration-routes.adoc`):
  - On a served class with the `StoredFile` mixin, unless `files` is declined: `POST {collection}`
    (`multipart/form-data`, parts `file` and `document`; the service computes `byte_size`,
    `sha256`, `uploaded`, `uploaded_by`, `media_type`, `file_name`, `file_key`, which a client may
    not send), `GET` and `PUT {member}/content` (`nosniff`, an RFC 6266 `Content-Disposition`),
    and `DELETE {member}` (the aggregate and the blobs only it names).
  - Unless `tenant-dump` is declined: `GET /{tenant_segment}/{t}/dump` (administer; a gzip
    archive) and `POST /{tenant_segment}/restore` (`?store=`; the body bounded by
    `max_restore_bytes` while it is copied).
  - `ServiceSettings.max_file_bytes` (32 MiB; an upload holds about 8.5 times the file in memory
    while it is parsed) and `tenant_restorer_roles`: restore is closed
    until a deployment names the global roles that may restore (`*` for any verified caller).
  - `TenantCreate.store`: a tenant created over HTTP may name a wired store; an unwired name is
    422 "not a wired store", naming no store.
  - `ServiceKit.upload`, `content`, `require_tenant_restorer` and `Gate.tenant_restore()`.
  - The served OpenAPI document gains the six operations and `TenantCreate.store`.
- **`ServiceKit.write_all(checked, writes)`** (#759): the in-process write of `PlannedWrite` items
  in one transaction, running the write transformers, the aggregate validators and the caller's
  access check as the routes do. A write to a class the service writes itself (a file class) is
  refused with `InvalidBody` before anything is written. It checks no permission per write
  beforehand: the session's guard decides access.
- **A fixed sub-path wins over a class's `{id}` route** (#788): a consumer route added after
  `install_service` with a literal segment where a toolkit route of the same method has a
  parameter (`GET /{t}/books/workflow`) is moved ahead of the toolkit's routes at start-up.

### Changed
- Whether a caller holds the assignee relation is decided in one place,
  `access.domain.relations.relations_for` (#892).
- `ServiceKit.aggregates_with` is typed `AsyncGenerator[M, None]`: a caller that stops early
  closes it with `contextlib.aclosing`, which closes the read session at once (#888).
- `KitFiles` (`api/entrypoints/kit_files.py`) takes the kit's logger; new modules
  `kit_writes.py`, `file_routes.py`, `file_openapi.py`, `tenant_dump_routes.py`,
  `api/services/file_upload.py` and `api/services/multipart_upload.py`.
- **A full-body listing pages by cursor** (`typed-ts-client` DD-11): a page that is not the last
  carries `next_cursor`, and `cursor=<it>` answers the next page with `total` and `offset`, in JSON
  or JSON-LD, as a summary listing does. `cursor` without `fields` no longer answers 400; a summary
  listing's cursor given to a full-body listing, or the reverse, does. `SparqlCatalogue.page` reads
  the body projection as a keyset page (`next_after`), its graphs by a second SELECT.
  A full listing sorted descending now orders ties by ascending IRI, as the summary listing does.

### Removed
- **`ServiceKit.rules`** (getter and setter, #894). It handed out the role table, which decides
  with the user's roles only, so a call on it skipped the ceiling of the agent acting for the user.
  What a consumer loses, and what replaces it:
  - `kit.rules.roles(caller, access, iri)` → `kit.policy.roles(caller, access, iri)` (same
    arguments, same answer).
  - `kit.rules.require(caller, access, iri, action)` → `kit.policy.decide(caller, access, iri,
    action)`, which also applies the agent's ceiling; for a verb whose right comes from its own
    role table (a workflow move, taking work), `kit.policy.decide_verb(...)`.
  - `kit.rules.defines(role)` → `kit.policy.defines(role)`.
  - `kit.rules = rules` → `kit.policy = kit.policy.with_rules(rules)`.
  - Wiring that needs the table itself reads `kit.policy.rules`, documented as deciding without the
    ceiling.

### Fixed
- `tenant_dump` restore opens the archive for reading whatever mode its stream reports: a restore
  from a `SpooledTemporaryFile` failed.
- **A keyset walk no longer ends early on a root held by two aggregate graphs of the listed type**
  (`typed-ts-client` A-1): the page counted (root, graph) rows, not roots, so such a root made a
  short page that carried no `next_cursor`, with no error and `total` still right. It hit summary
  listings since their cursor came, and full-body listings once they page by cursor. A summary item
  now reads its types and summary predicates from every visible aggregate graph of its root.

## [0.37.0] - 2026-12-07

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.37.0).

### Added
- **Protected slots** (`fine-grained-access`, stage 1). The policy file declares `slots:`
  (`SlotRule`: a class, a slot, and the roles that may read and modify it), resolved per class and
  its descendants at kit start; an unknown class or slot, an identifier, a unique-key slot, an
  `ifabsent` slot or conflicting roles are refused. A caller who may not read a slot does not see
  it: in an aggregate read, a listing item, referrer rows, lookup values and texts, a collection
  rule and a members page; a filter, `via` or sort on a hidden slot is refused. A policy that
  declares slots but is never resolved refuses its first slot question (fail closed). A policy
  without `slots:` behaves as before. `Session.get_graph` is now the caller's view;
  `Session.stored_graph` is the toolkit's internal read.
- `persistence.services.store.result_rows`: the rows of a `SELECT` answer, the one row filter of
  the services outside the session's parts.

### Changed
- `write_request.HOLDS_TOKEN` and `Ledger.holds` are removed; `at_version` builds the same pattern.
- `Ledger.removed` is a read-only property (the roots of `removed_graphs()`), and the ledger keeps
  a write, the end of the block and the cascade's guards through `collect_write`, `end` and
  `extend_guards`; no other module of the session's parts writes a ledger field by name; the write
  guards share its read cache by design.
- `find_filters.items`, `filter_of` and `text_of` are now private (`_items`, `_filter_of`,
  `_text_of`); `filters` stays public.
- **The mapper and the listings are split by concern** (#862). `Mapper`, `UnitOfWork`,
  `Listings` and every root name are unchanged. No shim is left at the old paths for these deep
  names (all under `rdf_persistence.persistence.services`):
  - `mapper.UnitOfWork` (every member, `_stored_version_if_equal` included) → `unit_of_work`
  - `listing.PAGE`, `MAX_OFFSET`, `CONTAINS`, `DESCENDING`, `PATH`, `MAX_HOPS`, `list_request`,
    `page_request`, `sort_keys` → `list_request`
  - `listing.MATCHING`, `COUNT`, `PAGE_BY_IRI`, `PAGE_BY_SLOT`, `plan_targets`, `plan_terms`,
    `listing_query`, `total_of`, `items_of` → `listing_query`
  - `mapper.GeneratedModels`, `generated_models`, `generated_models_of`, `new_part`, and
    `listing.typed_value`, `condition_pairs`, `condition_patterns` stay where they were.
- **The router and its OpenAPI are split by route family** (`split-the-api-kit`, stage 3).
  `install_service`, `install_openapi` and `limited_body` keep their paths; the served OpenAPI
  document is unchanged but for a description on the move and transaction operations, which had
  none: "The route admits a caller who may read; each change is then checked as its own route
  would check it."
  No shim is left at the old paths for these deep names (all under
  `rdf_persistence.api.entrypoints`):
  - `router.build_router`, `add_context_route`, `JsonLdResponse`, `CONTEXT_ROUTE` →
    `route_assembly`
  - `router.collection_items`, `member_query`, `referrer_query`, `cascade_of`, `CASCADE`,
    `CASCADE_MEMBERS`, `WITH`, `WITH_LABEL`, `REFERRERS_REFUSAL` → `reach_queries`
  - `router.DocumentApi` → `document_api`; `COLLECTIONS_REFUSAL` → `reach_api` (`ReachApi`);
    `add_workflow_routes`, `TRANSITIONS_REFUSAL` → `workflow_routes` (`WorkflowApi`);
    `add_aggregate_routes`, `add_collections_route` → `aggregate_routes`
  - `router.TenantApi`, `add_tenant_routes` → `tenant_routes`; `add_transactions_route`,
    `TRANSACTIONS_ROUTE` → `transaction_routes` (`TransactionApi`)
  - `openapi.RouteDocs`, `route_options`, `EXPECTED_VERSION` → `route_docs`;
    `openapi.TenantOpenApi` → `tenant_openapi`; `openapi.AggregateOpenApi` → `aggregate_openapi`;
    `openapi.component_roots`, `FASTAPI_COMPONENTS` → `openapi_components`;
    `openapi.BEARER_AUTH`, `DEEP`, `CASCADE`, `MEMBERS`, `TOOLKIT_BODIES`, `PREFIX_BODIES`,
    `DEFAULT`, `CURIE_NOTE`, `PATH_FILTER_DESCRIPTION` → `route_doc_constants`

  The private OpenAPI helpers are public in their new modules, without the underscore:
  `route_docs.ref`, `media`, `problem`, `success`, `body`, `page_of`, `member_page_of`,
  `parameter`, `header`, `query`, `with_caller_headers`, `server_sent_event`, `document_media`,
  `PAGING`; `route_doc_constants.AUTHENTICATED`, `IN_A_TENANT`, `READS`, `WRITES`, `BODY`,
  `CASCADE_NOTE`, `OPERATION_PARTS`; `filter_openapi.filter_parameter`, `contains_parameter`
  (were `_filter`, `_contains`); `openapi_components.listed_refusals` (was `_listed`),
  `refusal_components`, `inline_property_refs`, `without_item_schemas`, `accepting_refusals`.

### Fixed
- A create or replace whose reference slot names an aggregate of another tenant, or no aggregate,
  is refused as 422 `invalid-body` naming the slot; nothing is stored (#884). A reference to an
  application aggregate is not checked. An aggregate that already stores such a reference must
  drop it at its next replace.
- A JSON-LD create or replace (and a transaction) whose node is typed as a class but carries a slot
  of one of its `is_a` descendants, at the root or in an owned part, is refused as `InvalidBody`
  (`a Magazine has no field 'theme'`); it was stored and lost on read (#785).
- A body that gives a `toolkit_filled` slot a value (`invalidations`, `generations`,
  `started_at_time`, `ended_at_time`, `was_associated_with`, ...) is refused with 422 on a create
  or replace, JSON or JSON-LD, as a command's value already was (#741). A root that is an
  `Activity` stored them as sent; a client that sent `started_at_time` to such a root now omits it.
- `SparqlProtocolStore.__new__` returns `Self`, so a type checker types `FusekiStore(...)` as
  `FusekiStore`, not as the base class (#737).
- The serializer warning of a part union ("Expected 7 fields but got 6", #786, #898) came from the
  test helper `body_of`, which dumps parts built without their required `id`; valid `Note` and
  `MarginNote` parts dump without a warning. `body_of` drops that one warning, and `pytest.ini` now
  turns any `UserWarning` from `rdf_persistence.core.domain.base` into an error.
- `rp-generate` warns when a schema with aggregate roots does not import
  `rdf_persistence/model/rp_provenance`: every write records an activity, and without the module
  the relay cannot decode it, so no event is published; `generation.adoc` says the import is
  required (#781).
- `rp-uml2linkml` refuses, at conversion, an «own graph» part whose pointer to its whole has a
  toolkit slot's IRI (for example `prov:used`), and names the slot; it passed conversion and failed
  late in `rp-generate` (#910).

## [0.36.0] - 2026-12-06

### Added
- **Search by words on the Catalogue** (`search`, stage 1, D-1 to D-5, D-7). The slot annotation
  `rp_search`: a class's search slots are its lookup slots plus the slots it marks, and generation
  refuses a mark on the identifier, an owned part, an unlisted or a non-string slot.
  `Catalogue.search(SearchPlan) -> SearchHits` answers the roots whose search slots hold every word,
  ignoring case, optionally in one language, those whose labels hold every word first, with no
  total and no hidden count; `SparqlCatalogue` answers it with one query and `GuardedCatalogue`
  adds the caller's hidden graphs before paging. The service `Searches`
  (`api/services/search.py`) checks the request (at most 8 words, a window of 1,000) and labels
  the hits as lookup does. `testkit.search_conformance` runs the scenarios against any Catalogue.
  The kit call and the REST route come in stage 2. Nothing changes for a model that marks no slot
  `rp_search`.
- **A typed TypeScript client** (`typed-ts-client`, stage 1, D-2 to D-4). `rp-generate` writes
  `rp_client.ts` beside the TypeScript of the entry that sets `typescript-client = true` (the entry
  with `toolkit-typescript` when several write TypeScript; refused elsewhere or without
  `typescript`). It wraps openapi-fetch 0.17 (`createRpClient`, with the bearer token) and adds
  `orThrow` and `ApiError` (the problem document), `versionOf`, `memberIdOf`, `pages` (cursor
  listings, typed items), `upload` and `bytesBody`. New command `rp-openapi <module>:<app>
  [--out <file>]` writes an application's OpenAPI document without serving it, for
  `openapi-typescript`. Nothing changes for an entry without the key. The how-to "Call the
  service from TypeScript" and the reference "The generated TypeScript" describe it.

### Changed
- **Listing pages build on `PagePosition`** (`typed-ts-client`, DD-8). A new abstract class
  `PagePosition` (`total`, `limit`, `offset`, `next_cursor`) is the parent of `Page`, whose Python
  fields are unchanged. In the OpenAPI document a listing page is `allOf: [PagePosition]` plus its
  own `items`, no longer `allOf: [Page]`, so generated clients type a listing's items.
- **The OpenAPI components follow the LinkML types more closely** (`typed-ts-client`, DD-9). `Any`
  is any JSON value (an unconstrained schema, `unknown` in TypeScript); a bookkeeping slot that a
  class requires is documented (`PrefixEntry.version`, which the prefix routes already send); an
  abstract class's component no longer refuses additional properties. In the generated
  TypeScript a slot fixed to one string is typed as that literal
  (`BookCollection.member_class: "Book"`).
- `Transaction` takes the session's scope, rules, reads, loaded graphs and logger instead of
  reading them from the session; construct it through `Session.transaction()`.
- **`Documents` holds only its face** (`split-the-api-kit`, stage 1): it stays in
  `rdf_persistence.api.services.documents` with every public member and signature; its bodies
  moved to parts beside it (`document_scope`, `document_classes`, `plain_bodies`,
  `double_values`, `part_settling`, `document_render`, `body_parsing`). No shim is left at the old
  path for these deep names (all under `rdf_persistence.api.services`):
  - `documents.<name>` → `document_scope.<name>` for `NATIVE`, `NOT_INLINE`, `ONE_GRAPH`,
    `TYPE_KEYS`, `PLAIN_ID`, `VALUE_KEY`, `GRAPH_KEY`, `LANGUAGE_KEY`, `XML_FORBIDDEN`
  - `documents.dataset_of` (a re-import) → `rdf_persistence.persistence.services.jsonld.dataset_of`

  The parts read one frozen scope built in `Documents.__init__` and call each other directly:
  rebinding `documents.context` or `documents.shapes`, or overriding a public method such as
  `frame` or `stored_class` on an instance or a subclass, no longer changes parsing, rendering or
  validation. Wire a different folder instead.
- **`ServiceKit` holds only its face** (`split-the-api-kit`, stage 2): it stays in
  `rdf_persistence.api.entrypoints.kit` with every public member, signature and instance
  attribute; its bodies moved to parts beside it (`kit_wiring`, `kit_arguments`, `kit_events`,
  `kit_access`, `kit_tenants`, `kit_files`, `kit_lookup`, `kit_collaboration`). The parts read the
  kit's public attributes and call its public methods at call time, so setting `kit.view` or
  `kit.release_assignees` on an instance, or overriding a public method in a subclass, still
  reaches them. No shim is left at the old path for this deep name (under
  `rdf_persistence.api.entrypoints`):
  - `kit.toolkit_store` → `kit_arguments.toolkit_store`

  The private `ServiceKit._publish`, `_incoming` and `_hand_over` are gone
  (`KitEvents.publish`, `incoming`, `hand_over`). A test that patches
  `rdf_persistence.api.entrypoints.kit.tenant_dump` patches `kit_tenants.tenant_dump` instead.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.36.0).

## [0.35.0] - 2026-12-06

### ⚠ BREAKING
- **Access is checked inside a caller's session** (`enforcement-in-the-core`, stage 2, D-4 to
  D-6). The kit, the routes and the message bus open a caller's session with a `guard`: every
  read naming an aggregate, every listing and every commit is checked below every surface, not
  only at the route. REST answers are unchanged. Below REST:
  - `Session.find`, listings and lookups through a caller's session leave out what a Prohibition
    of `read` hides, before paging;
  - a listing or a lookup by text through a caller's session is refused with `Forbidden` when the
    caller may not read the tenant; a listing that names its IRIs keeps those the caller may read
    (DD-36);
  - a message-bus command handler acting for a caller cannot write what the caller may not
    (`Work.session`, `Work.unit_of_work` are the caller's checked session); observers keep today's
    reach;
  - a removal's cascaded parts and dependent records follow the whole's `delete`, but an explicit
    Prohibition of `delete` on one refuses the removal (DD-31).
  A session opened without a guard (`ServiceKit.session`, `Tenancy.tenant_session` without
  `guard`) is system reach, as before, and its span says `rp.access.reach=system`.
- **The aggregate services take `guard`, not `may_read`** (stage 2, D-6). In
  `rdf_persistence.api.services.aggregates.Aggregates`, `create`, `replace`, `remove`,
  `write_all` and `read`, and `remove_with_files` (`api/services/file_removal.py`, and
  `ServiceKit.remove_with_files`), replace `may_read: Callable[[str], bool] | None` with
  a required `guard: ScopeGuard` (`ServiceKit.remove_with_files` keeps `guard=None`, system reach).
  Migration: pass `guard=kit.guard(caller, access)` where you passed
  `may_read=kit.readable_by(caller, access)`.
- **`AccessPolicy` takes its rules** (stage 2, DD-21). `AccessPolicy(document, iris)` is now
  `AccessPolicy.from_document(document, iris)`; `AccessPolicy(rules, ceilings)` takes an
  `AccessRules`. `relations` arguments are `frozenset[RelationCondition]`;
  `rdf_persistence.access.services.access.ASSIGNEE` is removed (use `RelationCondition.ASSIGNEE`).
- **The hand-written roles and workflow files are no longer read** (`consumer-upgrade-fixes`,
  #869, D-3; deprecated in 0.33.0 by `generator-boundary`). A root schema without `rp_policy` or
  `rp_workflows` no longer has the `*.roles.yaml` or workflow files beside it read instead: no
  roles or workflow files are written and the reference shows none, with no warning. The files
  are left to the service; with the annotation present, a file of the same kind still fails the
  run, as in 0.34.0. Migration: move the content into the root schema's `rp_policy` and
  `rp_workflows`, then delete the files.

### Added
- **A caller's checked session** (stage 2, D-5, D-6). `ServiceKit.guard(caller, access)`,
  `ServiceKit.checked_session(caller, access)` and `ServiceKit.caller_session(caller, tenant_id,
  action)`; `CallerGuard` (`access/services/guard.py`), the `ScopeGuard` port
  (`persistence/services/scope_guard.py`) with `CommitChange` and `ChangeKind`; the keyword
  `guard` on `open_session`, `Tenancy.tenant_session`, `application_session`, `rename` and
  `open_schema_session`; `Session.guard` and `Session.assignees`; the span `rp.session` with
  `rp.access.reach`, and `rp.access.trusted` (`rp.access.verb`) for the toolkit's own writes.

### Fixed
- **A token's `act.sub` is validated as `sub` is** (stage 2, DD-21): a padded or malformed agent
  subject is an invalid token (401), through the generated `ActorClaim`.
- **SHACL shapes are copied off the event loop again** (stage 2, DD-21): `require_conforms` copies
  them in its worker thread.
- **A wrapper root can carry the converted root's roles and workflows** (`consumer-upgrade-fixes`,
  #871, D-1). `rp-generate` reads `rp_policy` and `rp_workflows` from the root schema or, when the
  root does not carry one, from the one module in the root schema's folder that does. A root that
  imports the converted root (to add imports the converter cannot write) is no longer refused.
  Two schemas carrying one annotation are still refused, naming both.
- **`Iris` satisfies `PrincipalIris` under strict mypy** (`consumer-upgrade-fixes`, #872, D-2).
  `PrincipalPolicy.principal_template` is typed `str | None`, as `IriPolicy`'s is: an unset
  template is still the default, which the effective policy fills. `PrincipalIris` is exported
  from `rdf_persistence`.

### Removed
- **The `schema_structure` shim for `iri_types` and `aggregate_keys`** (`consumer-upgrade-fixes`,
  #869, D-4; deprecated in 0.33.0). `rdf_persistence.schema.services.schema_structure.iri_types`
  and `.aggregate_keys` raise `AttributeError`. Migration: `from rdf_persistence import iri_types,
  aggregate_keys`.

### Changed
- **BREAKING: `ServiceKit.require_principal` takes `agent=` as a required keyword** (`enforcement-in-the-core`,
  stage 3, RISK-10): pass the request's agent (`caller_of(request).agent`) or `None`. A job that forgot
  the argument used to run with the user's full rights.
- **Deep paths moved in collaboration** (stage 2, DD-30): `rdf_persistence.collaboration.services.
  discussion.mint_iri` → `rdf_persistence.collaboration.services.toolkit_writes.mint_iri`;
  `rdf_persistence.collaboration.services.reference_collections.<name>` →
  `rdf_persistence.collaboration.services.collection_rules.<name>` for `rule_filters`,
  `rule_plan`.
- **`make check-map` checks scenarios too**: it warns about ADDED scenarios of open changes that no
  test marks; `make check-map CHANGE=<id>` fails on them (#867).
- **`testkit/fakes.py` holds only the face** (`split-the-themes`, stage 1): `FAKE_DATABASE`,
  `FAKE_TENANT`, `FAKE_PRINCIPAL` and `fake_session` stay; every name imported from
  `rdf_persistence.testkit` is unchanged. Migration: import the fakes from `rdf_persistence.testkit`;
  these deep paths moved:
  - `rdf_persistence.testkit.fakes.FakeStore` → `rdf_persistence.testkit.fake_store.FakeStore`
  - `rdf_persistence.testkit.fakes.<name>` → `rdf_persistence.testkit.fake_ports.<name>` for `FakeFileStore`, `FakeIdentity`
  - `rdf_persistence.testkit.fakes.FakeAggregateReader` → `rdf_persistence.testkit.fake_reader.FakeAggregateReader`
  - `rdf_persistence.testkit.fakes.<name>` → `rdf_persistence.testkit.fake_event_bus.<name>` for `InMemoryBroker`, `InMemoryEventBus`, `Message`
- **The three test-control tools hold only their face** (`split-the-themes`, stage 1):
  `run_queue`, `selection_data` and `changed_tests` in `rdf_persistence_test_control` keep their
  `__all__` unchanged, and every name in it stays importable from the tool. Migration: import the
  names in each tool's `__all__` from the tool; import any other moved name from its new module.
  The deprecated shims `rdf_persistence.testkit.{run_queue,selection_data,changed_tests}`
  re-export only `__all__`. These deep paths moved (all under `rdf_persistence_test_control`):
  - `run_queue.<name>` → `queue_rule.<name>` for `Demand`, `admit`, `mem_available_mb`, `RESERVED_SLOTS`, `ELASTIC_FLOOR`
  - `run_queue.<name>` → `queue_slots.<name>` for `RETRY_SECONDS`, `RECORD_BYTES`, `RESERVE_KEY`, `LABEL_WORDS`
  - `selection_data.<name>` → `selection_files.<name>` for `DATA`, `SEED`, `LOCK`, `SIDE_FILES`, `RED_SEED_MESSAGE`, `DAMAGED_MESSAGE`, `PACKAGES_MESSAGE`
  - `selection_data.<name>` → `seed_cache.<name>` for `ENTRY_SUFFIX`, `DIGEST_LENGTH`, `KEPT_ENTRIES`, `TEMPORARY_MAX_AGE`
  - `changed_tests.<name>` → `changed_selection.<name>` for `NO_DATA_HINT`, `DIST`, `TESTMON`
  - `changed_tests.SHA_FORM` → `changed_git.SHA_FORM`

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.35.0).

## [0.34.0] - 2026-12-05

### Added
- **`rp-uml2linkml --compare FOLDER`, a drift check for CI** (`generator-boundary`, stage 3, D-9,
  DEC-8). It converts, writes nothing and prints `missing`, `changed` or `extra` with the path of
  each schema file of the folder that differs from the conversion; exit 1 when there is a line.
  How to use it: the how-to "Generate the model from UML", section "Check for drift in CI".
- **Form hints on the generated shapes** (stage 3, D-10, DEC-9). A slot with `slot_group` gets
  `sh:group` and a `sh:PropertyGroup`; a derived or toolkit-filled slot gets `shui:readOnly true`;
  `rp_editor` and `rp_viewer` give `shui:editor` and `shui:viewer`, from the SHACL 1.2 UI terms.
  The new hard rule `form_hints` refuses an editor or viewer name the table does not define, and a
  slot group name that is not a URL segment. The table and the group form are on the reference
  page "The form hints of the shapes".

### Changed
- **Every generated `shapes.ttl` gains `shui:readOnly true`** on its derived and toolkit-filled
  properties (`generator-boundary`, stage 3, D-10). The hint is non-validating, so no graph
  validates differently. Regenerate.
- **`persistence/services/session.py` holds only the face** (`split-the-session`, stage 4):
  `Session` and `open_session`, and every root name, are unchanged. These deep paths moved:
  - `rdf_persistence.persistence.services.session.Transaction` → `rdf_persistence.persistence.services.transaction.Transaction`
  - `rdf_persistence.persistence.services.session.<name>` → `rdf_persistence.persistence.services.write_request.<name>` for `START`, `RELEASE`, `REPLACE`, `REMOVE`, `CONFIRM`, `ID_TAKEN`, `READ_VERSIONS` (moved in stage 1, not listed then)
  - `rdf_persistence.persistence.services.session.<name>` → `rdf_persistence.persistence.services.stored_triples.<name>` for `commit_marker_triples`, `marker_triples` (moved in stage 1, not listed then)
  - `rdf_persistence.persistence.services.session.Node` → `rdf_persistence.persistence.services.guard_port.Node` (moved in stage 2, not listed then)
  - `rdf_persistence.persistence.services.session.<name>` → `rdf_persistence.persistence.services.aggregate_reads.<name>` for `READ_STORED`, `READ_ROOT_VALUES`, `READ_ROOT_TEXTS`, `READ_NAMED_KEYS`, `READ_GRAPHS_WITH`, `MATCHES` (moved in stage 3, not listed then)
  - `rdf_persistence.persistence.services.session.<name>` → `rdf_persistence.persistence.services.outbox.<name>` for `READ_ACTIVITIES`, `READ_PENDING`, `READ_RELAYED`, `READ_RELAYED_AT`, `MARK_ACTIVITY` (moved in stage 3, not listed then)
  - `rdf_persistence.persistence.services.session.<name>` → `rdf_persistence.persistence.services.loaded_graphs.<name>` for `MARK_LOAD`, `OWNED_ELSEWHERE`, `READ_LOADED` (moved in stage 3, not listed then)

### Deprecated
- **The hand-written roles and workflow files beside the schema are read until 0.35.0**, not
  0.34.0 as 0.33.0 announced (`generator-boundary`): the removal of that path, and of the
  `schema_structure` shim, did not land in this release. Move their content into the
  annotations before 0.35.0.

### Fixed
- **Security: creating a tenant is bounded by the agent's ceiling** (`enforcement-in-the-core`,
  DD-20). Since 0.33.0, `POST /{tenant_segment}` and `ServiceKit.require_tenant_creator` checked
  only the user's global roles: a token whose `act` claim named an agent the policy file does not
  list, or one whose ceiling lacks `modify`, could create a tenant. Such a token is now refused
  (403). The check is `AccessPolicy.decide_tenant_creation`. Users without an agent are unchanged.

### Removed
- **`make refresh-map` and the re-keying of hand rows are gone** (`scenario-map-from-markers`,
  stage 2, D-6). The scenario map is generated from `spec` markers only: a hand row is no longer
  kept, `--moved` and `--base` are removed, and `make check-map` lists a hand row under *Not
  generated*. Use `make scenario-map`. Contributors only; nothing in the wheel changes.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.34.0).

## [0.33.0] - 2026-12-05

### ⚠ BREAKING
- **Every access decision goes through `AccessPolicy`** (`enforcement-in-the-core`, stage 1, D-1,
  DEC-1, DEC-7). A token whose `act` claim names a service agent the policy file does not list is
  refused (403); before, the agent was ignored and had the user's full rights. A listed agent is
  allowed at most what both its user and its ceiling allow, on every route, workflow move and
  change of assignees.
- **The collaboration services take the policy** (stage 1, D-1). `Collaboration`, `Transitions`,
  `Assignments`, `Discussion`, `PrefixRegistry`, `ReferenceCollections`, `Lookups` and
  `Tenancy.visible_tenants` take `policy: AccessPolicy` where they took `rules: AccessRules`.
  Migration: `rules=rules` becomes `policy=AccessPolicy.from_rules(rules)`, or pass `kit.policy`.
  `AccessRules.readable_slots` is removed; call `AccessPolicy.readable_slots` (DD-11).
- **`rp-uml2linkml` no longer writes a roles file or workflow files** (`generator-boundary`,
  stage 2, D-8). A project that passes `<root>.roles.yaml` or `workflows/*.workflow.yaml` from the
  converter's `--out` to `install_service` must pass the files `rp-generate` writes into the Python
  folder instead (`library/domain/generated/library.roles.yaml`, `.../workflows/<name>.workflow.yaml`),
  and delete the old ones: the converter reports each as `stale-file` and never deletes it.

### Added
- **The access policy** (`enforcement-in-the-core`, stage 1, D-1, D-9). `AccessPolicy` decides
  for a user and the agent acting for it; `Visibility` says what a listing may show. A role with
  `relation: assignee` counts only for the aggregate's assignees and never for reading.
  `ServiceKit.policy` holds the policy (`kit.rules` returns its role table), `ServiceKit.caller_of`
  rebuilds a caller with its agent, and `install_service(rules=...)` takes a path to a policy file
  with `agents`, an `AccessRules` or an `AccessPolicy`.
- **Roles and workflows are written in the root schema** (`generator-boundary`, stage 2, DEC-4 to
  DEC-7). The annotations `rp_policy` (the policy document: `roles`, optional `agents`) and
  `rp_workflows` are checked by the hard rule `behaviour`. A new `policy` step, after `context`,
  writes `<root name>.roles.yaml` and `workflows/<workflow_name>.workflow.yaml` into the Python
  folder, loads them back with the service's loaders, and records them as manifest outputs
  (`--check` names one edited by hand). Pass those paths to `install_service(rules=...,
  workflows=...)`. A target with an annotation regenerates its manifest once. See
  `howto/generate.adoc#behaviour`.

### Changed
- **`rp-uml2linkml` writes the roles and workflows into the root schema** (`generator-boundary`,
  stage 2, D-8). The annotations `rp_policy` and `rp_workflows` replace `<root>.roles.yaml` and
  `workflows/*.workflow.yaml`, which the converter no longer writes. It reports every such file
  under `--out` as `stale-file` ("written by an earlier conversion; the schema's annotations
  replace it: delete it"), unless an `rp-manifest.json` in `--out` records it; it never deletes.
  Delete them, run `rp-generate`, and pass the generated files to `install_service`.
- **The workflow tables, the roles section and the diagrams come from the annotations**
  (`generator-boundary`, stage 2). The docs step reads `rp_policy` and `rp_workflows`; the
  diagrams step writes a state diagram `workflows/<workflow_name>.mmd` per workflow.
- **`persistence/services/session.py` is split further** (`split-the-session`, stage 3); `Session`
  and `open_session` and every root name are unchanged; these deep paths moved:
  - `rdf_persistence.persistence.services.session.<name>` → `rdf_persistence.persistence.services.aggregate_reads.<name>` for `Stored`, `READ_GRAPH`, `READ_HEADS`

### Deprecated
- **Hand-written roles and workflow files** (`generator-boundary`, stage 2, DEC-6). A root schema
  without `rp_policy` or `rp_workflows`, with a `*.roles.yaml` or `*.workflow.yaml` beside it, is
  still read, and `rp-generate` prints one `rp-generate: deprecated: ...` warning per kind. They
  are read until 0.34.0. Move the content into the annotations; with both, the run fails naming
  both.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.33.0).

## [0.32.0] - 2026-12-05

### ⚠ BREAKING
- **The test-control tools ship as their own distribution** (`robustness-at-run-time`, stage 3,
  DEC-9). `run_queue`, `selection_data`, `changed_tests` and `wide_run` moved to
  `rdf-persistence-test-control` (package `rdf_persistence_test_control`), released with the
  library at the same version; public names are unchanged. A project that runs them installs
  `rdf-persistence-test-control` with the upgrade. The old `rdf_persistence.testkit.<module>` paths
  still work for one release and warn with a `FutureWarning`; without the new distribution they
  raise `ModuleNotFoundError` naming the install line.
- **`Tenancy.restore` takes its blobs as an async iterable** (`robustness-at-run-time`, D-3). A
  list raises `TypeError`. The documented call, `restore_tenant`, is unchanged.
- **Schema readers moved out of `schema_structure`** (`generator-boundary`, stage 1, DEC-3). Only a
  deep import changes; top-level names (`from rdf_persistence import …`) are the same objects. No
  alias is kept, but for the two names under Deprecated.
  - The 22 names only the generator uses move to `rdf_persistence_generation.schema_reading`:
    `ABSENT` (the presence value), `ANY_OF`, `EXACTLY_ONE_OF`, `PRESENT`, `UNDER_WORKFLOW`,
    `Alternative`, `UnsupportedRuleError`, `generated_schemas`, `inherits_from_metamodel`,
    `is_dotted_name`, `is_generated_with`, `is_switched_on`, `keyed_slots`, `owned_class_names`,
    `pointer_of`, `presence_alternatives`, `python_package_of` and the private helpers they use.
    Migration: `from rdf_persistence.schema.services.schema_structure import presence_alternatives`
    becomes `from rdf_persistence_generation.schema_reading import presence_alternatives`.
  - The 16 names only the library uses move to `rdf_persistence.schema.services.served_structure`:
    `DESCRIPTION`, `TENANT_ACCESS`, `aggregate_keys`, `holds_iri_value`, `internal_predicates`,
    `iri_types`, `lookup_slots`, `rdf_term`, `refuse_internal`, `refusing_classes`,
    `root_class_iris`, `root_paths`, `summary_slots`, `tenant_access_class`, `tenant_root_class`,
    `whole_class_iris`. Migration: `from rdf_persistence.schema.services.schema_structure import
    summary_slots` becomes `from rdf_persistence.schema.services.served_structure import
    summary_slots`; for `iri_types` and `aggregate_keys` use `from rdf_persistence import …`.
  - `listable_slots`, `family_kinds` and `family_listable_slots`, and the listing's reserved
    parameters `LIMIT`, `OFFSET`, `SORT`, `ABSENT` and `RESERVED`, move from
    `rdf_persistence.persistence.services.listing` to
    `rdf_persistence.schema.services.schema_structure`; the values are unchanged. Migration:
    `from rdf_persistence.persistence.services.listing import family_listable_slots` becomes
    `from rdf_persistence.schema.services.schema_structure import family_listable_slots`.

### Added
- **One policy file for roles and service-agent ceilings** (`enforcement-in-the-core`, stage 1,
  D-2). `rp_access.yaml` gains `PolicyDocument`, `AgentCeiling`, `RelationCondition` and an
  optional `RoleDefinition.relation`; `access/services/policy_file.py` (`load_policy`) reads the
  file. The UML converter accepts a drawn role without `relation`.
- **The caller's agent** (`enforcement-in-the-core`, D-3): `VerifiedCaller` and `Authorised` carry
  an optional `agent`; `JwksTokenVerifier` takes it from the token's RFC 8693 `act` subject.
- **SHACL validation in the library** (`enforcement-in-the-core`, D-7): `require_conforms` in
  `rdf_persistence.schema.services.shacl`, and `Documents.validate` calls it. The module moved
  from `rdf_persistence.api.services.shacl`; a deep import of the old path changes.
- **A change cannot be archived without the pages it owes** (`docs-client-side`, stage 1, D-1 to
  D-3). `docs/pages-owed.toml` registers each page a change promises, with its gap, nav section and
  change; `make check-docs` fails a row whose change does not exist, an archived change whose page
  is missing, and a page listed outside its row's nav section. The rule is in
  `develop/agents.adoc#pages-owed`.
- **The reference tables are generated from the code** (`docs-generated-reference`, stage 1,
  D-1 to D-4). The metamodel's classes, slots and enums on the models page, both CLIs' options,
  the `[tool.rp-generate]` keys, the settings groups and the IRI policy fields are partials written
  by `make docs-reference` or `rp-generate`, stale-checked by `make check-docs` and
  `make check-generation`. The hand meanings they replaced moved into the LinkML descriptions and
  the parsers' `help=` texts.
- **A Python API page** (`reference/python-api.adoc`, D-6): one section per public name of
  `rdf_persistence` and `rdf_persistence.testkit`, grouped by theme, with its signature and its
  docstring. The hand-kept import map on `reference/index.adoc` is gone; the page is a landing.
- **`make check-docs` fails on a partial no page includes, and checks links through partials**
  (D-9): an anchor defined in an included partial resolves, and a broken link written in one is
  reported against the page.
- **The write-cost measurements** (`robustness-at-run-time`, DEC-4): `make test-perf` holds the
  SHACL share of a write and the waits on the SPARQL parser and pyld locks to their budgets; the
  figures are in the change's `evidence/measurements.md`.
- **A session can be given its catalogue** (`split-the-session`, DEC-8): `Session` and `open_session`
  take `catalogue`, last, default none (a `SparqlCatalogue` over the session's store, built once).
  `Catalogue` gains `construct`, so an implementation of the port must provide it; `Session.catalogue`
  is typed `Catalogue` (was `SparqlCatalogue`).
- **`iri_types` and `aggregate_keys` are exported from `rdf_persistence`** (`generator-boundary`,
  stage 1, DEC-3). The user docs now import them from there.
- **The generator imports the library only across `library_interface.py`** (`generator-boundary`,
  stage 1, DEC-1, DEC-2). It names the library modules the generator may import, and a unit test
  fails on any other import. Its reading interface, seven modules, is the library part of every
  manifest's `inputs`; five are new: `schema/services/vocabulary.py`, `core/services/artifacts.py`,
  `core/domain/sparql.py`, `iris/domain/layout.py` and `persistence/services/list_parameters.py`.
  `served_structure.py` is not an input, so an edit to a library-only rule no longer makes targets
  stale.

### Changed
- **`persistence/services/session.py` is split by concern** (`split-the-session`); `Session` and
  `open_session` and every root name are unchanged; these deep paths moved:
  - `rdf_persistence.persistence.services.session.<name>` → `rdf_persistence.persistence.services.write_request.<name>` for `changed_text`, `add_parts`, `replace_parts`, `remove_parts`, `request_text`
  - `rdf_persistence.persistence.services.session.<name>` → `rdf_persistence.persistence.services.stored_triples.<name>` for `without_bookkeeping`, `payload_triples`, `registry_triples`, `new_marker`
  - `rdf_persistence.persistence.services.session.<name>` → `rdf_persistence.persistence.services.guard_port.<name>` for `GuardContext`, `WriteGuard`
  - `rdf_persistence.persistence.services.session.<name>` → `rdf_persistence.persistence.services.session_scope.<name>` for `utc_now`, `Clock`, `OnCommit`
- **Your first `rp-generate --check` after upgrading reports every target stale** (`generator-boundary`,
  RISK-11). The five new inputs change each manifest. Run `rp-generate` once; no generated file
  other than `rp-manifest.json` changes.
- **The scenario map is generated from `spec` markers** (`scenario-map-from-markers`, stage 1,
  DEC-1, DEC-4). Each test carries `@pytest.mark.spec(...)`, or takes its module's `pytestmark`
  default or a feature module's `SPEC_SCENARIOS` entry; `make scenario-map` writes
  `tests/audit/scenario-map.csv` (`make refresh-map` is its alias until stage 2) and
  `make check-map` fails a map that was not regenerated. Never edit or merge the map by hand: on a
  conflict, take develop's file, mark the branch's new tests and run `make scenario-map` (D-8).
  Contributors only; nothing in the wheel changes.

### Deprecated
- **`rdf_persistence.schema.services.schema_structure.iri_types` and `.aggregate_keys`**
  (`generator-boundary`, DD-6). Importing them from `schema_structure` still works and warns with
  a `DeprecationWarning`; the path is removed in the next minor release. Use
  `from rdf_persistence import iri_types, aggregate_keys`.

### Fixed
- **Every HTTP client tries a connection again** (`robustness-at-run-time`, DEC-2, D-1).
  `max_attempts` now covers the Fuseki, JWKS and Zitadel clients' connection attempts too; a
  request that reached the server is never sent again. A store that drops packets answers 503
  after 15.5 s at the defaults, where it was 5 s. Requests through an environment proxy are not
  retried.
- **Dump and restore keep the service answering** (`robustness-at-run-time`, D-3). The archive is
  written and read, and the quads parsed, moved and serialised, in worker threads; a cancelled
  dump or restore closes the archive only after its thread step returns.
- **A streamed NDJSON line escapes U+2028 and U+2029** (`robustness-at-run-time`, D-2), so a reader
  that splits text on them no longer cuts a record in two.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.32.0).

## [0.31.0] - 2026-12-05

### ⚠ BREAKING
- **`JwksTokenVerifier` requires `iris`** (`module-size-and-layers`, DEC-11). The keyword no longer
  defaults; a call without it raises `TypeError` naming `iris`. Pass the service's IRI policy, or
  `iris=DEFAULT_IRIS` (`from rdf_persistence import DEFAULT_IRIS`) for the default one.
- **Three technical schemas are renamed** (`module-size-and-layers`, DEC-8, DEC-15). A consumer
  schema that imports one by its path changes the import; class URIs and the served OpenAPI
  document are unchanged:
  - `rdf_persistence/model/technical/core/rp_core_services` → `…/core/rp_core_adapters`
  - `rdf_persistence/model/technical/access/rp_access_services` → `…/access/rp_access_callers`
  - `rdf_persistence/model/technical/events/rp_events_services` → `…/events/rp_events_adapters`

### Changed
- **Adapters import no services any more** (`module-size-and-layers`, stage 3, DEC-1, DEC-6). The
  layers follow the owner's order, `entrypoints > services > adapters > domain`, with no waiting
  list in `.importlinter`. Top-level names (`from rdf_persistence import …`) are the same objects;
  a deep import changes its path:
  - `rdf_persistence.core.services.generated.rp_core_services` → `rdf_persistence.core.adapters.generated.rp_core_adapters` (`HttpSettings`, `LogContext`)
  - `rdf_persistence.access.services.generated.rp_access_services` → `rdf_persistence.access.adapters.generated.callers.rp_access_callers` (`VerifiedCaller`, `GrantSet`, `CallerAccess`, `AccountSummary`)
  - `rdf_persistence.access.services.generated.settings.rp_access_settings` → `rdf_persistence.access.adapters.generated.settings.rp_access_settings`
  - `rdf_persistence.events.services.generated.rp_events_services` → `rdf_persistence.events.adapters.generated.rp_events_adapters` (`EventEnvelope`)
  - `rdf_persistence.events.services.generated.settings.rp_events_settings` → `rdf_persistence.events.adapters.generated.settings.rp_events_settings`
  - `rdf_persistence.core.services.telemetry` → `rdf_persistence.core.adapters.telemetry`
  - `Receive`: `rdf_persistence.events.services.events` → `rdf_persistence.events.adapters.ports`
  - `EpochClock`: `rdf_persistence.access.services.tokens` → `rdf_persistence.access.adapters.ports`,
    beside the new `PrincipalIris` and `PrincipalPolicy`, the ports `JwksTokenVerifier` takes;
    `TokenVerifier.iris` returns a `PrincipalIris`

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.31.0).

## [0.30.0] - 2026-12-05

### Added
- **Every docs page states its kind and when it was checked** (`docs-first-hour`, stage 4, D-11,
  D-12). `make check-docs` fails a page without `:page-quadrant:` (tutorial, how-to, reference,
  explanation or archive) or, but for archive pages, without a `:page-checked:` date that is not in
  the future; `:page-revised:` is retired. Every product page was checked against the code and
  dated 2026-12-05, its wrong facts fixed (`evidence/page-check.md` of the change).
- **Decision records ADR-006 to ADR-018** (`docs-first-hour`, stage 4, D-13): the decisions of the
  2026-11-05 log still in force and the metamodel revision, each a record of its own; the log is
  an archive page whose "Now" column names where each row went.
- **A how-to for the LinkML-first loop** (`docs-first-hour`, stage 4, D-14):
  `howto/linkml-from-diagrams.adoc` edits the model, regenerates, reads the Mermaid diagrams and
  shows what `rp-generate --check` reports for a stale or hand-edited one.
- **Upgrade notes for every breaking release from 0.16.0 to 0.29.0** in
  `reference/upgrade-notes.adoc`, from this changelog's entries.

### Changed
- **The upgrade notes have a page of their own** (`docs-first-hour`, stage 3, D-10).
  `reference/upgrade-notes.adoc` holds the notes of 0.15.0, 0.5.0, 0.3.0 and 0.2.0, moved
  unchanged from the guides that carried them.
- **Look-up material has reference pages of its own** (`docs-first-hour`, stage 3, D-9). The
  schema rules, the `rp-generate` and `rp-uml2linkml` options and exit codes, the migration file,
  the settings, the access check's answers, the tenant archive, the spans and attributes, and the
  rules and checks moved unchanged out of the guides and architecture pages into `reference/`.
  `id_source`, the catalogue's time targets and the escaping of filter values are now documented.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.30.0).

## [0.29.0] - 2026-12-04

### ⚠ BREAKING
- **Tenant creation is closed until the consumer names who may** (`safe-defaults-and-green-nightly`,
  DEC-1 to DEC-3). `POST /{tenant_segment}` answers 403 unless the caller's token carries a global
  role listed in the new service setting `tenant_creator_roles` (`["*"]` lets any verified caller
  create). The default is empty: after upgrading, set it in code or as
  `RP_TENANT_CREATOR_ROLES='["founder"]'`, or every creation is refused. A route of yours that
  restores or creates a tenant calls `kit.require_tenant_creator(caller)` first.

### Added
- **`open_schema_session`, `schema_invariants` and `SessionInvariants`** (`safe-defaults-and-green-nightly`,
  DEC-4, DEC-5). A session opened from the schema enforces its unique keys, the refusal of referenced
  removals, the dependent records and the links of dependence; each is switched off only by name
  (`without=`), and an unknown name is refused. Write guards stay the caller's (`guards=`). The
  service kit wires `Tenancy` from the same bundle; `open_session` and `Tenancy` are unchanged.
- **A generator workflow on pull requests** (`safe-defaults-and-green-nightly`, DEC-7, DEC-8): a PR
  into `develop` that touches the generator's inputs runs `make test-generator-ci` in 3 shards and
  `make coverage-combine-generator` (80 % of `rdf_persistence_generation`); it is not a required
  check.
- **`most_specific` has a strict mode** that the aggregate validators use, so one function serves
  every caller of the most-specific-class rule (#694).
- **A first tutorial that ends at an API over HTTP** (`docs-first-hour`, stage 1, D-1, DEC-3).
  *Your first API* (`tutorials/first-api.adoc`) installs the current release, generates a one-class
  model, serves it over the testkit's fakes and creates and reads a book with `curl`. Its code is the
  tested example `examples/first-api/`, which names the toolkit by git tag; `make check-docs` fails
  when that tag is not the release in `VERSION` (D-3), and the release PR moves it.
- **`make check-example-release`** runs the first-api example against the release it pins; the
  nightly workflow runs it as the job `example-release` (D-4). `make check-example` now runs both
  examples against the working tree, and `check_example.py` takes `--against=tree|release` (D-2).

### Changed
- **A long test may carry its own timeout** (`safe-defaults-and-green-nightly`, DEC-9, D-12, D-15,
  D-16): a test marked `slow` may set `pytest.mark.timeout` up to 600 s from its measured time,
  which `tests/unit/tooling/test_timeouts.py` enforces; the long generator tests carry 600 s. The
  nightly generator job stops after 45 minutes and runs the slow tests.
- **A subclass served at a path of its own is refused through its parent's route**, and the
  parent's create body no longer offers it (#693).
- **The UML converter refuses one role drawn to two classes**, naming it and asking for one
  association to an abstract parent of both (#670).
- **The documentation is ordered by kind** (`docs-first-hour`, stage 2, D-6 to D-8, DEC-1, DEC-2).
  The start page has three doors (build an app, work on an application team, change the toolkit);
  the navigation runs Start here, How-to, Reference, Explanation, Contribute, and the state-of-the-art
  study sits under Archive. The user manual's pages moved to `howto/`, `requirements/capabilities` and
  `architecture/models` to `reference/`, and the manual's step list is now *Build an application* on
  the how-to index. Every old URL redirects to the new page (DEC-9).

### Removed
- **The *Getting started* tutorial** (`tutorials/getting-started.adoc`), replaced by *Your first
  API*; its old URL redirects there (DEC-9).

### Fixed
- **`opentelemetry-api` is capped below 1.46** (`safe-defaults-and-green-nightly` D-14): 1.46.0 made
  `get_logger`'s arguments keyword-only and FastAPI 0.162.0 still passes them by position, so every
  request of an unlocked install failed (fastapi/fastapi discussion #16870).
- **A referrer stored as a class and its subclass is listed once**, and the listing's total counts
  it once (#691).

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.29.0).

## [0.28.0] - 2026-12-04

### ⚠ BREAKING
- **A slot over a class family becomes a union** (`class-hierarchy-parts`, #764, RISK-1, D-1). A
  slot that holds a class inline, and whose range has concrete descendants, is typed as the union
  of the concrete family on the consumer's next `make generate`, in Python, TypeScript and the
  OpenAPI components. A slot over a range with no concrete descendant is unchanged, and references
  stay IRI strings. A union member's dump carries `type` (D-13).
  *Migration:* after upgrading and regenerating, a consumer's type checker flags every place that
  reads such a part as the range class. Narrow it with `isinstance`:
  ```python
  for fmt in book.formats:          # PrintFormat | DigitalFormat
      if isinstance(fmt, PrintFormat):
          pages = fmt.pages
  ```
  A client that reads a dump should read `type` to tell the members apart.
- **A stored part typed only as an abstract class, or outside its slot's family, is refused on
  read** (`class-hierarchy-parts`, #764, D-4, DEC-3). The mapper reads a part as the most specific
  of its stored types among the slot's members; a part with none of them, or with two members
  sharing one class IRI, raises `StoredDataInvalid`.
  *Migration:* before reading the data with the new version, retype each such part to a concrete
  class. The how-to "Change a schema that has stored data" has the SPARQL update for a part stored
  as an abstract class. Data written through the toolkit's own write path never has this shape.
- **A part over an abstract range must name a concrete class** (`class-hierarchy-parts`, #764,
  D-5, DD-8). A write body's part, in plain JSON or JSON-LD, is typed by the class it names. When
  the range is abstract and the part names no concrete class, the write answers 422 `invalid-body`
  and lists the range's members. Nothing is stored.
  *Migration:* a consumer's client or import code sends the class of each such part, as `type` in
  plain JSON or `@type` in JSON-LD.

### Added
- **`examples/toy-library/`, the toy-service tutorial as a project** (`toy-library-example`, #597,
  DEC-1, DEC-2, DEC-6). Its `pyproject.toml` (with its own `uv.lock`), the model the converter writes
  for the tutorial's drawing, `app.py`, `try_it.py` and its expected output, and `sign_token.py`.
  It uses the toolkit's generic `…/transitions` routes and a key file, with no route or token
  printing of its own. A generator test draws the tutorial's model and checks the conversion
  equals `models/` byte for byte.
- **`make check-example`** (DEC-3, DEC-7). It syncs the example's own environment against the local
  toolkit, generates and checks its code, compares `try_it.py`'s output with the expected file
  (UUIDs masked), and checks that a token signed in one process is accepted by the app in another.
  `make check-all` runs it, `make lock` also locks the example, and release-please bumps its lock.
- **CI job "Example (the toy-library tutorial)"** runs `make check-example` on every PR, with Python
  and uv only (DEC-3).
- **`make check-docs` checks every include** (`toy-library-example`, DEC-5). An `example$` or
  `partial$` include must name a file that exists and tags the file opens and closes; an escaped
  `\include::` and another module's target are skipped, and a symlinked examples folder is
  followed.

### Changed
- **The toy-service tutorial includes the tested example** (DEC-5, DEC-6, DEC-13). Every code,
  model, report and output block of `tutorials/toy-service.adoc` comes from `examples/toy-library/`,
  except the shell commands and the git line that fetches the toolkit.
  It no longer teaches its own `/moves` route or tokens printed by the server process: moves use the
  generic `…/transitions` routes, and tokens come from `sign_token.py` and a shared key file.
- **`make build-docs` fails on an Asciidoctor warning** (DEC-12), so a missing include tag no longer
  leaves a blank block on the site; the docs workflow also runs when `examples/` changes.
- **A part is typed, read, written and framed as the class it is** (`class-hierarchy-parts`,
  #764, D-15). An owned part is read as the class it is stored as, a write body's part is typed
  by the class it names, and a frame takes the slots of all the members of a part's family.
  Generation computes the union on the whole run's view, so a member declared in an importing
  module counts. The toy model gains an abstract `Format` with `PrintFormat` and `DigitalFormat`.
- **Lookup of aggregates across types by text**, served at `rp-lookup`, with guards on the
  catalogue's budgets.

### Fixed
- **A JSON answer no longer gives a part its skolem IRI as `id`** (#740, closes #729, #726). A
  part with no identifier of its own is stored under a skolem IRI; the JSON and JSON-LD framing
  now reads those IRIs as blank nodes, so a part whose schema forbids extra properties, such as
  `Invalidation`, validates. The RDF serialisations keep the IRI. The schema is unchanged.
- **The service kit no longer pins fresh schema views**, and the view store frees those it drops
  (#719, #735).
- **A slot's field is resolved by the generator's naming rule** (#713), and `slot_usage`
  annotations merge over the slot's own (#715).
- **An IRI read from a slot that holds no IRI is refused** (#656); slot fields, usage annotations
  and stray IRIs are read correctly.
- **Every model's serialization schema is kept under the member dump**, and a linked-data part is
  stored with the one class it was read as.
- **Tests and docs**: the "no rp-comments route" check lists routes as `_refuse_shadowed` does
  (#725), and the hidden-referrer tests and docs are tightened (#692).

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.28.0).

## [0.27.0] - 2026-12-02

### ⚠ BREAKING
- **A route that repeats a toolkit route stops the start** (`workflow-route-control`, #662, DEC-4).
  A route added after `install_service` with the method and path pattern of a toolkit route
  (included routers and prefixes count) makes the start fail with a `ValueError` naming the method,
  both paths and, for a move, `declined_moves`. Such a route was never reached. Routes registered
  before `install_service` still override, as before.

### Added
- **`install_service(..., declined_moves={...})`** (`workflow-route-control`, #662, D-1). For each
  named class under a workflow, the toolkit mounts no generic `POST …/{aggregate_id}/transitions`
  and no OpenAPI operation, so the service can keep its own move; the `GET` history stays, and a
  `POST` with no consumer route answers 405. A name that is not a served root class under a
  workflow stops `install_service` with a `ValueError`. See "Keep your own move" in the workflow
  how-to.
- **A keyset cursor on summary listings** (`catalogue-port`, DEC-6). A summary page carries
  `next_cursor`; `cursor=` walks a long listing without repeating or skipping an item present
  throughout, even under writes. A cursor is refused with `offset`, on a full-body listing, given
  twice, forged or taken from another listing.
- **NDJSON summary streams** (`catalogue-port`, DEC-6). An aggregate listing negotiated as NDJSON
  answers every match line by line, in keyset pages of 200; a store failure before the first line
  is a 503; `limit`, `offset` and `cursor` are refused. The tenant listing now negotiates `Accept`.

### Fixed
- **A summary sorted by a slot some aggregates lack places them consistently**: an absent value
  stays unbound, first ascending and last descending, on every store.
- **A malformed or forged cursor is refused as a bad query**, no longer answered with a 500.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.27.0).

## [0.26.0] - 2026-12-02

### ⚠ BREAKING
- **A slot named by a Python keyword dumps and reads under its schema name**
  (`generator-consumer-schemas`, #709, D-1). The generated field `class_` now carries the alias
  `class`, so a body, a model and a round trip use `class`, no longer `class_`. Regenerate on
  upgrade.

### Added
- **Summary and lookup marks** (`catalogue-port`, DEC-3, DEC-5). The slot annotations `rp_summary`
  and `rp_lookup` say which slots a class shows in a summary and which it is matched on; generation
  refuses a mark that cannot work, naming the class and the slot.
- **Summary listings** (`catalogue-port`, DEC-3, #647). An aggregate listing with `fields=` answers
  each aggregate's identity and the chosen slots instead of its whole body, typed in the OpenAPI
  document by a `<Class>SummaryPage`; a full-body page keeps its schema. An unknown, unreadable or
  reserved slot in `fields=` or in the sort is refused, naming it; JSON-LD summaries answer 406.
- **A listing by several IRIs** (`catalogue-port`, DEC-4). An aggregate listing takes `id=`,
  repeatable, at most 50, absolute or compact.
- **`ServiceKit.aggregates_with(checked, cls, **equals)`** (`catalogue-port`, DEC-7). A service
  reads aggregates by slot value, with tenancy and prohibitions applied; each aggregate is decoded
  as its most specific stored class.
- **`canonical-prefixes-exclude` in `[tool.rp-generate]`** (`generator-consumer-schemas`, #710).
  It names the prefixes whose binding to a non-canonical namespace the lint accepts.

### Changed
- **Every read of many aggregates goes through the Catalogue port** (`catalogue-port`, DEC-2).
  Listings, `find`, the read by slot value and the members page share one port.
- **A members page reads its slice in one query** (#493): a page costs 3 queries beyond the walk,
  no longer 2 plus one per member.
- **A `python_package` with a Python keyword as a part is refused** (`generator-consumer-schemas`),
  both in the UML converter's prefixes file and in the annotation.

### Fixed
- **If-Match is evaluated before the write guards on a replace** (#708). A stale If-Match on a
  guarded `PUT` answers 409, no longer a 422 from a rule run on the stored copy.
- **A slot-sorted listing that matches nothing answers an empty page**, no longer a 500.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.26.0).

## [0.25.0] - 2026-12-02

### ⚠ BREAKING
- **The create and replace bodies of the generic API are write forms** (`generic-api-client-types`,
  DEC-3, DEC-13). In the OpenAPI document, the body of a create or a replace names `<Class>Write`
  (`anyOf` the write forms for a route with subclasses), in which the identifier and the slots a
  write transformer derives are optional; answers stay the class. Regenerate on upgrade
  (`make generate` or `rp-generate`), or the start fails (RISK-1): `openapi-components.json` of an
  earlier release has no write form. A client built from the document should be regenerated too.
  No alias is kept.
- **One IRI names one element across the whole project** (`generation-across-targets`, #649, DEC-3,
  DEC-4). `rp-generate` runs a project check (rule `project_iri`) after every target passed and
  before anything is written, `--check` included: two classes or enums, a class or enum and a slot
  or enum value, a slot and an enum value, or slots of two ranges on one expanded IRI are refused.
  A clash across targets is refused, **and so is one inside a single target or module**, such as
  two classes on one `class_uri`, which generation passed before. Technical schemas are not
  compared; a schema several targets import counts once. Migration (RISK-2): give each element its
  own IRI, or import the module that defines it.

### Added
- **A tenant's prefix registry** (`tenant-prefix-registry`, DEC-1 to DEC-11). A schema that imports
  `rdf_persistence/model/rp_prefixes` has `GET` and `POST …/{t}/rp-prefixes` and `PUT` and `DELETE
  …/{t}/rp-prefixes/{prefix_id}`, the read `collaboration.prefixes.mapping()` for a service or a job,
  and the test helper `declare_prefixes`. The toolkit never expands or compacts a name with the
  declarations. To adopt it, add the import line `- rdf_persistence/model/rp_prefixes` to the
  schema's `imports` and regenerate. Behaviour notes: a consumer schema may no longer declare a
  class named `PrefixDeclarationBody`, `PrefixProblem`, `PrefixEntry` or `PrefixList` (the module
  reserves them); and `rp_prefixes.ts` is now written for every consumer, since served schemas
  import the module.
- **The UML converter names the Python package of a converted model** (`generation-across-targets`,
  #648, DEC-2). The prefixes file of `rp-uml2linkml` takes an optional `python_package` key; when
  given, every converted module and the root schema carry the `python_package` annotation, so
  another `rp-generate` target imports their classes instead of generating a second copy. A value
  that is not a dotted Python name stops the converter with exit 2. Without the key the output is
  unchanged.
- **`rp-generate --reset-lock` for targets that re-seed** (`generation-across-targets`, #651, DEC-5
  to DEC-7). A `[[tool.rp-generate]]` entry may declare `reseeds = true` (no flag sets it). On such
  an entry with no migration file, `--reset-lock` accepts at an unchanged version the changes the
  lock refuses, prints one line each and records them in the lock's `reset_changes`; the record is
  kept while the version stays and dropped at the next one. It is refused with a migration file, at
  a changed version, with `--check`, or when no entry has both `migrations` and `reseeds`.
  Compatibility (RISK-6): a lock with `reset_changes`, or an entry with `reseeds`, is refused by an
  older toolkit; regenerate after upgrading.
- **`rp_derived`, the slots a write transformer fills** (`generic-api-client-types`, DEC-2, D-5,
  D-19). A class annotation, its value the slot names one space apart, on a client-written served
  root, a class of its family or an `is_a` ancestor of such a root; a subclass inherits it, a mixin
  does not. A UML class tagged value `rp_derived` becomes it. See "Slots a write transformer
  fills" in the model guide.
- **Write forms and write families** (`generic-api-client-types`, DEC-3, D-6, D-7). For each class a
  client writes, the generator emits the component `<Class>Write` and the TypeScript interface
  `<Class>Write` (the identifier and the derived slots optional, parts as their write forms), and,
  for a root with subclasses, the TypeScript union `<Root>WriteFamily`.
- **The start refuses a class whose derived slots no write transformer fills** (`generic-api-client-types`,
  DEC-4, D-8): `ValueError`, `<Class>: no write transformer derives <slots>`.
- **The hard check has the rule `write_form`** (`generic-api-client-types`, D-5, RISK-2), and
  `rp_derived` is checked under `annotation`. A consumer class named `<X>Write` (or
  `<Root>WriteFamily`) for a class that has a write form now fails generation, as does one named
  like a type the service serves; rename it.
- **A write rule can refuse while a hidden aggregate refers to its root** (`write-rule-hidden-matches`,
  #652, DEC-1 to DEC-9). `await reader.any_hidden_referrer(cls, slot)` answers `True` when an
  aggregate of `cls` (or a class derived from it) that the writer may not read holds the root the rule
  guards in `slot`; never which one, never a count. The rule asks `find(cls, **{slot: new.id})` for
  the readable referrers, then this call for the hidden ones. The reader of an aggregate validator,
  a delete validator and a write transformer is bound to its root: `reader(..., root=)` on the three
  registries, and `root=` on `FakeAggregateReader`. `Seeded` of `rdf_persistence.testkit.reader_conformance`
  gains the optional fields `referred`, `derived_iri`, `hidden_derived_iri`, `other_slot`,
  `other_value` and `other_ref_slot`, and the module gains `ROOT_CASES`. A class of a consumer that
  implements `AggregateReader` itself must add the method.
- **`testkit.fake_session` takes `database`** (`review-floor-sweep`, #645, D-12), to write into a
  served tenant's database (`await kit.bucket_of(tenant)`); keyword-only, default the fake's own.

### Changed
- **The cascade, move and batch how-tos completed** (`review-floor-sweep`, #608, #607, #516). The
  reference-collections, workflow and serve pages name every answer their routes can reach, and
  `rp-reference-collections` states when the cascade skips a member another writer removed (before
  it added that member's removal to the request).
- **The batch route's internals tidied** (`review-floor-sweep`, #516, #607), no behaviour change:
  the router plans a batch without reaching into another route's handler, and `Aggregates` shares
  `create`'s and `replace`'s rules with `write_all`. `DocumentApi.transitions` no longer takes the
  unused `caller` (not public API).

### Fixed
- **A collection is named by its most specific class** (`review-floor-sweep`, #644, D-13, D-16,
  D-17). `…/collections`, the referrers' address and the nesting check name a collection by its
  most specific class, and address a subclass where the router reads it: a holder or referrer of a
  subclass with no path of its own now has its nearest served ancestor's address (it had none). A
  holder stored as a class and its parent is named by the class, not the parent (a client keyed on
  the parent's name sees the subclass, RISK-6); a collection stored with two types is decoded,
  checked and cascaded as the subclass (RISK-8). Single-type data written through the API sees no
  change.
- **The fake reader's `find` matches derived classes** (`write-rule-hidden-matches`, DEC-9).
  `FakeAggregateReader.find` matched the exact class only, while the real reader matches the class and
  its descendants; a consumer test that relied on the exact match now sees the derived models too.
  The user manual no longer says that a derived class is found by its own class only.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.25.0).

## [0.24.0] - 2026-12-01

### Added
- **The referrers route names the referrers by their labels** (`generic-api-client-types`, D-1,
  D-3, D-4, D-13). `GET …/{id}/referrers` takes `with=label`: each item of the page whose root
  states a label carries it as `referrer_label`, read in one query for the page's items only. A
  referrer without a label has none; a referrer the caller may not read is counted in
  `hidden_count` and never labelled. Behaviour note (RISK-5): a request with `with=label` that was
  refused with 400 `bad-query` before now gets the labels; any other `with` value, or `with` given
  twice, is still 400.
- **The generic API serves the collections that hold an aggregate** (`collections-of-route`, #567,
  DEC-1 to DEC-7). When some served class mixes in `ReferenceCollection`, every served root,
  service-written ones included, has `GET …/{id}/collections`: a `CollectionPage` of the
  collections that name the aggregate or whose rule selects it and that the caller may read, each a
  `CollectionRef` with its class, address and `by_rule`, ordered by IRI, paged by `limit` and
  `offset`, with `total` and `hidden_count` (every holding collection the caller may not read,
  named or by rule, counted once). It asks `read` on the aggregate. A consumer route at that path
  is now shadowed by the generic one.
- **`MemberList.by_rule_iris`** (`collections-of-route`, DEC-5): `collections_of` and `members` name
  the listed collections or members held by a rule only and not named; `None` when there are none.
  A `MemberList` compared whole with `==` now differs when a rule holds.

### Fixed
- **Concurrent reads and writes no longer fail inside the JSON-LD processor**
  (`framing-and-context-fixes`, #640, DEC-1, DEC-2, DEC-11, DEC-12). Affected 0.20.0 to 0.23.0:
  pyld's shared caches are not safe for threads, so requests framed or parsed at once could fail
  with a `KeyError` from `cachetools`, most often with a schema of many scoped contexts. Every
  pyld call now goes through `rdf_persistence.persistence.services.jsonld`, one call at a time,
  and an import contract keeps it so. `Documents.expand_iri` and the hint of a refused body key
  no longer call pyld: they read the context processed once when `Documents` is built, so no
  request waits on the event loop, and a filter value pyld failed to expand is no longer passed
  through silently. Code of a consumer that calls pyld in the same process should call `expand`,
  `to_rdf`, `from_rdf` and `frame` of that module, now a supported import path. A `Documents`
  whose context pyld cannot process now fails when it is built instead of at its first frame.
- **The identifier keeps the JSON-LD term `id` in every generated context**
  (`framing-and-context-fixes`, #612, DEC-5, DEC-6). Affected 0.21.0 and 0.22.0 (0.23.0 only by
  the order its schemas import in): a slot aliased `id` beside the identifier, such as the batch
  route's `operation_id` and `result_id`, could take the term `id`, so a JSON-LD client read the
  identifier as an ordinary property. Such a slot's term is now its slot name; a non-identifier
  slot *named* like the identifier's term is refused at generation. The JSON field names, Python
  attributes and OpenAPI are unchanged. A consumer regenerates (`make generate`) to get the fixed
  context.
- **Missing from the 0.21.0 notes: the batch write.** 0.21.0 added `POST
  /<tenant segment>/{t}/rp-transactions`, which writes a `WriteBatch` of `WriteOperation`s in one
  transaction, all or none, and answers a `WriteResult` per operation; its models brought the two
  slots aliased `id` above. The 0.21.0 section did not list it and stays as published.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.24.0).

## [0.23.0] - 2026-12-01

### Added
- **The generic API moves an aggregate along its workflow and serves its moves**
  (`toy-service-without-workarounds`, #552, DEC-1 to DEC-10). Every served class under a workflow,
  service-written ones included, now has `POST …/{id}/transitions` (a `TransitionRequest`
  `{"target_state", "comment"}` with `If-Match`; asks `read`, then the transition's roles decide;
  answers 200 with the aggregate and its new `ETag`) and `GET …/{id}/transitions` (a
  `TransitionPage` of the stored `Transition` records, oldest first, paged by `limit` and
  `offset`). There is no switch to turn them off: a consumer that wrote its own move route with
  extra checks now has the generic one open for the same class too, so state those rules as the
  transition's roles in the workflow file.
- **`rdf_persistence.testkit.file_key(path, algorithm)`** (`toy-service-without-workarounds`, #553,
  DEC-6, DEC-7): a signing key kept in an unencrypted PEM file, written once (mode `0600`), for
  `TokenSigner(key=file_key(path))` in a toy server and a client in two processes. For tests and
  toys only; keep the file out of version control.

### Changed
- The collections how-to orders the refusals of a cascade, each with its HTTP status, and states
  what is deleted when a member goes meanwhile (`cascade-refusals-docs`, #572).
- **The public QEA reader moved** from `rdf_persistence_generation.uml.qea.read_qea` to
  `rdf_persistence_generation.uml.adapters.qea.read_qea` (`uml-converter-followups`, DEC-10);
  update the import.

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.23.0).

## [0.22.0] - 2026-11-30

### ⚠ BREAKING
- **A replace body that names a class other than the stored one is refused with 422**
  (`replace-keeps-its-class`, D-5, D-10): for example the parent's `type`, to re-type a stored
  subclass. Delete the aggregate and create it again as the other class.
- **A route whose class has concrete subclasses describes its bodies, answers and items as
  `anyOf`** in the OpenAPI (`replace-keeps-its-class`, DEC-8, RISK-4). Regenerate a client built
  from the document; in TypeScript, type such values with `<Class>Family`.
- **A schema declaring a class or enum named `<Class>Family` beside a served `<Class>` with
  subclasses is refused** at generate time (`replace-keeps-its-class`, D-9, RISK-6); rename it.

### Added
- **A listing filters and sorts on the slots of its class's subclasses** (`replace-keeps-its-class`,
  DEC-5, DEC-7, DEC-10): `?theme=snow`, `theme~=`, `absent=theme` and `sort=theme` on the magazines.
  A class that lacks the slot never matches an equality or contains filter, matches `absent` and
  sorts first. The class's own slots stay filterable, typed by the class, whatever a subclass
  declares, unless a subclass hides one (internal, bookkeeping, an owned part); a slot only
  subclasses have, which they declare differently, is not filterable (400).
- **The OpenAPI lists a route's family as `anyOf`** (`replace-keeps-its-class`, DEC-8, RISK-4): for a
  class with concrete subclasses, its create and replace bodies, answers and listing items are `anyOf`
  the concrete classes, and its listing takes the subclasses' filters. A client generated from the
  document sees a union for such a route; a route without subclasses is unchanged.
- **A TypeScript family type, `<Class>Family`** (`replace-keeps-its-class`, DEC-9): for each served
  class with concrete subclasses, the module that declares it gets
  `export type MagazineFamily = Magazine | SpecialIssue;`, the class first, then its concrete
  subclasses by name, a class that takes it as a mixin included, as the route serves it. A schema
  that declares a class or an enum with such a name is refused, naming both.
- **`make check-map`** is strict (`delivery-tooling-fixes`, DEC-1): it fails on any stale, unmapped,
  unknown-name or inconsistent row of the scenario map, and `make check-all` runs it. Every test has
  a row in `tests/audit/scenario-map.csv`.
- **A spec-link check in `make check-docs`** and **`make fix-spec-links`** (`delivery-tooling-fixes`,
  DEC-4): `check-docs` fails on a broken relative link in `openspec/specs`; `fix-spec-links`
  rewrites each broken link whose target is unique and lists the others.
- Unit tests of the mapper's value mapping (`value_to_graph`, `value_from_graph`): the scenarios and
  the error rows (`delivery-tooling-fixes`, DEC-5).

### Changed
- The mapper carries its read state in one object; no behaviour change (`delivery-tooling-fixes`).

### Fixed
- The user manual's snippet for a loaded graph (`files.adoc`) emptied the aggregate's other loaded
  graphs on `replace_graph`; it now keeps them with `*await session.loaded_graphs(iri)`
  (`delivery-tooling-fixes`, DEC-7).
- An aggregate stored as a subclass with no path of its own is read, listed and shown as a
  collection member as that subclass, with its `type` and slots, through its parent's route; a
  listing of the parent holds it and counts it in the total (`replace-keeps-its-class`, D-10, #540,
  the reads).
- A create through a parent's route may name a subclass with no path of its own (`type`, or
  `@type` in JSON-LD): it is stored as that subclass at the parent's path and answered as it. A
  replace keeps the class the aggregate is stored as: a body with no `type` stays that class; it
  used to re-type a stored subclass as the parent (`replace-keeps-its-class`, D-4, D-5, D-10,
  closes #540).

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.22.0).

## [0.21.0] - 2026-11-30

### ⚠ BREAKING
- **`dependents=` is now `dependent_records=`** (`session-and-converter-structure`, PD-3) in
  `Session`, `open_session`, `Tenancy` and `fake_session`; rename the keyword.
- **`referrers.Dependents` is now `DependentRecords`** (`session-and-converter-structure`, PD-3);
  rename the import.
- **`discussion.dependents` is now `discussion.dependent_records`** (`session-and-converter-structure`,
  PD-3); rename the use.
- **`schema_structure.is_whole` is removed** (`session-and-converter-structure`, PD-4); use
  `whole_class_iris(links)`.
- **`AggregateOpenApi` takes `wholes=`**, required (`session-and-converter-structure`, PD-4); pass
  `whole_class_iris(links)`.

### Added
- **`Mapper.value_to_graph(obj, root)` and `Mapper.value_from_graph(cls, graph, root)`**
  (`value-class-mapping`, #530): write a value (a class with no identifier) at an IRI the caller
  names, such as into a graph loaded for an aggregate, and read it back from that IRI. Nested
  values with no identifier become blank nodes; an absent list reads back empty; a list comes back
  in one fixed order. `value_to_graph` is the only supported producer of what the reader takes.
  `to_graph`, `to_triples` and `from_graph` are unchanged.
- **`ServiceKit.require_principal(tenant, principal, action)`** (`member-reads-for-jobs`, DEC-1): an
  `Authorised` for trusted code, such as a background job, acting as a principal without a token. It
  runs the request's check on the principal's stored grants, with no global role, and verifies no
  token; the principal must come from an authorised request. `kit.collaboration` takes it, so a job
  reads `members` and `collections_of` as a route does (`hidden_count` as for a request).
- **`Collaboration.tenant` and `Session.tenant`**, read-only: the tenant IRI the object was opened
  for.
- **`rdf_persistence.testkit.prohibit(kit, tenant, principal, target, action=Action.READ)`**, which
  hides one aggregate from one principal through `kit.set_grants`, on the aggregate's graph IRI.
- `EventHub.followers(tenant)` and `EventHub.backlog(tenant)`: public reads a test waits on
  instead of the hub's private queues (#214 f).

### Changed
- **A cascade refuses service-written members itself** (`guard-hardening`, D-2, D-3):
  `ReferenceCollections.delete_cascade` raises `BadQuery` naming the class when a member it would
  delete is of a class the service writes, whoever calls it, Python or HTTP, after its size,
  permission and member-class checks (a member of the wrong class is still `StoredDataInvalid`).
  An oversized cascade of such members answers 413 before any member is read. A
  Python clean-up job over such members is now refused (RISK-2).
- A `GuardContext` built outside a transaction raises `RuntimeError` on an absence guard
  (`rely_on_absent`) instead of checking nothing (#533, `guard-hardening`, DEC-4). A consumer that
  builds one by hand in its tests and changes a collection's member class through it now gets the
  error; use the context the transaction hands the guard.

### Fixed
- A nesting save stored a nested collection whose member class changed between its two reads; it
  is now a `Conflict` naming that collection (`guard-hardening`, D-1, #517).
- A change of a collection's member class that races a save making a nesting collection hold it
  now loses with a `Conflict` naming no root, instead of leaving a held collection of another
  member class (#235 k).
- A cascade delete over a stored nested collection of another member class is refused with
  `StoredDataInvalid` before anything is deleted (#235 l, T-5).
- The nesting check counts the shortest way back from any new member, and a collection removed
  earlier in the transaction is no longer a way back (#235 l, T-4, T-6).

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.21.0).

## [0.20.0] - 2026-11-29

### ⚠ BREAKING
- **`Aggregates.remove` takes `readable` and `may_read` keyword-only** (`floor-behaviour-fixes`,
  252-d). A caller that passed them positionally gets a `TypeError`; name them
  (`readable=...`, `may_read=...`).
- **`Collaboration.release_unreadable` is removed** (`assignee-release-hardening`, DEC-4). Use
  `ServiceKit.release_assignees(tenant, caller)`. `Assignments.release_unreadable` takes no
  argument any more.
- **A consumer that changes grants itself switches one line**: call `ServiceKit.set_grants`
  where it called `Tenancy.set_grants`, and the release of assignees follows. A direct
  `Tenancy.set_grants` still releases nothing.
- **The grants route's failed-release record moves from WARNING to ERROR**
  (`release-assignees-after-grants`, RISK-6). Its step and the 200 answer are unchanged; change an
  alert that matched the WARNING.

### Added
- **`ServiceKit.set_grants`**, which stores the grants and releases the assignees who lose read
  access; the grants route calls it.
- **The start-up releases after a migration's `grant_roles`**, on every active tenant, after
  `migrate_tenants`; it never stops the start-up.
- **A span `rp.assignees.release` per tenant release**, in error when the release aborts or leaves
  a root.
- **`Tenancy.caller_access(record)`**, the public way to build a `CallerAccess` from a tenant
  record.

### Changed
- The texts of a refused removal agree in number: "`a`, `b` are still referred to" for several
  roots, and "a dependent part of each is still referred to" for several veiled roots (252-g3).
- The boundary check's theme failure names the target kind ("a technical target's layer folder
  is ..."), and a target mixing kinds lists its technical modules joined with ", " (189-n, 189-o).
- `ServiceKit.release_assignees` does nothing on a tenant that is not `active`; a dead store aborts
  it instead of logging one warning per root.
- The listing's IRI filter check reuses `is_absolute_iri` (D-8): a filter IRI holding a Unicode
  space other than the ASCII ones is queried, no longer refused.
- The docs of the assignees say who authorises the kit calls, the token-role case and the
  `assign` and grants race.

### Fixed
- Two refusal problems that bring an equal `$defs` entry (a shared enum) no longer stop start-up:
  the entry is listed once. A different body, a class named like a component or another class,
  and FastAPI's `HTTPValidationError` or `ValidationError` stop it, naming the clash (#459).
- The generator's hard check refuses a module whose `python_package` names a toolkit target that
  does not generate it (#192 a).
- A commit adding an untyped root that links a root the same commit removes now applies; it was
  refused with `InUse` (#252 a).

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.20.0).

## [0.19.0] - 2026-11-29

Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.19.0).

## [0.18.0] - 2026-11-28

### ⚠ BREAKING
- **A language tag is never dropped: the mapper refuses a tagged literal in a slot that is not
  `lang_string`** (`langstring-support`, DEC-4). A session read, or a write guard's read, of an
  aggregate whose `string` slot holds `"Arrakis"@en` raises `StoredDataInvalid` naming the class,
  the slot and the tag, where it used to drop the tag and write the value back untagged. Tagged
  `skos:prefLabel`s on `label` are the likely case. Fix it with a slot of your own ranged
  `lang_string` (not a narrowed `label`, which `rp-generate` refuses) or a SPARQL migration that
  moves the values. An untagged literal stored in a `lang_string` slot is refused the same way. The
  API's GET is unchanged.
- **Plain JSON of a slot that becomes `lang_string` changes**: each value is a JSON-LD value object
  `{"@value": "Dune", "@language": "en"}`, read and written, in plain JSON as in JSON-LD.
- **Every generated manifest and context changes**: the metamodel binds `rdf`, `rdfs`, `owl`,
  `skos` and `sh`, and `rp_core` declares the `lang_string` type, so regenerate (`make generate`).
- **Decimal and float are strings in TypeScript and OpenAPI; double is a JSON number**
  (`langstring-support`, DEC-8). A read has always returned a decimal or a float as a JSON string,
  while the generated TypeScript said `number` and the OpenAPI schema `number`: both now say
  `string`, so TypeScript code that does arithmetic on such a field converts it first. A double
  is now read as a JSON number under the slot's name (it was keyed by the full IRI), and a number
  or a string written to a double slot is stored as `xsd:double`; a boolean is refused. Send an
  exact decimal as a string: a JSON number passes through a float on the way in. `NaN` and `INF`
  doubles have no JSON form and are not supported.

### Added
- **`lang_string`, a range for strings in a language** (`langstring-support`, #209). A slot ranged
  `lang_string` holds rdflib `Literal`s with their tags (`from rdf_persistence import LangString`),
  kept as written through a read-modify-write; JSON and TypeScript show each value as
  `{"@value": ..., "@language": ...}`, SHACL checks `rdf:langString`. A malformed tag is refused on
  write; listing filters on such a slot are refused; `rp-generate` refuses a range changed to or
  from `lang_string` and a `lang_string` slot in a unique key.
- **The UML converter maps `rdf:langString` to `lang_string`**; `rdf:PlainLiteral` stays refused and
  its message names `lang_string`.

## [0.17.0] - 2026-11-28

### ⚠ BREAKING
- **The toolkit's TypeScript modules are written once, in the entry that owns them**
  (`typescript-toolkit-modules`). A project with two or more TypeScript entries sets
  `toolkit-typescript = true` on one; until it does, `rp-generate` refuses the table, and so does
  every test session that loads the freshness plugin (it reads the same table), so set the key
  before running the tests. The other entries no longer hold `rp_core.ts`, `rp_service.ts` and the
  other toolkit modules: import those types (`TenantSummary`, `Problem`, `InUseProblem`, a
  metamodel type) from that entry's folder. A project upgrading from before the release that
  stopped copying a module another entry owns (#371) also moves those imports to the owning
  entry's folder. A project with one TypeScript entry is unchanged.
- **`AggregateReader` gains `find`** (`consumer-write-rules`, #397). A hand-written reader (a stub in
  a consumer's tests) implements it, or uses `rdf_persistence.testkit.FakeAggregateReader`.
- **`rp-uml2linkml` reads aggregates from compositions, not boundaries** (`aggregate-composition`,
  #437, #435). A composition is an EA Aggregation connector drawn beside the association that
  carries the property; the end that holds the diamond is the whole. Roots are derived: a concrete
  domain class that is no composition's part is a root, and the report lists each with its parts.
  A composite association (a diamond on an association) is refused, and boundary geometry is no
  longer read. A drawn «root» must agree with the derived roots. Pointers may target roots only.
  To move a model (the guide's "Redrawing a boundary model" has the details):
  1. Keep the schemas of the last conversion made with the previous release as the baseline.
  2. Run `rp-uml2linkml --check`: it lists every composite association, alone, as a problem.
     Replace each by a plain association plus an Aggregation (composition) from the whole to the
     part, and re-run until no problem is left. Keep «root» for now.
  3. Convert and diff the schemas against the baseline. They are byte-identical when each
     boundary-owned association was the only one between its classes; any other difference is a
     reference a boundary owned by accident, to decide. A `root_class` problem names a class to
     fix: draw its missing composition, or drop «root» from every class at once. The report gains
     `root` and `deprecated_root` lines.
  4. Move loaded-graph parts to «own graph» compositions; point only at roots.
  5. Drop «root», turn boundaries into annotations, and add `<package> · aggregates` diagrams. An
     agreeing «root» is informational and does not fail `--check`, so steps 1 to 4 can run under a
     CI gate.
  6. Put `rp-uml2linkml --check` in CI; retire the model's own copies of the conventions check.

  New with it: an «own graph» composition to a part that is not generated (the whole's slot is a
  URI marked `rp_loaded_graph`), and a Realisation from an Object to its classifier. See
  `howto/uml-to-linkml.adoc` and `reference/uml-conventions.adoc`.
- **A rule's `reader.find(cls)` with no slot raises `ValueError`** (`write-rules-followups`, #455),
  in the real reader and in `FakeAggregateReader`, before any query: on every write it would page
  through every aggregate of the class. Pass the slot the rule matches on. `Session.find` is
  unchanged.
- **`FakeAggregateReader.find` raises `BadQuery` for a dotted keyword** (`write-rules-followups`,
  #455), as the real reader does; it raised `NotImplementedError`. A test that expected
  `NotImplementedError` for a slot path expects `BadQuery`; a `Contains` is still the fake's limit.
- **`reader_conformance.Seeded` takes `not_root_slot` and `not_root_wrong_value`**
  (`write-rules-followups`, #455): a slot of `not_root` and a value not of its type. `CASES` gains
  three cases a reader of your own must pass: `find` with no slot (`ValueError`), a dotted keyword
  (`BadQuery`), and a mistyped value checked before the root (`BadQuery`).

### Added
- **Assignees on aggregates under a workflow** (`workflow-assignees`, #426). A workflow file with
  `assignable: true` gives its aggregates `assigned_to`, owned by the toolkit like the state.
  `Collaboration.assign(iri, principals, if_version)` sets it: whoever may modify sets anyone; a
  caller with a role on an edge leaving the current state takes the work; any assignee drops
  itself; each added principal must read the aggregate by the stored grants. Every change is an
  `Assignment` activity, listed by `Collaboration.assignments(iri)`. An edge with
  `clears_assignees: true` clears them. After `PUT …/grants`, the assignees who lost read access
  are released (`ServiceKit.release_assignees`). A person's queue is `?assigned_to=<principal>`.
- **`rp-uml2linkml --check`** (`aggregate-composition`): reads and converts the model, writes
  nothing, and exits 1 on any problem or convention line, 0 otherwise. `--out` is optional with
  `--check`. The conventions a model's own script used to check are converter findings now, and
  the report's convention lines are listed on the UML conventions page.
- **Modelling rules adopted** (`aggregate-composition`): the rulebook gains P-0025 to
  P-0040, the generic modelling rules and the deletion test (scope `activity:modelling`).
- **A rule finds the aggregates that hold a value, and is typed for its class**
  (`consumer-write-rules`, #397, #387, #386). `reader.find(cls, **equals)` answers the IRIs of the
  aggregates of `cls` whose slots equal the values, limited to what the writer may read in the
  write's tenant and leaving out the roots the transaction removed or changed earlier; a `None`
  value raises `TypeError`. `aggregate_rules(cls, *rules)` and `delete_rules(cls, *rules)` build the
  mapping entries with rules typed for `cls` (`new` is the class; `old` is `BaseModel | None`).
  `state_name(workflow, iri)` is the inverse of `state_iri`. `rdf_persistence.testkit` gains
  `FakeAggregateReader`, an in-memory reader to unit-test a rule, and `reader_conformance` (`Seeded`,
  `CASES`), the cases a reader of your own must pass.
- **A rule refuses a write with a problem of the application's own** (`consumer-write-rules`, #397,
  #415). `RuleRefusal(problem)` is a new error: raised from a write rule with an instance of a
  subclass of `Problem`, it is answered as that problem, extra fields included, at 409 or 422.
  `install_service` and `ServiceKit` gain `refusal_problems`, the classes allowed (a class that is
  not a `Problem` raises `TypeError` at start-up); any other class, a subclass of a registered one,
  a non-`Problem` object or another status is a 500 `internal-error`, logged once with the class or
  the status. A delete rule raising it is a 500.
- **The OpenAPI document lists the refusal classes** (`openapi-refusal-problems`, #457). Each
  registered class is a component schema; the 409 and 422 answers of each aggregate's generic create
  and replace, and every operation's `default` answer, accept it beside `Problem` (`anyOf`), so a
  generated client types the extra fields. A class whose name is already a component schema stops the
  service at start-up with `ValueError`; a service with no refusal classes publishes the same document.
- **A consumer's technical module may import the toolkit's technical modules** (`consumer-write-rules`,
  #415): by `rdf_persistence/model/technical/<theme>/<module>` (`model/migrations/` stays out of the
  importmap). The one supported extension is `Problem`: generation refuses a class that uses a
  toolkit technical class `rdf_persistence` does not export, and a slot that shadows a field of the
  class it extends.
- **Dependent aggregates** (`dependent-aggregates`, #437). A root class annotated
  `rp_dependent_on: <slot>` is a part stored as an aggregate of its own (its own graph, version
  token, resource and access) that points to its whole by that slot, required, single-valued and
  fixed at creation. A part's write checks in the same update that the whole exists (else
  `NotFound`, nothing written), so parallel writers of parts never conflict on the whole's
  version. Deleting a whole deletes its parts transitively in one commit, with the delete right on
  the whole alone, all or nothing: above `max_roots` it is `CommitTooLarge`, a part added
  meanwhile is a `Conflict` to retry, and a part referenced from outside the cascade whose class
  refuses is `InUse`. `rp-generate` refuses a pointer slot that is not required, single-valued and
  ranged over a served root, and a cycle of dependence. `rp-uml2linkml` emits a generated «own
  graph» part as such a root. See the aggregate store how-to and the UML guide.

### Changed
- **`rp-generate` parses each imported schema once per generation**, not each time a schema view
  is built: a generation that imports a technical module's closure runs about a quarter faster,
  and its output is byte-identical.

### Fixed
- **A narrowed or re-ranged slot generates a field mypy accepts** (`narrowed-slot-override`, #417).
  A subclass that narrows an inherited list slot to one value (or changes its range to one not
  under the parent's) generates a field mypy accepts, and an inherited unique-key check accepts
  the single value.
- **A unique key over a slot rendered as a dict is checked** (`narrowed-slot-followups`, #428).
  The generated unique-key check of a keyed slot that LinkML renders as a dict (multivalued,
  `inlined: true`, no `inlined_as_list`, over a class with an identifier) checks the dict's values
  instead of failing with `AttributeError`.
- **The follow-ups of the consumer's write rules** (`write-rules-followups`, #455).
  `refusal_problems` given as a generator registers every class (it registered none). A refusal
  whose status equals 409 or 422 but is not an `int` (`409.0`) or is a `bool` is a 500, as any
  other status. Both readers' `find` refuse in one order, a `None` inside a list included, and a
  `BadQuery` for a value of the wrong type quotes it bounded. Generation refuses a consumer slot
  ranged to a toolkit technical enum that `rdf_persistence` does not export, naming it, as for a
  class. `hbreader`, which the generator's schema cache uses, is a declared dependency of the
  `generate` extra.

## [0.16.0] - 2026-11-27

### Added
- **Provenance activities follow the IRI policy** (`activity-iri-policy`, #197). `IriPolicy` gains
  `activity_template` (default `urn:uuid:{id}`, so nothing changes for an application that sets
  nothing); under, for example, `{tenant}/activity/{id}` every commit records its activity under
  its tenant. `Iris.activity`, `is_activity` and `activity_uuid` are new; the session places each
  commit's activity (`Session.activity_iri`) and every PROV event names it; the event stream
  resumes after a placed activity IRI. A template a restore cannot move is refused when `Iris` or
  the kit is built, and the start-up guard and a tenant dump refuse a changed `activity_template`.
- **The testkit carries the test queue, the selection-data tools and the changed-tests planner**
  (`test-control-testkit`). `rdf_persistence.testkit.run_queue` (the machine-wide queue and the
  worker count), `rdf_persistence.testkit.selection_data` (the seed, swap and check of the
  selection data) and `rdf_persistence.testkit.changed_tests` (the tests a change reaches, from a
  project's own `Classifier` and `ChangedTestsLayout`) replace the repository's own
  `tests/queue.py`, `tests/testmon_data.py` and the generic part of `tests/changed.py`; a project
  runs them by module name or from its own file and needs only `pytest-testmon` and `pytest-xdist`.
  The testkit's model gains `SelectionDataOutcome` and the changed-tests records.
- **Service kits built from one schema file share one parse** (`test-memory-followups`, DEC-2).
  `rdf_persistence.schema.services.schema.service_view` keeps up to `SERVICE_VIEWS` (8) views,
  keyed by the file's path and content; `clear_service_views` empties it, and the testkit's
  `release_memory` does so at each module boundary and reports `service_views`. `ServiceKit.view`
  is now shared by every kit built from the same file: never modify it, copy it or `load_schema`
  your own.
- **A dropped service is freed without clearing `typing`'s caches** (DEC-1): the kit's
  dependencies are default arguments, not `Annotated` metadata. `clear_caches(include_typing=False)`
  leaves `typing` alone.
- **A shared file unchanged since the seed no longer forces the full suite** (`test-memory-followups`,
  #416). The seed records its commit in `.testmondata.commit`; with sound data, `changed_tests`
  keeps a path's fallback reasons only if it differs from that commit, and says which it set aside.
  `select` and `plan` gain the keyword `since_seed`; `seed_commit`, `changed_since` and
  `selection_data.SEED_COMMIT` are new.

### Changed
- **The generator builds the served TypeScript types once per process** (`consumer-friction`):
  with several TypeScript targets a generation no longer rebuilds the same modules per target;
  the output is unchanged, only the manifests' input hashes move.

### Fixed
- **Test control** (#403, `test-control-testkit`): `make test-changed` no longer syncs the shared
  environment, even in its `make test-fast` fallback, and prints its hints before falling back; a
  bad `PYTEST_CHANGED_N` is a usage error (exit 2); the seed's clean, run and swap are one queued
  process, so a second seed cannot delete the first one's data; on CI the worker count is computed
  quietly and only for a lane that needs it.

### ⚠ BREAKING
- **A module another target writes as TypeScript is no longer copied into the importing target's
  folder** (`consumer-friction`, #371). The importing target's TypeScript files import its types
  from the owner's folder by a relative path, and its `index.ts` no longer lists the module. Before,
  the module was copied, so its types existed twice. To fix it, import the types from the owner's
  folder. A module whose owner does not set `typescript` is copied as before.

## [0.15.0] - 2026-11-25

### Added
- **The testkit releases library caches between tests** (`agent-test-control`,
  `rdf_persistence.testkit.memory_plugin`). After every test it clears the caches of
  linkml-runtime's `SchemaView`, FastAPI's dependency models and `typing`, which otherwise keep
  every service a test built alive; at each module boundary it also collects garbage and returns
  freed memory to the system. A project that builds services with the toolkit in its tests enables
  it with one line in its root `conftest.py`:
  `pytest_plugins = ["rdf_persistence.testkit.memory_plugin"]`. `TEST_RELEASE=off` turns it off.

### Fixed
- **A string literal holding a control character followed by hex digits round-trips through SPARQL**
  (`sparql-control-escape`, #270). `term()` wrote a control character as `\uXXXX`, and rdflib reads
  `\u` with four or eight hex digits, so `"\x1f0000"` failed to parse as the code point `001f0000`,
  and `"\x010000"` was silently stored as U+10000. Control characters now go out as `\UXXXXXXXX`,
  which no reading extends. The SPARQL text sent for such literals changes; what the store holds is
  what the caller gave.

## [0.14.0] - 2026-11-25

### ⚠ BREAKING
- **`rp-generate` refuses two differently named slots or attributes on one expanded IRI**
  (`slot-uri-clash`, rule `slot_iri`). A model that declares, for example, `parts` on
  `dcterms:hasPart` while the toolkit's `has_part` already sits there generated before; now the
  hard check fails, exit 1, nothing is written, and the problem names every slot on the IRI with
  its module. Slots and attributes with `identifier: true` are exempt. To fix it, reuse the existing
  slot, or give yours its own `slot_uri`. See the hard checks in "Model to code: the generation workflow".
- **The UML converter writes one module per package and never merges a cycle**
  (`generator-module-cycles`). The merge of packages that refer to each other, and the failure of
  merged packages with different kinds, both described in `[0.8.1]`, are removed, and so is the
  `merged-cycle` report line. Before, packages that referred to each other were written as one
  module named after the first in path order, so their classes lived in that module; now each
  package is its own module (`app_catalogue`, `app_shelves`) and the modules import each other.
  A class of a later package moves to its package's module, and a slot shared between packages may
  take another home module. Imports through the root module are unchanged. Regenerate converted
  schemas and update imports of the moved classes that name their module. Packages of different
  kinds that import each other are now converted and refused by `rp-generate`'s boundary check;
  classes that inherit both ways between two packages are refused by `rp-generate`: move them into
  one package. See "Packages and modules" in "UML conventions".

### Added
- **Ask which roles the caller holds** (`grant-roles` stage 2, #310, #367). `Collaboration.roles_held(iri)`
  returns the role names the caller holds on an aggregate: its role grants in scope plus the token
  roles defined at system level, by the same rule as a comment's audience and the transitions. It
  needs read access and refuses as `thread` does; the discussion module is not required. Every
  aggregate and tenant read now sends `Held-Roles` beside `Allowed-Actions`: the names sorted and
  comma separated, empty when none is held. The OpenAPI document declares both headers. See "Ask
  which roles the caller holds" in the access user manual.

### Changed
- **A role name holds no comma** (#367). A roles file that names a role with a comma (`a,b`) is
  refused when it loads, and so is a migration whose `grant_roles.rename` targets such a name, so
  `Held-Roles` always reads back as the names held.

### Fixed
- **The start-up report names each undefined role once** (`grant-roles`, #375). The stale-grants
  warning repeated a `level:role` pair for every grant naming it; it now lists each pair once, in
  the grants' order.
- **The UML converter refuses sibling packages of one name with different kinds**
  (`generator-module-cycles`). Two such packages share a module; without the removed merge the last
  kind won silently. The converter again reports the module and both kinds.

## [0.13.0] - 2026-11-25

### Added
- **A listing filters through references** (`reference-filters`). `<reference>.<slot>=<value>` and
  `<reference>.<slot>~=<text>` read the slot in the aggregate the reference points to, up to three
  references deep (`author.name~=le`). Each hop is a listable reference to an aggregate root in the
  same database; an aggregate the caller may not read does not match; `absent=` and `sort=` take no
  path. A path that breaks these answers 400 `bad-query`. A reference collection's membership rule
  takes no path either (422 `invalid-body`). Every aggregate listing in the OpenAPI
  document now carries a description of the syntax. See "Filters through references" in the HTTP API
  reference.
- **Held writes in the testkit** (`consumer-test-gaps` stage 1, #323, #319). `FakeStore.hold(operation,
  until, timeout=5.0)` is an async context manager: the first `until` calls of `operation` inside
  it wait for each other, then run one by one in arrival order, so a test can make two writers
  meet at one version without patching the store. Hold `update` inside `kit.relay.paused()`. The
  testing page now shows how to aim a fault at the request with `kit.relay.paused()` (#319). See
  "Test the service".
- **Referrers say where to read them** (`consumer-test-gaps` stage 2, #320). `Referrer` gains the
  optional `referrer_rp_path` and `referrer_id`, set together in the `in-use` problem and in
  `Collaboration.referrers` when the referrer's class is a served root and its IRI is an aggregate
  IRI of the policy, so `GET {tenant_segment}/{t}/{referrer_rp_path}/{referrer_id}` reads it.
  `Iris.aggregate_id_of(iri)` gives the id an aggregate IRI ends in; `install_problem_handlers` and
  `in_use_problem` take an optional `locate`, which `install_service` wires. Neither field is set
  for an unserved class, a foreign IRI or an unfiltered refusal, and the other members are unchanged.

### Fixed
- **The UML converter keeps a redrawn role's own cardinality** (`consumer-test-gaps` stage 3,
  #332). When the usages of a slot differ on a cardinality, each class's `slot_usage` now writes
  its own `minimum_cardinality` (0 included) and finite `maximum_cardinality`; before, a subclass
  that redrew a `2..*` role as `1`, or a `0..5` role as `0..1`, inherited the ancestor's bound.
  Regenerate your model: slots whose usages differ gain explicit cardinalities. An unbounded role
  under a bounded `is_a` ancestor's (`0..5` redrawn `0..*`; or `0..1` redrawn `0..*` when another
  class bounds the same role at another maximum) now fails conversion with `cardinality_unbounded`
  (R-31); bound the role or unbind the ancestor's.

## [0.12.0] - 2026-11-24

### Added
- **Delete rules** (`aggregate-guards` stage 2, #309, #346). `install_service` and `ServiceKit`
  take `delete_validators`: a mapping from a class of the schema to rules called as
  `(old, principal, reader)`, checked at start-up as `aggregate_validators` are. They run on every
  transaction remove of a root of that class or a derived one, cascades included, before anything
  is removed; with none registered, a remove reads nothing more. A rule refuses by raising
  `Refused`, a new `Conflict` exported from `rdf_persistence` with `DeleteValidator`. The rule's
  reader answers only for what the caller may read, on the generic delete and on
  `remove_with_files` (which takes the caller's `may_read`). See "Control access".
- **The `refused` problem** (#309). A rule's refusal answers 409 with the problem type `refused`,
  whose `detail` is the rule's message; a version or key conflict still sends no text. A stale
  `If-Match` is the version conflict, not the refusal. The `ProblemSlug` enum, the OpenAPI
  components and the served TypeScript gain `refused`.
- **Rename and drop roles in stored grants** (`grant-roles` stage 1, #307, #310, #345). A
  migration file takes `grant_roles` with `rename: {old: new}` and `drop: [names]`; on the system
  database it renames or drops the role of every stored grant (a rename that would duplicate a
  grant the assignee already holds removes the duplicate), then rotates the version tokens. Other
  databases and `migrate_dataset` get no grant operations. A drop of a renamed name, a chain, a
  self-rename, a name renamed twice or an empty name is refused when the file loads. See "A model
  round renames or drops a role" in the migration how-to.
- **Stale grants reported at start-up** (#307, #345). After `migrate_shared`, the service warns
  for each tenant whose grants name an undefined `(level, role)` and for each tenant no grant
  administers; a store failure or an undecodable record is logged at ERROR. Start-up never stops.
  `AccessRules` gains `undefined_roles` and `administered`.

### Changed
- **A lone `dct:hasPart` role to the collection's own class now fixes `member_class`**
  (`converter-hardening`, #260). A reference collection whose only `dct:hasPart` role to a
  converted class points at itself becomes a collection of collections: its own class is its
  member class. Beside a role to another class, or when another collection in its class
  hierarchy fixes a member class, the self-role stays nesting, as before. A model that drew a
  lone self-role to mean nesting now gets a `member_class` and refuses `nests` data after
  regeneration: draw the member class instead. See "A reference collection's member class" in
  the UML conventions.
- **A roles file that gives a key twice in one entry now stops the service at start**
  (`converter-hardening`, #258). `load_role_definitions` reads through the same reader as the
  workflow files, so a repeated key is an `InvalidRoleDefinition` naming it; before, the last
  value silently won.

### Fixed
- **Schema modules that import each other now generate Python that loads** (#208). `rp-generate`
  used to refuse them: the `[0.8.1]` entry on the Python import check describes the run that
  failed on two modules that import each other. Now the names a module only annotates are imported
  under `if TYPE_CHECKING:`, and the package's `__init__.py` binds them and rebuilds the classes, so
  either module can be imported first. A target with no such modules is written as before. A cycle
  that needs a class of the other module while it loads (a parent class, a default instance, a
  union alias) is still refused, naming the modules and classes: put those classes in one module, or
  break the cycle. Import the package, not a module by path, and a class from its own module or the
  root module.
- **Role definitions are read as UTF-8 whatever the locale** (#258); a byte that is not UTF-8
  is an `InvalidRoleDefinition`, not a `UnicodeDecodeError`.
- **`rp-uml2linkml` refuses workflows the service would refuse at start** (#259): it runs the
  library's own start-up check on the files it is about to write, and moves nothing (exit 1).
- **`rp-uml2linkml` names every read and write failure instead of a traceback** (#229): a
  missing model file, an unreadable or corrupt `.qea`, and an `--out` that cannot be written
  are one `rp-uml2linkml:` line each, exit 2. Reading a `.qea` no longer creates `-shm` or
  `-wal` files beside it, and an interrupted write leaves no report in `--out`.

## [0.11.0] - 2026-11-24

### ⚠ BREAKING
- **The UML converter writes explicit `required` and `multivalued` flags in a `slot_usage` whose
  limits differ** (`consumer-gap-fixes`, #304). A class that narrows an inherited `0..*` role to
  `1` now carries `multivalued: false` (and `required: false` for a `0..1` under a `1..1`), so
  `unique_key` can name it; before, the omitted flag inherited the parent's `true`. Regenerate
  converted schemas: every usage of a slot whose limits differ gets the explicit flags.
- **`Tenancy` takes `rules`, and `set_grants` refuses an undefined or system-only role**
  (`consumer-gap-fixes`, #306). `Tenancy(...)` has a new required keyword `rules: AccessRules`
  (the toolkit's own composition root passes its rules; a consumer that builds `Tenancy` directly
  must pass them). `Tenancy.set_grants` now runs `rules.validate_grants` after reading the record,
  so it refuses what `PUT …/grants` refuses (`UnknownRole`, `InvalidGrant`); the route no longer
  validates on its own and its 422 `invalid-body` answer is unchanged. Stored grants are not
  migrated: a set that drops a stored bad role is accepted. See "Grant and prohibit" in "Control
  access".

### Added
- **Absence filter** (`consumer-gap-fixes`, #312). `Session.find(cls, slot=None)` and the listing
  parameter `?absent=<slot>` (repeatable) match the aggregates with no value for the slot, and
  combine with every other filter; the listing's `total` counts them. A `None` inside a list is a
  `ValueError`. A slot with an `ifabsent` default is never absent. `Filter` and `Condition` gain
  `absent`. See "Listings and paging" in the HTTP API reference.
- **`state_iri` is public** (`consumer-gap-fixes`, #311). A consumer imports it from
  `rdf_persistence` to build a workflow state IRI, as the workflow how-to shows.
- **An aggregate validator reads a referenced aggregate** (`aggregate-guards` stage 1, #305,
  #334). `await reader.aggregate(iri)` returns the generated model as the transaction leaves it,
  or None when it is missing, removed earlier in the transaction, or not readable by the writer.
  A read pins the aggregate's version: the commit fails as a `Conflict` naming it if it changed
  meanwhile. See "Control access".

### Changed
- `Session.find(cls, slot=None)` now matches the aggregates with no value for the slot; it matched
  nothing before.
- `absent` is a reserved listing name, like `limit`, `offset` and `sort`: a model slot named
  `absent` can no longer be filtered or sorted on in a listing. Rename the slot.

## [0.10.0] - 2026-11-24

### ⚠ BREAKING
- **A slot over an abstract aggregate root is now generated as an IRI** (#303, #314). In a
  consumer's generated code such a slot changes from the embedded class to `str` (Python),
  `string` (TypeScript) and `sh:nodeKind sh:IRI` (shapes); the runtime mapper reads it as an IRI.
  No valid instance could have used the embedded form. An abstract root whose concrete kinds
  declare different identifier slots is now refused. See "Fixed" below for the cause.

### Added
- **Value modules for never-stored domain values** (`domain-values-and-fixes`, #301, #313). A
  fourth module kind, `module_kind: value`, generates the classes and enums that pure domain logic
  returns (a status, a finding, a report) into `<pkg>.domain.generated[.<group>]`. Their classes
  skip the stored-class rules. A domain or technical module may import a value module; a value
  module may import only domain, value and toolkit modules. A value class is never a root, and no
  stored class holds one; a stored class may use a value enum. A technical target that imports a
  value module gets its classes from the value package. See "Value modules" in "Model to code".
- **`expected_version` and `matched_version` are public** (#300, #316). A consumer's own route
  imports them from `rdf_persistence` and reads `If-Match` with the toolkit's rules: one strong
  tag gives its version; a missing header, a list or `*` gives 428; a weak tag gives 409.

### Fixed
- **A slot over an abstract aggregate root is a reference** (#303, #314). The abstract root had
  no identifier slot of its own (its concrete kinds take one from `Described`), so the generators
  read the slot as inlined. `load_schema` and `apply_defaults` now give the abstract root its
  kinds' identifier slot, so the runtime and every generator agree.
- **The testkit and the context honour `slot_usage`** (#302, #315). The aggregate strategy draws
  the value an `equals_string` or `equals_string_in` narrowing fixes. A class whose `slot_usage`
  changes a slot's `multivalued` gets a type-scoped JSON-LD term, so framing returns a list where
  the class holds one (and one value where it holds one). This also fixes the framed JSON the API
  serves for such a class.

> **On upgrade:** run `rp-generate` and commit the output. Code that built the embedded class for
> a slot over an abstract root now passes the referenced aggregate's IRI. The context can gain
> type-scoped terms for classes that narrow `multivalued` in `slot_usage`.

## [0.9.0] - 2026-11-22

### Added
- **Aggregate validators: a consumer's rules on any root's writes** (`aggregate-validators`).
  `install_service(aggregate_validators=...)` and `ServiceKit` take rules keyed by a schema class.
  They are checked at start-up: the key must be a class, not a mixin and not a toolkit class, and a
  root must derive from it. The write guard runs them last, on the old and new aggregate, with an
  `AggregateReader` that answers the classes of a member the writing caller may read. A refusal
  (`InvalidBody`, 422) stops the write before anything is stored. A rule that refuses the tenant
  root on create leaves no database or bucket. `AggregateValidator` and `AggregateReader` are
  exported. To support this, `open_session`, `Tenancy.tenant_session` and the session take an
  optional `may_read` check (`Session.may_read`); existing calls keep working. See "Enforce
  your own rules on aggregate writes" in "Control access".
- **`rp-uml2linkml` converts drawn role definitions and workflows** (`uml-roles-and-workflows`,
  #245 parts 2 and 3). Role definitions drawn as EA objects become the roles file that
  `load_role_definitions` reads. Each Statechart becomes `workflows/<name>.workflow.yaml`, which
  `load_workflow` reads; a transition's roles must be drawn role definitions. Constructs the
  converter does not support fail the run and name the node, diagram or transition. Workflow files
  are staged and read back before anything moves, and the consumer's other files in `workflows/`
  are kept. See "UML conventions".
- **`Relay.paused()`** holds the event relay still: committed activities stay pending while the
  block is open, and the relay runs one round after it.
- **The event-bus conformance suite can poll faster:** `run_case(..., poll_seconds=...)`.

### Fixed
- **A new tenant's root may own parts** (#276, #288). Tenant create answered
  `422 <part>.id: Field required` for a root owning a part. It now mints each owned part's IRI,
  nested parts included, from the part template, as an ordinary create does. A part that names its
  own `id` in the create body is refused with 422.
- **A business identifier on `dcterms:identifier` is accepted** (#277, #289). The toolkit's `id`
  slot shares the property and gave every class shape a property shape asking for an IRI, so a
  string identifier was refused as "not an IRI". The identifier slot no longer takes part in
  property resolution; the node itself stays `sh:nodeKind sh:IRI`.
- **A module's own slot wins over a toolkit slot of the same name** (#278, #289). A module slot
  named `version` (`dcat:version`) resolved to the toolkit's internal `version` depending on import
  order, so a value was dropped silently or every write was refused. Every view now keeps the
  application's slot when no toolkit class carries the toolkit's one. When a toolkit class does
  carry it, the clash is a hard-check problem, `toolkit_slot_name`, that names both definitions.
- **`rp-uml2linkml` fixes `member_class` only below an abstract collection** (#274, #287). An
  abstract reference collection whose concrete subclasses draw their own `dct:hasPart` role keeps
  the toolkit's `has_part`; each subclass fixes its own member class. Before, the two fixed values
  contradicted each other and `rp-generate --check` failed. A subclass member class that does not
  descend from the parent's is a `toolkit_slot` problem.

### Changed
- **Shapes are parsed once per process** (`api`). A second `Documents` over the same shapes reuses
  the parsed triples (keyed by their digest), and the warm-up runs once per process: building the
  toy service takes about a third of the time it did.

> **On upgrade:** run `rp-generate` and commit the output. The shapes change for every class
> (no `id` property shape), and so can the context and the lock. A schema that reuses the name of
> a slot a toolkit class carries now fails the hard check (`toolkit_slot_name`), so rename the
> slot. Tenant-create bodies must leave part `id`s out.

## [0.8.1] - 2026-11-21

### Fixed
- **A subclass whose `is_a` parent is in another module imports** (#242, #249). The parent is now
  the first Python base wherever it is declared; before, an imported parent came after the mixins it
  already has, and the module failed to import (no consistent MRO). In existing output, only a class
  whose parent sits in another module changes its base order, and with it its field order.
- **A schema class named like a library name no longer shadows it** (#243, #249). Generated modules
  import the capitalised `pydantic`, `typing`, `decimal` and `enum` names under `_` aliases
  (`_Field`, `_Optional`, `_BaseModel`, `_Decimal`, `_Enum`, …), so a class named `Field` or
  `Optional` is safe. The unused `LinkMLMeta` class is no longer generated. Regenerating changes
  every generated module; nothing outside them refers to the new names.
- **`rp-generate` checks the Python it writes** (#249). A run imports every generated module, and
  `rp-generate --check` also runs mypy over the generated packages; either failure names the module
  (or file and line) and the error, and the run exits 1. A run that used to report "no problems"
  for unimportable output now fails, including two modules that import each other (#208). mypy
  joins the `generate` extra; `make check-generated` type-checks too.
- **A dependent record of a root the same commit removes is refused** (#226, #251). Adding or
  replacing a dependent record (such as a comment's `has_target`) on a root the commit also removes
  raises `Conflict`, naming the record and the root, before anything is sent. Before, depending on
  the order, the record was dropped and reported as "removed by someone else", or stored dangling.
- **`assert_public_imports` guards `rdf_persistence_generation` too** (#200, #251): any submodule
  other than the package, its `testkit` and that testkit's plugins is refused and named.
- **`rp-uml2linkml` carries a collection's member class and a package's module kind** (#241, #245
  part 1, #247). A reference collection's `dct:hasPart` role to another converted class becomes its
  `member_class`; roles to two different classes fail the run. A package's `module_kind` tagged
  value becomes the module's annotation (`domain` when absent); an unknown value, or merged packages
  with different kinds, fail the run. See "UML conventions".

## [0.8.0] - 2026-11-21

### Added
- **`rp-uml2linkml`: generate LinkML modules from a UML class model** (`uml-to-linkml`, #196). It
  reads an Enterprise Architect `.qea` model, applies the toolkit's rules (tenant and abstract roots,
  the toolkit's mixins and shared slots, tagged values as annotations and unique keys) and writes
  the schemas with a report of what it left out. See the how-to "Generate the model from UML" and
  the reference "UML conventions".
- **Nested reference collections** (`nested-collections`, #198). The `nests` slot lets a collection
  hold collections of its own kind; a save that makes a nesting cycle is refused, and
  `members(collection, deep=True)` reads the items of the whole tree. The member class of a
  collection that another one nests cannot change. `WriteGuard.prepare` takes a keyword-only
  `context: GuardContext`, so a write guard can rely on the versions it read.
- **Refuse deleting a referenced aggregate** (`delete-refuses-referenced`, #201). A class annotated
  `rp_on_referenced_delete: refuse` cannot be removed, by `session.remove` or the generic
  `DELETE`, while another aggregate points to it: the session raises `InUse`, naming the referrers,
  and the API answers `409` with the `in-use` problem type. A collection cascade over such a member
  is refused too. Without the annotation, deletion behaves as before.
- **Unique keys where absent values count as equal** (`unique-key-nulls-equal`, #202). A
  tenant-scoped unique key may set the LinkML field `consider_nulls_inequal: false`: an absent key
  slot then counts as one value, in the key guard and in `key_duplicates()`. Other scopes keep
  refusing the option.
- **A case-insensitive contains filter on listings** (`listing-contains-filter`, #203):
  `Session.find` takes the `Contains` operator, and the generated API offers a `<slot>~` parameter
  for every text slot; on any other slot it answers `400 bad-query`.
- **`testkit.open_event_stream`** (`testkit-event-stream`, #204) opens a tenant's event stream
  in-process for tests. The toolkit's lifespan sets `app.state.rp_lifespan_started` while it runs.

### Changed
- **BREAKING: reference collections state members with `dct:hasPart`** (`collection-has-part`, #199).
  The slot and field `had_member` (`prov:hadMember`) of `ReferenceCollection` is now `has_part`
  (`dcterms:hasPart`), in Python, JSON, TypeScript and the API: the listing filter `had_member`
  becomes `has_part`, and the sort keys `had_member` and `-had_member` become `has_part` and
  `-has_part`. `vocabulary.HAD_MEMBER` is now `vocabulary.HAS_PART`; there is no alias.
  - The toolkit's own schema goes to version 3. Its migration rewrites the stored members of every
    collection at start-up and on restore of a dump at version 2. Every version token is rotated
    once by the upgrade, so a client that holds one re-reads before it replaces, or the replace
    answers 409.
  - A consumer whose lock names a collection class migrates in three steps. (1) Raise the `version:`
    of your schema. (2) Run `rp-generate`: it drafts `<old>__<new>.yaml` with one
    `DROP <http://www.w3.org/ns/prov#hadMember>` step per collection class. (3) Keep or delete that
    step, since it matches nothing after the toolkit's 2 to 3 step, and commit the file and the
    lock. Without the raised version, `rp-generate` refuses and names the class. A consumer with no
    locked collection class only regenerates.
  - The mixin's class IRI changes from `prov:Collection` to `dcmitype:Collection`. The JSON-LD term
    `ReferenceCollection` and the target of the mixin's shape change; no stored data does, because
    no graph is typed with the mixin.
  - To state `dct:hasPart` elsewhere in a model, reuse the toolkit's `has_part` slot instead of
    declaring another slot with `slot_uri: dcterms:hasPart`.

## [0.7.0] - 2026-11-19

### Changed
- **BREAKING: a target's kind is derived from its modules, and its package must sit in a folder that
  kind allows** (`target-kind-from-the-model`). A target is `technical` when every module it
  generates is annotated `module_kind: technical`, and `domain` otherwise. The `kind` key of
  `[[tool.rp-generate]]` is gone, and an entry that still has it is refused as an unknown key. Rule
  `TARGET_KIND` now applies to every target, a consumer's included: the package has `domain` (a
  domain target) or `services`, `adapters` or `entrypoints` (a technical one) before `generated`,
  and a target that generates technical modules beside others fails, naming them. The toolkit's own
  theme check stays for its own targets. The toy library and the getting-started example moved to
  `domain/generated/`.
  - Migrate in three steps. (1) Package: change each `package` to
    `<your package>.<layer>.generated`, for example `app.generated` to `app.domain.generated`, and
    move the generated folder (`python`, `diagrams`) to match. (2) The `kind` key: delete it from
    every entry. (3) A technical module: annotate it `module_kind: technical` and put it in a target
    of its own whose package is in `services`, `adapters` or `entrypoints`; a technical module left
    unannotated is derived as `domain`, and the error says to annotate it. Then run `rp-generate`.

- **BREAKING: the domain model is generated per theme** (`domain-model-per-theme`). Each theme that
  owns domain concepts has its own `<theme>.domain.generated` package, and seven modules moved out
  of `rdf_persistence.core.domain.generated`:
  - `rp_access`, `rp_tenancy`: `rdf_persistence.core.domain.generated.<module>` →
    `rdf_persistence.access.domain.generated.<module>`
  - `rp_provenance` → `rdf_persistence.provenance.domain.generated.rp_provenance`
  - `rp_files` → `rdf_persistence.files.domain.generated.rp_files`
  - `rp_collections`, `rp_discussion`, `rp_workflow`:
    `rdf_persistence.core.domain.generated.<module>` →
    `rdf_persistence.collaboration.domain.generated.<module>`

  `rdf_persistence.core.domain.generated` keeps `rp_core` and `rp_annotations`;
  `rdf_persistence.core.domain.generated.rp`, the module that re-exported every class, is gone. The
  names exported from `rdf_persistence` are the same objects (148): only a deep import of a moved
  path breaks, with `ModuleNotFoundError`, and no old path keeps a re-export shim. The combined
  `shapes.ttl`, `context.jsonld` and frames stay in `core/domain/generated/` and are the ones to
  load; the new theme targets write partial copies beside their classes, which are not loaded.
  `rp_tenancy` generates in `access`, and `themes-ordered` ranks `files` above `provenance`. A
  consumer's generated code does not change; run `rp-generate` once and rewrite any deep import of
  a moved path.
- **A module beside the root that names another package is imported from it**
  (`domain-model-per-theme`). The generator imports a module in the root's folder from its own
  `python_package` when that differs from the root's, and on the toolkit's run checks that a toolkit
  target generates that package.
- **A stored file is recognised by `class_uri: rp:StoredFile`, not by the class name `StoredFile`**
  (`domain-model-per-theme`). A consumer's own stored-file mixin must declare that `class_uri`, or
  mix in the metamodel's `StoredFile`.

## [0.6.0] - 2026-11-19

### Added
- **Imports between generation targets** (`thematic-structure`): a schema that imports a module of
  another target, where that module declares `python_package`, imports its classes from
  `<python_package>.<module>` and does not generate them again; the manifest lists the imported
  YAML as an input. A module without `python_package` is generated as before.
- **A toolkit target's folder follows its kind** (`thematic-structure`): in the toolkit's own run,
  rule `TARGET_KIND` also refuses a target whose `package` does not have `domain` (for a `domain`
  target) or `services`, `adapters` or `entrypoints` (for a `technical` one) before `generated`,
  and a theme of the library (`rdf_persistence.<theme>.<layer>.generated`) before that layer.
  `rdf_persistence.testkit` and `rdf_persistence_generation` are exempt. A consumer's run is not
  checked.

### Changed
- **The library is organised in thirteen themes** (`thematic-structure`). Every module moved from
  `rdf_persistence/{domain,services,adapters,entrypoints}/` to
  `rdf_persistence/<theme>/<layer>/`: `core`, `iris`, `schema`, `files`, `provenance`,
  `persistence`, `migrations`, `access`, `tenancy`, `events`, `collaboration`, `messaging` and
  `api` (the map: `docs/modules/ROOT/pages/architecture/index.adoc`, "Where a module lives"). The names of `rdf_persistence`
  are the same objects (148 once `mint_aggregate_iri` is removed, see Removed); only a deep import
  of an old module path breaks, with `ModuleNotFoundError`, and no old path keeps a shim:
  `rdf_persistence.services.session`, `rdf_persistence.services.messagebus`,
  `rdf_persistence.services.{events,event_hub,event_stream,relay}`,
  `rdf_persistence.services.{collaboration,discussion,reference_collections,transitions,workflows,write_guards}`,
  `rdf_persistence.adapters.redis_events` or `rdf_persistence.entrypoints.kit` are gone. The
  metamodel's generated package moved from `rdf_persistence.domain.generated` to
  `rdf_persistence.core.domain.generated`.
- **The technical schemas are split by theme** (`thematic-structure`). `model/technical/{service,
  settings,telemetry,templates,wire}/` are now `model/technical/<theme>/rp_<theme>_<layer>.yaml`
  (`rp_<theme>_settings.yaml` or `rp_<theme>_templates.yaml` for a non-served group), each generated
  into `rdf_persistence/<theme>/<layer>/generated/` (a group into `generated/settings/` or
  `generated/templates/`; `testkit` is unchanged). The
  top-level names are unchanged; a deep import moves:
  - from `rdf_persistence.services.generated.service.rp_service`: `ServiceSettings`, `IriPolicy`,
    `IdSpec`, `IdKind` to `rdf_persistence.iris.services.generated.rp_iris_services`; `Page`,
    `Filter`, `ListRequest`, `Condition`, `ListPlan`, `AggregateHead` to
    `rdf_persistence.persistence.services.generated.rp_persistence_services`; `Migration`,
    `MigrationStep` to `rdf_persistence.migrations.services.generated.rp_migrations_services`;
    `VerifiedCaller`, `GrantSet`, `CallerAccess`, `AccountSummary` to
    `rdf_persistence.access.services.generated.rp_access_services`; `TenantDump`, `TenantSummary`
    to `rdf_persistence.tenancy.services.generated.rp_tenancy_services`; `EventEnvelope` to
    `rdf_persistence.events.services.generated.rp_events_services`; `Referrer`, `ReferrerList`,
    `MemberList` to `rdf_persistence.collaboration.services.generated.rp_collaboration_services`;
    `TenantCreate`, `LabelUpdate`, `Authorised`, `Problem`, `ProblemKind`, `ProblemSlug` to
    `rdf_persistence.api.entrypoints.generated.rp_api_entrypoints`;
  - from `rdf_persistence.services.generated.settings.rp_settings`: `HttpSettings` to
    `rdf_persistence.core.services.generated.rp_core_services`; `LimitSettings` to
    `rdf_persistence.persistence.services.generated.settings.rp_persistence_settings`;
    `JwksSettings` and `DirectorySettings` to
    `rdf_persistence.access.services.generated.settings.rp_access_settings`; `EventSettings` to
    `rdf_persistence.events.services.generated.settings.rp_events_settings`; `SseSettings` and
    `ToolkitSettings` to `rdf_persistence.api.entrypoints.generated.settings.rp_api_settings`;
  - `LogContext`, from `rdf_persistence.services.generated.telemetry.rp_telemetry`, to
    `rdf_persistence.core.services.generated.rp_core_services`; the SPARQL term bundles, from
    `rdf_persistence.services.generated.templates.rp_templates`, to
    `rdf_persistence.schema.services.generated.templates.rp_schema_templates`, and
    `IriTemplateVariables`, `IriParts` to
    `rdf_persistence.iris.services.generated.templates.rp_iris_templates`;
  - from `rdf_persistence.adapters.generated.rp_wire`: the `Zitadel*` records, `JwtClaims`,
    `DiscoveryDocument` and `BadRequestMeans` to
    `rdf_persistence.access.adapters.generated.rp_access_adapters`; `FusekiDatasetList` and
    `FusekiDataset` to `rdf_persistence.persistence.adapters.generated.rp_persistence_adapters`.
- **The served types come from eight schemas** (`thematic-structure`). `/openapi.json` is
  unchanged. `rp_service.ts`, which every consumer's TypeScript output carries, holds the same
  declarations in a new order: that of the served schemas (`iris`, `persistence`, `migrations`,
  `access`, `tenancy`, `events`, `collaboration`, `api`).
- **A consumer's generated code imports `RpModel` from `rdf_persistence`** (`thematic-structure`),
  where it named `rdf_persistence.domain.base`. Its freshness check fails once after the upgrade:
  run your regenerate command.
- **`FusekiStore` is built on `SparqlProtocolStore`** (`thematic-structure`), a base in
  `rdf_persistence.persistence.adapters.sparql_protocol` that holds the SPARQL 1.1 Protocol;
  neither is a new public name, and `FusekiStore` behaves and is built as before. Its error
  messages name its `service` ("Fuseki"), so they read as before.
- **BREAKING for log readers: logger names follow the new module paths** (`thematic-structure`).
  Each module logs under `__name__`, so a configuration on an old name no longer matches; one on
  `rdf_persistence` still does. Old → new:
  `rdf_persistence.adapters.fuseki` → `rdf_persistence.persistence.adapters.sparql_protocol`;
  `adapters.redis_events` → `events.adapters.redis_events`; `adapters.s3` → `files.adapters.s3`;
  `adapters.zitadel` → `access.adapters.zitadel`; `entrypoints.kit` → `api.entrypoints.kit`;
  `entrypoints.problems` → `api.entrypoints.problems`; `services.file_removal` →
  `api.services.file_removal`; `services.iri_policy_guard` → `tenancy.services.iri_policy_guard`;
  `services.messagebus` → `messaging.services.messagebus`; `services.migration_runner` →
  `tenancy.services.migration_runner`; `services.relay` → `events.services.relay`;
  `services.session` → `persistence.services.session`; `services.sweep` →
  `tenancy.services.sweep`; `services.tenancy` → `tenancy.services.tenancy`;
  `services.tenant_dump` → `tenancy.services.tenant_dump`; `services.tenant_sweep` →
  `tenancy.services.tenant_sweep` (each under `rdf_persistence.`).
- **The store's 400 log line** (`thematic-structure`): "Fuseki refused a request with 400" is now
  "A SPARQL Protocol store refused a request with 400", under the logger
  `rdf_persistence.persistence.adapters.sparql_protocol`. `BAD_QUERY_MESSAGE` and `UNREADABLE` are
  no longer in the new module, and no old module keeps them (see Removed).
- **`error.type` names the new module** (`thematic-structure`): the attribute is the exception's
  module and class, so `rdf_persistence.domain.exceptions.Conflict` is now
  `rdf_persistence.core.domain.exceptions.Conflict`, and so for every toolkit exception. A
  dashboard or alert that matches the old value must change.
- **The documentation is restructured** (#180, #182) into a tutorial, a user manual, guides and
  the specification; `howto/adopt.adoc` is split into `user-manual/*` pages (its old address
  redirects), and `make check-docs` resolves every `xref` and its anchor.
- **`rp-generate --help` names the real configuration keys** (#182), and the description of
  `max_document_nodes` says what it limits. The tests' example IRI policy is generic.

### Removed
- **BREAKING: the four generator testkit shims** (`generator-package`, #165). The modules
  `rdf_persistence.testkit.{freshness,conformance,roundtrip,strategies}` are gone, and so are the
  names `Conformance`, `conformance_problems`, `round_trip` and `aggregate` of
  `rdf_persistence.testkit`: an import of an old path fails with `ModuleNotFoundError`. Use
  `rdf_persistence_generation.testkit.*` (`pytest_plugins =
  ["rdf_persistence_generation.testkit.freshness"]`). `assert_isomorphic` stays in
  `rdf_persistence.testkit.graphs`. The contract `library-never-imports-the-generator` now has no
  ignored edge.
- **BREAKING: `rdf_persistence.domain.base`, `rdf_persistence.adapters.fuseki` and
  `mint_aggregate_iri`** (`thematic-structure`). No release ever shipped them as deprecated: they
  are removed in the release that ships the move, with no deprecation period.
  - `rdf_persistence.domain.base` is gone (`ModuleNotFoundError`), and with it the `domain/` and
    `adapters/` folders at the top of the package. `RpModel` is the same class: import it with
    `from rdf_persistence import RpModel` (it is defined in `rdf_persistence.core.domain.base`). A
    consumer's old generated code that names `rdf_persistence.domain.base` fails at import: run
    your regenerate command. The model guard still names a class derived from the old path.
  - `rdf_persistence.adapters.fuseki` is gone: import `FusekiStore` from `rdf_persistence`, or from
    `rdf_persistence.persistence.adapters.fuseki`. The module's other names are not re-exported:
    the SPARQL Protocol constants (`SPARQL_QUERY`, `SPARQL_UPDATE`, `RESULTS_JSON`, `GRAPH_PARAM`)
    are in `rdf_persistence.persistence.adapters.sparql_protocol`; `BAD_QUERY_MESSAGE` and
    `UNREADABLE` have no module that holds them any more.
  - `mint_aggregate_iri` is removed with its top-level export, so `rdf_persistence.__all__` holds
    148 names. Call `Iris.mint_aggregate` on the service's `Iris`
    (`DEFAULT_IRIS.mint_aggregate(tenant, cls_type="", rp_path=path)` mints the same IRI).
- **The eleven IRI wrappers that only called `DEFAULT_IRIS`** (`thematic-structure`), from
  `rdf_persistence.services.iris` (none was a top-level name): `mint_tenant_iri`, `tenant_iri`,
  `aggregate_iri`, `is_aggregate_iri`, `is_aggregate_graph_iri`, `is_loaded_graph_of`,
  `mint_part_iri`, `loaded_graph_iri`, `tenant_resource_name`, `principal_iri` and the helper
  `_default_iris`. Call the `Iris` of the service instead (`mint_tenant`, `tenant`, `aggregate`,
  `is_aggregate`, `is_aggregate_graph`, `is_loaded_graph`, `mint_part`, `mint_loaded_graph`,
  `resource_name`, `principal`). `Iris.resource_name` takes the tenant's IRI, not its id, and reads
  the id through the policy, so it is stricter than `tenant_resource_name(prefix, id)`; a bad tenant segment is refused by `ServiceSettings` (`ValidationError`), where a wrapper raised
  `InvalidIri`. The twelve layout functions that no policy changes stay, in
  `rdf_persistence.iris.domain.layout`.

### Fixed
- **The generator's guards are harder to fool** (#164): the check that library tests never load
  the generator reads every form of `pytest_plugins`, `__import__` and `importorskip`;
  `rp-generate --list-python-folders` works without `linkml` installed; the freshness report names
  a stale generator module once, with the targets it affects, instead of once per target.

## [0.5.0] - 2026-11-18

### Added
- **A generation target declares its `kind`** (`technical-models`): the optional `kind` key of a
  `[[tool.rp-generate]]` entry is `domain` or `technical`; `rp-generate` fails, naming the target
  and the module, when a technical target holds a module not annotated `module_kind: technical`,
  or a domain target holds one annotated `technical`. A target without `kind` generates as before.
- **The toolkit's deployment values are settings** (`technical-models`): `HttpSettings`,
  `JwksSettings`, `DirectorySettings`, `EventSettings`, `SseSettings` and `LimitSettings`, held
  together by `ToolkitSettings`, are generated from `model/technical/settings/rp_settings.yaml` into
  `rdf_persistence.services.generated.settings` and exported from `rdf_persistence`. Every value
  defaults to the one the toolkit used before, with bounds (a zero timeout, a shared-secret
  algorithm or a leeway outside 0 to 300 seconds is refused). Each adapter and service takes its
  group as a constructor argument; `ServiceKit` and `install_service` take `toolkit=` and hand each
  object it builds its group.
- **`settings_from_env`** reads any generated settings model, `ToolkitSettings` included, from
  environment variables (`RP_HTTP__READ_TIMEOUT_SECONDS=60`), validated once through the model. It
  needs the new `settings` extra (`rdf-persistence[settings]`, pydantic-settings); importing the
  toolkit reads no variable and loads no dotenv file.
- **Generation: `default_instance` and list defaults** (`technical-models`): a slot annotated
  `default_instance: 'true'` defaults to a fresh instance of its range class (checked by a hard
  rule: the range must be a class that can be built with no argument and be declared first); the
  `ifabsent: string(a, b, ...)` of a multivalued slot is generated as the list `['a', 'b']`, where
  the stock generator wrote the one string.
- **`fill_terms` and `fragment_terms`** (`rdf_persistence.domain.sparql`): they fill a query
  template from a bundle of `SparqlTerm` fields and render a fragment from one.
- **Generation: `field_name: slot`** (`technical-models`): a slot annotated `field_name: slot` (a
  `GenerationAnnotation`) is named after the slot in Python and in the JSON-LD context, and keeps its
  alias. Every other field keeps its name.
- **Generation: `python_import`** (`technical-models`): a LinkML type annotated `python_import`
  with a module name, together with `repr`, generates its field as the `repr` class imported from
  that module.
- **Four more RDF representations** (`manual-revision-notes`): a route that answers one aggregate
  also serves N-Triples, N-Quads, TriG and RDF/XML, chosen by `Accept`; a listing stays JSON and
  JSON-LD. RDF/XML is 406 for a predicate with no XML local name or a value XML 1.0 cannot hold,
  and on a create or replace that 406 comes before anything is written. The LinkML `RdfFormat`
  enum declares each serialisation's media type.
- **`If-Match` takes `*` and a list of tags** (`manual-revision-notes`, RFC 9110 §13.1.1).
- **The token verifier's algorithms and leeway are configurable** (`manual-revision-notes`):
  RS, PS and ES 256 to 512 and EdDSA by default, `none` and shared-secret algorithms always refused,
  with a leeway on `exp` and `nbf` (about 30 s by default); through `JwksSettings` since
  `technical-models`. Each key is bound to the token's algorithm, and only signature keys verify.
- **Tracing through the OpenTelemetry API** (`otel-observability`): spans around every store call,
  the commit, the migrations, both sweeps, the relay rounds and the message bus's handlers and
  observers. They are no-ops until the application installs a provider; a span records an
  exception's type, never its message. `opentelemetry-api>=1.44,<2` is a declared dependency.
  `RedisEventBus(middlewares=...)` lets the application add FastStream's broker telemetry. The
  how-to "See what the toolkit is doing" (`howto/observability.adoc`) shows the set-up.
- **One log context** (`otel-observability`): `LogContext`, generated from
  `model/technical/telemetry/rp_telemetry.yaml`, names every log attribute after the OpenTelemetry
  semantic conventions (`db.*`, `error.type`, `messaging.*`) plus an `rp.*` namespace.
- **The generator is its own top-level package** (`generator-package`): `rdf_persistence_generation`,
  shipped in the same wheel behind the `generate` extra. The library never imports it, and the
  generator has its own unit, feature, integration and end-to-end tests (`make test-generator`).
- **The metamodel says where its classes live** (`generator-package`): each toolkit schema module
  declares `python_package`, and `rp.yaml` its `public_package`; the generator reads them in place
  of two hard-coded constants and checks them with two hard rules.
- **Decision records** (`manual-revision-notes`): ADR-001 to ADR-005 (own SPARQL client, own JWKS
  cache, FastAPI rather than connexion, signing algorithms, representations), and a contract test
  of every operation against the served OpenAPI (schemathesis).

### Changed
- **A `SparqlTerm` model field refuses a raw `str`** (`technical-models`): a field of that type
  raises a `ValidationError` when built with a plain string, before any query text is made. Build
  the term with the `domain.sparql` factories.
- **`ZitadelUserState` is a generated enum** (`technical-models`): the six user states of a Zitadel
  answer. A user state outside the six makes the directory answer unreadable
  (`IdentityUnavailable`) where the adapter accepted any string before.
- **`[[tool.rp-generate]]` keys are unchanged** (`technical-models`): the keys of a target are read
  as before; `field_name: slot` (Added) is the only new way to name a field after its slot.
- **BREAKING for a deployment that sets such a value: the settings are bounded tighter**
  (`technical-models`). Every duration is at most one year (31,536,000 seconds; an infinite or
  larger value is refused), `unknown_kid_cooldown_seconds` is at least 1 second (it was 0.001),
  and `JwksTokenVerifier` refuses a cooldown longer than `ttl_seconds`. A deployment that keeps the
  defaults is not affected. `settings_from_env` no longer repeats the input value in a
  `ValidationError`.
- **BREAKING: the testkit's records moved to `rdf_persistence.testkit.generated`**
  (`technical-models`). `ClassShape`, `SlotShape`, `ContainerMarker`, `Violation`, `MachineUser`,
  `ZitadelProject`, `ZitadelServer`, `ExecResult`, `FusekiServer` and `GarageServer` are generated
  from `model/technical/testkit/rp_testkit.yaml` and are imported from
  `rdf_persistence.testkit.generated.rp_testkit`, no longer from
  `rdf_persistence.generation.generated.rp_generation`; there is no shim. A new `FieldFlags`
  record (`required`, `multivalued`) is what the model-shape test compares. `ConstraintCase`,
  `ConstraintKind` and `GenerationTarget` stay in `rp_generation`.
- **BREAKING: the per-value keywords and constants the settings replace are removed**
  (`technical-models`). A caller that passes an old keyword gets a `TypeError` from every constructor, except `bootstrap`,
  which takes dependencies by keyword: `bootstrap(limit=...)` raises `ValueError` ("no handler or
  observer names the dependency limit"), or binds to a handler that declares a `limit` dependency.
  One that imports an old constant gets an `ImportError`. Pass the group instead:
  - `JwksTokenVerifier(algorithms=, leeway_seconds=)` is now `jwks=JwksSettings(allowed_algorithms=,
    leeway_seconds=, ...)`;
  - `RedisEventBus(stream=, retention=, claim_idle=)` is now `events=EventSettings(stream=,
    retention_seconds=, claim_idle_seconds=, ...)`;
  - `Relay(interval=, publish_timeout=)` is now `events=` (`relay_interval_seconds`,
    `publish_timeout_seconds`), and `EventHub(max_queue=)` is `events=` (`hub_queue_size`);
  - `MessageBus(limit=)` and `bootstrap(limit=)` are now `limits=LimitSettings(max_messages=)`;
  - `Mapper(max_roots=)` and `UnitOfWork(max_roots=)` are now `limits=LimitSettings(max_roots=)`
    on the `Mapper`; `UnitOfWork` reads it from the mapper and takes no limit of its own;
  - `add_events_route(access_ttl=, keep_alive=, resume_window=, max_lifetime=)` is now
    `sse=SseSettings(access_ttl_seconds=, keep_alive_seconds=, resume_window_seconds=,
    max_lifetime_seconds=)`;
  - `FusekiStore`, `JwksTokenVerifier`, `ZitadelIdentity` and `S3FileStore` take `http=HttpSettings(...)`
    (connect and read timeouts, attempts), and `ZitadelIdentity` also `directory=DirectorySettings(page_size=)`;
  - `Documents` takes its node limit, and `tenant_dump.restore` its manifest cap, from
    `limits=LimitSettings(max_document_nodes=, max_manifest_bytes=)`;
  - removed constants: `CONNECT_TIMEOUT_SECONDS` and `READ_TIMEOUT_SECONDS` (`adapters/_http.py`,
    `adapters/s3.py`), `MAX_ATTEMPTS` (`adapters/s3.py`), `JWKS_TTL_SECONDS`,
    `UNKNOWN_KID_COOLDOWN_SECONDS`, `DEFAULT_ALGORITHMS`, `DEFAULT_LEEWAY_SECONDS` and
    `MAX_LEEWAY_SECONDS` (`adapters/jwks.py`), `POLLING_INTERVAL_MS` (`adapters/redis_events.py`),
    `PAGE_SIZE`, `ACTIVE_STATE` and `INACTIVE_STATE` (`adapters/zitadel.py`), `MAX_LIFETIME`,
    `ACCESS_TTL`, `KEEP_ALIVE_SECONDS` and `RESUME_WINDOW` (`entrypoints/sse.py`), `MAX_NODES`
    (`services/documents.py`), `DEFAULT_MAX_ROOTS` (`services/mapper.py`), `MAX_MANIFEST_BYTES`
    (`services/tenant_dump.py`), `FIELD_OF_TOML_KEY` and `TOML_KEY_OF_FIELD`
    (`generation/config.py`; the aliases of `GenerationTarget` replace them); their values are the defaults of the groups;
  - the Zitadel slugs `PROJECTS`, `MACHINE_USERS`, `OWN_ORGANISATION` and `TOKEN_PATH`, only the
    testkit used, moved from `rdf_persistence.adapters.zitadel` to `rdf_persistence.testkit.zitadel`.
- **BREAKING: the technical models moved out of the domain layer** (`technical-models`). Every
  name still imports from `rdf_persistence`; only a deep import of an old module path breaks, with
  `ModuleNotFoundError`:
  - `rdf_persistence.domain.generated.service` is now `rdf_persistence.services.generated.service`
    (the service records, loaded lazily from the top level);
  - `rdf_persistence.domain.iris` is now `rdf_persistence.services.iris` (the IRI policy, `Iris`,
    `DEFAULT_IRIS`, `IdSource`, `mint_aggregate_iri`) and `rdf_persistence.domain.layout` (the
    fixed IRI and name layout functions, free of the policy);
  - `rdf_persistence.domain.tenant_move` is now `rdf_persistence.services.tenant_move`;
  - the schemas `model/service/` and `model/adapters/` are now `model/technical/service/` and
    `model/technical/wire/`; the domain schemas `model/rp_*.yaml` stay where they are, and a
    consumer schema still imports `rdf_persistence/model/rp_core` (no technical schema can be
    imported that way).
- **BREAKING: the generator moved to `rdf_persistence_generation`** (`generator-package`).
  `rdf_persistence.generation` is gone, with no shim; import the generator from
  `rdf_persistence_generation`, and the `rp-generate` entry point is
  `rdf_persistence_generation.cli:main`. Every manifest's input paths change, so run your
  regenerate command once after upgrading (`howto/adopt.adoc#upgrade-generator-package`). The
  testkit's freshness plugin, conformance suite, round-trip check and strategies moved to
  `rdf_persistence_generation.testkit`; their old paths in `rdf_persistence.testkit` warn and go in
  0.6.0 (#165). `assert_isomorphic` stays in `rdf_persistence.testkit.graphs`.
- **BREAKING for log readers: log attributes and messages** (`otel-observability`). Attribute names
  follow `LogContext` (`step` is `rp.step`, `tenant` is `rp.tenant.id`, ...) and every message is a
  constant; there are no aliases. `howto/observability.adoc` lists the old and new names. The
  library logs an error only where it handles it, so `MessageLimitExceeded` is logged once.
- **BREAKING: `FusekiDataset.ds_name` is now `fuseki_dataset_name`** (`otel-observability`): the
  generator names a field after its slot when the alias is no Python name.
- **BREAKING: `If-Match` is compared strongly** (`manual-revision-notes`): `W/"v"` is now 409 and
  an unquoted `v` 428 (both matched before); `expected_version` refuses `W/`, `*` and lists.
- **BREAKING: Accept** (`manual-revision-notes`). Parsing is python-mimeparse's (a new dependency,
  `python-mimeparse==2.0.0`): an unparsable or empty `q` reads as 1 (it read as 0) and a `q` above 1
  as 1 (it outranked `q=1`). A wildcard or a type range can now be answered with one of the four new
  serialisations where it was 406; a client that refuses every type by name must name the new ones
  too.
- **BREAKING: a language-tagged value keeps its tag in JSON-LD** (`manual-revision-notes`): it is a
  value object, where it lost the tag before; JSON still shows a plain string.
- **BREAKING: JSON-LD is read on one path, PyLD's** (`manual-revision-notes`). A body or loaded file
  with an invalid IRI, or that is not a JSON object or array, is refused where it gave fewer or no
  triples. A loaded file that names a graph or uses a relative IRI without `@base` is refused with
  `InvalidGraph`, and such a body with `InvalidBody`; those triples were dropped without a word.
- **BREAKING: token checks** (`manual-revision-notes`): `jwks.ALLOWED_ALGORITHMS` and `jwks.ES256`
  are removed (the algorithms are `JwksSettings.allowed_algorithms`), and a token expired by less
  than the leeway is now accepted.

### Fixed
- **Reference collections honour the mapper's `max_roots`** (`manual-revision-notes`); they used the
  default limit.
- **Models are built with keyword arguments, not `model_copy(update=...)`**
  (`manual-revision-notes`), so a misspelt field fails validation instead of being ignored.
- **rdflib's SPARQL parsing is safe across threads** (`manual-revision-notes` follow-ups): parsing
  goes through locked wrappers, which an import contract enforces; concurrent requests could fail
  in pyparsing before.
- **The RDF writers run off the event loop**, in a worker thread.
- **The OpenAPI document** gives the generated component schemas their `type` (#148) and each
  server-sent event its shape (#153).
- **A hung test times out with a signal**, so a test worker never crashes.

## [0.4.0] - 2026-11-16

### Added
- **Several stores** (`tenant-stores`): `install_service(..., stores={name: store})` wires named
  stores beside the default one; each tenant's access record names its store, and the kit routes
  the tenant's sessions, sweep and migrations there. A record naming a store the service does not
  wire raises `StoreNotWired`.
- **Events across deployments** (`aggregate-events`): every recorded activity is the outbox entry;
  a relay that runs with the service publishes it, as the generated JSON with a JSON-LD context
  link (`context_link`), to an `EventBus` (`install_service(..., event_bus=...)`). Incoming events
  of other deployments go to the message bus (`Receive`). The Redis Streams bus on FastStream is
  the optional extra `events` (`rdf-persistence[events]`). A tenant's events can be followed over
  server-sent events, resuming with `Last-Event-ID` within 7 days; the stream shows only what the
  caller may read. Exported: `EventBus`, `EventEnvelope`, `Receive`, `context_link`.

### Fixed
- **A literal holding `\u` is stored as sent** (#108): a backslash followed by `u` or `U` was
  read by the store as a code-point escape.
- **A failed tenant create or restore cleans up only what it made.**
- **Event logs carry no tenant values** (#125).

## [0.3.0] - 2026-11-15

### Added
- **Atomic commits** (`atomic-commit`, #83): `session.transaction()` commits the writes to several
  aggregates of one tenant as one guarded update request, all or nothing. `UnitOfWork` gained
  `remove`, `version` and `discard`. A commit is limited to 500 roots by default (`CommitTooLarge`,
  413); `commit(batches=True)` takes a larger one in several transactions.
- **Unique keys across aggregates** (`cross-aggregate-unique-keys`): a scoped `unique_keys`
  declaration is enforced at commit; a clash raises `KeyConflict` (409 `key-conflict`), and
  `Session.key_duplicates()` reports the values a tenant's aggregates already repeat.
- **Collaboration** (`collaboration-and-reference-collections`, #78–#81), through the
  `Collaboration` service opened from the kit: the aggregates that refer to a resource
  (`referrers`); reference collections by list or by rule (`ReferenceCollection`, `members`),
  guarded on every write and deleted with their members; comments and replies on any aggregate
  with the `annotate` action; workflows read from files, with a toolkit-owned state and recorded
  transitions (`Workflows`, `transition`, `transitions`).
- **Dump and restore a tenant** (`tenant-dump-restore`): `kit.dump_tenant` writes the tenant's
  database as N-Quads with a `TenantDump` manifest; `kit.restore_tenant` restores it into a new
  tenant, rewriting the tenant id in every IRI.
- **Application data** (`app-level-data`): one application database, `{prefix}-app`, for data that
  belongs to no tenant. A class annotated `database: application` lives there; open it with
  `kit.application_session` after `kit.require_application`.
- **Message bus and provenance** (`message-bus`): every commit records one PROV activity (`Add`,
  `Replace`, `Remove`, or the toolkit's and the application's own commands) with a `Generation` or
  `Invalidation` per aggregate, in the tenant's provenance graph. `MessageBus` and `bootstrap`
  hand a command to its nearest handler and the committed activity to its observers along the
  class hierarchy. `RecordingObserver` in the testkit.
- **Schema migrations** (`schema-migrations`): `rp-generate` keeps a schema lock and writes
  migration files; each database is stamped with its schema version and migrated at start-up
  (`MigrationFailed`, `TenantBehind`); a restore migrates a dump from an older version of the
  chain.

### Changed
- **BREAKING: commits are all or nothing.** A unit of work that touches several aggregates either
  commits all of them or none; before, each aggregate committed on its own.
- **BREAKING: every commit writes a provenance graph** (`<tenant>/provenance`). Tests that compare
  a whole dataset will see it.
- **BREAKING: `TransitionRecord` is replaced by `Transition`.** Records written by an earlier
  `develop` build are no longer read by `transitions()` and are kept when their aggregate is
  deleted.
- **BREAKING: `install_service` and `ServiceKit` require `migrations`**, the folder of the
  application's migration files.
- **BREAKING: a restore refuses a dump whose schema stamps are outside the service's chain**; a dump
  made before the stamps existed no longer restores.

### Fixed
- **The tenant root is found whatever string type its IRI has** (#76).

## [0.2.0] - 2026-11-13

### Added
- **IRI policy** (`iri-policy`, #26): `ServiceSettings.iri_policy` sets the template and id kind
  of every IRI the toolkit mints: tenants, aggregates, parts, loaded graphs, access records, meta and
  registry graphs, and principals (short random ids, flat IRIs, a `{type}` from the class or its
  `rp_iri_type`, a `{deployment}` segment). One `Iris` per service mints and checks them; ownership
  follows the stored graph and the registry, not IRI nesting. At start-up the effective policy is
  recorded in the system database, and a later start under another policy refuses with
  `IriPolicyChanged` naming the fields. Exported: `Iris`, `IriPolicy`, `IdSpec`, `IdKind`,
  `DEFAULT_IRIS`, `AccessRules.with_iris`. With no policy, IRIs are minted as before.
- **Waiting helpers** (`testkit-wait-until`, #24): `wait_until` and the new `wait_until_async` are
  exported from `rdf_persistence.testkit`.

- **Sweep of a live tenant** (`live-tenant-sweep`): `kit.sweep_tenant(tenant, remove=False,
  remove_blobs=False, older_than=1 hour)` finds the loaded graphs no commit owns and the blobs no
  `file_key` names, older than the grace period, and returns a `TenantSweepReport`. It is a dry run
  by default; `remove` deletes the graphs and `remove_blobs` the blobs (pass it only when every blob
  key is stored in `file_key`). `Session.load_graph` now writes a load marker (`rp:loadedAt`) in the
  registry graph; a graph loaded before the upgrade has none and counts as old, so do not sweep with
  removal during a deploy. Exported: `sweep_tenant`, `TenantSweepReport`, `BlobEntry`, `PendingLoad`.
- **`remove_with_files`**: `kit.remove_with_files(tenant, principal, iri, if_version)` removes a file
  aggregate and the blobs only it names; a failed blob delete is logged and left to the sweep.
  `Session.named_file_keys(keys)` reads which keys a graph still names.

### Changed
- **The boundary REFERENCE problem names its fixes** (`boundary-owned-hint`, #72): annotate the
  slot `owned: true`, make the range an aggregate root, or point the slot at a root, `Principal`
  or `Activity`. Rule id unchanged; the old text stays a prefix.
- **BREAKING for third-party adapters: `FileStore.list_blobs(bucket)`**: the `FileStore` protocol
  gained `list_blobs`, returning `BlobEntry` (`file_key`, `modified`) in key order. Adapter authors
  add it; the `file_store_conformance` suite has a case for it. `FakeFileStore` takes a `clock` to
  stamp `modified`.
- **BREAKING: `TokenVerifier.iris`** (`iri-policy`): a token verifier exposes the `Iris` it mints
  principals with, and `install_service` refuses a verifier whose principal template differs from
  the settings'. `JwksTokenVerifier` takes `iris=Iris(settings)`.
- **Freshness hint** (`generation-fix-hint`, #25): a failed freshness check now names
  `rp-generate`, or the `regenerate-command` of each stale `[tool.rp-generate]` entry, instead of
  `make generate`. A configuration error no longer prints a hint.
- **Releases** (`release-pipeline`): releases are proposed by release-please; `VERSION` removed,
  the version lives in `pyproject.toml`.

## [0.1.0] - 2026-11-06

The first version: the toolkit of change `toolkit-v1-foundation`, archived in
`openspec/changes/archive/2026-11-06-toolkit-v1-foundation/`. Its requirements are the `rp-*`
capabilities in `openspec/specs/`.

### Added
- **Metamodel** in LinkML (`rdf_persistence/model/`): aggregate roots, owned parts, provenance,
  tenancy, ODRL-based access (grants, prohibitions, role definitions) and stored files.
- **Generation** (`rp-generate`). It generates Pydantic classes, SHACL shapes, the JSON-LD context
  and frames, TypeScript types, JSON Schema, OpenAPI components and diagrams from a consumer's
  LinkML schemas. It adds:
  - generator extensions, each with its own test;
  - hard and boundary checks;
  - a manifest with `rp-generate --check`, a freshness pytest plugin and a pre-commit hook.
- **Aggregate store**:
  - sessions and a unit of work over a SPARQL store, with optimistic concurrency, skolemised
    parts, loaded graphs and provenance;
  - the Fuseki adapter.
- **Tenancy**: a database and a bucket per tenant, access records, creation and deletion steps, and
  a start-up sweep.
- **File store**: the `FileStore` port and the S3 adapter (Garage-tested).
- **Identity and tokens**: JWKS token verification and the Zitadel identity adapter.
- **Access check**:
  - per tenant and per aggregate, in a fixed order (scope, state, prohibition, permission,
    action);
  - prohibitions and global roles.
- **Service kit** (`install_service`, `ServiceKit`):
  - a generic router per aggregate root, with JSON, JSON-LD and Turtle by content negotiation;
  - strict bodies with size limits, ETags and `If-Match`, and problem responses;
  - listings with paging, filters and sorting, and an OpenAPI document.
- **Testkit**:
  - fakes of every port;
  - conformance suites for the store, the file store and identity, and a round trip with
    Hypothesis;
  - model and file guards, token signing, and containers for Fuseki, Garage and Zitadel.
- **Docs**: the build guide, the architecture pages, the common questions, and the developer guide
  with the check timings.

<!-- Release process: docs/modules/ROOT/pages/develop/index.adoc#release -->

[Unreleased]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.45.0...HEAD
[0.45.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.44.0...v0.45.0
[0.44.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.43.0...v0.44.0
[0.43.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.42.1...v0.43.0
[0.42.1]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.42.0...v0.42.1
[0.42.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.41.0...v0.42.0
[0.41.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.40.0...v0.41.0
[0.40.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.39.0...v0.40.0
[0.39.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.38.0...v0.39.0
[0.38.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.37.0...v0.38.0
[0.37.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.36.0...v0.37.0
[0.36.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.35.0...v0.36.0
[0.35.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.34.0...v0.35.0
[0.34.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.33.0...v0.34.0
[0.33.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.32.0...v0.33.0
[0.32.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.31.0...v0.32.0
[0.31.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.30.0...v0.31.0
[0.30.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.29.0...v0.30.0
[0.29.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.28.0...v0.29.0
[0.28.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.27.0...v0.28.0
[0.27.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.26.0...v0.27.0
[0.26.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.25.0...v0.26.0
[0.25.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.24.0...v0.25.0
[0.24.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.23.0...v0.24.0
[0.23.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.22.0...v0.23.0
[0.22.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.21.0...v0.22.0
[0.21.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.20.0...v0.21.0
[0.20.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.19.0...v0.20.0
[0.19.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.18.0...v0.19.0
[0.18.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.17.0...v0.18.0
[0.17.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.16.0...v0.17.0
[0.16.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.15.0...v0.16.0
[0.15.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.14.0...v0.15.0
[0.14.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.13.0...v0.14.0
[0.13.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.12.0...v0.13.0
[0.12.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.10.0...v0.11.0
[0.10.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.8.1...v0.9.0
[0.8.1]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/meaningfy-ws/rdf-persistence/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/meaningfy-ws/rdf-persistence/releases/tag/v0.1.0
