<!-- Parents: backlog EPIC B10 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 5, approved by the owner 2026-12-04), the owner's
     option B (analysis/p6-generate-or-configure.md, § Owner's decision), record-rules-and-decisions
     D-1 (option B in AGENTS.md principle 2); capabilities rp-package-boundaries, rp-generation,
     rp-uml-import. Seeds: inputs/seed.md, inputs/recheck.md, inputs/qa.md. -->

# EPIC: The generator boundary, option B

**Golden-thread parents:** backlog EPIC **B10** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 5), answering F-P1A-005 (with F-P0-006, F-P1B-017, F-P7-017), F-P1B-013, F-P1B-014,
F-P1B-015, F-P6-003 and recording F-P1B-016, F-P1B-018, F-P1B-019, F-P0-007, F-P1A-022; the
owner's option B (`analysis/p6-generate-or-configure.md`, § Owner's decision) as B2 writes it
(`record-rules-and-decisions` D-1: behaviour data "is still generated from LinkML, never written by
hand"); capabilities `rp-package-boundaries`, `rp-generation`, `rp-uml-import`.

**Need served (D-12):** MWBv2, the first consumer, stops hand-writing its roles and workflow files
on whichever model path it uses, gets a check that its EA model and its LinkML agree, and gets
shapes a generic form layer (B11) can render. MWBv2's own change names this change id when it
moves its roles and workflows into its schema.

**The answers:** the developer answered the four questions on 2026-12-04, each with the
recommended option ([inputs/qa.md](inputs/qa.md)); each decision below cites its question.

## Appetite

**LARGE.** Several related capabilities move: the line between the library and the generator is
drawn and checked, part of a 952-line library module moves to each side, roles and workflows move
from hand-written files into the model on the LinkML-first path and the converter's output changes
shape on the EA path, and the shapes gain form hints. Existing fixtures, examples and manifests
migrate. Three stages, one PR each.

## Why

Option B says the generator writes contracts and the model-derived data behaviour is read from;
three things stop that today. The generator reaches 22 library modules for what a schema means,
29 times into `schema_structure.py` alone, and 17 of that module's public names are reached by no
library code at all (F-P1A-005, F-P1B-017); because the module is a recorded input of all 28 manifests,
every library edit to it stops every pytest session until `make generate` runs (F-P0-006,
F-P7-017). On the LinkML-first path roles and workflows are hand-written YAML, while the EA path
derives them, so the two paths configure behaviour differently and one of them breaks principle 2
(F-P1B-015, F-P6-003); the EA path itself is one-way, and a LinkML edit drifts unseen
(F-P1B-013). And no form or view hint is generated, so the generic React layer B11 has nothing to
read beyond names, descriptions and order (F-P5-004 via option B). B5 has just made the roles file
the policy file; this is the moment to derive it.

## Solution outline

1. **One line, checked** (DEC-1 to DEC-3). The generator imports from the library only its
   generated models, a named reading interface (the schema modules that decide how a schema is
   read), the loaders of the files it writes, and, for its testkit only, what a conformance test
   needs. A unit test walks every import of the generator and fails naming the file, line and
   module. The manifest records exactly the reading interface as inputs. `schema_structure.py`
   splits by who uses each name: generator-only names move into the generator, library-only names
   into a library module the generator never reads, shared names stay.
2. **Roles and workflows in the model** (DEC-4 to DEC-7). The root schema holds the policy
   document and the workflow documents as two annotations; `rp-generate` validates them with the
   library's own loaders and writes `<root>.roles.yaml` (B5's mapping form) and
   `workflows/<name>.workflow.yaml` into the target's Python folder, beside `shapes.ttl`. The
   reference pages and a new state diagram per workflow read them from the model. The EA converter
   writes the same annotations instead of the two files, so both paths derive.
3. **The EA path checked** (DEC-8). `rp-uml2linkml --compare <folder>` converts without writing
   and lists each file that differs from the committed one.
