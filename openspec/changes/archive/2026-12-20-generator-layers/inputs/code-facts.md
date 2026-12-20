<!-- SECONDARY INPUT: facts read from the checkout of 2026-12-18 (branch docs/shape-epic-candidates,
     develop at 7c5d1b882). Counted with `wc -l`; the issues' figures are weeks old. -->

# Code facts for generator-layers

## The generator outside `uml/`

- 44 hand-written modules besides `generated/` and `testkit/`: 22 at the package root, 13 in
  `checks/`, 9 in `extensions/` (counted by hand from `find` and `wc -l`; `testkit/` holds 5 more,
  `generated/rp_generation.py` is written by the generator and not counted by the guard).
- No layer folder exists. `.importlinter` has no `layers` contract for it. Its only contracts are
  `works-without-the-generate-extra` (a `forbidden` contract that names, by module path, `cli`,
  `config`, `manifest`, `pipeline`, `exceptions`, `schema_reading`, `module_cycles`, `problems`,
  `generated`, `testkit`, `uml`; it ignores `cli -> steps`), `library-never-imports-the-generator`,
  `library-never-imports-the-test-control`, and the `uml-*` contracts.
- `uml/` has four folders, `entrypoints`, `services`, `adapters`, `models`, the contract
  `uml-layers` (`entrypoints > services > adapters > models`), the contract
  `uml-passes-are-pure`, and one sibling-order contract per split package
  (`uml-qea-order`, `uml-aggregates-order`, `uml-classes-order`, `uml-links-order`,
  `uml-conventions-order`, `uml-workflows-order`). `test_uml_passes_pure.py` pins the order and
  has `test_every_sub_package_of_uml_is_one_of_the_four_layers`; `test_uml_package_contracts.py`
  fails a split package that has no `layers` contract.

## Modules over 300 lines (guard: `CEILINGS` in `tests/unit/tooling/test_module_size.py`)

