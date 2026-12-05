# Page map of docs-first-hour

Part of the PLAN ([design.md](design.md) D-6, D-8, D-9 point here). Paths are under
`docs/modules/ROOT/pages/`. Source: the review's page map (p8-synthesis § 3), re-checked in
[inputs/recheck.md](inputs/recheck.md).

## Navigation

The order of `nav.adoc` after stage 2 (D-6): product sections first, the archive last.

| Section | Pages |
|---|---|
| (top) | `index`, `questions` |
| Start here | `tutorials/first-api` ("Your first API"), `tutorials/toy-service` ("From a UML model to a running service: the EA-first path") |
| How-to: build an application | `howto/index` (the manual's order as one list) |
| How-to: model and generate | `howto/model`, `generate`, `generated-classes`, `change-model`, `uml-to-linkml`, `linkml-from-diagrams` (stage 4) |
| How-to: set up and serve | `howto/install`, `serve`, `settings`, `iri-policy`, `test` |
| How-to: data | `howto/store-and-read`, `tenants`, `files`, `reverse-references`, `reference-collections`, `summaries-lookup-and-streams`, `application-data`, `prefix-registry`, `migrate` |
| How-to: collaborate | `howto/access`, `discussion`, `workflow`, `event-driven` |
| How-to: operate | `howto/dump-restore`, `tenant-stores`, `observability` |
| Reference | `reference/index`, `http-api`, `upgrade-notes`, `capabilities`, `models`, `uml-conventions`, and the new pages of [Splits](#splits) |
| Explanation | `architecture/index`, `data-flows`, `commits`, `generation`, `api`, `access-control`, `requirements/use-cases` |
| Contribute | `develop/index`, `generator`, `testing`, `agents`; `adr/index` and ADR-001 onwards |
| Archive | `background/soa/*` (34 pages, today's sub-structure); `architecture/open-decisions` joins in stage 4 (35) |

## Moves

Stage 2 (D-8, DEC-9). Each target carries `:page-aliases:` with the old path, plus any alias the
old page already carried.

| # | Old | New | Aliases carried over |
|---|---|---|---|
| 1 | `user-manual/install.adoc` | `howto/install.adoc` | |
| 2 | `user-manual/generated-classes.adoc` | `howto/generated-classes.adoc` | |
| 3 | `user-manual/tenants.adoc` | `howto/tenants.adoc` | |
| 4 | `user-manual/files.adoc` | `howto/files.adoc` | |
| 5 | `user-manual/test.adoc` | `howto/test.adoc` | |
| 6 | `requirements/capabilities.adoc` | `reference/capabilities.adoc` | `requirements/index.adoc` |
| 7 | `architecture/models.adoc` | `reference/models.adoc` | |
| 8 to 14 | `user-manual/{model,generate,change-model,serve,iri-policy,store-and-read,access}.adoc` | `howto/<same name>.adoc`, unsplit (split in stage 3) | |
| 15 | `user-manual/index.adoc` | merged into `howto/index.adoc` | `howto/adopt.adoc`, `user-guide/index.adoc` |
| 16 | `tutorials/getting-started.adoc` (stage 1) | `tutorials/first-api.adoc` | |

## Splits

Stage 3 (D-9, DEC-6). "Out" leaves the page, moved, not rewritten; the rest stays.

| # | Page (after stage 2) | Out | Target |
|---|---|---|---|
| 1 | `howto/model.adoc` | the schema rules | `reference/schema-rules.adoc` (new) |
| 2 | `howto/generate.adoc` | options, exit codes, fragment format | `reference/rp-generate.adoc` (new; includes the `rp-generate-usage` partial) |
| 3 | `howto/change-model.adoc` | `[#upgrade-notes]` | `reference/upgrade-notes.adoc` (new, D-10) |
| 4 | `howto/uml-to-linkml.adoc` | options and exit codes | `reference/rp-uml2linkml.adoc` (new, hand-written until B16) |
| 5 | `howto/migrate.adoc` | rules and file format | `reference/migration-files.adoc` (new) |
| 6 | `howto/serve.adoc` | `== The routes` | `reference/http-api.adoc` (existing) |
| 7 | `howto/settings.adoc` | § 1 groups and defaults; § 4 old keywords | `reference/settings.adoc` (new); `reference/upgrade-notes.adoc` |
| 8 | `howto/iri-policy.adoc` | the fields | `reference/settings.adoc` |
| 9 | `howto/store-and-read.adoc` | `== Changed in 0.3.0` | `reference/upgrade-notes.adoc` |
| 10 | `howto/access.adoc` | "what the check answers" | `reference/access-rules.adoc` (new) |
| 11 | `howto/dump-restore.adoc` | archive format | `reference/tenant-archive.adoc` (new) |
| 12 | `howto/observability.adoc` | spans and attributes | `reference/telemetry.adoc` (new) |
| 13 | `architecture/index.adoc` | the public API theme map | `reference/index.adoc` |
| 14 | `architecture/data-flows.adoc` | `== Rules and checks` (l.1234 to 1372 today) | `reference/rules-and-checks.adoc` (new) |
| 15 | `architecture/generation.adoc` | the how-to part; `[#revision]` (stage 4) | `howto/generate.adoc`; an ADR (D-13) |
| 16 | `develop/index.adoc` | the dated rows of `== How long the checks take` (F-DOC-011) | current numbers kept; dated rows to the archived changes they came from, linked |
