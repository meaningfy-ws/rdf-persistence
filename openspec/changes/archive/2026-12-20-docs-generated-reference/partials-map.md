# Partials map of docs-generated-reference

Part of the PLAN ([design.md](design.md#d-1) D-1 points here). Paths of pages and partials are under
`docs/modules/ROOT/`; every partial below is in `partials/reference/` and written by
`docs/tools/reference.py`.

## What each partial holds and which hand-written text it replaces

| Partial | Function | Source | Included by (replaces) | Task |
|---|---|---|---|---|
| `rp-generate-usage.adoc` | `options_table(parser)` (today `cli_usage`) | `rdf_persistence_generation.cli.build_parser` | `reference/rp-generate.adoc` only (the include on `reference/index.adoc:35` goes) | 1.3 |
| `rp-uml2linkml-usage.adoc` | `options_table(parser)` | `rdf_persistence_generation.uml.entrypoints.cli.build_parser`; positionals listed too | `reference/rp-uml2linkml.adoc` `[#options]` table, l.9-30 | 1.3 |
| `rp-generate-keys.adoc` | `model_table(GenerationTarget)` | `rdf_persistence_generation.generated.rp_generation` `GenerationTarget.model_fields` (key as alias, default, `cli_flag` annotation, description) | new `[#keys]` on `reference/rp-generate.adoc`; the keys table of `howto/generate.adoc` becomes one pointer sentence | 1.4 |
| `settings-groups.adoc` | `settings_table()` | `ToolkitSettings.model_fields`, then each group model's fields | `reference/settings.adoc` l.21-60 | 1.5 |
| `iri-policy-fields.adoc` | `model_table(IriPolicy)` | `IriPolicy.model_fields` | `reference/settings.adoc` l.70-100 | 1.5 |
| `python-api.adoc` | `api_sections()` | `rdf_persistence.__all__`, `rdf_persistence.testkit.__all__` | new `reference/python-api.adoc` | 1.6 |
| `public-api.adoc` | `api_table()`, plus a Theme column | as today | `reference/python-api.adoc` top (moved from `reference/index.adoc:99`) | 1.6 |
| `http-routes.adoc` | `routes_table()` | toy golden OpenAPI ([D-5](design.md#d-5)) | `reference/http-api.adoc` l.40-70 | 2.2 |
| `problem-types.adoc` | `problem_table()`, unchanged | as today | unchanged | none |

Outside `partials/reference/`: `partials/model/rp_<module>.adoc`, written by `rp-generate`
([D-2](design.md#d-2), task 1.1), and `llms.txt` at the repository root, written by `llms_index()`
([D-7](design.md#d-7), task 2.4). `reference.py --check` covers every file above but the model
fragments, which `make check-generation` covers.

## B15 pages this EPIC changes

No page moves. Hand-written text replaced by a generated include, or by a pointer to one:

| Page | What goes | Task |
|---|---|---|
| `reference/rp-uml2linkml.adoc` | the options table (exit codes stay) | 1.3 |
| `reference/index.adoc` | both includes; the theme map `[#exports]` l.37-92 (now the Theme column) | 1.3, 1.6 |
| `howto/generate.adoc` | the `[tool.rp-generate]` keys table | 1.4 |
| `reference/settings.adoc` | the groups table and the IRI policy fields table | 1.5 |
| `reference/models.adoc` | nothing; gains the fragments and the `rp_prefixes` section | 1.1 |
| `reference/http-api.adoc` | the routes table (prose kept) | 2.2 |