Eight now, 3,900 lines (#818 says seven, 3,157 lines: `components.py` joined the list).

| Module | Lines now | Ceiling | Concerns seen (top-level symbols) |
|---|---|---|---|
| `extensions/pydantic_split.py` | 797 | 797 | import aliasing (`alias_imports`, `drop_imports`, `alias_leaf`), module naming (`target_module`, `_dotted_package`, `base_model_module`), classes `InternalAttribute`, `RpBaseModel`, `RpModule`, `SplitPydanticGenerator`, the incompatible-override tests (`_overrides_incompatibly` and seven `_changes_*`/`_loosens_*`), `_Run`, `render` |
| `checks/hard.py` | 682 | 682 | annotation tables and patterns (`ALLOWED_ANNOTATIONS`, `PATTERNED_ANNOTATIONS`), element, key, path, derived, workflow, summary, lookup and search problems (`_element_problems`, `_key_problems`, `_path_problems`, `_derived_problems`, `_workflow_problems`, `_summary_reason`, `_search_reason`, `_mark_problems`) |
| `extensions/typescript.py` | 638 | 638 | `ToolkitTypescriptGenerator`, clash checks (`_clashes`, `_family_clashes`, `_refuse_clashes`), shared and owner imports (`_imported_from_owners`, `_shared`, `_importing_toolkit`), the client and React files (`client_file`, `react_files`), served and merged modules (`_served_modules`, `_merged`), `render` |
| `checks/boundary.py` | 389 | 389 | kind and ownership problems, reference problems, direction problems, module problems, never-stored homes and holding problems, folder problems (`kind_folder_problems`, `LAYER_FOLDERS`, `FOLDER_EXEMPT`), `boundary_problems` |
| `extensions/asciidoc.py` | 387 | 409 (stale, above its lines) | mappings and text helpers (`mappings_of`, `adoc_text`, `adoc_cell`), `ToolkitDocGenerator`, `render` |
| `components.py` | 348 | 348 | OpenAPI components: hidden, shown, identifier properties; `_rewritten`; write-form references (`_pointed_at_write_forms`, `_with_write_forms`); `render` |
| `steps.py` | 338 | 338 | lint (`lint_problems`, `metamodel_aware_linter`), check steps, folder lookups (`_python_folder` … `_docs_folder`), `_write_typescript`, `_write_diagrams`, the `*_STEP` constants and `STEPS` |
| `lock.py` | 321 | 321 | summarise (`summarise`, `_locked_class`, `_merged`), compare (`changes` and the `_*_changes` helpers), draft (`draft`, `_drop_step`) |

Near the limit, not listed: `extensions/jsonld_context.py` 289, `testkit/conformance.py` 285,
`pipeline.py` 283 (#695 says an options model is "needed before the next addition there").

## Where the file work is (candidates for `adapters/`)

Modules that read or write files, run a process or print: `cli.py`, `config.py`, `lock_step.py`,
`manifest.py`, `pipeline.py`, `steps.py`, `strays.py` (runs `git`), `checks/hard.py`,
`checks/importable.py`, `extensions/typescript.py`. Pure values and rules: `problems.py`,
`exceptions.py`, `schema_reading.py`, `library_interface.py` (standard library only, by its own
docstring).

## What fixes the paths

- `manifest.py` `_toolkit_files()` hashes every `*.py` under `rdf_persistence_generation/` but
  `generated/` and `testkit/`, plus the templates and the `READING` modules of
  `library_interface.py`. Every generator edit therefore changes the `inputs` of every
  `rp-manifest.json`; the `outputs` entries change only if a generated file changes.
- `pyproject.toml`: `rp-generate = "rdf_persistence_generation.cli:main"`,
  `rp-uml2linkml = "rdf_persistence_generation.uml.entrypoints.cli:main"`. The testkit paths
  `rdf_persistence_generation.testkit` and `.testkit.freshness` are public
  (`tests/unit/testkit/test_public_imports.py`).
- `Makefile` imports `rdf_persistence_generation.extensions.typescript.react_files` (REACT_COPY).
- 171 test files import `rdf_persistence_generation`; the most imported are `generated.rp_generation`,
  `cli`, `config`, `steps`, `problems`.
- Templates are found by `Path(__file__).parents[1] / "templates"` (`extensions/pydantic_split.py`)
  and `Path(__file__).parent.parent / "templates"` (`extensions/typescript.py`): a moved module
  must keep resolving them.

## The issues, item by item

### #818 (F3)

Both asks open: no generator contracts outside `uml/`; eight modules listed.

### #698 item 1: open

`ToolkitTypescriptGenerator.source_folder` is a bare class annotation; `_generator()` assigns it
after construction; `written` reads it. (Item 2, `"with"` and `["label"]` in
`rdf_persistence/api/entrypoints/openapi.py`, is not this EPIC's: seed of `review-floor-sweep-two`.)

### #695

| Item | State |
|---|---|
| Split the feature test by Rule | Open. `tests/generator/feature/test_generation_across_targets.py` (389) star-imports `project_iri_steps` (226) and `reset_lock_steps` (261); `generation_across_targets.feature` has three Rules |
| One dotted-name test rejecting keywords | **Done.** `schema_reading.is_dotted_name` uses `keyword.iskeyword`; `uml/entrypoints/cli.py` and `extensions/pydantic_split.py` both import it |
| `project_iris.py`: `Entry` as a `NamedTuple`; `where()` with `ids.get`; shared LinkML namespace constant | Open. Entries are indexed (`entry[0]`, `entry[3]`); `where` still reads `ids[file]`; `LINKML_NAMESPACE` is defined in `checks/project_iris.py` and `LINKML_PREFIX` in `uml/services/schemas.py`, two literals of one URL |
| `pipeline.py` options model | Open. Both `noqa: PLR0913` are there (`_run_target`, `generate`); file is 283 lines |
| `lock_step.py` conventions | Open. `_refusals`, `reset_changes` literal and `_reset_record` (it prints) are as the issue says |
| `schema.py` `element_iri()` | Open but not here: `rdf_persistence/schema/services/schema.py` is a library module; `split-the-themes` DEC-2 puts it in its stage 3 |
| Test nits (E-11 step, skipped-extra test, defaults-only tests, repeated `EXIT_FAILED`) | Open, not individually re-verified; `EXIT_FAILED` is defined in both `project_iri_steps.py` and `reset_lock_steps.py` |
| The owner's call (unit and feature outlines both prove a row) | The owner's; not decided here |

### #629

| Item | State |
|---|---|
| Sibling-order contracts for the six split packages (S3-W1, S4-W3, S5-S3) | **Done** by `module-size-and-layers` DEC-5: `uml-qea-order` to `uml-workflows-order`, with `test_uml_package_contracts.py` |
| `test_uml_pass_signatures.py` skips (S6-W1) | **Done:** it calls `pytest.fail` for a listed pass that is missing, with a test of the failure |
| Pin on the `layers` list (S2-S3) | **Done** (`test_uml_passes_pure.py`, as `module-size-and-layers` DEC-5 says) |
| Packaging test checks `rp-uml2linkml` (L45-S5) | **Done:** `tests/unit/package/test_packaging.py` has the id |
| Pass counts pinned (D-12) | Open; `tests/generator/unit` has no count of index builds or `slot_by_uri` calls (only behaviour tests in `test_uml_toolkit.py`) |
| `models/dump.py` imports `yaml` (L3-W1) | Open: `import yaml` and `yaml.safe_dump` in `uml/models/dump.py` |
| Two `Findings` classes | Open: `uml/services/context.py` and `uml/services/aggregates/findings.py` |
| `ends()` returns private `_End`; `is_own_graph` in `screening.py` | Open (`uml/services/aggregates/owned_ends.py`, `screening.py`) |
| Other structure, efficiency, docs and scenario-map items | Not re-verified one by one; none touches a module this EPIC splits |
