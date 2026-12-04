<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check of B10's findings on today's develop

The review was pinned at `1431881bb` (2026-12-03). Re-checked on `develop` at `532a41fe7`
(2026-12-04) by the planner, by reading the code and counting with `grep` and Python's `ast` over
the two packages (read only). Result per finding: still open, fixed, or changed.

| Finding | Result | Evidence today |
|---|---|---|
| F-P1A-005 | **changed** | Of the six names, `write_set` is now library code too (`api/entrypoints/kit.py:110`, `:290`; `openapi.py:589`, `router.py:1088`) and `generation_view` is used by the library's testkit (`testkit/shape_snapshot.py:10`): both stay. By import, `apply_defaults`, `generated_schemas`, `python_package_of`, `is_toolkit_schema` are still used only by the generator; by the module's call graph (fresh gate, re-run by the planner), `apply_defaults` and `is_toolkit_schema` are reached from library code through `generation_view` (`schema_structure.py:595`, which calls `apply_defaults`, which calls `is_toolkit_schema` at `:583`), so only 17 public names (119 lines) are reached by no library code (design.md § D-2). |
| F-P0-006 | still open | `schema/services/schema_structure.py` is 952 lines (901 at the pin); listed under `inputs` in all 28 `rp-manifest.json` files; `manifest.py:39-40`, `:85-86` record `schema/services/schema*.py`. `tests/unit/tooling/test_module_size.py:42` pins it at 952. |
| F-P1B-017 | still open, grown | 29 imports of `schema_structure` (28 at the pin) and 17 of `schema.py` in `rdf_persistence_generation/`; 42 generator modules import the library; besides the schema modules they reach `persistence.services.listing` and `list_parameters` and `iris.domain.layout` (`checks/hard.py:30-32`), `core.domain.sparql` (`lock.py:16`), `core.services.yaml_files` (`uml/adapters/qea/database.py:10`), the role and workflow loaders (`extensions/asciidoc.py:22-25`, `uml/adapters/write.py:18-20`, `uml/services/workflows/statechart.py:14`), the migrations loader (`lock_step.py:14-16`) and `api.services.documents`, `api.services.shacl`, `persistence.services.mapper` (`testkit/conformance.py:29-32`). |
| F-P7-017 | still open | the same work as F-P1A-005; the reason holds (every edit of `schema_structure.py` stops every pytest session until `make generate`). |
| F-P1B-013 | still open | `uml/adapters/qea/database.py` opens the `.qea` read only; no write-back and no drift check (no `--compare` or similar flag in `uml/entrypoints/cli.py:54-80`). |
| F-P1B-014 | still open | `extensions/mermaid.py:85-97`: one class diagram per module, mixins skipped; `templates/mermaid/` holds only `module.mmd.jinja`. |
| F-P1B-015 | still open | the converter derives the roles and workflow files (`uml/services/convert.py:224-233`); `rp-generate` only reads hand-written ones beside the schema (`config.py:70-81`; `extensions/asciidoc.py:124`, `:147`). |
| F-P1B-016 | info, holds | `model/rp_generation.yaml` still models the generator's own data. |
| F-P1B-018 | still open | `steps.py:91-99` patches `linkml.linter.linter.SchemaView` (`steps.py:64`); LinkML 1.12.1's `Linter.__init__(config)` and `Linter.lint(schema, …)` still take no `SchemaView`. |
| F-P1B-019 | info, holds | staging and the manifest unchanged (`pipeline.py`); the derived files of this EPIC ride on it. |
| F-P6-003 | still open | same evidence as F-P1B-015. |
| F-P1A-022 | **fixed before the pin (the finding missed it)** | `rp-generate` already drafts a migration from the schema lock's difference: `lock.py:307` `draft(old, new)` (a drop step per destructive change, an unresolved step per change that needs one), written by `lock_step.py:189` `_write_draft` ("review it before you commit"); present since `fe6d02984` (2026-11-18). The finding read only the library's loader. Dropped from scope. |
| F-P0-007 | info, holds | no action. |
| Q-02 | open | asked again in [qa.md](qa.md). |

## Facts the PLAN rests on (not findings)

- B2 is not yet on `develop`: `AGENTS.md` principle 2 holds no option B paragraph at `532a41fe7`.
- B5 is not yet on `develop`: no `access/services/policy_file.py`, no `PolicyDocument`; the roles
  file is a list read by `access.py:75` `load_role_definitions`.
- Documented deep imports of library-only names: `user-manual/iri-policy.adoc:215`
  (`schema_structure.iri_types`), `howto/prefix-registry.adoc:113` (`schema_structure.aggregate_keys`).
- A structured annotation value loads and passes the stock generators: a schema with
  `annotations: {rp_policy: {tag: rp_policy, value: {roles: [...]}}}` loads through `SchemaView`
  (value a `JsonObj`), and LinkML 1.12.1's SHACL, Pydantic, JSON-LD context and TypeScript
  generators and its linter run on it without error (planner's spike, scratchpad, 2026-12-04). The
  short form `rp_policy: {roles: [...]}` (no `tag`/`value`) fails in the loader with
  `TypeError: Annotation.__init__() got an unexpected keyword argument 'roles'`.
- LinkML's YAML dumper writes such an annotation back in the `tag`/`value` form, and the dumped
  schema reloads with the same value (planner's spike, 2026-12-04), so the converter can write it.
- The shapes already carry `sh:name`, `sh:description` and `sh:order` on 317 properties of the
  generator's own shapes (`rdf_persistence_generation/generated/shapes.ttl`); no `sh:group`, no
  editor or viewer hint is generated.
