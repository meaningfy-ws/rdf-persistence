<!-- Parents: capability rp-generation (requirements "Each artefact goes to its declared place",
     "LinkML is the single source of every model artefact", "Stale or edited generated output is
     detected"); generator decisions PD-25 (the toolkit's own templates) and PD-26 (the manifest);
     issue #481. Seeds: inputs/seed.md; Q&A: inputs/qa.md (round 1 answered provisionally).
     Serves the consumer need named in #481: MWB2's model page keeps a hand-written class reference
     beside the generated diagrams, which drifts at every EA round; MWB2's change that adopts the
     `docs` key names this change id (D-12). -->

# EPIC: A generated AsciiDoc class reference per module

## Appetite

**MEDIUM**: one new generator output (a target key, one extension, one template, its view-models)
with its tests and docs; the manifest's inputs and the toy fixture touched lightly. One stage.

## Why

A consumer documents its model on an Antora site. `rp-generate` draws a diagram per module, but the
text that says what each class is (its description, parent, slots, keys, aggregate role and
workflow) is written by hand beside the diagram and drifts from the model at every round of the UML
model. Every consumer would write the same text from the same LinkML, so the toolkit should
generate it, and `--check` should catch it when it is stale, as it does for the diagrams.

## Solution outline

A target may name a `docs` folder. `rp-generate` then writes one AsciiDoc fragment per module of
the target, `<module>.adoc`, next to where it already writes `<module>.mmd`. The consumer includes
each fragment in its own page, under its own heading, as it includes the diagrams today. For each
class the fragment states what the model says and nothing more: description, IRI, parent, mixins,
its place in an aggregate, its keys, its workflow with states and transitions, and a table of its
slots. Each enum gets its values. Everything comes from the LinkML schema the other outputs read
and, for workflows, from the workflow files the converter writes beside the schema. The pages are
deterministic, listed in the manifest like every other output, so a stale or hand-edited page
fails `--check`. The toy library's pages are committed and are the golden file.

Success: MWB2 can delete its hand-written class tables and include the fragments, and the next EA
round changes them through `make generate` only.

## Key decisions

- **DEC-1**: A target key `docs` (flag `--docs-out`), a project-relative folder like `diagrams`.
  When set, the run writes one `<module>.adoc` for each module of the target (`own_schemas`, as the
  diagrams) that defines a class or an enum; when absent, nothing. A fragment has no document
  title: each class and enum is a level-1 section (`==`), so the consumer includes it with a
  `leveloffset`. Rejected: one whole page per module (the consumer could not place it in its own
  page) and one file per class (the stock layout; too many includes).
- **DEC-2** (provisional: Q-1): The writer subclasses LinkML's `DocGenerator`, as the diagram
  writer subclasses the stock Mermaid generator: it keeps the stock `name`, `uri` and `cardinality`
  helpers, opens the schema through the metamodel import map, and renders one fragment per module
  from the toolkit's own template and view-models in memory. It never calls `serialize`. Rejected:
  the stock `gen-doc --template-directory` (no AsciiDoc format; one file per element, written to
  disk; Markdown link helpers) and a writer from scratch (repeats the stock helpers; cardinality
  text could differ from the diagram's).
- **DEC-3**: Per class: its name as heading, its description, IRI (CURIE), parent, mixins,
  aggregate role, keys (name, slots, in the aggregate or across the tenant), workflow, and a slot
  table with the issue's five columns (name, IRI, range, cardinality, description); the range cell
  also says `owned` or `loaded graph`. Per enum: its description and each value with its meaning
  and description (planner's addition: a reference that names an enum range must say what its
  values are; MWB2's tables list enumerations).
- **DEC-4**: The aggregate role is read from the toolkit's existing schema helpers (`is_tenant_root`,
  `aggregate_roots`, `owned_slots`, `dependence_links`, the `rp_loaded_graph` annotation), never
  derived again in the extension. One role per class, the first that holds of: mixin, abstract
  root, abstract, tenant root, dependent root, root, part, not stored (a class of a `technical` or
  `value` module), none.
- **DEC-5** (provisional: Q-2): The workflow files are found by convention: `*.workflow.yaml` in
  the root schema's folder and in its `workflows/` subfolder, where `rp-uml2linkml` writes them.
  They are read with the toolkit's `load_workflow` and matched to a class by `workflow_name`. A
  class whose workflow has no file still shows the workflow's name. Rejected: a new `workflows`
  key (the toy's file sits where a `relative_path` cannot name it).
- **DEC-6** (provisional: Q-3): The roles file is not read. The role names a class's reference
  needs are on its workflow's transitions. Rejected: a roles table in a module fragment or a
  fragment of its own (an access reference, not a class reference; a follow-up if wanted).
- **DEC-7** (provisional: Q-4): Each class and enum section carries the anchor
  `<default_prefix>_<Name>` of its defining module (`lib_Book`), stable while the name and prefix
  are. A range defined in the target's own modules links with `<<lib_Book,Book>>`, which resolves
  when all fragments of a target are on one page; any other range is plain code text. Rejected:
  attribute-driven `xref:` links (not needed by the one consumer yet; can be added without
  changing anchors) and anchors from the class IRI (two classes may share one).
- **DEC-8** (provisional: Q-5): A class's table lists the slots it declares or narrows, without
  the `internal` ones, as the diagram does. Rejected: every induced slot (repeats the toolkit's
  slots on every class).
- **DEC-9**: A description is the LinkML `description` as it is: a UML note already lands there
  through the converter (`description_of`). The writer escapes only what breaks the fragment: `|`
  in a table cell and an attribute reference `{name}`. No other markup conversion.
- **DEC-10**: The output is byte-identical for the same inputs: classes and enums sorted by name;
  slots in declaration order; values, states and transitions in source order; no date, version or
  absolute path; the header comment names the schema file by its file name only.
- **DEC-11**: No new freshness check. The pages are outputs in the target's manifest, and the
  workflow files of DEC-5 become inputs of a target that sets `docs`, so `--check` and the pytest
  plugin report a stale or edited page as they do for the diagrams.
- **DEC-12**: The toy library sets `docs = "domain/generated/docs"`; its committed fragments are
  the golden file, compared by the same golden helper the diagrams use.

## Rabbit-holes

- Rendering AsciiDoc to check it: the toolkit has no Asciidoctor in its Python lanes. The golden
  file and the escaping tests prove the text; MWB2's Antora build proves it renders.
- Converting free text: a UML note is plain text. Turning Markdown-like text into AsciiDoc, or
  sanitising every AsciiDoc construct, is out; only the two breaking cases of DEC-9 are handled.
- Order of work: no dependency on the parallel changes. `uml-workflow-assignee-tags` adds UML tags
  that write `assignable` and `clears_assignees` into the workflow files; this change shows those
  fields when present, whoever wrote them.

## No-gos

- No roles reference (DEC-6), no access or grant reference.
- No reference of the toolkit's own metamodel on the toolkit's site in this change.
- No per-slot anchors, no index page, no navigation file, no images.
- No new freshness mechanism, and no detection of a `docs` key added without a regeneration (the
  same holds for `diagrams` today; RISK-3).
- No change to the diagrams, to `rp-uml2linkml` or to the converter's description handling.
- No Markdown, HTML or other output format.

---

## What Changes

- `GenerationTarget` gains the slot `docs` (`--docs-out`).
- A new extension writes `<module>.adoc` fragments from a new template, through new view-models in
  `rp_generation.yaml`; a new pipeline step `docs` runs after `diagrams`.
- The manifest's inputs of a target that sets `docs` include the workflow files found by DEC-5.
- The toy library sets `docs`; its fragments are committed.
- The user manual's generation page documents the key, the flag, the fragment and how to include it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-generation`: the reference fragments become a declared, generated, fresh artefact.

## Impact

- Code: `rdf_persistence_generation/` only (model, config, manifest, steps, a new extension and
  template). The library is not touched: the extension imports `schema_structure` and
  `load_workflow`, which the generator already does.
- Every target's manifest: its generator inputs change (a new module and template), so every
  committed manifest is refreshed once, and a consumer regenerates after upgrading, as after any
  generator change.
- Consumer: MWB2 adds `docs` to its targets and replaces its hand-written tables with includes, in
  its own change that names `model-reference-docs`.