4. **Form hints on the shapes** (DEC-9). Groups from LinkML's `slot_group`, a read-only hint on the
   slots the toolkit fills, and an editor or viewer where the model names one, in the SHACL 1.2 UI
   draft's terms where it has one.
5. **What B7 and B11 receive** (DEC-10): a written contract, so they plan on it, not on code.

## Key decisions

- **DEC-1** The generator may import from `rdf_persistence` only: (1) generated models and their
  base (any module under a `generated` package, `core.domain.base`, `core.domain.exceptions`);
  (2) the **reading interface**, listed in `rdf_persistence_generation/library_interface.py`;
  (3) the **loaders** of the files it writes or reads beside a schema (the policy, workflow and
  migration loaders); (4) for `rdf_persistence_generation/testkit/` only, the library's testkit and
  the readers a conformance test must share with the server; and the facade only where a named
  module reads its `__all__` (`technical_checks.py`). A unit test enforces it, dynamic and
  re-exported imports included. Rejected: an
  import-linter `forbidden` contract (it lists what is refused, so a new library package passes
  unseen); a separate library package for the interface (more moves, the same rule); copying the
  reading code into the generator (two truths of how a schema is read).
- **DEC-2** The manifest's library inputs are exactly the reading interface, replacing the glob
  `schema/services/schema*.py` (`manifest.py:40`). Modules that shape output but were never
  recorded (`vocabulary.py`, `core/services/artifacts.py`, `core/domain/sparql.py`,
  `iris/domain/layout.py`, `persistence/services/list_parameters.py`) become inputs. Rejected: the transitive import closure
  (records half the library; every edit would stale). Accepted: a module the interface itself
  imports is not recorded, as today (RISK-8).
- **DEC-3** `schema_structure.py` splits by its call graph: a name no library code reaches,
  directly or through a call, moves to `rdf_persistence_generation/schema_reading.py` (17 names,
  119 lines); a name reached only from library code moves to the new
  `rdf_persistence/schema/services/served_structure.py` (16 names, 151 lines; not an input); a name
  reached from both stays (68), so no staying name calls a moved one. The two
  library-only names the docs show consumers importing (`iri_types`, `aggregate_keys`) join the
  public facade, and their old deep path warns for one minor release. Rejected: moving only
  F-P1A-005's six names (two of them are library code now, and the staleness stays); splitting
  `schema.py` too (it is how a schema is loaded, 335 lines; nothing gained).
