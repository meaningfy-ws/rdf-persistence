# Docs owed and the replaced tables (M2)

Each hand-written table this change replaces, row by row: where the row's fact lives now (D-4).
"Description" means the LinkML `description` of the slot, or the argparse `help=`, that the
generated partial prints. Stage 1 rows are the builders' reports, read by the lead against each
diff; the checker compares them against the old tables (`git show 8a72ebe5a:<page>`).

## Stage 1

### `reference/rp-uml2linkml.adoc` options (task 1.3)

| Old row | Where its fact lives now |
|---|---|
| `qea` | `help=` of `qea` |
| `--package` | `help=` of `--package` (subpackages; a name or a `MODEL/library` path; required) |
| `--prefixes` | `help=` of `--prefixes`; the xref to step 1 is page prose above the table |
| `--out` | `help=` of `--out` (required unless `--check`) |
| `--check` | `help=` of `--check` (convention lines on standard output, exit 1 or 0); the xref to "Check the model" is page prose |
| `--root-name` | `help=` of `--root-name` (default `app`, prefix of module files and report) |
| `--exclude-package` | `help=` of `--exclude-package` (repeatable, `excluded-link`) |
| `--default-mixins` | `help=` of `--default-mixins` (default `Described,Tracked`; a non-toolkit name exits 1) |
| `--not-generated` | `help=` of `--not-generated` (default `loaded graph`, naming one replaces it, quoting) |

New in the generated table: the `-h, --help` row and metavars (`--package PACKAGE`).

### `howto/generate.adoc` keys (task 1.4), now `reference/rp-generate.adoc#keys`

| Old row | Where its fact lives now |
|---|---|
| `schema`, `package` | descriptions; the old Required column is the Default column's `required` |
| `migrations` | description, with "required when the schema defines aggregate roots of its own" |
| `python` | description, with "set it only when the folder is not the `package` path" |
| `typescript`, `diagrams`, `regenerate-command` | descriptions |
| `toolkit-typescript` | description (`rp_core.ts`, `rp_service.ts`, needs `typescript`, freshness inputs); the upgrade-notes xrefs are page prose under the table |
| `docs` | description; the link to "Include the reference" stays in the how-to's pointer sentence |
| `openapi` | description, with the `OSError` fact |
| `canonical-prefixes-exclude` | description, with the `["rml"]` example and its reason |
| `reseeds` | description, with "no command-line flag sets it"; the xref to "Accept a change at the same version" is page prose |

Left on `howto/generate.adoc`: the exit code 2 without `schema` or `package`, the links to
`<<outputs>>` and `<<reference>>`.

### `reference/settings.adoc` groups and IRI policy fields (task 1.5)

| Old row | Where its fact lives now |
|---|---|
| http: `connect_timeout_seconds`, `read_timeout_seconds`, `max_attempts` | descriptions in `HttpSettings` (`rp_core_adapters.yaml`, renamed from `rp_core_services.yaml` by `module-size-and-layers` stage 3); the clients are named generically, not Fuseki, Zitadel, S3 |
| jwks: `ttl_seconds`, `leeway_seconds` | descriptions |
| jwks: `unknown_kid_cooldown_seconds` | description, with "not above `ttl_seconds`" |
| jwks: `allowed_algorithms` | description, with "a list of at least one" |
| directory: `page_size` | description |
| events: `stream`, `retention_seconds`, `claim_idle_seconds`, `polling_interval_ms`, `relay_interval_seconds`, `publish_timeout_seconds` | descriptions; "seven days" for 604800 is page prose |
| events: `hub_queue_size` | description (the connection is closed) |
| sse: `max_lifetime_seconds`, `keep_alive_seconds` | descriptions |
| sse: `access_ttl_seconds` | description, with "before an open connection reads it again" |
| sse: `resume_window_seconds` | description, with `Last-Event-ID` |
| limits: `max_messages`, `max_roots`, `max_document_nodes`, `max_named_referrers` | descriptions, with `handle`, `CommitTooLarge`, 413, `InUse` 409 and `more_count` |
| limits: `max_manifest_bytes` | description |
| IRI policy: each template's "may use" and "must" columns | the slot's description |
| IRI policy: `loaded_graph_template`, `activity_template` | descriptions; the Activity IRIs xref is page prose |
| IRI policy: `tenant_id`, `object_id` | descriptions ("absent, a UUIDv4"); the Default column now reads `none`; the `IdSpec` xref is page prose |

## Stage 2

### `reference/http-api.adoc` routes table (task 2.2)

The old table is `git show b552fd2cf:docs/modules/ROOT/pages/reference/http-api.adoc`. Each row's
Needs is now the `Needs:` sentence of the operation (2.1); the texts below are constants in
`route_doc_constants.py`, in the description after that sentence unless noted.

| Old row | Where its fact lives now |
|---|---|
| tenants POST | "creator role", `["*"]` and 403: `CREATOR_ROLES` |
| tenant PUT | "not its label": `ROOT_REPLACE` |
| referrers | the readable ones and the hidden count: `REFERRERS_DESCRIPTION`; `?with=label`: the `with` parameter's description (`REFERRER_LABEL`) |
| collections | by name or by rule, the hidden count, on every root with `ReferenceCollection`: `COLLECTIONS_DESCRIPTION` |
| transitions POST / GET | `TRANSITION_DESCRIPTION`; "oldest first": `TRANSITIONS_DESCRIPTION` |
| comments GET / POST | `ThreadPage`, JSON only, `rp_discussion`, `declined_routes`: `THREAD_DESCRIPTION`; "not written": `COMMENT_DESCRIPTION`; 201 "The `Comment`" in the response |
| assignees PUT | `LIBRARY_DECIDES` (`assignee_routes.py`), with `If-Match` and the mount condition |
| assignments GET | `ASSIGNMENTS_DESCRIPTION` |
| file upload, content GET and PUT, file DELETE | `UPLOAD_DESCRIPTION`, `CONTENT_DESCRIPTION`, `CONTENT_REPLACE`, `FILE_REMOVE`; `nosniff` and `attachment` were already response headers |
| dump | `DUMP_DECLINE`; the gzip archive was already the 200 description |
| restore | `RESTORER_ROLES`; `?store` was already a parameter description |
| rp-transactions | `WriteBatchResult`: the 200 description (`TRANSACTION_ANSWER`); all or nothing: `ALL_OR_NOTHING` |
| rp-prefixes GET / POST | `PREFIX_LIST`; 201, 422, 409 and `field`: `PREFIX_DECLARE` |
| prefix PUT, DELETE; rp-events, members, cascade, tenants GET, the rest | already in the document |
| rp-lookup | `LOOKUP_ANSWER` |
| context, shapes, workflows | `PUBLIC_FILES`, by file name, used by `add_public_route` |
| every row's xref | the page's hand-written list "Where each route is explained" (`#explained`) |

## Docs owed

Stage 1: none beyond the pages above (`CHANGELOG.md` carries the entry).

Stage 2: `CHANGELOG.md` and `reference/upgrade-notes.adoc` (every operation's description now opens
with `Needs:`, so an adopter's own OpenAPI golden or snapshot changes); the routes table and
`llms.txt` are generated; `for-agents.adoc` is new (2.3). Todos found on the way are in `tasks.md`
and `agent-read.md`.
