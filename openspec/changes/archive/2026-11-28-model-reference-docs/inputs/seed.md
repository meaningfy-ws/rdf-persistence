# Seeds of `model-reference-docs` (secondary; never deleted or groomed)

The EPIC (`proposal.md`) is the shaped truth; this file records what it was shaped from.

## The issue: rdf-persistence#481 (open, 2026-11-28)

Title: rp-generate: a docs target that writes an AsciiDoc class reference per module

> **Need.** A consumer (MWB2) documents its model on an Antora site. `rp-generate` writes the
> diagrams per module (`diagrams`), which the site includes, but no reference: for each class, its
> description, parent, slots (name, IRI, range, cardinality, description), keys, the aggregate it
> belongs to (root, part, dependent, loaded graph) and its workflow. Today that text is maintained
> by hand beside the generated diagrams and drifts from the model at every EA round.
>
> **Proposal.** A target key `docs = "<folder>"` (and `--docs-out`) that writes one AsciiDoc page
> fragment per module (`<module>.adoc`, includable with `include::`), from the same LinkML the
> other targets read, plus the roles and workflow files when present. Deterministic output,
> checked by `rp-generate --check` like the other targets.
>
> **Acceptance.** Every class and slot of the schema appears, with the description converted from
> the UML notes. `rp-generate --check` fails when the committed pages differ from the schema. The
> toy Book model's reference is a golden file.
>
> **Why not in the consumer.** MWB2 does not script around the toolkit; every rdf-persistence
> consumer would write the same thing.

## The lead's brief (planner prompt, 2026-11-28)

Start from how `diagrams` is wired; the ladder question (can LinkML's stock `gen-doc` be driven
with AsciiDoc templates?); how aggregate role and workflow are derived (reuse, never re-derive);
how UML notes become descriptions; stable anchors for the consumer's Antora site; sort order.
Read MWB2's hand-maintained Antora text to fit its include. Expected appetite MEDIUM.

## What was read

Toolkit (`rdf-persistence`, branch `docs/plan-mwb-upstream-gaps`, v0.18.0):

- `AGENTS.md`, `openspec/config.yaml`, `openspec/schemas/meaningfy/templates/*`.
- `rdf_persistence_generation/steps.py` (the step list; `DIAGRAMS_STEP = render_step("diagrams",
  mermaid.render, _diagrams_folder)`), `pipeline.py` (`render_step`, `stage`, staging and publish,
  `--check` skips writing steps), `manifest.py` (inputs: schema closure, generator modules,
  templates; outputs hashed; `_input_problems`, `_output_problems`), `cli.py` (flags from the
  model's `cli_flag` annotations; `--check` = manifest freshness), `config.py` (`cli_flags`,
  single-string flags), `templating.py`, `extensions/mermaid.py` (subclass of the stock
  `MermaidClassDiagramGenerator`, own template, view-models `MmdModule`/`MmdClass` in
  `rp_generation.yaml`, `own_schemas`, `root_classes`, `owned_class_names`), the template
  `templates/mermaid/module.mmd.jinja`, `model/rp_generation.yaml` (`GenerationTarget`, the slot
  `diagrams` with `cli_flag: --diagrams-out`).
- `rdf_persistence/schema/services/schema_structure.py`: `workflow_name_of`, `is_tenant_root`,
  `aggregate_roots`, `root_classes`, `owned_slots`, `owned_class_names`, `dependence_links`,
  `is_whole`, `_all_keys_of`, `is_scoped`, `is_internal`, `declared_slot_names`, `own_schemas`,
  `annotation_text`.
- `rdf_persistence/model/rp_core.yaml`: the annotations `rp_dependent_on`, `workflow`,
  `rp_loaded_graph`, `graph: meta`, `rp_path`.
- `rdf_persistence/collaboration/services/workflows.py` (`load_workflow`) and the generated
  `Workflow`/`WorkflowTransition` (`assignable`, `clears_assignees`).
- `rdf_persistence_generation/uml/classes.py` (`description_of`: a UML note becomes the LinkML
  `description`, line ends normalised, stripped).
- LinkML 1.12.1 `linkml/generators/docgen.py` (`DocGenerator`: formats markdown, rst, html,
  latex; one file per class, slot, enum, type, subset and imported schema, plus an index, written
  to disk by `serialize`; helpers `name`, `uri`, `cardinality`, `get_direct_slots`) and
  `mermaidclassdiagramgen.py` (its `cardinality` reuses `DocGenerator.cardinality`).
- Specs: `openspec/specs/rp-generation/spec.md` (placement, reproducibility, single source,
  freshness), `openspec/specs/rp-uml-import/spec.md` (roles file `<root-name>.roles.yaml`,
  workflow files `workflows/<name>.workflow.yaml` under `--out`).
- Archived: `2026-11-18-generator-package`, `2026-11-19-domain-model-per-theme`,
  `2026-11-28-workflow-assignees` (for the change layout).
- Toy fixture `tests/fixtures/library/` (`pyproject.toml` with `diagrams`, `books.yaml`,
  `audits.yaml` with `rp_dependent_on`, `library_tenant.yaml` with `graph: meta`,
  `review.workflow.yaml` beside the schema, `library_roles.yaml`), and the golden helpers in
  `tests/generator/unit/golden.py`, `test_ext_mermaid.py`, `tests/generator/feature/generation.feature`.
- `docs/modules/ROOT/pages/user-manual/generate.adoc` (the key table, the flags),
  `architecture/generation.adoc` (the key list).

Consumer (MWB2, read-only, at `5531cd4`):

- `pyproject.toml`: four `[[tool.rp-generate]]` entries, each with `diagrams` under
  `docs/modules/ROOT/examples/model/...`; two share the folder `.../technical`.
- `models/workflows/conceptual-mapping.workflow.yaml`, `models/mwb2.roles.yaml` (beside the root
  schema, as the converter writes them).
- `docs/modules/ROOT/pages/architecture/model.adoc` (946 lines): per module a hand-written
  "Class | What it is" table, an aggregates table (module, root, owned parts, loaded graphs), a
  roles table, a workflow states table; the generated diagrams are included at the end with
  `include::example$model/<module>.mmd[]` under `=== Diagram of <module>`, all modules on one page.
  The descriptions in `models/mwb2_*.yaml` carry no markup today.

## Open questions (answered provisionally; see `qa.md`)

Q-1 to Q-5 in `qa.md`.