- **DEC-4** (Q-B10-1 (a), the developer) Roles and workflows are written in the root schema
  as two structured annotations, `rp_policy` (one B5 `PolicyDocument`) and `rp_workflows` (a list
  of `Workflow` documents, today's file form), in LinkML's explicit `tag`/`value` form. Rejected:
  states as enums with annotated transitions (a new encoding and a translator, larger); keeping the
  hand-written files as inputs (against option B as B2 writes it).
- **DEC-5** (Q-B10-2 (a), the developer) The `rp_policy` value is the whole B5 policy
  document, `agents` included; the generated file is B5's mapping form (`roles`, `agents`), so B5's
  `load_policy` reads it unchanged. A deployment whose agent IRIs differ passes its own
  `AccessPolicy` to `install_service(rules=...)` (B5 D-2). This EPIC changes nothing in B5's form.
  Rejected: agents in the generated settings (a library change for a case not yet met); a
  hand-written agents file (against option B).
- **DEC-6** (Q-B10-3 (a), the developer) For one minor release, hand-written roles and
  workflow files beside a schema without the annotations are still read for the reference pages,
  with a `deprecated` warning naming the annotation to write; a schema with an annotation and a file
  of the same kind beside it fails the run naming both. Rejected: refusing them at once (every
  LinkML-first consumer breaks on upgrade); keeping both for good (two sources of one fact).
- **DEC-7** A new `policy` step writes the derived files into the target's Python folder
  (`<root name>.roles.yaml`, `workflows/<workflow_name>.workflow.yaml`), as manifest outputs, after
  running the library's own loaders and `Workflows.from_files` on them against the schema, as the
  converter does today (`uml/adapters/write.py:84-96`); a refusal fails the run and nothing is
  written (F-P1B-019). The docs step and a new state diagram per workflow read the model. The EA
  converter writes the annotations into the root schema instead of the two files. Rejected:
  writing the files beside the schema (they would collide with the hand-written ones of DEC-6 and
  not ship with the package).
- **DEC-8** (Q-02 (c), the developer) Both the `.qea` and the LinkML stay; the drift check
  is `rp-uml2linkml <qea> --package … --prefixes … --compare <folder>`: it converts, writes
  nothing, and prints `changed <path>` or `missing <path>` for each LinkML schema file a write
  would produce that differs from, or is absent in, the folder, and `extra <path>` for an orphaned
  `<root>_*.yaml` module there; exit 0 when none, 1 otherwise, 2 for a usage error.
  Rejected: EA as sole master with no check (drift stays silent); write-back into the `.qea`
  (a second converter).
- **DEC-9** Form hints on the shapes, generated in the SHACL step: `sh:group` with a
  `sh:PropertyGroup` per LinkML grouping slot (`slot_group`, `is_grouping_slot`); a read-only hint
  on a property whose slot the toolkit fills or derives; an editor or viewer hint only where the
  slot carries the annotation `rp_editor` or `rp_viewer`. The terms are the SHACL 1.2 UI Working
  Draft's where it defines one, else an `rp:` term, fixed in one table (the owner's accepted risk,
  F-P4-014). No hint is inferred from a range: a renderer reads `sh:datatype`, `sh:in` and
  `sh:class` itself. Rejected: DASH (not W3C); a separate UI schema file (a second artefact for one
  fact); list-column hints (B11 decides what it needs, R-0021).
- **DEC-10** The contract left to B7 and B11 (design § "What B7 and B11 receive"): the shapes with
  names, descriptions, order, groups and hints; the generated policy and workflow files; the JSON-LD
  context and frames; the TypeScript types. B7's client generator and anything B11 generates sit
  inside DEC-1's line. Rejected: planning either here.
