<!-- SECONDARY INPUT: preserved, never groomed. Not shaped yet: no proposal.md. -->

# The owner's structure feedback: findings

**Status: FROZEN by the owner, 2026-12-12.** Findings only: nothing below is decided, shaped or
planned. Read on `develop` at `bdc01b658`. The owner's comments are quoted in part.

## Where it belongs

Proposed home: this change, `themes-follow-features`. It is an unshaped seed about the same
question (the grouping of the code does not follow its features).

- Not `split-the-themes`: it is gated and in delivery, and its no-gos forbid a theme move, a new
  theme and any edit of `api/` (its DEC-6).
- With this feedback the bet grows past the seed's LARGE estimate. Shaping has to stage or split it.
- The adapter findings (F-2, F-3) do not depend on the theme moves.

## Findings

### F-1 Generated and hand-written code in `domain/`

> "either we generate everything or not? or how is that distinction made?"

- Generated: what LinkML can express (classes, enums, slots, patterns). Hand-written: behaviour and
  types it does not express, e.g. `core/domain/{base,exceptions,lang_string,sparql}.py`,
  `files/domain/blob_keys.py`, `iris/domain/layout.py`.
- The schemas are the toolkit's own: the metamodel a consumer's schema imports
  (`model/rp_*.yaml`) and the technical schemas (`model/technical/<theme>/`), which `rp.yaml` does
  not import. Documented in `architecture/generation.adoc#kinds`.

### F-2 Adapters do not declare the interface they implement

> "nowehere there is a definition nor an extention of that abstraction"

- The interfaces exist, as `Protocol`s in `services/`: `FileStore` (`files/services/files.py`),
  `EventBus` (`events/services/events.py`), `Store` (`persistence/services/store.py`), `Identity`
  and `TokenVerifier` (`access/services/`). `FileStore` and `EventBus` each have a fake and a
  conformance suite in `testkit`.
- No adapter class names its port as a base: not `S3FileStore`, `RedisEventBus`,
  `JwksTokenVerifier` or `ZitadelIdentity`. `SparqlProtocolStore`, the owner's good example, is an
  abstract base for SPARQL servers and does not name `Store` either.
- Cause: the import contract `layers-across-themes` (2/4) forbids an adapter to import a service,
  so an adapter cannot inherit a port that sits in `services/`. Declaring it needs the ports in
  `domain/` or `adapters/` (`access` and `events` already have an `adapters/ports.py`).
- `EventBus` uses `EventEnvelope`, generated into `events/adapters/`, so a move of that port to
  `domain/` depends on F-5.

### F-3 `files/adapters/s3.py` (184 lines)

> "arent there adapters already for s3? ... So many string references"

- It already wraps a library, `boto3`. The rest is the port's seven methods, the mapping of S3
  errors to the toolkit's exceptions, worker threads (boto3 blocks) and paging.
- The string keys are real: the module reads and writes literal keys (`"Contents"`, `"Key"`,
  `"IsTruncated"`, ...). boto3's answers are plain dicts and the repository has no types for them.
- Two methods page by hand; the installed boto3 has paginators for `list_objects_v2` and
  `list_buckets` (checked).
- `list_buckets` reads one answer and does not page. Whether that can drop buckets was not tested.
- `aioboto3` was rejected in `toolkit-v1-foundation`. No other S3 library was compared.

### F-4 `DeleteFile` and the activity classes

> "all specific activities we could place them into a dedicated module file_activities"

- `DeleteFile` is an activity (`is_a: Remove`), named as a command like `PostComment` and
  `PostReply`.
- A rename that also changes `class_uri` (`rp:DeleteFile`) would touch stored activity records.
  A separate module need not: one schema module generates one Python module, so it is a split of
  `rp_files.yaml`.
- `rp_files.yaml` also holds `BlobEntry`, a row of a bucket listing, beside the domain classes.

### F-5 Generated classes outside `domain/`

> "why is this domian class in /adapters subfolder, it clearly must be in the domian subfolder"

- **Conflict to settle.** The current place is a hard rule from the owner's words, P-0011
  (2026-11-17): technology-bound DTOs go to the layer that owns the technology and "the domain layer
  never imports them". `rp-package-boundaries`, `rp-generation`, the `TARGET_KIND` check and the
  import contracts enforce it. Moving these classes to `domain/` reverses that rule.
