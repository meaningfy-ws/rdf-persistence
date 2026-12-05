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
| `reference/settings.adoc` | 1.5 | defaults, bounds and the range paragraph against the generated settings models; `ServiceSettings` slots and `install_service` exist | pass | none |
