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

## Docs owed

Stage 1: none beyond the pages above (`CHANGELOG.md` carries the entry). Stage 2 adds its rows.