- **DEC-11** Out, each with its reason: F-P1A-022 (already done: `rp-generate` drafts migrations
  from the lock's difference, `lock.py:307`); F-P1B-018 (the patch stays until LinkML's `Linter`
  takes a `SchemaView`; an upstream issue is a todo, sent only with the owner's consent);
  F-P1B-014's enum and module-import diagrams (todo; the workflow state diagram is in, DEC-7);
  F-P1B-016, F-P1B-019, F-P0-007 (information; nothing to do).

## Rabbit-holes

- **The import closure as inputs.** Recording every module the interface imports would stale half
  the library on every edit; the interface is the list, RISK-8 names the gap.
- **A general SHACL UI generator.** Only groups, read-only and named editors and viewers; widgets
  by range, layouts and list columns are B11's to ask for.
- **Workflows as enums.** Tempting for typed state names in TypeScript; it is option (b) of
  Q-B10-1, not chosen.
- **Write-back into Enterprise Architect.** Option (d) of Q-02; not chosen.
- **Reorganising the generator's checks.** Only their imports change.

## No-gos

- No change to what the library reads at run time: the policy file is B5's form, the workflow file
  `load_workflow`'s; `install_service` takes paths as today.
- No change to any generated Python, TypeScript, JSON-LD or OpenAPI output of a schema without
  the new annotations; stage 1 changes no output byte except the manifests' `inputs`.
- No new library feature in the access or collaboration themes.
- No typed client (B7), no React layer (B11), no MCP (B8).
- No write to a `.qea` file.
- No edit of another change's folder; what B5, B6, B7, B11 need is said in the report and the design.
- No consumer terms in package code, tests or architecture pages.

---

## What Changes

- New `rdf_persistence_generation/library_interface.py` (`READING`, `LOADERS`, `TESTKIT_ONLY`,
  `is_allowed`); new `tests/generator/unit/test_library_interface.py`.
- `rdf_persistence_generation/manifest.py` records the reading interface as inputs; every
  `rp-manifest.json` is regenerated once (its `inputs` list grows by five files).
- New `rdf_persistence_generation/schema_reading.py` (the 17 names no library code reaches);
  new `rdf_persistence/schema/services/served_structure.py` (the 16 names only library code
  reaches); `schema_structure.py` shrinks from 952 lines to about 690 (the three listing readers
  join it).
- `iri_types` and `aggregate_keys` exported from `rdf_persistence`; the deep path
  `rdf_persistence.schema.services.schema_structure.iri_types` (and `aggregate_keys`) warns
  `DeprecationWarning` for one minor release.
- `listable_slots`, `family_kinds`, `family_listable_slots` move from
  `persistence/services/listing.py` into `schema_structure.py` (the hard check reads them).
- The generator's model gains the annotations `rp_policy`, `rp_workflows`, `rp_editor`,
  `rp_viewer` (`GenerationAnnotation`); a new `policy` step; new
  `rdf_persistence_generation/model_behaviour.py` reading them.
- **BREAKING (EA path output)** `rp-uml2linkml` writes the roles and workflows into the root
  schema as annotations; it no longer writes `<root>.roles.yaml` or `workflows/*.workflow.yaml`.
  `rp-generate` writes them into the Python folder.
- **Deprecated (LinkML-first path)** hand-written roles and workflow files beside the schema.
- `rp-uml2linkml --compare <folder>`.
- The shapes gain `sh:group`, `sh:PropertyGroup` nodes and the read-only, editor and viewer hints.
- Mermaid: one `stateDiagram-v2` per workflow.
- Docs: `develop/generator.adoc` (the line), `user-manual/generate.adoc` and `howto/workflow.adoc`
  (roles and workflows in the schema), `howto/uml-to-linkml.adoc` (the drift check), a new reference
  page for the form hints (G10 of the review, its form-hint part), `user-manual/access.adoc` (the
  policy file is generated); `AGENTS.md` and `develop/agents.adoc` name the reading interface in the
  builder guard.

### Reconciliation (rolling, P-0060)

| What Changes item | State | Where | Differs from the shape |
|---|---|---|---|
| `library_interface.py`, its test | delivered | stage 1, #839 | `LOADERS` gained `policy_file` in stage 2 (DD-1, DD-13) |
| manifests record the reading interface | delivered | stage 1, #839 | none |
| `schema_reading.py`, `served_structure.py` | delivered | stage 1, #839 | `schema_structure.py` 702 lines, not ~690: the listing's reserved names joined it (DD-7) |
| `iri_types`, `aggregate_keys` on the facade | delivered | stage 1, #839 | none |
| the three listing readers into `schema_structure.py` | delivered | stage 1, #839 | with the five reserved-name constants (DD-7, DD-8) |
| annotations, `policy` step, `model_behaviour.py` | delivered | stage 2, #847 | three modules, not one: reading `model_behaviour.py`, writing `behaviour_files.py` (DD-14), the docs' choice of source `documented_behaviour.py` (review fix); stage 3's fix pass moved the rendering and the load-back, shared with the converter, into `behaviour_documents.py`; hard rule `behaviour`; `rp_editor`/`rp_viewer` are names only until stage 3 |
| BREAKING: the converter writes annotations | delivered | stage 2, #847 | old files reported `stale-file` unless a manifest in `--out` records them (D-8, base found by `manifest.recorded_outputs_of`, review L2-1); the write-time check is `uml/adapters/staged_behaviour.py`; eight UML tests of removed behaviour removed (DD-15) |
| Deprecated: hand-written files | delivered | stage 2, #847 | read until 0.34.0, not "one minor" from 0.31: 0.32.0 shipped mid-stage (DD-17); `examples/first-api` stays on its file until its pin passes 0.33 (DD-16) |
| `rp-uml2linkml --compare` | delivered | stage 3, #PR3 | as DEC-8; `write` and `--compare` share `schema_text` (D-9); a schema name that is not a plain file name is refused (final review L1-2) |
| form hints on the shapes | delivered | stage 3, #PR3 | terms from the SHACL 1.2 UI Working Draft of 1 December 2026, all `shui:` (DD-18, no `rp:` term needed); the value check is its own hard rule `form_hints` (DD-19), which also refuses a group name that is not a URL segment; the editor and viewer names are the generator model's enums `FormEditor` and `FormViewer` (the model guard refused a hand-written table, fix pass E); the toolkit's own shapes gain only `shui:readOnly` (DD-20) |
| Mermaid state diagram per workflow | delivered | stage 2, #847 | none |
| Docs | delivered | #839, #847, #PR3 | the pages are `howto/generate.adoc` and `howto/access.adoc`, not `user-manual/…`; `architecture/generation.adoc` also changed (stage 3: the `FORM_HINTS` rule); the new page is `reference/form-hints.adoc` |
| DEC-5: a deployment passes its own `AccessPolicy` | holds | B5 #845, #847 | `AccessPolicy` landed with B5's #845 during the stage; `howto/access.adoc` names it |
| No-gos | held | #839, #847, #PR3 | no library code changed in stages 2 and 3 but generated files; output changes only for schemas with the annotations (the toy and the fixture, by 2.5) and the shapes' new hint triples (stage 3) |
| Final review and the open findings | delivered | stage 3, #PR3 | the full review ran once over the whole change (DD-9); its findings worth doing and the open stage-1 and stage-2 ones were fixed in one pass (design.md "Final review"); four stay under the floor, with their reason |

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-package-boundaries`: the generator imports the library only across its interface.
- `rp-generation`: roles and workflows generated from the model; the reference reads the model;
  form hints on the shapes; the manifest records the reading interface.
- `rp-uml-import`: roles and workflows convert into the schema's annotations; the drift check.

## Impact

- Code: `rdf_persistence_generation/{library_interface.py, schema_reading.py,
  model_behaviour.py, behaviour_files.py, behaviour_documents.py, documented_behaviour.py,
  manifest.py, steps.py, pipeline.py, config.py, lock.py, form_terms.py, checks/hard.py,
  checks/form_hints.py, extensions/asciidoc.py, extensions/mermaid.py, extensions/shacl.py,
  extensions/shacl_constraints.py, extensions/form_hints.py, uml/adapters/write.py, uml/adapters/staged_behaviour.py, uml/adapters/qea/database.py,
  uml/services/convert.py, uml/services/roles.py, uml/services/workflows/entries.py,
  uml/entrypoints/cli.py, model/rp_generation.yaml}` and every generator
  module importing a moved name; `rdf_persistence/schema/services/{schema_structure.py,
  served_structure.py}`, `rdf_persistence/persistence/services/listing.py`,
  `rdf_persistence/__init__.py`, and every library module importing a moved name.
- Tests: `tests/generator/unit/` (new boundary, policy step, state diagram, form hint and
  `--compare` tests; the docs tests of `test_ext_asciidoc.py` read annotations), the fixtures
  `tests/fixtures/library/{library.yaml, library.roles.yaml, review.workflow.yaml}`, the example
  `examples/toy-library/models/`; import paths only elsewhere.
- **Every consumer, once:** the five new manifest inputs make each consumer's targets stale on its
  first `rp-generate --check` after upgrading; one `rp-generate` run clears it (RISK-11).
- **MWBv2 (consumer), medium:** if it authors in EA, its next conversion writes annotations and no
  roles or workflow file; `rp-generate` then writes them into its Python folder and its
  `install_service` paths change once. If it authors in LinkML, its files keep working for one
  minor release with a warning. A deep import of a moved `schema_structure` name breaks (unverified
  which it uses, the review's Q-25). Its own change names `generator-boundary`.
- **Backlog position:** sixth in order, after B1, B2, B15, B3, B4, B5; beside B6. Needs on
  `develop` before stage 1: B2 delivered (option B in `AGENTS.md`); before stage 2: B5's stage 1
  delivered (`PolicyDocument`, `load_policy`). Consumed by B7, B11, B12 and B17.
