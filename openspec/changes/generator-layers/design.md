# Design: split the generator's eight oversized modules

> Derives from: EPIC `generator-layers` (proposal.md), DEC-1 to DEC-17; #818 (split half), #695,
> #698 item 1. Capability `rp-package-boundaries`. MEDIUM, two stages, starts after none
> (DEC-12), rebases (RISK-1, RISK-2).

## Context

Eight generator modules are over the 300-line limit and listed in `CEILINGS`
(`tests/unit/tooling/test_module_size.py`). Each becomes a package of parts of at most 300 lines
at its present dotted path (DEC-13), with a sibling-order contract in `.importlinter` (DEC-3). No
behaviour and no generated file changes (DEC-8, No-gos). Three #695 floors ride in stage 1 and
#698 item 1 in stage 2.

### Anchors (`develop` d5188e9dd; Read, Grep; GitNexus not used)

| Anchor | What holds there |
|---|---|
| `checks/hard.py` (682), `checks/boundary.py` (389), `steps.py` (338), `lock.py` (321) | Stage 1 modules. Line counts on d5188e9dd. |
| `extensions/pydantic_split.py` (797), `extensions/typescript.py` (638), `extensions/asciidoc.py` (387, ceiling 409), `components.py` (348) | Stage 2 modules. |
| `cli.py`, the lazy `from rdf_persistence_generation import steps` | Reads `steps.STEPS` in a `try` for a missing `linkml`; `.importlinter` ignores `cli -> steps` in `works-without-the-generate-extra`. import-linter 2.11 fails on an ignore that no longer matches. |
| `cli.py` `warning_problems` | Module-level import from `checks.hard`; `cli` is a source of `works-without-the-generate-extra`. |
| `uml/services/tags.py` | Imports `ALLOWED_ANNOTATIONS`, `PATTERNED_ANNOTATIONS`, `pattern_of` from `checks.hard` (DEC-15). |
| `steps.py` `LINT_CONFIG = Path(__file__).with_name("lint.yaml")` | Module-relative path. |
| `pydantic_split.py` `TEMPLATE_DIR = Path(__file__).parents[1] / "templates" / "pydantic"`; `typescript.py` `REACT_TEMPLATES = Path(__file__).parent.parent / "templates" / …` | Module-relative paths. |
| `typescript.py` `_generator` | Builds `ToolkitTypescriptGenerator`, then sets `source_folder` (#698 item 1). |
| `Makefile` REACT_COPY recipe | `from rdf_persistence_generation.extensions.typescript import react_files`. |
| `tests/generator/unit/test_generate_cli.py` `without_linkml`; `test_freshness.py` (the comparison without the extra) | Delete `sys.modules["rdf_persistence_generation.steps"]` and the package attribute so the lazy import fails. |
| `tests/generator/unit/test_uml_package_contracts.py` `_uncovered`, `_layers_containers` | C1: every package of two or more modules below a layer of `uml/` is a `layers` container. |
| `manifest._toolkit_files` | Every generator `*.py` outside `generated/` and `testkit/` is an input of all 28 tracked `rp-manifest.json`. |
| `pipeline.py` (283) `_run_target`, `generate` | Both carry `# noqa: PLR0913`; `generate` is called by `cli.py` and eight test files, `reset_lock=` and `project_checks=` only by `cli.py` and `test_generate_cli.py`. |
| `lock_step.py` `_refusals`, `_reset_record`, `write_lock` | `reset: list | None`; `_reset_record` prints; `"reset_changes"` literal in `write_lock`. |
| `checks/project_iris.py` `Entry`, `where` | `Entry = tuple[str, str, str, str]`; `where` reads `ids[file]`. |

Importers of the eight modules (git grep on d5188e9dd): in the package `cli.py`, `steps.py`,
`checks/hard.py`, `extensions/asciidoc.py`, `lock_step.py`, `uml/services/tags.py`; the
`Makefile`; 45 test files under `tests/generator/` and two under `tests/unit/collaboration/`.
None under `tests/unit/testkit/` (the proposal's Impact names it; nothing there changes). No
generated file and no non-Python fixture names a generator module path.

## Goals and non-goals

Goals: no generator module over 300 lines; `CEILINGS` with no generator row after stage 2; one
contract per new package; the floors of DEC-9 (less DEC-17) and DEC-10. Non-goals: the proposal's
no-gos; any rename beyond DEC-13's underscore rule; any change to a test beyond where it finds a
name, except the two fixtures of [D-5](#d-5).

## Decisions

<a id="d-1"></a>**D-1: the package recipe (DEC-13, DEC-6, DEC-7).** For module `m.py`: create
`m/`, move every definition into exactly one part, untouched except the underscore rule, delete
`m.py`, write `m/__init__.py` with the old docstring only. Each importer imports each name from its
part. Imports inside a part are absolute (`from rdf_persistence_generation.checks.hard.keys import
…`), as `uml/` does. The class of a LinkML generator stays one class; what moves out of it becomes
a module function taking the values it reads (a `SchemaView`, a mapping), never the generator.

Four packages get a part named `render` that holds a function `render` (`pydantic_split`,
`typescript`, `asciidoc`, `components`). After the split `<package>.render` is the module, so a
call `typescript.render(...)` fails ("module is not callable"), and an unchanged
`from <package> import render` silently binds the module. The rule:

- A file that imports the function by name keeps its local name and changes only the path:
  `from rdf_persistence_generation.extensions.pydantic_split import render as render_modules`
  becomes `from rdf_persistence_generation.extensions.pydantic_split.render import render as
  render_modules`. On d5188e9dd: `test_declared_rules.py`, `test_ext_pydantic_extra.py`,
  `test_ext_pydantic_split.py`, `test_ext_pydantic_strict.py`, `test_ext_pydantic_union.py`,
  `test_ext_pydantic_validators.py`, `test_generated_source_safety.py`, `test_templates.py`,
  `test_library_names.py` (`pydantic_split`); `test_ext_asciidoc.py` (`asciidoc`, a local
  import); `test_openapi_components.py` (`components`).
- A file that calls it through the package (`<leaf>.render(...)`) imports
  `from rdf_persistence_generation.<path>.render import render as <leaf>_render` and calls
  `<leaf>_render(...)`, `<leaf>` being `pydantic_split`, `typescript`, `asciidoc` or
  `components`. On d5188e9dd: `steps.py` (all four; after 1.5 in the `steps/` parts);
  `test_components_served.py` (3 calls); `test_consumer_problem.py` (`typescript` 1,
  `pydantic_split` 7); `test_ext_typescript.py` (13); `test_react_layer_module.py`,
  `test_typescript_client_module.py`, `test_typescript_imports.py`,
  `test_typescript_toolkit_owner.py` (1 each); `test_typescript_service_types_adversarial.py` (4).
- A patch target names the module `<package>.render` as a dotted string ([D-8](#d-8)).

<a id="d-2"></a>**D-2: the module map.** Line counts are estimates from the source (Assumed:
within 20 lines). Levels are top first; `|` joins parts of which none imports another, per
import-linter's `layers` rule. The builder writes the order the moved imports give; a level that
differs from this table is reported, not drift, while each part keeps its concern.

| Package | Part: what it holds (about lines) | Order |
|---|---|---|
| `checks/hard/` | `check`: `QUOTES`, `VERSION_KEY`, `_version_problems`, `stored_schema_problems`, `_stored_classes`, `hard_problems`, `warning_problems` (120). `classes`: `DESCRIBED`, `RESERVED_PREFIX`, `_inherited_path`, `_path_problems`, `_described_problems`, `_iri_type_problems`, `_reserved_segment_problems`, `_workflow_problems`, `_annotated_workflow_problems`, `_bad_derived_slot`, `_derived_problems`, `_client_written`, `_reserved_served_types`, `_write_form_problems`, `_name_clash`, `_class_problems` (240). `elements`: `ELEMENT_METASLOTS`, `VALUE_METASLOTS`, `_has_default_prefix`, `_element_problems`, `_unique_key_problems`, `_schema_problems`, `_value_problems`, `_slots_by_iri`, `_declared_slots`, `_slot_iri_problems`, `_slot_name_problems` (120). `keys`: `_bad_key_slot`, `_scoped_key_reasons`, `_key_problems` (70). `marks`: `SUMMARY_KEYS`, `LABEL`, `_summary_reason`, `_lookup_reason`, `_search_reason`, `_mark_problems` (60). `annotations`: `CORE_MODEL`, `URL_SEGMENT`, `BOOLEAN`, `SEGMENT_ANNOTATIONS`, `SLOT_NAME_PATTERN`, `SLOT_NAMES_PATTERN`, `POSITIVE_INTEGER_PATTERN`, `PATTERNED_ANNOTATIONS`, `METAMODEL_ANNOTATIONS`, `ALLOWED_ANNOTATIONS`, `GENERATION_ALLOWED_ANNOTATIONS`, `_annotated_elements`, `segment_pattern`, `pattern_of`, `_lowered`, `_annotation_problems` (140) | `check` > `classes \| elements` > `keys \| marks` > `annotations` |
| `checks/boundary/` | `check`: `boundary_problems` (40). `references`: `REFERENCE_CLASSES`, `_NO_TECHNICAL_OR_ACCESS`, `IMPORT_RULES`, `_is_activity`, `_use_cases`, `_ownership_problems`, `_may_be_referred_to`, `_reference_problems`, `_direction_problems`, `module_name`, `_imported`, `_module_problems` (140). `holding`: `WHY_NOT_HELD`, `_held_slots`, `_may_hold`, `_held_ancestors`, `_holding_problems`, `_never_stored_root_problems` (80). `folders`: `GENERATED`, `DOMAIN_FOLDERS`, `TECHNICAL_FOLDERS`, `LAYER_FOLDERS`, `THEME_PATH`, `FOLDER_EXEMPT`, `derived_kind`, `mixed_kind_problems`, `_is_exempt`, `toolkit_themes`, `_in_a_theme`, `_folder_message`, `kind_folder_problems` (110). `kinds`: `VALUE`, `NEVER_STORED`, `_kind_of`, `technical_classes`, `never_stored_homes`, `_is_technical` (45) | `check` > `references \| holding \| folders` > `kinds` |
| `steps/` | `order`: the 14 `*_STEP` constants and `STEPS` (50). `lint`: `LINT_CONFIG`, `PREFIX_RULE`, `CANONICAL_PREFIX`, `LINTER_SCHEMA_VIEW`, `_lint_config`, `raised_rules`, `_lint_files`, `metamodel_aware_linter`, `_excluded`, `_lint_problems`, `lint_problems` (70). `checks`: `_rules_problems`, `_boundary_problems`, `_toolkit_packages`, `_generated_by`, `_root_names`, `_metamodel_root_names`, `_stores_its_roots_here`, `_hard_problems` (100). `writes`: `_python_folder`, `_typescript_folder`, `_components_folder`, `_diagrams_folder`, `_docs_folder`, `_typescript_owners`, `_toolkit_folder`, `_write_typescript`, `_MODULE_DIAGRAMS`, `_write_diagrams` (80) | `order` > `lint \| checks \| writes` |
| `lock/` | `draft`: `DRAFT_DESCRIPTION`, `_drop_step`, `_unresolved_step`, `draft` (45). `changes`: `described`, `_slot_changes`, `_class_changes`, `_by_iri`, `_class_slot_changes`, `_enum_changes`, `_all_class_changes`, `_all_enum_changes`, `changes` (135). `summary`: `_iri`, `_range_of`, `_stored_classes`, `_locked_slot`, `_locked_class`, `_slot_key`, `_merged` (public as `merged`), `_merge_group`, `_locked_enum`, `summarise` (135) | `draft` > `changes` > `summary` |
| `extensions/pydantic_split/` | `render`: `TEMPLATE_DIR`, `INIT`, `INIT_DOC`, `_Run`, `_generator`, `render`, `_second_pass`, `_package_init` (130). `generator`: `SplitPydanticGenerator`, its `after_generate_slot` reduced to a call of `fields`' attribute function (285). `fields`: `InternalAttribute`, `_LIST_DEFAULT`, `_named_after_slot`, `_list_default`, `_default_factory`, `_python_module`, `_python_import`, and the body of `after_generate_slot` as a function taking the slot, the view, the member names and the class-name function (110). `overrides`: `_overrides_incompatibly`, `_incompatible_with`, `_loosens_requiredness`, `_changes_multiplicity`, `_changes_list_range`, `_changes_list_inlining`, `_changes_inlining`, `_leaves_the_range`, `_is_class`, `_is_under` (95). `modules`: `METAMODEL_DIR`, `GENERATED_LEAF`, `BASE_MODEL`, `BASE_MODULE`, `public_package`, `_required_annotation`, `metamodel_module`, `toolkit_base_module`, `base_model_module`, `target_module`, `_dotted_package`, `RpBaseModel`, `RpModule` (100). `aliases`: `LIBRARY_MODULES`, `SHADOWABLE`, `TYPING`, `alias_imports`, `drop_imports`, `alias_leaf`, `alias_heads`, `_import_type_checking` (95) | `render` > `generator` > `fields` > `overrides \| modules \| aliases` |
| `extensions/typescript/` | `render`: `render`, `_module_files` (55). `served`: every reader of `SERVED_SCHEMAS`: `_clashes`, `_family_clashes`, `_refuse_clashes`, `_is_served`, `_served_modules`, `_with_served`, `_pointing_at_merged`, `_merged`, `_merged_imports`, `_shared`, `_shared_modules`, `_shared_names`, `_importing_toolkit` (250). `owners`: `_specifier`, `_imported_from_owners`, `_importing` (45). `generator`: `ToolkitTypescriptGenerator`, `_generator` (260). `files`: `TEMPLATES`, `SERVICE_MODULE`, `CLIENT_MODULE`, `CLIENT_TEMPLATE`, `OPENAPI_FETCH_PIN`, `REACT_MODULE`, `REACT_LAYER_PINS`, `USE_CLIENT`, `REACT_TEMPLATES`, `MODULE_TEMPLATE`, `INDEX_TEMPLATE`, `INDEX_NAME`, `_file`, `client_file`, `react_files`, `with_index` (85). `types`: `NUMBER_URIS`, `LANG_STRING_TYPE`, `UNION`, `_has_interface`, `family_name`, `_suffix`, `_array_of`, `doc` (45) | `render` > `served` > `owners` > `generator` > `files \| types` |
| `extensions/asciidoc/` | `render`: `render` (15). `generator`: `ToolkitDocGenerator` less what moves (280). `roles`: `_roles`, `_role_transitions`, `_workflow`, `_part_map` as functions (90). `text`: `TEMPLATES`, `TEMPLATE`, `ATTRIBUTE_REFERENCE`, `NO_PREFIX`, `MAPPING_KINDS`, `mappings_of`, `adoc_text`, `adoc_cell`, `_text`, `_prefix_of` (45) | `render` > `generator` > `roles` > `text` |
| `components/` | `render`: `_generated`, `_declared`, `_refuse_import_of_a_later_schema`, `_left_out`, `render`, every reader of `SERVED_SCHEMAS` (75). `forms`: `CLOSED_KEYS`, `_open_when_abstract`, `_trimmed`, `_retargeted`, `_pointed_at_write_forms`, `_write_form_reference`, `_write_form`, `_with_write_forms` (115). `properties`: `JsonSchema` (the alias `render` and `forms` also use), `_hidden_properties`, `_shown_tracking`, `_identifier_properties`, `PROPERTIES_KEY`, `TYPE_PROPERTY`, `TYPE_SCHEMA`, `STRING_SCHEMA`, `STRING_RANGES`, `ITEMS_KEY`, `ARRAY_TYPE`, `KEPT_ON_REWRITE`, `LANG_STRING_SCHEMA`, `_derives_from`, `_is_string_range`, `_rewritten`, `_rewrites`, `_shown_properties` (140) | `render` > `forms` > `properties` |

Every module-level name of the eight modules on d5188e9dd is in this table (checked by listing
each module's top-level `def`, `class` and assignments with `grep` and comparing). The size of
`pydantic_split/generator.py` is the class (257 lines today) less the 24 lines of
`after_generate_slot` that move to `fields`, plus about 50 lines of imports: about 285. A part the
builder finds over 300 lines, or a concern that does not fit one part, goes back to the planner
(rabbit-hole "Splitting by line count"); RISK-4 names the likely ones.

<a id="d-3"></a>**D-3: one contract per package (DEC-3).** `.importlinter` gets
`[importlinter:contract:generator-<name>-order]`, `type = layers`, `containers =` the package,
`layers =` the order of [D-2](#d-2), `exhaustive = true`, the name line "the parts of `<package>`
keep their sibling order (generator-layers DEC-3)". Names: `hard`, `boundary`, `steps`, `lock`,
`pydantic-split`, `typescript`, `asciidoc`, `components`.

<a id="d-4"></a>**D-4: the coverage test (DEC-3).** `test_uml_package_contracts.py` gains C3: every
package of the generator outside `uml/` with two or more modules is the container of a `layers`
contract. C1's glob `uml_dir.glob("*/*/**/__init__.py")` starts two levels down, so it would miss
`steps/`, `lock/` and `components/`. `_uncovered` therefore takes the list of `__init__.py` paths,
the folder they are relative to and its dotted name. C1 passes its glob unchanged. C3 passes
`GENERATOR_DIR.rglob("__init__.py")` less: the generator's own `__init__.py`, the
`__init__.py` of `checks/` and `extensions/` (their sub-packages are scanned), and every
`__init__.py` under `uml/` (C1's), `generated/` and `testkit/`. It reuses `_layers_containers`.

<a id="d-5"></a>**D-5: the without-the-extra fixtures.** Today they delete one `sys.modules` key.
After the split the parts of `steps/` stay cached and `cli` would find them without importing
`linkml`, so the two tests would pass for the wrong reason or fail. Both fixtures delete every key
equal to `rdf_persistence_generation.steps` or starting with `rdf_persistence_generation.steps.`
(with `raising=False` where they had it), and keep the `delattr` of the package attribute. They
change before the split (task 1.2), green before and after.

<a id="d-6"></a>**D-6: `cli` and the extra contract (DEC-3).** `cli.py` imports the order lazily
from `rdf_persistence_generation.steps.order` and reads its `STEPS`; the ignore line becomes
`rdf_persistence_generation.cli -> rdf_persistence_generation.steps.order`. `warning_problems`
comes from `checks.hard.check`. No other line of `works-without-the-generate-extra` changes.

<a id="d-7"></a>**D-7: module-relative paths.** A part one level deeper climbs one more level:
`LINT_CONFIG = Path(__file__).parents[1] / "lint.yaml"`; `TEMPLATE_DIR =
Path(__file__).parents[2] / "templates" / "pydantic"`; `REACT_TEMPLATES =
Path(__file__).parents[2] / "templates" / TEMPLATES / REACT_MODULE`. The renderer and lint tests
read these files, so a wrong level fails them.

<a id="d-8"></a>**D-8: a patched name has one binding, or the test patches each.** A patch target is
written as the dotted string of the module that binds the name, so no `render` module is confused
with the `render` function ([D-1](#d-1)). In `typescript` every reader of `SERVED_SCHEMAS` is in
`served`: the tests patch
`"rdf_persistence_generation.extensions.typescript.served.SERVED_SCHEMAS"`. In `components` all
readers are in the module `components/render.py`: the tests patch
`"rdf_persistence_generation.components.render.SERVED_SCHEMAS"`. In `pydantic_split`,
`METAMODEL_DIR` is read by `modules` and by `SplitPydanticGenerator.generate_module_import`: the
two tests that patch it patch both `"…pydantic_split.modules.METAMODEL_DIR"` and
`"…pydantic_split.generator.METAMODEL_DIR"` (DEC-14: a `monkeypatch` target).

<a id="d-9"></a>**D-9: the pipeline options (DEC-9, DEC-16).** `pipeline.py` gains
`@dataclass(frozen=True) class RunOptions` with `reset_lock: bool = False` and
`project_checks: Sequence[ProjectCheck] = ()`; `generate(targets, base, steps, *, check, options:
RunOptions | None = None)`, `None` read as `RunOptions()`. Inside, one private frozen
`_Batch(targets, base, steps, reset_lock)` is passed to `_run_targets(batch, stagings)` and
`_run_target(batch, target, staging)`. Both `noqa: PLR0913` go. Callers: `cli.py` and the two
calls of `test_generate_cli.py` that pass `project_checks=`; the other `generate(...)` calls pass
only `check=` and do not change.

<a id="d-10"></a>**D-10: `lock_step.py` (DEC-9).** The `None`-or-list `reset` argument goes:
`_refusals` is removed and its two guards move into `lock_problems`, in today's order. First the
"version … the chain already left" problem (from a helper `_left_problems(new, left)`); then, when
`old is None`, return; when `old.schema_id != new.schema_id`, add the "is the lock of …" problem
and return; only then compute the change list, `_reset_problems(...)` on a reset and
`_change_problems(old, new)` otherwise. So no change list is computed without an old lock of the
same schema, as today. `RESET_CHANGES = "reset_changes"` names the field in
`write_lock`'s `exclude`. `_reset_record` returns `(record, accepted)` and `write_lock` prints
each accepted line, in the order and words of today, before it stages the lock.

<a id="d-11"></a>**D-11: `project_iris.py` (DEC-9, DEC-16, DEC-17).** `class Entry(NamedTuple)`
with `kind`, `file`, `name`, `slot_range`; index reads become field reads; sorting and messages are
those of the tuple. `where()` reads `ids.get(file, file)`. `LINKML_NAMESPACE` stays (DEC-17).

<a id="d-12"></a>**D-12: `source_folder` at construction (DEC-10).** `ToolkitTypescriptGenerator`
becomes a `@dataclass` with `source_folder: Path = field(kw_only=True)`, no default; `_generator`
passes `source_folder=schema_path.parent` and no longer sets it after. `TypescriptGenerator` is a
dataclass with defaulted fields, so a keyword-only field without a default is allowed.

## Algorithm

Per split task, in the builder's own worktree:

1. `make check-architecture` before; keep its report.
2. Apply [D-1](#d-1) and [D-2](#d-2); [D-7](#d-7) and [D-8](#d-8) where they apply; repoint every
   importer (the `Anchors` list; `git grep` the old dotted path and the old file path to find
   them all).
3. Add the contract ([D-3](#d-3)); remove the module's `CEILINGS` row (the size guard flags a
   row whose module is gone).
4. `make generate`; `git diff --stat` lists only `rp-manifest.json` files besides the edited
   sources, tests, `.importlinter` and docs, and in each manifest only `inputs` lines change
   (DEC-8).
5. Narrow checks, then `make check-architecture`: the same contracts kept as in step 1 plus the
   new one.

Example, `lock.py`: `lock/__init__.py` (docstring), `lock/summary.py`, `lock/changes.py`,
`lock/draft.py`; `_merged` becomes `merged` as `changes` imports it; `lock_step.py` imports
`changes`, `described` from `lock.changes`, `draft` from `lock.draft`, `summarise` from
`lock.summary`; `tests/generator/unit/lock_helpers.py`, `test_lock.py`,
`test_lock_adversarial.py` likewise; contract `generator-lock-order` with layers `draft`,
`changes`, `summary`; `CEILINGS` loses `lock.py`. Holds when `make generate` changes only
`inputs`; breaks when a test asserts on an old path (none found).

## Anti-patterns

| Instead of | Do | Why |
|---|---|---|
| `from .hard import *` or a name re-exported in `__init__.py` | import from the part | DEC-7: no shim |
| a base class per part (`class A(B, C)`) | functions the class calls | DEC-6 |
| cutting a function in two to fit 300 lines | move a whole concern | rabbit-hole; back to the planner |
| renaming or "tidying" while moving | move as is; only the underscore rule | No-gos |
| a test asserting the package layout | the coverage test C3 and the contract | DEC-3, DEC-8 |
| a new LinkML class for an option | a frozen dataclass | DEC-16 |

## Invariants

| ID | Invariant | Example (holds; breaks) | Write paths | Test |
|---|---|---|---|---|
| INV-1 | A split changes no generated file. | Holds: after `make generate`, `git diff` shows `inputs` lines of `rp-manifest.json` only. Breaks: a `react_files` header or a template path read one level too high changes `rp_react/*.ts`. | create: none; update: none; replace: none; delete: none; bulk or import: none; internal: `make generate` (`rp-generate`), checked by the DEC-8 diff | the DEC-8 diff after `make generate`, per task and per stage; `check-freshness` in `make check-quality` |
| INV-2 | No generator module is over 300 lines once its stage merges, and `CEILINGS` lists no generator module after stage 2. | Holds: `typescript/served.py` at 250. Breaks: `pydantic_split/generator.py` at 310. | create: none; update: none; replace: none; delete: none; bulk or import: none; internal: none | `tests/unit/tooling/test_module_size.py` |
| INV-3 | Every new package is the container of a `layers` contract that `make check-architecture` keeps. | Holds: `steps/` with `generator-steps-order`. Breaks: `lock/` with no contract. | create: none; update: none; replace: none; delete: none; bulk or import: none; internal: none | C3 ([D-4](#d-4)); `make check-architecture` |
| INV-4 | What runs without the `generate` extra imports no `linkml`. | Holds: `cli -> checks.hard.check` reaches `linkml_runtime` only. Breaks: `warning_problems` moved into a part that imports `steps.lint`. | create: none; update: none; replace: none; delete: none; bulk or import: none; internal: none | `works-without-the-generate-extra`; the two tests of [D-5](#d-5) |

This change has no stored data, so no create, update, replace, delete or bulk path exists for any
invariant. The one path that writes what INV-1 protects is `make generate`, which runs
`rp-generate` over the split code; the DEC-8 diff is its check. INV-2 to INV-4 hold over source
files and imports, which no run writes; their checks run on every PR.

## Error matrix

| Case | What happens | Answer |
|---|---|---|
| A module-relative path left as it was | The template or `lint.yaml` is not found; renderer and lint tests fail | [D-7](#d-7) |
| A call `<leaf>.render(...)` or a `from <package> import render` left as it was | "module is not callable", or the module bound where the function was meant | [D-1](#d-1) render rule |
| `cli -> steps` ignore left unchanged | import-linter fails on an unmatched ignore | [D-6](#d-6) |
| Only `…steps` removed from `sys.modules` | The extra tests no longer prove exit 2 | [D-5](#d-5) |
| A test patches a name in a part that does not read it | The patch is silent; the test may pass while proving less | [D-8](#d-8); the builder `git grep`s each patched name in the package |
| A part imports a sibling on its own level | The contract fails | Move the level ([D-2](#d-2) note) |
| A part over 300 lines | The size guard fails | Back to the planner (RISK-4) |
| `make generate` diff shows more than `inputs` | DEC-8 fails | The task is not done; find the moved behaviour |
| A `CEILINGS` row left for a removed module | The size guard flags "gone" | Remove it in the same task (Algorithm step 3) |
| A builder runs pytest before `make generate` | The session stops (manifest inputs changed) | Own worktree, `make generate` first (tasks.md guards) |
| `ToolkitTypescriptGenerator` built without `source_folder` | `TypeError` at construction | [D-12](#d-12), task 2.3's test |

## Risks

- **RISK-1 Parallel edits to `checks/hard.py`.** `search-in-list-screens` 1.2, `model-extension`,
  `file-routes-per-class` stage 3, `delete-with-referenced` and `split-the-themes` edit or import
  it. A rebase may land a rule in the wrong part. At stage start the lead re-reads the map of
  [D-2](#d-2) against the rebased module; a new rule goes to the part of its concern.
- **RISK-2 `steps.py` is edited by `client-for-servers`** (`_client_folder`, `_write_typescript`),
  so DEC-12 and Q-2's "stage 1 touches no file the client work edits" does not hold. Whichever
  lands second rebases; the new functions go to `steps/writes.py`.
- **RISK-3 Concurrent sessions.** This EPIC must not run beside `client-for-servers` stage 1 or the
  fix session for #1046 and #1058 (they edit `steps.py`, `extensions/typescript.py` and its
  templates). The lead checks before each stage start; no task covers it.
- **RISK-4 Parts near the limit.** `pydantic_split/generator.py` (about 290),
  `asciidoc/generator.py` (about 280), `typescript/generator.py` (about 260), `pipeline.py` after
  [D-9](#d-9) (283 plus about 12). Over 300 goes back to the planner, not cut by lines.
- **RISK-5 A consumer importing a deep path** (Need served: assumed none). The CHANGELOG names the
  new paths at close.
- **RISK-6 One ADDED scenario has no test.** "a split is regenerated" is proved by `make generate`
  and its diff (DEC-8 rejects a byte-comparison test), so `make check-map CHANGE=generator-layers`
  names it as unmarked. Assumed: the lead accepts the stage-close diff as its evidence; otherwise
  the scenario is reworded or a test is added, the owner's call.
- **RISK-7 Parallel tasks meet in the same lines.** In stage 1, 1.3 and 1.6 each add a block to
  `.importlinter` and remove a row of `CEILINGS`, and 1.8 runs beside them in another worktree; in
  stage 2, 2.1, 2.2 and 2.4 also edit import lines in `steps/`. The lead merges in task order and
  resolves those conflicts, which are path lines, contract blocks and table rows only.

## Test strategy

**Tests moved or rewritten.** Moved: none. Rewritten: the `without_linkml` fixture of
`test_generate_cli.py` and the comparison test of `test_freshness.py` ([D-5](#d-5)); both stay in
the generator lane (PR workflow "generator", `make test-generator-ci`; nightly `test-generator`)
and still prove that a missing extra exits 2 naming the extra, and that the freshness comparison
runs without it. The two `generate(..., project_checks=...)` calls of `test_generate_cli.py`
([D-9](#d-9)) stay in the same lane and prove the same. Every other test edit changes only where
a name is found (DEC-14) and runs where it ran: `tests/generator/**` in the generator lane,
`tests/unit/**` in `test-unit-ci`; the size guard and C3 also in `check-guards`.

New tests, all in the generator lane: C3 and its `tmp_path` case; in `test_generate_cli.py`, a
`generate` call with `RunOptions(project_checks=…)` running the check; in `test_lock_step.py`,
`_reset_record` returning the accepted lines without printing (the print is still asserted by its
existing tests; the guards moved out of `_refusals` are proved by the existing lock tests staying
green); in `test_ext_typescript.py`, construction without
`source_folder`; in `test_project_iris.py`, an `iri_index` entry read by `kind`, `file`, `name`,
`slot_range`. Proof of INV-1 is `make generate` and its diff, not a test (DEC-8).
