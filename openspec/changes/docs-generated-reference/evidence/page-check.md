# Page check of the pages this change edits (D-8)

Each page edited gets B15 D-12's whole-page check before its `:page-checked:` moves. Every page
below already carried `:page-checked: 2026-12-05` from B15 stage 4 (checked whole that day,
`archive/2026-12-05-docs-first-hour/evidence/page-check.md`), so stage 1 checked the parts it
changed against the code and kept the date. `make check-docs` checks every link and include,
partials expanded (task 1.2). Rows are the builders' reports, read by the lead against each diff.

| Page | Task | Checked | Result | Todo |
|---|---|---|---|---|
| `reference/models.adoc` | 1.1 | the 10 module sections against `rp.yaml`'s imports and the 10 generated fragments; the technical schema paths exist | pass | none |
| `reference/rp-uml2linkml.adoc` | 1.3 | the generated options table against `uml/entrypoints/cli.py`; the prose xrefs | pass | none |
| `reference/index.adoc` | 1.3, lead, 1.6 | rewritten as a landing: the import map and both includes gone, a row for the Python API page; every row's xref resolves | pass | none (B15's "two lists of one thing" and "options twice" closed) |
| `reference/python-api.adoc` (new) | 1.6 | head and lazy-loading claim against the code (`Session.load_graph`, `wait_until`, `wait_until_async`, the generator's testkit, `rp-package-boundaries`); the generated partial: 218 sections, no address, no module path in signatures | pass | none |
| `architecture/index.adoc` | 1.6 | one xref re-pointed from `reference/index.adoc#exports` to `reference/python-api.adoc#exports` | pass | none |
| `howto/generate.adoc` | 1.4 | every key against `GenerationTarget`; the pointer sentence | pass | B15 todo (2) stands: no option to run one target of several |
| `reference/rp-generate.adoc` | 1.4 | the keys section against the model and `config.cli_flags()` | pass | none |
| `for-agents.adoc` (new) | 2.3 | each rule against the page it cites (`howto/generate` l.156, `reference/rp-generate#exit-codes`, `howto/generate#check`, `reference/python-api`, `howto/settings`, `reference/http-api` l.11-12, `howto/test` "The fakes", `reference/upgrade-notes` l.8-9); the read-first list against task 2.4 | pass | the tag rule (DEC-5) has no page stating it: todo in `tasks.md` |
| `index.adoc` | 2.3 | whole page: every name and xref against the pages and the code; the new line's xref | pass; date moved to 2026-12-07 | none |
| `questions.adoc` | 2.3 | the new row; every backticked name and the defaults (`max_roots` 500, `max_document_nodes` 10000, `max_body_bytes` 1048576, `leeway_seconds` 30.0) against the code, but not every prose claim | pass for what was checked; date kept at 2026-12-06 | the "At 0.21.0" size figures are stale (`VERSION` 0.39.0): `develop/index.adoc#size` states them |
| `reference/settings.adoc` | 1.5 | defaults, bounds and the range paragraph against the generated settings models; `ServiceSettings` slots and `install_service` exist | pass | none |
| `reference/http-api.adoc` | 2.2 | the routes section: the include, the new prose, the explained list (every xref target exists, the link checker passes), `{id}` renamed `{aggregate_id}`; the replaced claims against the golden and the code (`FAMILIES`, `tenant_creator_roles`, `tenant_restorer_roles`) | pass; date already 2026-12-07 | the headers, bodies, listings, problems and events sections not re-read in this stage |
| `reference/upgrade-notes.adoc` | 2.5 | the Unreleased note against the golden diff (descriptions only, the TypeScript goldens unchanged) | pass; date already 2026-12-07 | none |
