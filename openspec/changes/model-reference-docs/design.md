<!-- PLAN (design half). PLAN = this file + tasks.md. -->

> Derives from: EPIC `model-reference-docs` (`proposal.md`, #481). Decisions DEC-1 to DEC-12 are
> the EPIC's; D-1 to D-8 below are this PLAN's.

## Context

`rp-generate` runs a list of steps per target (`steps.STEPS`). A writing step is
`render_step(name, render, folder_of)`: `render(schema_path)` returns `GeneratedFile`s in memory,
`stage` writes them into the staging folder, and `_publish` moves them into place and writes the
target's manifest (inputs and outputs, each with its SHA-256). `--check` skips writing steps and
compares the manifest with the files (`manifest._input_problems`, `_output_problems`). The diagrams
are the model to follow: `extensions/mermaid.py` subclasses the stock Mermaid generator, builds
view-models declared in `model/rp_generation.yaml` (`MmdModule`, `MmdClass`), renders
`templates/mermaid/module.mmd.jinja` through `templating.environment`, and writes one file per
module of `own_schemas`. The target key and its flag come from the model: a `GenerationTarget`
slot with a `cli_flag` annotation (`config.cli_flags`).

What the reference needs already exists: `schema_structure` answers roots, tenant root, owned
slots, dependence links, keys, internal slots, workflow names; `load_workflow` reads a workflow
file; the converter already writes a UML note into `description` (`uml/classes.description_of`).

## Goals / Non-Goals

**Goals:** the `docs` key and flag; one deterministic `<module>.adoc` per module of a target;
the content of DEC-3; freshness through the manifest (DEC-11); the toy's golden pages (DEC-12);
the user manual.

**Non-Goals:** the EPIC's no-gos. No change to the library's behaviour; the one library edit is a
rename that makes a private helper public (D-6).

## Decisions

### D-1 The model: one key, the view-models, one enum

In `rdf_persistence_generation/model/rp_generation.yaml` (lead, then `make generate`):

- Slot `docs`: `is_a: relative_path`, title "Docs folder", description "The folder that receives
  one AsciiDoc reference fragment per module; none are written when absent.", `slot_uri:
  rp:docsFolder`, annotation `cli_flag: --docs-out`. Listed in `GenerationTarget.slots` after
  `diagrams`.
- View-models, each with `title`, `description` and an `rp:` `class_uri` as the lint requires:
  `DocModule` (header line, description, classes, enums), `DocClass` (name, anchor, IRI,
  description, parent, mixins, role, role details, keys, workflow, slots), `DocRef` (text, optional
  anchor: a link when set, code text when not), `DocSlot` (name, IRI, range as a `DocRef`,
  cardinality, description, owned flag, loaded-graph flag), `DocKey` (name, slot names, scoped
  flag), `DocWorkflow` (name, IRI, found flag, initial state, states, transitions, assignable),
  `DocTransition` (from, to, roles, comment required, clears assignees), `DocEnum` (name, anchor,
  IRI, description, values), `DocValue` (text, meaning, description). Slot names that already
  exist in the model with another range (`range`, `name` where the range differs) get a `doc_`
  prefix; the implementer picks them, the template is the only reader.
- Enum `ReferenceRole`: `mixin`, `abstract_root`, `abstract`, `not_stored`, `tenant_root`,
  `dependent_root`, `root`, `part`, `none`, each with title, description and `meaning`
  (`rp:ReferenceRole<Name>`). The template prints the title in lower case ("dependent root").

### D-2 The writer: `extensions/asciidoc.py` (DEC-2)

`ToolkitDocGenerator(DocGenerator)`, built like `ToolkitMermaidGenerator`:
`ToolkitDocGenerator(str(schema_path), directory="", importmap=metamodel_importmap(),
mergeimports=False)`; `__post_init__` calls the parent, then sets `self.schemaview.importmap`
(as `mermaid.py` does) and computes once, from `own_schemas(view, schema_path.parent)`: the own
class and enum names, the roots (`root_classes`), the part map (D-3), the dependence links
(`dependence_links(view)`), and the workflows (D-4). It defines `module(schema) -> DocModule`,
`files(schemas) -> list[GeneratedFile]` and the module-level `render(schema_path)`. It never calls
`serialize`. It reuses the stock `cardinality` (the same text as the diagram) and `uri(element,
expand=False)` for CURIEs.

The template is `templates/asciidoc/module.adoc.jinja`, rendered through `templating.environment
("asciidoc")` with two filters registered on that environment: `adoc_text` and `adoc_cell` (D-5).

### D-3 The aggregate role, from the existing helpers (DEC-4)

For a class `C` of the target's own modules, the first that holds:

| Role | Test (existing helper) | Role details printed |
|---|---|---|
| mixin | `C.mixin` | none |
| abstract root | `C.abstract` and `AggregateRoot` in `view.class_ancestors(C)` | "its concrete subclasses are roots" |
| abstract | `C.abstract` | none |
| not stored | the defining module's `module_kind` is `technical` or `value` (`annotation_text` on the schema) | none |
| tenant root | `is_tenant_root(C)` | none |
| dependent root | `C` in the roots and its IRI in some `DependenceLink.part_classes` | "dependent on" each whole of the link, "through" the pointer (its CURIE) |
| root | `C` in `root_classes(view, folder)` | "path `<rp_path>`" when set; "deletion refused while referenced" when `refuses_deletion` |
| part | `C` in the part map | "part of" each whole, "through" the slot name |
| none | otherwise | none |

The part map: for each own class `W`, `owned_slots(view, [W])` gives `(slot, range)`; `range` and
its `class_descendants` are parts of `W` through `slot`. A root that is a whole of some link also
gets "dependents:" with each part class of the link. A slot whose induced definition carries
`rp_loaded_graph: true` sets the slot's loaded-graph flag. Wholes, parts and dependents are listed
sorted by name. A whole outside the own modules is code text (DEC-7).

### D-4 Workflows (DEC-5, DEC-6)

`config.workflow_files(schema_path) -> list[Path]` (in `config.py`, so `manifest.py` can call it
without LinkML): the files matching `*.workflow.yaml` in `schema_path.parent`, sorted, then those
in `schema_path.parent / "workflows"`, sorted; files only, no recursion. The writer loads each with
`load_workflow`; a class's workflow is `workflow_name_of(view, C)`, matched against
`Workflow.workflow_name`. Found: the section shows the IRI (`Workflow.id`), the states in file order
with the initial one marked, `assignable` when true, and a transitions table (from, to, roles,
comment required, clears assignees) in file order. Not found: the name only, followed by "(no
workflow file beside the schema)". An `InvalidWorkflow`, or two files with one `workflow_name`,
raises `SchemaGenerationError` naming the file(s) by their path relative to the schema's folder, so
`schema_faults` turns it into a failure of the `docs` step and nothing is written.

The manifest: `manifest.current_inputs(target, base)` adds `workflow_files(base /
target.schema_file)` when `target.docs` is set. A target without `docs` keeps its inputs as they
are.

### D-5 Text and escaping (DEC-9)

- `adoc_text(s)`: replaces each attribute reference `{name}` (regex `\{([A-Za-z0-9_][A-Za-z0-9_-]*)\}`)
  with `\{name}`. Used for the module and class descriptions.
- `adoc_cell(s)`: `adoc_text`, then `|` becomes `\|`. Used in every table cell.
- Line ends are already `\n` (the converter's `description_of`); the template keeps inner line
  breaks. A missing description is an empty cell, and no paragraph.
- Names, IRIs, slot names, key names and states are printed as code text (`` `isbn` ``).

### D-6 Keys

`schema_structure._all_keys_of` is renamed `unique_keys_of` (public; its two callers in the module
follow; behaviour unchanged). A class shows the keys `unique_keys_of(view, C)` returns, sorted by
key name: the name, its slots in declared order, and "in the aggregate" or "across the tenant"
(`is_scoped`).

### D-7 Order and determinism (DEC-10)

Classes and enums sorted by name; mixins and slots in declaration order (`cls.mixins`,
`declared_slot_names`); values, states and transitions in source order; every set (roots, parts,
wholes) turned into a sorted list before it reaches a view-model. The header line is
`// Generated by rp-generate from <schema file name>; do not edit.`. The file ends with one
newline. A module that defines neither a class nor an enum gets no file.

### D-8 The step and the toy

`steps.py`: `_docs_folder(run)` like `_diagrams_folder`; `DOCS_STEP = render_step("docs",
asciidoc.render, _docs_folder)` placed after `DIAGRAMS_STEP`, before `LOCK_STEP`.
`tests/fixtures/library/pyproject.toml`: the first entry gains `docs = "domain/generated/docs"`.

## Algorithm / approach

1. `render(schema_path)` builds the generator, takes `own_schemas` sorted by name, and for each
   schema that defines a class or an enum builds a `DocModule` and renders it.
2. `module(schema)`: for each class of `schema.classes`, sorted by name: anchor
   `<schema.default_prefix or schema.name>_<Name>`; IRI `uri(cls, expand=False)`; parent and mixins
   as `DocRef`s; role and details (D-3); keys (D-6); workflow (D-4); slots: for each name of
   `declared_slot_names(cls)`, the induced slot, skipped when `is_internal`, its CURIE, its range as
   a `DocRef` (an own class or own enum: link to its anchor; else code text), `cardinality`, its
   description, owned (`is_owned`), loaded graph. Then each enum, sorted by name, with its values.
3. Idempotency: a pure function of the schema closure, the workflow files and the generator's
   code; running twice gives the same bytes, which the existing "Generating twice gives the same
   files" scenario checks once the toy sets `docs`.

Worked example: the toy's `Book` (illustrative; the committed golden file is the truth):

```asciidoc
[#lib_Book]
== Book

A book held by a library; an aggregate root that owns its chapters.

[horizontal]
IRI:: `bibo:Book`
Mixins:: `AggregateRoot`, `Described`, `Tracked`, `UnderWorkflow`
Aggregate role:: root; path `books`
Keys:: `isbn_key` (`isbn`), across the tenant
Workflow:: `review` (`https://example.org/ns/library/workflows/review`)

[cols="2,2,2,1,4",options="header"]
|===
|Slot |IRI |Range |Cardinality |Description
|`isbn` |`bibo:isbn` |`string` |0..1 |The International Standard Book Number of the book.
|`genre` |`schema:genre` |<<lib_Genre,Genre>> |0..1 |The literary genre of the book.
|`chapters` |`lib:chapter` |<<lib_Chapter,Chapter>>, owned |* |The chapters of the book; they live in the book's graph.
|===

.Workflow `review`
States: `draft` (initial), `in_review`, `accepted`.

[cols="1,1,2,1,1",options="header"]
|===
|From |To |Roles |Comment required |Clears assignees
|`draft` |`in_review` |`librarian` |no |no
|`in_review` |`accepted` |`librarian` |no |no
|`in_review` |`draft` |`librarian` |yes |no
|===
```

`Chapter` reads "Aggregate role:: part; part of <<lib_Book,Book>> through `chapters`". The
consumer includes a fragment under its own heading:

```asciidoc
=== The books module
include::partial$model/books.adoc[leveloffset=+2]
```

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Decide roots, parts or dependents in the extension | Call the `schema_structure` helpers (D-3) | DEC-4: one derivation; the diagram, the lock and the reference agree |
| Call `DocGenerator.serialize` or write files | Return `GeneratedFile`s to `render_step` | Staging and the manifest own writing (PD-26) |
| Build AsciiDoc strings in Python | Fill view-models; the template writes the text | PD-25; data goes through the generated models |
| Iterate a `set` into the output | Sort first (D-7) | Byte-identical output (DEC-10) |
| Read the roles file | Use the transitions' role names | DEC-6 |
| Put a date, a version or an absolute path in a page | Only the schema file name | DEC-10; a page must not change between machines |
| Name a consumer in the toolkit's docs, tests or specs | Use the toy (`lib_Book`) | Generic only (`make check-docs`) |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A workflow file is not valid (`InvalidWorkflow`) | `load_workflow` raises | `docs` step fails naming the file; nothing written (T9, S4) |
| Two workflow files give one `workflow_name` | the writer's name map | step fails naming both files; nothing written (T10) |
| A class names a workflow no file defines | lookup misses | name only, "(no workflow file beside the schema)"; no failure (T8) |
| A description holds `\|` or `{name}` | `adoc_cell`, `adoc_text` | escaped; the table keeps its columns (T8) |
| A range is defined outside the target's modules | not in the own names | code text, no link (T8) |
| A module defines no class and no enum | empty lists | no file (T2) |
| A committed page is edited by hand | manifest output hash | `--check`: "edited by hand: <page>" (S3) |
| A schema module changes, not regenerated | manifest input hash | `--check`: "stale input: <module> (changed)" (existing scenario) |
| A workflow file changes, is added or removed | manifest inputs (D-4) | `--check`: "stale input: <file> (changed/new/removed)" (S2, T12) |
| A target without `docs` | `_docs_folder` is `None` | no page, inputs unchanged (T11); the existing `test_check_reads_no_converter_side_files.py` still passes, unchanged |
| A target with `docs` beside a garbage workflow file | `--check` hashes the file, never parses it | `--check` passes on hashes; the next `rp-generate` fails naming the file (S4) |
| `--docs-out` with several entries | `config._refuse_unusable` (existing) | usage error naming the flag (existing behaviour, T13) |
| A run fails in an earlier step | pipeline | nothing moved; previous pages unchanged (existing) |
| LinkML upgrade changes `cardinality` or `uri` text | golden test T1 | diff reviewed; regenerate (RISK-4) |

## Risks / Trade-offs

- **RISK-1** A UML note holds text AsciiDoc reads as markup (a line `----`, `*bold*`, a heading).
  Likelihood low (MWB2's notes hold none today); impact low (one paragraph renders oddly on the
  consumer's site). Accept beyond D-5's two escapes; the consumer's Antora build shows it.
- **RISK-2** A consumer spreads a target's fragments over several pages, and `<<anchor>>` links
  across pages do not resolve. Likelihood low (one page today); impact low (a link shows as text).
  Mitigation: the user manual says to include all fragments of a target on one page; Q-4 option
  (b) is the follow-up.
- **RISK-3** A `docs` key added without regenerating passes `--check` (the manifest records no
  configuration). Same as `diagrams` today. Accept; the user manual says to regenerate after
  changing a key.
- **RISK-4** A LinkML upgrade changes the stock helpers' text. Detected by T1; accept.
- **RISK-5** The new module and template change every target's generator inputs, so every
  committed manifest, the toolkit's and the consumer's, goes stale once. Certain; impact low.
  Mitigation: the lead refreshes the toolkit's manifests in task 1.6; the release note says to run
  `rp-generate` after upgrading.
- **RISK-6** Tests that list the toy's generated files exactly break when the toy gains pages.
  Likelihood medium; impact low. Mitigation: task 1.6 runs the generator lanes and updates such
  lists; a list that changes is reviewed, never loosened to a subset.

- **RISK-7** Any edit to a generator module or template changes every target's inputs, so the
  freshness plugin stops every test session in the worktree until `make generate` runs. Certain
  during tasks 1.3 to 1.5; impact: builders cannot run their task gate. Mitigation: builders run
  their narrow checks with `uv run pytest <file> -p no:rdf_persistence_generation.testkit.freshness`
  (the escape `develop/testing.adoc` gives for a planted mutation) and report; the lead runs
  `make generate` once 1.3 to 1.5 are in, then the task gates (tasks.md 1.6).

## How this succeeds, fails and is checked

- **Succeeds** when T1 to T13 and S1 to S4 pass, the toy's pages are committed and fresh
  (`make check-quality` runs `rp-generate --check`), `make check-all` is green, and the user
  manual's example matches the golden file's shape.
- **Fails** when a page differs between two runs, a role contradicts the diagram's stereotype for
  the same class, a hand-edited or stale page passes `--check`, or the step writes anything when a
  workflow file is invalid.
- **Checked** by the tests below, the golden comparison, the existing reproducibility scenario, and
  the stage review. The consumer's Antora build is the render check, in its own change.

## Tests

Unit, `tests/generator/unit/test_ext_asciidoc.py` (generator unit lane), using `run_toy(DOCS_STEP,
..., target=DOCS_TARGET)` with `DOCS_TARGET = TOY_TARGET.model_copy(update={"docs":
"domain/generated/docs"})` (so the tests run before the toy's `pyproject.toml` gains the key in
task 1.6), `assert_matches_toy` from `golden.py`, and small schemas written into `tmp_path` as
`test_hard_check.py` does:

- **T1** The rendered toy pages equal the committed `domain/generated/docs/*.adoc` (golden).
- **T2** One page per own module that defines a class or an enum, and none for the metamodel's.
- **T3** `Book`: anchor, IRI, mixins, role root with its path, key across the tenant, slots in
  declaration order, `chapters` links to `Chapter` and says owned, `genre` links to `Genre`.
- **T4** `Chapter` is a part of `Book` through `chapters`; `Note` a part of `Chapter`.
- **T5** The audits module: each dependent class says dependent root with its whole and pointer;
  the whole lists its dependents.
- **T6** `Library` is the tenant root; `LendingItem` an abstract root; `Magazine` a root.
- **T7** `Book`'s workflow from `review.workflow.yaml`: IRI, states with `draft` initial, the three
  transitions with `librarian` and comment required on `in_review` to `draft`.
- **T8** A small schema: a class of a `module_kind: value` module is not stored; a mixin class
  says mixin; a slot with `rp_loaded_graph: true` says loaded graph; a range of the
  toolkit is code text; a description with `a | b` and `{type}` is escaped in its cell and its
  paragraph; a class whose workflow has no file shows the name and the "no workflow file" text.
- **T9** An invalid workflow file beside the schema: the step fails naming it; nothing staged.
- **T10** Two workflow files with one name: the step fails naming both.
- **T11** A target without `docs`: no `.adoc`, and `current_inputs` holds no workflow file.
- **T12** `current_inputs` of a target with `docs` holds the workflow files beside the schema and
  under `workflows/`, sorted.
- **T13** `--docs-out` sets `docs` on the only entry (`test_generate_config.py` pattern).

Feature, `tests/generator/feature/model_reference.feature` (drafted in this change's
`features/`), steps in `tests/generator/feature/test_model_reference.py`, `@slow` like
`generation.feature` (feature lane):

- **S1** The toy library's reference is generated, one page per module, listed in the manifest.
- **S2** A workflow file changed after generation makes the check fail naming it and the command.
- **S3** A reference page edited by hand makes the check fail naming it.
- **S4** An invalid workflow file fails generation and leaves every page as it was.

Existing scenarios that now also cover the pages: "Generating twice gives the same files" and "A
schema changed without regenerating is reported as stale" (`generation.feature`), once the toy
sets `docs`. No existing test is moved or rewritten; lists of the toy's files that change are
updated in place (RISK-6) and stay in their lanes.

## Open Questions

Q-1 to Q-5 (`inputs/qa.md`) are answered provisionally as DEC-2, DEC-5, DEC-6, DEC-7, DEC-8. A
reversed answer changes D-2, D-4, D-1 or D-3 only; the step, the manifest wiring and the golden
approach stand in every option.