- The folder is chosen by who imports the class (the highest layer every user may import, in the
  lowest theme that uses it), not by what it means. So a folder mixes kinds: `access/adapters/`
  holds Zitadel wire records and, in `callers/`, `VerifiedCaller` and `CallerAccess`, which 10
  `access/services` and 27 `api/entrypoints` modules import from.
- Clearly technology-bound: `Zitadel*`, `Fuseki*`, `JwtClaims`, the settings groups. Open to
  argument as domain concepts: `IriPolicy`, `IdSpec`, `EventEnvelope`, `CallerAccess`, `GrantSet`,
  `TenantSummary`, `Migration`, `Page`, `Filter`.
- `rp_iris_services.py` is not a module of validators: it holds settings classes
  (`ServiceSettings`, `IriPolicy`, `IdSpec`) whose generated pattern checks fill most of the file.

### F-6 `.ttl`, `.jsonld` and `.json` beside the Python

> "any non-python generated files, must be in each module in a new sub-fodler called /resources"

- `rp-generate` writes one folder per target, with the data files beside the classes. Committed
  in `rdf_persistence/` today: 24 `shapes.ttl` (756 KB), 24 `context.jsonld` (157 KB), 8
  `openapi-components.json` (181 KB), plus frames and manifests.
- Much of it looks unused. `architecture/index.adoc` says the four other domain targets' copies are
  never loaded, only the set in `core/domain/generated/`. No loader of a technical target's shapes
  or context was found; that was a text search, not a proof. The components files are loaded.
- So the question before "where" is "whether": not writing a file is an option beside moving it.
- Sub-folders in `generated/` (`settings/`, `callers/`, `rows/`, `templates/`) exist because a
  target is a folder and a served schema may not share one with an unserved schema. A flat folder of
  `.py` files needs a generator change.
- Consumers generate with the same tool, so a change of its output layout reaches them.

### F-7 `messagebus.py` and `RedisEventBus`

> "what is the difference between message bus and redisEventBus?"

- `MessageBus` (301 lines) is in-process, in the Cosmic Python style: a command to its handler, a
  committed activity to its observers, at most once.
- `RedisEventBus` (120 lines) is an adapter of the `EventBus` port, over FastStream: it carries
  committed activities between deployments, sent by the relay, and redelivers a message whose
  receiver failed. The two are complementary; neither wraps the other.
- `MessageBus` is tied to the toolkit: sessions, collaboration, unit of work, class hierarchy
  dispatch.
- **Not answered:** whether a library covers `MessageBus`. The search was stopped before it ran.
- Its split is already planned: `split-the-themes` stage 4b.

### F-8 The `api` theme

> "each of the entry point and api service must be segregated and placed into their thematic sub-modues"

- Size: 55 hand-written modules in `api/entrypoints`, 21 in `api/services`. It is the only theme
  with entrypoints.
- Some modules belong to one feature: `thread_routes`, `assignee_routes`, `workflow_routes`,
  `prefix_routes`, `file_routes`, `tenant_routes`, `tenant_dump_routes`, `sse`,
  `file_{upload,write,removal}`. Others span themes: `kit`, `kit_wiring`, `service`, `router`,
  `route_assembly`, the OpenAPI assembly, the MCP modules.
- **Obstacle:** the feature routes import shared API modules (`auth`, `kit`, `router`, `responses`,
  `negotiation`, `route_docs`), and `themes-ordered` puts `api` on top. A route moved as it is would
  import upward and fail the contract. The shared part has to move below the features first.
- `core` cannot take all of it: `auth`, `kit` and `router` import `access`, which is above `core`.
- `kit_collaboration.py` is a part of `ServiceKit` and reads the kit at each call; it imports
  `access`, `collaboration` and `persistence`. It moves only once that tie is cut.
- `rp_api_entrypoints.py` mixes feature bodies (`CommentRequest`, `AssigneesRequest`,
  `TransitionRequest`, `PrefixDeclarationBody`) with shared ones (`Problem`, `Authorised`) and
  argument records (`ListArguments`, `MoveArguments`). All of them in `core/domain` would meet the
  conflict of F-5.

## Open for the owner when this thaws

1. F-5: does P-0011 stand, change (place by meaning), or go?
2. F-6: drop the unused copies, move them to `resources/`, or both?
3. F-8: what stays above the features once `api` is emptied of them?
4. One staged change or several; and do F-2 and F-3 go first on their own?

## Not done

No proposal, design, tasks or backlog row; no rule recorded from the feedback; no GitNexus impact
run; no library comparison (F-3, F-7).
