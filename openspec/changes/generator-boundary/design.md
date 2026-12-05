> Derives from: EPIC `generator-boundary` (proposal.md), backlog B10 of the toolkit critical review.
> Decisions DEC-1 to DEC-11 are the EPIC's; D-1 to D-11 below are the PLAN's. The developer answered
> the four questions on 2026-12-04, each with the recommended option ([inputs/qa.md](inputs/qa.md)).
> Clarity gate:
> [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Re-checked on `develop` at `532a41fe7` ([inputs/recheck.md](inputs/recheck.md)):

- The generator imports 22 library modules. `schema_structure.py` (952 lines) is imported 29
  times and `schema.py` 17 times; the rest are generated models, constants
  (`vocabulary.py`, `core/services/artifacts.py`, `iris/domain/layout.py`,
  `persistence/services/list_parameters.py`), `core.domain.sparql.term` (`lock.py:16`, `:292`),
  `core.services.yaml_files.SHOWN` (`uml/adapters/qea/database.py:10`, `:79`),
  `persistence.services.listing.family_listable_slots` (`checks/hard.py:32`), the role and workflow
  loaders (`extensions/asciidoc.py:22-25`, `uml/adapters/write.py:18-20`,
  `uml/services/workflows/statechart.py:14`), the migration loader (`lock_step.py:14-16`), and, in
  the conformance testkit, `api.services.documents.Documents`, `api.services.shacl.validate_locked`,
  `persistence.services.mapper.generated_models_of` (`testkit/conformance.py:29-32`).
- The manifest records the library files matched by `schema/services/schema*.py`
  (`manifest.py:39-40`, `_toolkit_files` `:85-90`), so `schema.py` and `schema_structure.py` are
  inputs of all 28 manifests, while `vocabulary.py` and the other constant modules, which also shape
  output, are not recorded.
- Roles and workflows: the converter derives them (`uml/services/convert.py:224-233`, written by
  `uml/adapters/write.py`, checked at `:84-96` with `load_role_definitions`, `AccessRules`,
  `Workflows.from_files`); `rp-generate` only reads hand-written files beside the schema for the
  docs step (`config.py:70-81` `workflow_files`, `roles_files`; `extensions/asciidoc.py:124`,
  `:147`) and records them as inputs (`manifest.py:116-120`).
- Shapes: `extensions/shacl.py` already writes `sh:name`, `sh:description`, `sh:order`; no group or
  hint.
- After B5 (planned, not yet on `develop`): `PolicyDocument` (generated in
  `rdf_persistence/access/domain/generated/rp_access.py`), `load_policy` in
  `rdf_persistence/access/services/policy_file.py`; the roles file is a mapping
  `{roles: [...], agents: [...]}`, a list still valid (B5 DEC-6, design D-2). This PLAN produces that
  mapping and reads it with `load_policy`; it adds nothing to it.

## Goals / Non-Goals

**Goals:** a written, checked line between the library and the generator; the manifest records
what shapes output; library edits to runtime-only schema helpers no longer stop pytest; roles and
workflows derived from the model on both paths; a drift check on the EA path; form hints on the
shapes; a contract for B7 and B11.

**Non-Goals:** the EPIC's no-gos; the typed client; the React layer; write-back to EA; enum and
module-import diagrams; migration skeletons (already done).

## Decisions

### D-1

**The line** (DEC-1). New module `rdf_persistence_generation/library_interface.py`:

- `READING: tuple[str, ...]`, the reading interface (manifest inputs, D-4):
  `rdf_persistence.schema.services.schema`, `rdf_persistence.schema.services.schema_structure`,
  `rdf_persistence.schema.services.vocabulary`, `rdf_persistence.core.services.artifacts`,
  `rdf_persistence.core.domain.sparql`, `rdf_persistence.iris.domain.layout`,
  `rdf_persistence.persistence.services.list_parameters`.
- `CONTRACTS: tuple[str, ...]`: `rdf_persistence.core.domain.base`,
  `rdf_persistence.core.domain.exceptions`; and every module with a `generated` package in its
  dotted path (`is_generated(module)`: `".generated." in module or module.endswith(".generated")`).
- `LOADERS: tuple[str, ...]`: `rdf_persistence.access.services.policy_file` (B5),
  `rdf_persistence.access.services.access` (`AccessRules`, needed by `Workflows.from_files`),
  `rdf_persistence.collaboration.services.workflows`,
  `rdf_persistence.migrations.services.migrations`. They refuse what start-up would refuse; they
  shape no output, so they are not inputs.
- `TESTKIT_ONLY: tuple[str, ...]`, allowed only under `rdf_persistence_generation/testkit/`:
  `rdf_persistence.testkit.graphs`, `rdf_persistence.api.services.documents`,
  `rdf_persistence.schema.services.shacl` (B5's task 1.5 moves `api/services/shacl.py` there; until
  that is on `develop` the entry is `rdf_persistence.api.services.shacl`),
  `rdf_persistence.persistence.services.mapper`. The conformance kit must read a body exactly as the
  server does (`Documents.expand`); a copy would test the copy.
- `is_allowed(importer: str, module: str) -> bool`: true for a module outside `rdf_persistence`,
  for a generated module, or for a module in `READING`, `CONTRACTS` or `LOADERS`, or in
  `TESTKIT_ONLY` when `importer` starts with `rdf_persistence_generation.testkit`. A bare
  `import rdf_persistence` (the facade) is allowed only for the importers in `FACADE_READERS`
  (today `rdf_persistence_generation.technical_checks`, which reads `__all__`, D-3).
- The module imports only the standard library: `manifest.py` imports it, and `manifest.py` is
  under the `works-without-the-generate-extra` contract (`.importlinter:130-153`).

The check, `tests/generator/unit/test_library_interface.py` (unit): parses every `.py` under
`rdf_persistence_generation/` with `ast`, takes every `Import` and `ImportFrom` (at any depth, so
function-level imports count) whose module is `rdf_persistence` or starts with `rdf_persistence.`,
and fails with one line per breach, `<file>:<line> imports <module>`. It closes three bypasses the
fresh gate named:

- **A submodule imported from its package.** `from rdf_persistence.persistence.services import
  session` is read as the module `rdf_persistence.persistence.services.session` when that name is a
  module (`importlib.util.find_spec`), else as the package with an attribute.
- **A re-exported name.** For each `from M import n` with M allowed, the test imports M and, when
  `getattr(M, n)` has a `__module__` inside `rdf_persistence`, requires that module to be allowed
  too (a name defined in `persistence.services.session` and re-exported by an allowed module
  fails). A constant has no `__module__`, so the test also parses M with `ast`: a name `n` that M
  itself imports from a library module that is not allowed is refused the same way.
- **A dynamic import.** Every call of `importlib.import_module`, `import_module` or `__import__`
  whose first argument is a string literal starting with `rdf_persistence` is checked like an
  import; a call with a computed argument is a breach unless its file is in
  `DYNAMIC_IMPORTERS` (today `testkit/__init__.py`, whose `_LAZY_NAMES` name generator modules only;
  `testkit/conformance.py:89` and `checks/importable.py:51`, which import the consumer's generated
  modules by the names its target gives).

A second case fails when a
module named in `READING`, `LOADERS` or `TESTKIT_ONLY` does not exist (a rename in the library
shows here first). Until task 1.5, a tuple `KNOWN_BREACHES` in the test lists today's breaches by
`(file, module)`; each task that removes one removes its row; 1.5 deletes the tuple.

### D-2

**The split of `schema_structure.py`** (DEC-3). Measured at `532a41fe7` with an `ast` call graph
of the module (every top-level name, and the top-level names each one's body refers to), and the
names each package imports from it (`from … schema_structure import`, or `schema_structure.<name>`).
The fresh gate found that a split by name search broke the rule; this table replaces it.

The rule, on that graph: **L** is the closure of the names library modules import; **G** the
closure of the names generator modules import. A name in L and in G **stays**; a name in L only
moves to `rdf_persistence/schema/services/served_structure.py`; a name not in L moves to
`rdf_persistence_generation/schema_reading.py`. So a staying name calls only staying names (checked:
none calls outside), a moved library name calls only staying or library names (checked: none calls
a generator name), and `schema_structure.py` never imports `served_structure.py`. Each builder
re-runs the scan on the tree it starts from (RISK-3) and moves what it gives, not this table, when
they differ.

| Goes to | Names | Lines |
|---|---|---|
| `rdf_persistence_generation/schema_reading.py` | 12 functions and classes and 5 constants: `ABSENT`, `ANY_OF`, `EXACTLY_ONE_OF`, `PRESENT`, `UNDER_WORKFLOW`, `Alternative`, `UnsupportedRuleError`, `generated_schemas`, `inherits_from_metamodel`, `is_dotted_name`, `is_generated_with`, `is_switched_on`, `keyed_slots`, `owned_class_names`, `pointer_of`, `presence_alternatives`, `python_package_of`; private `_SUPPORTED_CONDITION_FIELDS`, `_alternative`, `_condition_presence`, `_holds_objects`, `_keys_of` | 119 |
| `rdf_persistence/schema/services/served_structure.py` | 14 functions and 2 constants: `DESCRIPTION`, `TENANT_ACCESS`, `aggregate_keys`, `holds_iri_value`, `internal_predicates`, `iri_types`, `lookup_slots`, `rdf_term`, `refuse_internal`, `refusing_classes`, `root_class_iris`, `root_paths`, `summary_slots`, `tenant_access_class`, `tenant_root_class`, `whole_class_iris`; private `_marked_slots`, `_only` | 151 |
| stays in `schema_structure.py` | 57 functions and 11 constants (68 public names, among them `annotation`, `flag`, `family`, `generation_view`, `apply_defaults`, `served_roots`, `database_roots`, `slot_field`, `write_set`, `dependence_links`, `holds_text`, `holds_iri`, `iri_type_of`, `kebab_case`, `is_service_written`, `client_written_roots`, `owned_classes`, `is_scoped`, `keyed_roots`, `unique_keys_of`) and private `_DATABASES`, `_UNSET`, `_Unset`, `_concrete_iris`, `_held_classes`, `_set_required`, plus the three listing readers of D-3 | 437 + about 60 = about 690 lines with imports and the module docstring |

68 public names stay (57 functions, 11 constants), confirmed by the fresh gate's re-score; the 45
of its first run was the remainder of the old, name-search table. The win is smaller than the name search
promised (270 lines leave, not 384), and real: library-only edits to the 16 moved names stop
staling, and the 17 generator names leave the library.

- `iri_types` and `aggregate_keys` are named in the user docs as deep imports
  (`user-manual/iri-policy.adoc:215`, `howto/prefix-registry.adoc:113`): they are added to the
  facade (`rdf_persistence/__init__.py`, its lazy map and `__all__`), the two pages import them from
  `rdf_persistence`, and `schema_structure.py` keeps a module `__getattr__` that imports
  `served_structure` lazily, inside the function (never at the top, so `schema_structure.py` does
  not depend on it and no import cycle forms), and returns them with a `DeprecationWarning` naming the new import, for one minor release (as
  the testkit shims of `rp-package-boundaries`). No other moved name gets a shim.
- `schema.py` does not split (DEC-3).
- `tests/unit/tooling/test_module_size.py:42` pins `schema_structure.py` at 952: the entry drops to
  the new line count; `served_structure.py` and `schema_reading.py` get no entry unless they exceed
  the module-size limit.

### D-3

**The other reaches** (DEC-1).

| Today | After |
|---|---|
| `checks/hard.py:32` imports `family_listable_slots` from `persistence/services/listing.py:199` | `listable_slots` (`:175`), `family_kinds` (`:194`) and `family_listable_slots` (`:199-235`) move to `schema_structure.py`; `listing.py` imports them; behaviour unchanged |
| `lock.py:16` `term` from `core.domain.sparql` | unchanged; `core.domain.sparql` is in `READING` (it renders the lock's text, so it shapes output) |
| `uml/adapters/qea/database.py:10` `SHOWN` from `core.services.yaml_files` | the converter's own constant `SHOWN = <the same value>` in `uml/adapters/qea/database.py` |
| `technical_checks.py:33-35` `import rdf_persistence` inside `_exported_names` to read `rdf_persistence.__all__` | allowed by name: `library_interface.FACADE_READERS = ("rdf_persistence_generation.technical_checks",)` may import the facade and read `__all__` only; the scan refuses the facade anywhere else (a third breach the planner's first scan missed, found by the fresh gate) |
| `checks/hard.py:30-31` `LAYOUT_WORDS`, `CURSOR`, `FIELDS` | unchanged; their modules are in `READING` |
| `extensions/asciidoc.py:22-25`, `uml/adapters/write.py:18-20`, `statechart.py:14` loaders | allowed (`LOADERS`) |
| `testkit/conformance.py:29-32` | allowed (`TESTKIT_ONLY`); `validate_locked` imported from `schema.services.shacl` once B5 is in |
| `config.py:14`, `manifest.py:18`, `extensions/*` `METAMODEL`, `BOOKKEEPING_PREDICATES`, `SHAPES_FILE` | unchanged; in `READING` |

### D-4

**The inputs** (DEC-2). `manifest.py`: `SCHEMA_SERVICES_DIR` and `SCHEMA_READERS` (`:39-40`) are
removed; `_toolkit_files()` yields, for each module of `library_interface.READING`, its file
(`PACKAGE_DIR / <dotted path after rdf_persistence>.py`), then the generator files as today. Each
of the 28 manifests gains in `inputs` the files of `vocabulary.py`, `core/services/artifacts.py`,
`core/domain/sparql.py`, `iris/domain/layout.py`, `persistence/services/list_parameters.py`, and
`served_structure.py` is never one. The task regenerates every manifest once (`make generate`); no
output other than `rp-manifest.json` changes (the test of D-4: `git diff --stat` after
`make generate` lists only manifests).

`AGENTS.md` "Guards for builders" and `develop/agents.adoc#brief` replace "the generator package,
`rdf_persistence/schema/services/schema.py` and `schema_structure.py`" by "the generator package and
the library modules listed in `rdf_persistence_generation/library_interface.py` `READING`".

### D-5

**Roles and workflows in the model** (DEC-4, DEC-5; Q-B10-1 (a), Q-B10-2 (a)).

- `rdf_persistence_generation/model/rp_generation.yaml`, enum `GenerationAnnotation`, gains
  `rp_policy`, `rp_workflows` (schema annotations), `rp_editor`, `rp_viewer` (slot annotations,
  D-10). A generator input: the `make generate` guard.
- New module `rdf_persistence_generation/model_behaviour.py`:
  - `policy_of(view: SchemaView) -> PolicyDocument | None`: the root schema's `rp_policy` value,
    turned into plain data (`JsonObj` → `dict`, recursively) and validated by
    `PolicyDocument.model_validate`; `None` without the annotation.
  - `workflows_of(view: SchemaView) -> list[Workflow]`: each item of `rp_workflows` validated by
    `Workflow.model_validate`; `[]` without it.
  - `behaviour_problems(view, schema_path) -> list[CheckProblem]` (a new hard rule
    `HardRule.BEHAVIOUR`): a validation error, naming the annotation, the item index and the field;
    an `rp_policy` or `rp_workflows` on a schema other than the root, naming the module; an
    annotation value that is not a mapping (`rp_policy`) or not a list (`rp_workflows`); two
    workflows with one `workflow_name`; a file of the same kind beside the root schema (DEC-6,
    D-7), unless that file is an output recorded in the target's own manifest (a target whose
    Python folder is the schema's folder writes its policy file there, and must not trip on it
    at the next run).
  - The annotations are read only from the root schema (`view.schema`), never from imports, so a
    consumer schema importing another target's root does not inherit its policy.
- Form (in the root schema, explicit `tag` and `value`; the short form fails in LinkML's loader,
  recheck.md):

```yaml
annotations:
  rp_policy:
    tag: rp_policy
    value:
      roles:
        - {role: librarian, level: tenant, actions: [read, modify, delete, administer]}
        - {role: reviewer, level: tenant, actions: [read]}
  rp_workflows:
    tag: rp_workflows
    value:
      - id: https://example.org/ns/library#review
        workflow_name: review
        workflow_states: [accepted, draft, in_review]
        initial_state: draft
        workflow_transitions:
          - {from_state: draft, to_state: in_review, transition_roles: [librarian]}
          - {from_state: in_review, to_state: accepted, transition_roles: [reviewer]}
          - {from_state: in_review, to_state: draft, transition_roles: [reviewer], comment_required: true}
```

### D-6

**The policy step** (DEC-7). `steps.py` gains `POLICY_STEP = Step("policy", write_behaviour,
writes=True)`, placed in `STEPS` after `CONTEXT_STEP` (it needs the checks passed and writes into
the Python folder). `write_behaviour(run)` in `model_behaviour.py`:

1. Without either annotation: writes nothing, returns.
2. Renders `<root name>.roles.yaml` (when `rp_policy`) as B5's mapping form: `data =
   policy.model_dump(mode="json", exclude_none=True)`, then `data.pop("agents")` when it is an
   empty list (a multivalued slot may dump as `[]`, which `exclude_none` keeps), dumped with
   `yaml.safe_dump(data, sort_keys=False, allow_unicode=True)`, keys `roles` then `agents`; and one
   `workflows/<workflow_name>.workflow.yaml` per workflow (today's file form,
   `workflow.model_dump(mode="json", exclude_none=True)`, so enums are their values), into the run's
   staging folder under the Python folder.
3. Loads them back with `load_policy` and, when there are workflows,
   `Workflows.from_files(paths, run.view, AccessRules(policy.roles))` (a workflow without a policy
   is checked against `AccessRules([])`, so any role it names is refused, as at start-up). A
   refusal (`InvalidRoleDefinition`, `InvalidWorkflow`) becomes a `CheckProblem` naming the
   annotation and the message with the staging path replaced by the output path; the run fails
   and nothing is moved (F-P1B-019).
4. The files are outputs of the manifest (edited by hand → `--check` names them).

`<root name>` is the root schema's `name`, as the converter uses today (`ROLES_SUFFIX`,
`config.py:44`). The consumer passes `<python folder>/<root name>.roles.yaml` and the files of
`<python folder>/workflows/` to `install_service(rules=..., workflows=...)`.

### D-7

**The docs, the diagrams, the old files** (DEC-6, DEC-7; Q-B10-3 (a)).

- `extensions/asciidoc.py`: `_workflows` and the roles section read `workflows_of(view)` and
  `policy_of(view).roles`; the rendering is unchanged (the same tables, the same anchors).
- Deprecated path: when the root schema has no `rp_policy` and a `*.roles.yaml` sits beside it, or
  no `rp_workflows` and `*.workflow.yaml` files sit beside it or under `workflows/`, the docs step
  reads them as today and the run prints one warning per kind:
  `rp-generate: deprecated: <file> is hand-written; move it into the root schema as the annotation
  rp_policy (or rp_workflows); hand-written files are read until <next minor + 1>`. With the
  annotation and a file of the same kind beside the schema, `behaviour_problems` fails the run
  naming both. `config.workflow_files` and `roles_files` stay for this path and the manifest keeps
  them as inputs; the open issue in tasks.md removes them in the next minor release.
- `extensions/mermaid.py`: a new `workflow_files(view) -> list[GeneratedFile]`, one
  `workflows/<workflow_name>.mmd` per workflow from a new template
  `templates/mermaid/workflow.mmd.jinja`: `stateDiagram-v2`, `[*] --> <initial>`, one line
  `<from> --> <to> : <roles joined by ", ">` per transition, ` (comment)` appended when
  `comment_required`. Written by the diagrams step beside the module diagrams.

### D-8

**The converter writes annotations** (DEC-7). `uml/services/convert.py:224-233`: the role entries
and the workflows are put into the root schema's `annotations` (D-5's form; roles as
`{roles: [...]}`, since EA draws no agent and no relation) by `assemble`, and `files` no longer
holds `<root>.roles.yaml` or `workflows/*.workflow.yaml`. `uml/adapters/write.py:84-96` keeps its
check: it dumps the two documents from the staged root schema to a temporary folder inside the
staging folder, runs today's loaders and `Workflows.from_files` on them, then removes that folder
before the move; messages stay as today (staging path replaced by `--out`). The report lines
(`ReportKind.ROLE`, the workflow lines) are unchanged. A model with no role object and no
Statechart diagram converts byte for byte as before (the `rp-uml-import` requirement holds).

**The upgrade trap** (found by the fresh gate). `_stale_files` (`uml/adapters/write.py:59-68`)
reports `*.roles.yaml` and `workflows/*.workflow.yaml` under `--out` only when the run itself
writes such a file; after this change it never does, so files an earlier conversion wrote would
stay unreported, and the next `rp-generate` would fail under DEC-6 (annotation and a file beside
the schema). `_stale_files` therefore always reports, as `stale-file`, every `*.roles.yaml` and
every `workflows/*.workflow.yaml` under `--out`, with the message "written by an earlier
conversion; the schema's annotations replace it: delete it", except a file recorded as an output
in an `rp-manifest.json` in `--out` (when `--out` is also a target's Python folder, TC-2.1-10, the
policy and workflow files `rp-generate` wrote there are never reported). The converter still never deletes
(PD-4). The how-to (`howto/uml-to-linkml.adoc`) and the changelog give the delete step.

### D-9

**The drift check** (DEC-8; Q-02 (c)). `uml/entrypoints/cli.py` gains
`--compare FOLDER`, exclusive with `--out` and `--check` (both given: usage error, exit 2). The run
converts as for a write, then, for each relative path of the LinkML schema files a write would
produce (the root schema and its modules; not the report, which may name the `.qea`'s path, nor
the diagrams, which follow from the schemas), compares the text with `FOLDER/<path>`. The text is
rendered exactly as `write` renders it (`uml/adapters/write.py:190`,
`yaml_dumper.dump(schema, …)`): `--compare` uses `yaml_dumper.dumps(schema)` through one shared
function `schema_text(schema) -> str` that `write` also calls, so the two cannot drift. It prints
`missing <path>` when absent, `changed <path>` when different (comparison of the UTF-8 texts),
and `extra <path>` for each file matching `<root name>_*.yaml` in `FOLDER` that the conversion does
not produce (an orphaned module, the same pattern `_stale_in` uses, `write.py:63`); nothing when
all are equal; sorted by path; exits 1 when it printed a line, else 0. A conversion with problems
prints them and exits 1, as `--check` does. Other files in `FOLDER` are not reported (a
hand-written file beside the model is legitimate). The how-to shows it
as a CI step.

### D-10

**Form hints** (DEC-9). In `extensions/shacl.py`, after the stock generator, for each node shape
of a class and each property shape of a slot:

| Hint | When | Triples |
|---|---|---|
| group | the slot has `slot_group: g` and `g` is `is_grouping_slot: true` | `<prop> sh:group <G>`; once per `g`: `<G> a sh:PropertyGroup ; rdfs:label <g's title or name> ; sh:order <g's rank>` (no `sh:order` without `rank`); `<G>` is `<default prefix namespace>` + `groups/` + `g` |
| read-only | the slot is in `derived_slots(view, class)` or annotated `toolkit_filled: true` | `<prop> <READ_ONLY> true` |
| editor | the slot is annotated `rp_editor: <name>` | `<prop> <EDITOR> <term of name>` |
| viewer | the slot is annotated `rp_viewer: <name>` | `<prop> <VIEWER> <term of name>` |

- (As delivered: the names and terms are the generator model's enums `FormEditor` and
  `FormViewer`, each term a value's `meaning`, every term `shui:`; the three predicates are
  constants of `rdf_persistence_generation/form_terms.py`; DD-18, fix passes A and E.) `<READ_ONLY>`, `<EDITOR>`, `<VIEWER>` and the editor and viewer names are fixed in one table
  `FORM_TERMS` in `extensions/shacl.py`, filled in task 3.1 from the SHACL 1.2 UI Working Draft
  (the term where the draft defines one; else `rp:readOnly`, `rp:editor`, `rp:viewer` and `rp:`
  names), and the table is copied into the reference page. `sh:group`, `sh:PropertyGroup` and
  `sh:order` are SHACL 1.0 core and used as they are. The planner did not read the draft's term
  list; 3.1 records what it found, with the draft's date, in `## Delivery decisions`.
- An `rp_editor` or `rp_viewer` value not in `FORM_TERMS` is a hard-check problem naming the slot
  and the value, listing the allowed names.
- The hints are non-validating: pyshacl ignores them. The validation suites stay green unchanged
  (the proof); shape snapshots and golden files are regenerated by `make generate`.

### D-11

**Docs** (DEC-10, DEC-11). `develop/generator.adoc:58` (the line, the four kinds, the check);
`user-manual/generate.adoc` (the `policy` step, its outputs, the annotations);
`howto/workflow.adoc` (write a workflow in the schema; the deprecated files);
`user-manual/access.adoc` (the policy file is generated; agents per deployment through
`AccessPolicy`); `howto/uml-to-linkml.adoc` (the converter's new output, the drift check in CI);
new `reference/form-hints.adoc` (the `FORM_TERMS` table, the group form; its question added to
`questions.adoc`); `user-manual/iri-policy.adoc:215`, `howto/prefix-registry.adoc:113` (facade
imports); `architecture/index.adoc:398` (the `schema` theme row names `served_structure`).

## What B7 and B11 receive

The contract (DEC-10), on `develop` after stage 3. B7 and B11 plan on these, never on the
generator's internals:

| Artefact | Where | What it holds |
|---|---|---|
| Shapes | `<python folder>/shapes.ttl` | per property `sh:path`, `sh:name`, `sh:description`, `sh:order`, `sh:group` and its `sh:PropertyGroup` (label, order), the constraints (`sh:datatype`, `sh:class`, `sh:in`, cardinalities), and the read-only, editor and viewer hints of `FORM_TERMS` |
| Policy file | `<python folder>/<root>.roles.yaml` | B5's `PolicyDocument`: roles with level, actions, relation; agents |
| Workflow files | `<python folder>/workflows/<name>.workflow.yaml` | states, initial state, transitions with roles, `comment_required`, `clears_assignees`, `assignable` |
| JSON-LD context and frames | as today | unchanged |
| TypeScript types | as today | unchanged |

A new generator part B7 or B11 adds (a client template, a UI schema) lives in
`rdf_persistence_generation/` and imports the library only across `library_interface.py`; adding a
module to `READING` is a change the PR names (it becomes a manifest input).

## Algorithm / approach

Stage order: the line first (no output changes but manifests), then behaviour from the model (B5's
form needed), then the EA check and the form hints.

### Worked example 1: a builder edits a library-only helper after stage 1

A builder changes `summary_slots` in `served_structure.py`. No manifest lists the file, so the
freshness plugin does not stop pytest; `make generate` is not needed. Before stage 1 the same edit
in `schema_structure.py` stopped every session (F-P0-006). Had the builder imported
`served_structure` from `checks/hard.py`, `test_library_interface.py` fails:
`rdf_persistence_generation/checks/hard.py:33 imports rdf_persistence.schema.services.served_structure`.

### Worked example 2: a LinkML-first consumer moves its workflow into the schema

Before: `models/library.yaml`, `models/library.roles.yaml`, `models/workflows/review.workflow.yaml`
(hand-written). `rp-generate` warns twice (`deprecated: models/library.roles.yaml is hand-written …`).
The developer copies both documents into `library.yaml` (D-5's form) and deletes the two files.
`rp-generate` then: checks pass; the policy step writes `library/generated/library.roles.yaml`
(mapping form) and `library/generated/workflows/review.workflow.yaml`, loads them with
`load_policy` and `Workflows.from_files` against the schema (green); the docs step shows the same
roles section and workflow table as before; the diagrams step writes `workflows/review.mmd`. The
consumer's composition root changes its two paths to the generated ones. If the developer had
kept `library.roles.yaml` beside the schema, the run fails:
`behaviour: library.yaml declares rp_policy and models/library.roles.yaml is beside it: delete the file`.

### Worked example 3: an EA team drifts and is caught

A modeller adds a transition `accepted → draft` in EA; a developer, meanwhile, hand-edits
`models/library.yaml` to add a slot. CI runs
`rp-uml2linkml model.qea --package Library --prefixes prefixes.yaml --compare models/`: the fresh
conversion has the new transition in `rp_workflows` and not the slot, so it prints
`changed library.yaml` and exits 1. The team redraws the slot in EA, converts with `--out models/`,
regenerates, and the check is green.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Import a library module from the generator that `library_interface.py` does not list | Use a listed module, or add the module to `READING` in the same PR and say so | DEC-1; the test fails |
| Add to `READING` a module that only refuses input | Put it in `LOADERS` | DEC-2: `READING` is the manifest's inputs; a loader would stale for nothing |
| Hand-write `*.roles.yaml` or `*.workflow.yaml` for a new schema | The `rp_policy` and `rp_workflows` annotations | DEC-4, principle 2 |
| Write the short annotation form `rp_policy: {roles: …}` | `rp_policy: {tag: rp_policy, value: {roles: …}}` | LinkML's loader refuses the short form (recheck.md) |
| Edit the generated policy or workflow file | Edit the annotation, regenerate | DEC-7; `--check` names the edit |
| Move a shared name to one side because one caller is there | The D-2 rule, confirmed with `find_referencing_symbols` | DEC-3 |
| Infer an editor from a range in the generator | Leave it to the renderer; name one with `rp_editor` only when needed | DEC-9 |
| Read `rp_policy` from an imported schema | The root schema only | D-5 |

## Error matrix

| Case | Where decided | Answer |
|---|---|---|
| The generator imports an unlisted library module | `test_library_interface.py` | test fails: `<file>:<line> imports <module>` |
| A module listed in the interface does not exist | `test_library_interface.py` | test fails naming the entry |
| `import rdf_persistence` outside `FACADE_READERS` | `test_library_interface.py` | test fails naming the file and line |
| `from <allowed module> import n` where `n` is defined in an unlisted library module | `test_library_interface.py` | test fails naming the name and its defining module |
| `import_module("rdf_persistence.…")` with an unlisted module; a computed argument outside `DYNAMIC_IMPORTERS` | `test_library_interface.py` | test fails naming the file and line |
| A `*.roles.yaml` or `workflows/*.workflow.yaml` an earlier conversion wrote under `--out` | converter `_stale_files` | `stale-file` report line, "delete it"; not deleted |
| `--compare` folder holds `<root>_old.yaml` the conversion no longer produces | converter CLI | `extra <root>_old.yaml`, exit 1 |
| An interface module changes after generation | `rp-generate --check`, the freshness plugin | stale input named, the regenerate hint (as today) |
| A `served_structure.py` edit | nothing | no staleness (by design) |
| A deep import of `schema_structure.iri_types` | module `__getattr__` | works, `DeprecationWarning` naming `from rdf_persistence import iri_types` |
| A deep import of another moved name (`summary_slots`, …) | Python | `ImportError` (RISK-5) |
| `rp_policy` short form | LinkML loader (`load_schema`) | run fails with the loader's error (`LOAD_ERRORS`, as for any unloadable schema) |
| `rp_policy` with level `planet` | `behaviour_problems` | `HardRule.BEHAVIOUR` problem naming `rp_policy`, `roles[0]`, `level`; nothing written |
| `rp_workflows` not a list | `behaviour_problems` | problem naming `rp_workflows` |
| A workflow names an undefined state or role | the policy step (`Workflows.from_files`) | problem naming the annotation and the loader's message, output paths shown; nothing written |
| Two workflows with one name | `behaviour_problems` | problem naming both items |
| `rp_policy` on an imported module | `behaviour_problems` | problem naming the module |
| Annotation and a hand-written file of the same kind | `behaviour_problems` | problem naming both |
| Annotation, and the target's own generated policy file beside the schema (Python folder = schema folder) | `behaviour_problems` | no problem: a recorded output is not hand-written |
| Hand-written file and no annotation | docs step | read; one `deprecated` warning per kind |
| A generated policy or workflow file edited by hand | `rp-generate --check` | named as edited by hand (manifest outputs) |
| `rp_editor: slider` not in `FORM_TERMS` | hard check | problem naming the slot and the allowed names |
| `slot_group` naming a slot without `is_grouping_slot` | stock LinkML (lint or load) as today; the SHACL step adds no group | no hint written; the lint result is LinkML's |
| `--compare` with `--out` or `--check` | converter CLI | exit 2, usage line |
| `--compare` folder missing | converter CLI | exit 2, `<folder> is not a folder` |
| `--compare` and the conversion has problems | converter CLI | problems printed, exit 1, no comparison |
| EA model draws roles; B5's loader refuses the converted document | converter's write check (D-8) | exit 1 naming the object, as today |

## Risks / Trade-offs

Asked: what outside this work could change, who is hurt and how badly, what we do, what we accept
(R-0002).

- **RISK-1** A LinkML generator or a later LinkML release mishandles a structured annotation value
  (the spike ran SHACL, Pydantic, context, TypeScript and the linter on 1.12.1, not the docs,
  diagram or OpenAPI steps). Likelihood low, impact the consumer's run fails. Mitigation: task 2.2's
  feature test runs the whole pipeline on the toy library with both annotations; a failing stock
  step is fixed in its extension (principle 2: extend the generator).
- **RISK-2** Stage 1 restamps every manifest and edits two generation inputs; every pytest session
  of a builder in a shared worktree stops until `make generate`. Likelihood certain, impact a
  stopped builder. Mitigation: each stage-1 task runs in its own worktree and runs `make generate`
  there; tasks 1.2 to 1.5 run one after the other.
- **RISK-3** In-flight work edits `schema_structure.py` or `listing.py` while it splits
  (`class-hierarchy-parts`, B4's session split, B6). Likelihood medium, impact a merge conflict.
  Mitigation: task 0.2 re-reads both files on `develop`; the split is one task per side, early in
  stage 1; the lead rebases before the moves.
- **RISK-4** B5's delivered policy file differs from its plan (a renamed loader, a new key, another
  suffix). Likelihood medium, impact D-1's `LOADERS`, D-5 and D-6 re-pointed. Mitigation: 0.2 reads
  B5's delivered `policy_file.py` and `rp_access.yaml` and folds a drift into D-5 before stage 2.
- **RISK-5** A consumer imports a moved `schema_structure` name by its deep path. Likelihood
  medium (Q-25 of the review unverified), impact an `ImportError` on upgrade. Mitigation: only the
  two documented names keep a shim; the changelog lists every moved name with its new module; the
  public API is the facade (`rp-package-boundaries` "Consumers use the public API only").
- **RISK-6** MWBv2's composition root reads the roles and workflow files from beside its schema;
  after its next conversion (EA) or after it moves to the annotations (LinkML), those paths change.
  Likelihood high, impact a failed start-up until the paths change. Mitigation: the how-to and the
  changelog; the deprecation window on the LinkML path; MWBv2's change names this id (task 4.1).
- **RISK-7** SHACL 1.2 UI changes its terms before Recommendation. Accepted by the owner
  (F-P4-014); `FORM_TERMS` is the one place to change.
- **RISK-8** A module the reading interface imports and that is not itself listed (today only
  `core/domain/exceptions.py` and the generated models, imported by `schema_structure.py:30-39`
  and `vocabulary.py:18-20`; and, through `persistence/services/list_parameters.py`, an input,
  the listing module `persistence/services/listing.py`, which is not one, S-L3-3) changes output
  without staling a manifest. Likelihood low, impact a stale artefact
  undetected until the next regeneration. Accepted, as today; the test of D-1 makes the list
  visible, and an edit known to change output adds its module to `READING`.
- **RISK-9** B6 moves `Documents` out of `api/services/documents.py`. Likelihood low: B6's plan
  keeps it defined there (the lead, 2026-12-04). Impact `TESTKIT_ONLY` names a missing module and
  the test fails. Mitigation: the second test case names the entry; a later move updates it.
- **RISK-11** Stage 1 adds five library files to every manifest, so each consumer's first
  `rp-generate --check` after upgrading reports its targets stale. Likelihood certain, impact one
  regeneration (as for most library upgrades, which change `schema.py`). Mitigation: the changelog
  says so; the fix hint `rp-generate` prints names the command.
- **RISK-10** The read-only hint is wrong for a slot a consumer does set (a derived slot it also
  writes). Likelihood low, impact a form field greyed out. Mitigation: the rule uses the two
  existing markers whose meaning is "the toolkit fills it"; a consumer with a different need names
  an editor (`rp_editor`) and B11 decides precedence.

## Open Questions

None open: Q-02 (DEC-8), Q-B10-1 (DEC-4), Q-B10-2 (DEC-5) and Q-B10-3 (DEC-6) answered by the
developer on 2026-12-04 ([inputs/qa.md](inputs/qa.md)). Carried as todos in [tasks.md](tasks.md#open-issues): the
upstream `Linter` issue (F-P1B-018), enum and module-import diagrams (F-P1B-014), removing the
deprecated files path, agents per deployment (Q-B10-2 (b)) if a consumer meets it.

## Delivery decisions

- **0.2 re-check, 2026-12-05, `develop` at `d4be23577`** (after module-size-and-layers stage 3,
  PR #815). D-2's scan re-run with the D-2 rule: the same split, 17 + 5 names to
  `schema_reading.py`, 16 + 2 to `served_structure.py`, 68 + 6 stay; no staying name calls a moved
  one, no served name calls a generator one; `schema_structure.py` still 952 lines;
  `listing.py`'s three readers still at `:175`, `:194`, `:199`. The generator's library imports
  are D-1's and D-3's, unchanged by stage 3 (the moved technical models sit under `generated`
  packages): two breaches (`checks/hard.py` → `persistence.services.listing`,
  `uml/adapters/qea/database.py` → `core.services.yaml_files`), the facade in
  `technical_checks.py`, the three dynamic importers. 28 manifests.
- **DD-1 (RISK-4, lead).** B5 is not on `develop`: `access/services/policy_file.py` does not
  exist. Stage 1's `LOADERS` therefore lists only existing modules
  (`access.services.access`, `collaboration.services.workflows`,
  `migrations.services.migrations`) and `TESTKIT_ONLY` names `api.services.shacl`, so D-1's
  existence case holds; stage 2 adds `access.services.policy_file` (and re-points `shacl`) when
  B5's stage 1 is on `develop` (0.2's B5 half, before stage 2).
- **0.2 impact, 2026-12-05** (GitNexus, index of this worktree at `d4be23577`, upstream, depth 3).
  CRITICAL: `family_listable_slots` (24), `listable_slots` (23), `family_kinds` (21),
  `python_package_of` (16), `UnsupportedRuleError` (138; a file-level attribution: its 58
  "direct" importers import other names of `schema_structure.py`; the `ast` scan finds no library
  importer of it). HIGH: `presence_alternatives`, `keyed_slots`, `is_dotted_name`,
  `is_generated_with`, `holds_iri_value`, `rdf_term`, `refuse_internal`, `refusing_classes`,
  `tenant_root_class` (6 to 10 each). MEDIUM: `pointer_of`. LOW: the other 14 named functions.
  Constants are not measured by GitNexus; the `ast` scan covers them. Every task moves a
  definition, not its behaviour: callers change their import path only. Brought to the
  developer (AGENTS.md: a HIGH or CRITICAL impact goes to the developer) before 1.3.
- **DD-2 (the developer, 2026-12-05: "check MWBv2 first").** The local MWBv2 checkout, read only,
  at its checked-out branch (`b6cff11a`) and at `origin/develop`: no import of any of the 36
  moved names (D-2's two moved rows, D-3's three listing readers), by deep path or through the
  facade; it imports the facade (172), the testkit and one adapter. Review Q-25 answered: RISK-5
  is low for MWBv2; no shim beyond D-2's two. Stage 1 goes on as planned.
- **DD-3 (1.3, lead).** `test_module_size.py`: `schema_structure.py` 952 → 798;
  `pydantic_split.py` 795 → 797, the only ceiling raised: its five moved names need their own
  `from … schema_reading import (…)` block, which `ruff format` keeps on seven lines; splitting
  the module is outside this EPIC. `.importlinter` and `test_technical_split.py` list
  `schema_reading` under `works-without-the-generate-extra` (`exceptions.py` imports it).
  `tests/unit/schema/test_schema_structure.py` and
  `tests/unit/persistence/test_mapper_abstract_root_reference.py` now import moved names from the
  generator (import path only, as 1.3 says); moving those cases to `tests/generator/unit/` is a
  follow-up the review may weigh, not done here (no test moved, tasks.md).
- **DD-4 (1.4; the developer accepted the output change, 2026-12-05).** The facade gains
  `iri_types` and `aggregate_keys` (D-2): `tests/fixtures/public-surface.json` gains exactly those
  two entries (`NAMES` 183 → 185 in `test_public_surface.py`) and the generated partial
  `public-api.adoc` is regenerated (`make docs-reference`). The developer had asked to stop on any
  output change beyond the manifests; these two follow from D-2 and were accepted. No model-derived
  output changes. `make refresh-surface` also rewrote three unrelated entries
  (`SessionInvariants`, `open_schema_session`, `schema_invariants` lost their `collaboration.`
  theme); the builder kept the committed values, so the snapshot's net change is the two names. A
  follow-up for the review: why the refresher and the committed snapshot disagree on those three.
- **DD-5 (1.4, lead).** Like DD-3: `schema_structure.py` 798 → 636; four ceilings rise by one or two
  lines each, for the split import blocks (`api/entrypoints/kit.py` 1010 → 1012,
  `api/entrypoints/openapi.py` 982 → 984, `api/services/documents.py` 982 → 983,
  `tenancy/services/tenancy.py` 1047 → 1049).
- **DD-6 (lead).** Stage 1 moves public deep-import names and adds two facade names, and a release
  can fall between stages: the stage-1 changelog entry (the moved names with their new modules,
  the two facade names and the deprecated deep path, the five new manifest inputs and the one
  regeneration they cause) goes in 1.6, under `[Unreleased]`, not only in 2.6.
- **DD-7 (1.5, lead).** D-3 missed that `listable_slots` reads `RESERVED`
  (`listing.py:62,67`: `LIMIT, OFFSET, SORT, ABSENT` and the frozenset of them, the listing's
  reserved query parameters). `schema_structure.py` cannot import `listing.py` (a cycle, and a
  persistence service in an input's imports), so the five constants move with the three readers
  into `schema_structure.py`, values unchanged; `listing.py` and their other importers import them
  from there. It also makes the manifest honest: those names decide which slots are listable,
  which shapes the generated OpenAPI, yet an edit to them staled nothing.
- **DD-8 (1.5, lead).** Two different constants are named `ABSENT`: the presence value in
  `schema_reading.py` (moved in 1.3) and the listing's reserved parameter now in
  `schema_structure.py` (DD-7). TC-1.3-1/-3 check by name, so `ABSENT` leaves their list
  (commented); the presence constant's return into the library is no longer guarded by name. Its
  only users are generator modules, which the boundary scan already holds. `schema_structure.py`
  636 → 702, `listing.py` 639 → 579; no other ceiling changes. `KNOWN_BREACHES` is gone: the scan
  of the generator finds no breach.
- **DD-9 (the developer, 2026-12-05).** Stage 1's review is one pass of L2 and L3 together plus
  the checker (P-0005); the full review (L1, L2, L3 apart, L4 with L5) runs once, at the end of
  stage 3, over the whole epic. The session brief had said "LARGE review set"; the developer
  chose P-0005 when asked.
- **Stage 1 review (L2+L3, one pass): 0 Critical, 4 Warning, 10 Suggestion; accepted=0 for a fix
  pass (the developer: fix Critical only).** Under the floor, each carried as a `tasks.md` open
  issue where it is worth doing:
  - W-L2-1 the existence case skips `CONTRACTS` and `FACADE_READERS` (todo).
  - W-L2-2 "facade readers read `__all__` only" is not enforced (todo: test it or reword the
    delta).
  - W-L2-3 the re-export rule covers `from M import n` only (`import M as m; m.n`, `import *`,
    an aliased `import_module`, two-hop constants pass); `generator.adoc` claims more (todo).
  - W-L2-4 `SHOWN = 200` in the converter is an unpinned copy (todo: one assertion).
  - S-L2-1 TC-1.2-2 asserts less than "library inputs equal `READING`"; S-L2-2
    `test_the_moved_names_import_from_schema_reading` is redundant; S-L2-3 TC-1.3-3 half
    duplicates `library-never-imports-the-generator`; S-L2-4 TC-1.4-5 is textual only; S-L2-5
    two scenario-map rows are loose (no change).
  - S-L3-1 the two `ABSENT` constants (DD-8) can be confused silently (todo: rename the listing
    one, e.g. `ABSENT_PARAM`); S-L3-2 two `tests/unit/` files test generator names (todo, DD-3);
    S-L3-3 `list_parameters.py` (an input) imports `listing.py` (not one): RISK-8 widened (todo:
    name it in RISK-8); S-L3-4 `TESTKIT_ONLY`'s `startswith` would match a sibling
    `testkit_extra` (todo); S-L3-5 ceilings consistent (no change).
- **Stage 1 gates, first run (2026-12-05, head `a45d14505`).** `make check-generated` and
  `make check-architecture` (27 contracts kept) green; `make check-all` red, 3 failed of 11,405
  (1,829 s), each caused by this stage, treated as Critical: (1) four `tests/unit/` files import
  the generator (`test_library_tests_stay_apart.py`; S-L3-2 was a defect, not a follow-up);
  (2) the generator CI workflow's `paths` lack the five new inputs (`test_generator_workflow.py`);
  (3) `served_structure` has no `LAYOUT` row (`test_theme_layout.py`). One fixer: the
  generator-name cases move to `tests/generator/unit/`, the paths and the row are added.
- **Stage 1 gates, second run (head `46f09a804`, base `681b50314`).** `make check-all` green:
  unit 11,438, feature 382, generator 2,798 passed; quality, spec, docs, examples green (5,288 s,
  of which 4,107 s in the shared test queue). A first attempt was stopped by the 90-minute limit
  in the generator lane, after unit and feature passed.
- **DD-10 (lead, the developer's "skip CI, merge admin, local green is enough", 2026-12-05).**
  Develop moved four times during the close (#825, #831, #835 to #838). The rebases took
  develop's `rp-manifest.json` at each step and regenerated them once at the end (P-0003); the
  `public-api.adoc` and new `python-api.adoc` partials were regenerated, not merged; the source
  conflicts (`CHANGELOG.md`, `AGENTS.md`'s new `pkill` guard, `test_public_surface.py` 188 names,
  `layout_table.py`, `test_tenant_dump.py`, `test_module_size.py` with `tenancy.py` 1072, the
  scenario map) keep both sides. B5's stage 1 (#838) moved `shacl` to `schema.services`: the
  boundary test caught it, and `TESTKIT_ONLY` now names `rdf_persistence.schema.services.shacl`
  (DD-1's foreseen re-point; `policy_file` joins `LOADERS` in stage 2, when the generator first
  imports it). After the last rebase, by P-0049, only the checks the new base could break ran: the
  stage rule, a dangling-import scan, the generation, architecture, quality (spec, docs) and map
  gates, and the 13 test files that conflicted or guard this stage; the full `make check-all`
  green of `46f09a804` covers the rest. The PR merges with `--admin` on those local gates.
- **DD-11 (0.2's B5 half, lead, 2026-12-05, `develop` at `ed3793d41`).** B5's stage 1 is on
  `develop` (#838): `access/services/policy_file.py` `load_policy(path) -> PolicyDocument`, the
  file a list (roles only) or a mapping with only `roles` and `agents`. Drift against D-5 and D-6:
  (1) `RoleDefinition` gained an optional `relation` (`RelationCondition`); an `rp_policy` role
  may carry it, `exclude_none` drops it when absent, and the converter still writes none (EA draws
  no relation), so D-8's `{roles: [...]}` holds. (2) `load_policy` refuses more than
  `PolicyDocument.model_validate` does: empty `actions`, a role defined twice at one level, a role
  with a `relation` that permits `read`, an agent named twice. D-5's `behaviour_problems` stays
  schema validation (model, shape, root only, duplicate workflow, file beside the schema); those
  four refusals surface at the policy step, where D-6 step 3 loads the written file back with
  `load_policy` and turns `InvalidRoleDefinition` into a problem naming `rp_policy`. No PLAN
  change. `rdf_persistence.access.services.policy_file` joins `LOADERS` (DD-1) in the task whose
  code first imports it (DD-13).
- **DD-12 (2.1, lead).** `behaviour_problems(view, schema_path, recorded=())`: the target's
  recorded outputs come in as a parameter, read by `recorded_outputs(target, base)` from the
  manifest, so the reader stays free of manifest I/O; `steps._hard_problems` passes them. D-5's
  two-argument call still works (no file is then recorded). In 2.1 the module was written before
  its test, so TC-2.1-1 was never seen red for its own reason; the ten rows are green and each
  asserts its own outcome, so no re-run was asked for.
- **DD-13 (2.1, lead).** 2.1 imports the generated `PolicyDocument` and `Workflow` models, not
  `policy_file`, so `LOADERS` is unchanged there; the policy step (2.2) imports `load_policy` and
  adds the entry. Bootstrap note for later tasks: a new `GenerationAnnotation` or `HardRule` value
  that the generator reads at import time breaks the first `make generate` (the enum is generated
  from the same YAML); generate once with the string, then switch to the enum.
- **DD-14 (2.2, lead; amends D-6 step 2).** A workflow file is dumped with
  `exclude_none=True, exclude_defaults=True`: `exclude_none` alone writes
  `clears_assignees: false` on every transition (a model default), which today's files do not
  carry (TC-2.2-1). A value equal to its default is the loader's default, so the file loads to the
  same `Workflow`. The roles file keeps `exclude_none` only. The writing side lives in its own
  module `behaviour_files.py` (`render_files`, `load_back`, `write_behaviour`), apart from
  `model_behaviour.py`'s reading (P-0059); `LOADERS` gains `policy_file` there (DD-13).
- **DD-15 (2.4, lead; departs from tasks.md "No test is removed").** D-8's function is `convert`
  (`uml/services/convert.py`), not `assemble`. Eight UML tests asserted behaviour this change's
  `rp-uml-import` delta REMOVES (the converter writing roles and workflow files, a stray file left
  unreported, "the file this run writes is not stale on a rerun", the new workflow file moving in
  beside others); each idea is now held by a TC-2.4 row (written-file cases → TC-2.4-1 and -5;
  stale cases → TC-2.4-6 and -7) or a renamed test (`…_byte_identical`, `…_only_the_root_annotations`),
  so they were removed, not rewritten. The write-time check moved to
  `uml/adapters/staged_behaviour.py` (Xenon rank) and now loads roles with `load_policy` (DD-11's
  refusals apply to EA models too); `write.py` reads `<out>/rp-manifest.json` itself, since the
  converter has no `GenerationTarget`. The lead reworded three steps of `uml_import.feature`
  (`lead-fixed: 2.4-feature-wording`): "the roles file", "the file workflows/loan.workflow.yaml"
  became the root schema's policy and workflow, as the delta's scenarios say.
- **DD-16 (2.5, lead).** Once the fixture's roles and workflow files are generated outputs, two
  `model_reference.feature` scenarios ("an invalid workflow / roles file stops generation") edited
  a file the next run rewrites, and went green-to-red (exit 0). The `rp-generation` delta's
  REMOVED requirements migrate an invalid policy to "Roles and workflows are generated from the
  model", which names the annotation: the two scenarios now edit the copy's root schema
  `rp_workflows` / `rp_policy` and assert the problem names the annotation; "no reference page has
  changed" stays. The feature's `# spec:` comments point to the delta's requirements. The toy
  example's `models/` was refreshed through `RP_REFRESH_GOLDEN=1` (its golden rule), the two old
  files removed with `git rm`. `examples/first-api` keeps its hand-written roles file: it also
  runs against its pinned release (`make check-example-release`), which reads no annotation, so it
  moves when its pin passes this release; until then `make check-example` generates it with the
  deprecation warning (todo in tasks.md).
- **Stage 2 review (L2+L3, one pass, DD-9): 2 Critical, 5 Warning, 5 Suggestion; accepted=2
  for the fix pass (Critical only, as in stage 1).** Both Critical findings were checked by the
  lead before acceptance:
  - L3-1 `config.py:12` imports the `rdf_persistence` facade for `__version__`
    (`rp-package-boundaries`); `test_the_generator_breaches_nothing` fails on it. Fix: read the
    version without the facade.
  - L2-1 `uml/adapters/write.py:_recorded` resolves a manifest's recorded paths against `--out`;
    they are relative to the `pyproject.toml` folder, so with `--out` a target's Python folder
    (TC-2.4-7's case) the generator's own files are reported stale. Its test recorded unrealistic
    paths. Fixed together with L3-2 (one manifest function for both callers), its cause.
  Under the floor (todo in tasks.md where worth doing): L2-2 TC-2.3-2 asserts the warnings, not the
  pages; L2-3 four tests' markers name a neighbouring requirement; L2-4 tasks.md header (lead-fixed);
  L3-3 the converter adapter reaches `pipeline` through `behaviour_files` for `render_files`;
  L3-4 `staged_behaviour` and `load_back` duplicate the load-back; L3-5 `mermaid.workflow_files`
  shadows a config name; L3-6 dead `files` plumbing (already a todo); L3-7 warning text in
  `config.py`; L2-5 TC-2.2-3 checks "no output changes" from an empty folder only; L2-6 TC-2.4-4
  asserts absence of `rp_`, not byte identity.
- **DD-17 (lead, 2026-12-05).** 0.32.0 was released during the stage (develop `VERSION` 0.32.0),
  so stage 2 ships in 0.33: the deprecated hand-written files are read until 0.34.0
  (`removal_version()` computes it from the installed version; the docs and the changelog say
  0.34.0), and the tasks.md open issue removes the path in 0.34. The rebase had placed stage 2's
  changelog lines inside `[0.32.0]` by context; they are under `[Unreleased]`. The fix pass's
  `recorded_outputs_of` takes as base the nearest folder above a manifest holding a
  `pyproject.toml`, the folder the generator records from (L2-1).
- **DD-18 (3.1, lead, 2026-12-05; fills D-10's `FORM_TERMS`).** Source: SHACL 1.2 UI, W3C Working
  Draft of **1 December 2026** (<https://www.w3.org/TR/2026/WD-shacl12-ui-20261201/>), prefix
  `shui:` = `http://www.w3.org/ns/shacl-ui/`. The draft defines a term for every row, so no `rp:`
  term is needed:

  | D-10 row | Term | Draft |
  |---|---|---|
  | read-only | `shui:readOnly`, value `true` | § 10.6: "the values of a shape or property group are not editable by the user"; a node expression whose only output is `true` or `false` (a constant `true` is one; Example 26 uses `shui:readOnly true`) |
  | editor | `shui:editor <instance>` | § 6.1: "Property shapes can pin the editor for their values using `shui:editor`"; at most one per shape |
  | viewer | `shui:viewer <instance>` | § 6.2, the same for viewers |

  The editor and viewer names an `rp_editor` / `rp_viewer` annotation may use are the draft's
  built-in instances (§ 13.1, § 13.2), named in lower camel case without the `Editor` / `Viewer`
  suffix, so `rp_editor: textArea` gives `shui:editor shui:TextAreaEditor`. Editors (16):
  `autoComplete`, `blankNode`, `boolean`, `datePicker`, `dateTimePicker`, `details`, `enumSelect`,
  `instancesSelect`, `iri` (`IRIEditor`), `numberField`, `richText`, `subClass`, `textArea`,
  `textAreaWithLang`, `textField`, `textFieldWithLang`. Viewers (10): `blankNode`, `details`,
  `html` (`HTMLViewer`), `hyperlink`, `image`, `iri` (`IRIViewer`), `label`, `langString`,
  `literal`, `valueTable`. `sh:group`, `sh:PropertyGroup` and `sh:order` stay SHACL core: the
  draft uses them as they are (Appendix F, "non-validating property shape characteristics"); its
  open issue 824 asks whether they move to `shui:`, a move this table would then follow. Risk the
  owner accepted (F-P4-014): a Working Draft's terms can change before Recommendation; the one
  table and the reference page are the places to change.
- **DD-19 (3.2, lead).** The `rp_editor` / `rp_viewer` value check is its own hard rule,
  `form_hints` (a new `HardRule` value), not part of `behaviour`: it checks slot annotations, not
  the root schema's policy and workflows, and its problems then name their own rule. Wave B (3.2)
  started beside 3.3 rather than after it: 3.2 depends only on 3.1, and each builder has its own
  worktree, so the staleness guard does not cross; the regenerated manifests are reconciled at
  the merge by P-0003.
- **DD-20 (3.2, lead).** 3.2's builder wrote the hint code before its tests, so TC-3.2-1 was never
  seen red for its own reason (as DD-12); the six rows are green and each asserts its own outcome.
  TC-3.2-7 is held by the library's SHACL validation files, green unchanged (D-10's proof), and by
  the lead's check: in each of the seven regenerated `shapes.ttl`, the graph without its `shui:`
  triples is isomorphic to the old one, and `shui:readOnly` is the only new predicate (the
  toolkit's schemas use no slot group, `rp_editor` or `rp_viewer`). `test_module_size.py`:
  `checks/hard.py` 666 → 667, the one ceiling raised (the import of the form-hints check and its
  call; the check itself lives in `checks/form_hints.py`).
- **Final review, L1, L3 and L4+L5 (DD-9: the full review over the whole change; L2 runs after
  the fix pass, on the final code, with the gate report): 0 Critical; L1 2 Suggestion, L3 1
  Warning 2 Suggestion, L4 1 Warning 2 Suggestion, L5 2 Warning 3 Suggestion.** The epic closes
  here, so the lead takes into one fix pass (three builders, disjoint files, each in its own
  worktree) the findings worth doing, with the open stage-1 and stage-2 ones:
  - Fix pass A (form hints): L3-1/L5-2 one helper finds a class's property shape by the stock
    generator's `sh:order` (also used by `_require_iri_nodes`), a slot without its shape raises
    instead of being skipped, and a test pins the numbering (`sh:path` alone cannot tell the
    identifier's two shapes apart); L5-4/L3-2/L4-2 `FORM_TERMS` moves to its own module
    `form_terms.py` with the full local names, no re-export from `shacl.py`; L5-5 the
    `_annotated_elements` move reverted; L1-1 a slot group name that is not a URL segment is a
    `form_hints` problem.
  - Fix pass B (behaviour files and the converter): L5-1 (= stage 2's L3-3, L3-4) one load-back
    shared by the policy step and the converter's check, in a module free of `pipeline`; L5-3 (=
    DD-15's todo) the converter's dead `files` plumbing removed; L1-2 `compare` refuses a schema
    name that is not a plain file name, through the guard `stage()` uses; stage 2's L2-5 (TC-2.2-3
    from a generated folder); the reference page's "(no workflow of that name)" (todo).
  - Fix pass C (the boundary test): stage 1's W-L2-1 to W-L2-4 and S-L3-4.
  - Under the floor, not done: L4-1 (a LinkML enum for the editor and viewer names; the table is an
    index, P-0007 allows it, and the draft's names may still move: when B11 wants typed names);
    L3-3 (`compare` in a module named `write`: one reader, the name still fits its pair
    `schema_text`); L4-3 (`_dump` names: go with L5-1); S-L3-1 (rename the listing's `ABSENT`: a
    public constant a consumer may import, for a clarity gain only).
  - Lead: RISK-8 names `listing.py`'s reach through `list_parameters.py` (S-L3-3); the reference
    page names the schema whose prefix a group IRI takes (L5).
- **Final review, L2 (after the fix pass, on `438c84554`): 0 Critical reported, 5 Warning, 4
  Suggestion; the lead raised L2-4 to Critical.** L2-4: task 3.3's builder deleted the last
  assertion of `test_a_reader_problem_short_circuits_check_and_is_the_only_output`
  (`assert not stdout`, A-21) as a "stray line"; the lead checked `b73c20ce8`: it was the test's
  own line, so an existing assertion was removed against the stage rule. Fix pass D (one builder,
  tests, markers and docs only) takes L2-4 (restore), L2-1 (a test for "validation unchanged":
  the same conformance with and without the hint triples, beyond DD-20's one-off check), L2-2 (the
  drift-check rows name their scenarios), L2-3 (a row derived through an `is_a` ancestor), L2-5
  (the group-name rule and the hints on the two pages), stage 2's L2-3 (the four markers, now
  named, and a fifth from stage 3) and L2-6 (five stage-2 scenarios the map did not link). Under
  the floor: L2-7 (two requirement-level guards marked with a scenario), L2-8 (an early `return`
  in two table tests), L2-9 (TC-3.3-6's trailing slash: `Path` drops it).
- **`make check-all`, first run on `438c84554`: stopped at `make lint`** (C901 and PT018 in fix
  pass C's `test_library_interface.py`, which its builder reported green: the rebase onto
  `d6bd35e2f` came between). The lead split the scan's name check (`lead-fixed: fix-c-lint`).
- **`make check-all`, second run on `e46e16cd0`: quality, docs, examples and the map green; unit
  2 failed of 11,590 (feature and generator lanes not reached).** Both caused by this stage,
  treated as Critical: (1) a monkeypatch of an interface table without its kind marker in fix pass
  C's test (`test_patch_markers.py`; marked `# X1`, `lead-fixed: patch-marker`); (2) the model
  guard refuses `FormTerms`, a hand-written `NamedTuple` (principle 2, P-0007 [hard]): the lead
  had put L4-1 under the floor, wrongly. Fix pass E models the editor and viewer names as the
  generator model's enums `FormEditor` and `FormViewer`, each term the value's `meaning`; the
  three predicates stay module constants. L4-1 is no longer under the floor.
- **`make check-all`, third run on `9f91f3cc3` (rebased on `b2c13b1b5`, fix passes D and E in):
  quality (43 items), docs, examples and the map green; unit 11,592 and feature 382 passed;
  generator 4 failed of 2,873**, all `test_extension_register.py` for the new module
  `extensions/form_hints.py` (PD-25, PD-27: its own `test_ext_form_hints.py`, a golden, a row in
  `generation.adoc#extensions`). The registry lesson again: no brief named that register. Fix pass
  F moves the form-hint tests into their own file with a golden and adds the row.
- **Checker (one pass, on `e46e16cd0`): `met=7 not_met=2 not_checked=0`.** Both unmet items are
  in fix pass D, raised before the checker reported: (7) the six drift-check scenarios unnamed by a
  marker (L2-2); (8) the deleted A-21 assertion (L2-4). Its other notes were folded in by the lead:
  the hard.py ceiling recorded (DD-20), D-10 points at the delivered table, reconciliation row 11
  names `behaviour_documents.py`, the form-hints page's group-name rule (fix pass D).

