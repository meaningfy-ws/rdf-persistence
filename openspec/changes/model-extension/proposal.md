<!-- Parents: backlog EPIC B12 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 10, approved by the owner 2026-12-04), the target model
     of analysis/p5-target.md (F-P5-007, F-P5-010, F-P5-012) and the W3C landscape of
     analysis/p4-landscape.md (F-P4-007 to -010, -014, -021), F-P1A-015 (CURIE half); capabilities
     rp-discussion, rp-metamodel, rp-aggregate-store, rp-generation, rp-uml-import, rp-service-api.
     Seeds: inputs/seed.md, inputs/recheck.md. -->

# EPIC: Model extension and W3C vocabularies

> **Status 2026-12-18 (portfolio review):** stage 1 is delivered (#972). Stage 2 (the history) may
> start now. Stage 3 starts after `split-the-themes` stage 3, whose own wait is met: the refactors
> #914 and #920 to #924 are closed (#1060).

**Golden-thread parents:** backlog EPIC **B12** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 10), answering F-P5-010, F-P5-007 (with F-P4-008), F-P5-012 (with F-P4-009), F-P4-007 and the
CURIE half of F-P1A-015, and recording F-P4-010, F-P4-014, F-P4-021; the open questions Q-23 and
Q-24 of that synthesis; capabilities `rp-discussion`, `rp-metamodel`, `rp-aggregate-store`,
`rp-generation`, `rp-uml-import`, `rp-service-api`.

**Need served (D-12):** a consumer that annotates a part of a document, reads who changed an
aggregate and when, and adds its own fields to a comment without a toolkit change. The first
consumer's target model draws these links (`p5-target.md` § The model's read-back); its own change
names `model-extension` when it adopts them. Nothing here names it in code.

**The answers:** the developer answered Q-23, Q-24 and Q-B12-1 to Q-B12-3 on 2026-12-05, each
with the recommended option ([inputs/qa.md](inputs/qa.md)); each decision below cites its question
([inputs/recheck.md](inputs/recheck.md) holds the evidence).

## Appetite

**MEDIUM**, at its top. One new capability (a declared extension of a toolkit class) and three
additive W3C forms on capabilities that exist (the comment's anchor, the files' mappings, the
history read), each with its tests and docs; the mapper and the converter touched lightly. No data
migration. Three stages, one PR each; the developer chose to build stage 3 now (Q-23 (a)).

## Why

The target model draws 51 associations; 15 start at a toolkit class and a consumer model cannot add
one of them (F-P5-010). The re-check shows 12 of the 15 are toolkit slots already, two more are
covered by B10 and B5, and one is missing everywhere: the anchor of a comment inside its target
(F-P5-007). What stays true is the general case: a consumer that wants its own field on a toolkit
class it does not write (a comment's severity) has no way to add it, and the EA converter drops such
a drawn link without a word (`link_slots.py:118-121` at `9e2de5aa6`; `:119-122` on 2026-12-09). Beside that, three things a W3C client would
read are missing or hidden: no Web Annotation selector, no read of an aggregate's PROV-O history
(F-P5-012), no statement of which W3C terms the file metadata stands for (F-P4-007); and a compact
IRI written through Python is stored as the IRI `<ex:a>` (F-P1A-015). B10 and B6 have just given the
model its behaviour annotations and the comment and file routes; this is the moment to finish the
vocabulary on top of them.

## Solution outline

1. **The anchor** (stage 1, DEC-1 to DEC-3). A comment may carry one `rp:anchor`: a Web Annotation
   `oa:SpecificResource` with its `oa:hasSource` (the target or one of its parts) and, optionally,
   the property whose text it selects and one selector, `oa:TextQuoteSelector` or
   `oa:TextPositionSelector`. The
   comment's `oa:hasTarget` stays the aggregate, so every thread and reference read works unchanged.
   B6's comment route takes and returns it.
2. **The files' W3C terms** (stage 1, DEC-4). The `StoredFile` mixin and its slots state their DCAT,
   LDP, SPDX and PROV equivalents as LinkML mappings; stored predicates do not change; the generated
   reference renders the mappings of every class and slot.
3. **Compact IRIs expanded on write** (stage 1, DEC-5). A `prefix:local` value in a slot that holds
   IRIs is expanded by the same rule the HTTP listing uses, the generated context's term map.
4. **The history** (stage 2, DEC-6). `Collaboration.history(iri)` and `GET {member}/history` list
   the PROV-O activities that generated or invalidated a version of one aggregate, oldest first,
   under the aggregate's read rule.
5. **A declared extension of a toolkit class** (stage 3, DEC-7 to DEC-10). A toolkit class marked
   `rp_extensible` (this EPIC marks `Comment`) may be extended by one consumer class that is its
   subclass, keeps its class IRI and adds optional slots. The generator checks it and gives it the
   toolkit class's shape; the toolkit builds and reads the extension wherever it would the class;
   the converter reports a drawn link it does not generate.

## Key decisions

- **DEC-1** (Q-B12-1 (a), the developer) The anchor is a new optional slot `anchor`
  (`rp:anchor`) on `Comment`, ranging over a new owned part `Anchor` (`oa:SpecificResource`) with
  `has_source` (`oa:hasSource`, required), `anchored_property` (`rp:anchoredProperty`, optional) and
  `has_selector` (`oa:hasSelector`, optional; a selector needs the anchored property, whose text it
  selects). An anchor with a source alone points at a part. `has_target` stays the aggregate's IRI. Reason:
  additive (an optional slot asks for no version, `rp-schema-migrations` "an added optional slot"),
  W3C-correct where Web Annotation puts a selector (on a specific resource, not on the annotation),
  and the thread query on `oa:hasTarget` is untouched. Rejected: (b) `has_target` becomes a specific
  resource (every stored comment migrates, every thread and reference query changes); (c) the
  selector straight on the annotation (not the Web Annotation model).
- **DEC-2** Two selectors, as an owned hierarchy under the abstract `Selector` (`oa:Selector`):
  `TextQuoteSelector` (`exact_text` required, `prefix_text`, `suffix_text`) and
  `TextPositionSelector` (`start_position`, `end_position`, both required, non-negative). Reason: the
  pair Web Annotation recommends for text that may change; the hierarchy reads and writes as
  `class-hierarchy-parts` DEC-1 and DEC-3 decide. Rejected: `oa:FragmentSelector`, XPath, CSS, range
  and SVG selectors (no need named; a todo).
- **DEC-3** The toolkit checks of an anchor only what it can decide from stored data: the source is
  the target or a subject of the target's graph; the anchored property, when given, is stated about
  the source there with a text value; a selector comes with an anchored property; a position
  selector has start not after end; a quote is not blank; a reply
  carries no anchor (it is anchored by the comment it answers). It never matches the quote against
  today's text (a quote is meant to outlive an edit). Rejected: matching the quote (refuses a
  comment on text that changed in between).
- **DEC-4** (Q-B12-2 (a), the developer) Files keep their predicates; the model states
  their W3C equivalents: `StoredFile` `close_mappings` `ldp:NonRDFSource`, `dcat:Distribution`;
  `byte_size` `exact_mappings` `dcat:byteSize`; `media_type` `close_mappings` `dcat:mediaType`
  (DCAT asks for an IANA IRI, the toolkit stores the media type text); `sha256` `close_mappings`
  `spdx:checksumValue`; `uploaded_by` `close_mappings` `prov:wasAttributedTo`; `file_name` none
  (no W3C term). The asciidoc reference renders `exact_mappings`, `close_mappings`,
  `broad_mappings`, `narrow_mappings` and `related_mappings` of every class and slot. Reason: no
  migration, no change of a value's form; the LDP shape (bytes outside the store, an RDF
  description under the same policy) already holds with B6. Rejected: (b) move to DCAT terms with a
  metamodel migration 3 → 4 (`dcat:mediaType` turns the text into an IRI, a breaking read for every
  client); (c) record F-P4-007 as covered and do nothing (the equivalence stays unwritten).
- **DEC-5** (Q-B12-3 (a), the developer) `Mapper` takes an optional `expand_iri` callable;
  when given, a unit of work, at the start of its commit, passes through it each value of a slot
  that holds an IRI and is no enum (`holds_iri_value`, the listing's rule; never an `id`), before
  any guard or validator reads it. The service kit passes `Documents.expand_iri` (the term
  map of the generated context, `listing-curie-filter` DEC-2), so a value reads as a body value
  does. A value no declared prefix expands is stored as given. Data stored before stays as it is.
  Reason: one rule for every write; reverses no decision (`listing-curie-filter` DEC-4 kept
  `Session.find` and membership rules out, not writes). Rejected: (b) refuse a value under a
  declared prefix (breaks writers that rely on it); (c) leave it and document (the finding stays);
  a second CURIE parser from the schema's prefixes (two rules, against DEC-2 of that change).
- **DEC-6** The history is the activities of the tenant's provenance graph with a generation or an
  invalidation of the aggregate, each read as the most specific activity class of its stored types
  that the schema knows (`specificity.most_specific`), narrowed to that aggregate's generations and
  invalidations (as `aggregate_activities._about` does), oldest first, ties by IRI, paged. It is
  served only while the aggregate exists, under its `READ` rule. A post of a comment is not in it
  (it generates the comment, not the aggregate). Reason: the route reads what is stored, in PROV-O,
  with no new record. Rejected: a history of a removed aggregate (B9's gated SPARQL);
  `prov:wasRevisionOf` statements (a todo).
- **DEC-7** (Q-23 (a), the developer) A consumer extends a toolkit class by a **declared
  extension**: one class with `is_a: <ToolkitClass>`, the toolkit class's `class_uri`, the
  annotation `rp_extends: <ToolkitClass>` and its own optional slots. Reason: the toolkit stays
  generic; the consumer's class is already generated as a subclass (`pydantic_split.py:5-6`); one
  class in the consumer's model, read by LinkML's own `SchemaView`. Rejected: (b) move every such
  link into the toolkit (each consumer field becomes a toolkit change); (c) defer the mechanism
  until a consumer names a link (the developer chose (a) over (c) knowing that no target link needs
  the mechanism today, the re-check finding none left once the anchor lands); LinkML `apply_to` (`SchemaView` ignores it; every reader would need
  to inject slots); a separate mixin plus a generated combined class (two classes for one fact).
- **DEC-8** IRIs: the extension shares its toolkit class's IRI, so a stored comment stays an
  `oa:Annotation` and comments stored before the extension read as the extension with its slots
  empty: no migration. Its slots take their own `slot_uri`; one equal to a slot IRI of the toolkit
  class is refused. Rejected: the extension's own class IRI (the mapper writes one type,
  `mapper.py:251` at `9e2de5aa6`, `:287` on 2026-12-09, so stored comments would stop being Web
  Annotations).
- **DEC-9** Only a toolkit class annotated `rp_extensible: true` may be extended; this EPIC marks
  `Comment` alone. Reason: activities already extend through the command (`activity_record` keeps a
  consumer's subclass, `aggregate_activities.py:62-66` at `9e2de5aa6`, `:63-68` on 2026-12-09); `Workflow`, `Policy`, `Grant` and
  `RoleDefinition` are configuration in B10's annotations and B5's policy file, where an extra slot
  has no reader; `Principal` comes from the token. Rejected: every toolkit class (a promise the
  toolkit cannot keep for configuration classes).
- **DEC-10** The converter reports a drawn association end it does not generate, held by a toolkit
  class, as the new warning kind `toolkit-link-not-generated` (not failing), naming the class, the
  role and the toolkit slot it matched or "none"; it writes no extension class. Reason: today's
  drop is silent; an EA-drawn extension is a todo. Rejected: a failing kind (every target model
  that draws a toolkit link the toolkit has would fail `--check`).
- **DEC-11** (Q-24 (a), the developer) The tenant stays a first-class concept as modelled
  (a root aggregate with its own database, bucket and creation rule); this EPIC changes nothing in
  it. F-P4-010 (settled by P5 and B10), F-P4-014 (B10 DEC-9's accepted risk; this EPIC uses SHACL
  1.0 only) and F-P4-021 (information) are recorded with no work.
- **DEC-12** What B10 already covers, used here, not redone: the states of a workflow (the third
  missing link) are in `rp_workflows` (`generator-boundary` DEC-4); rules, assignees and targets are
  in `rp_policy` (DEC-5); `extension_of`, a name the library and the generator both read, joins
  B10's reading interface (DEC-1, `library_interface.READING`). Relation constraints
  (`odrl:constraint`) are B5's (F-P5-011).

## Rabbit-holes

- **A general selector set.** Only the two text selectors; fragment, XPath, CSS and SVG wait for a
  need.
- **Matching a quote to today's text.** A quote outlives edits by design; checking it refuses good
  comments.
- **Extending every toolkit class.** Only `Comment` is open; each further class is its own decision
  with its reader named.
- **Generating the extension from EA.** The converter reports; it writes no extension (todo).
- **Turning the file metadata into DCAT data.** A migration and a value change; DEC-4 keeps the
  mapping on paper.
- **A tenant-wide audit.** The history is per aggregate; the cross-aggregate audit is B9's SPARQL.

## No-gos

- No data migration and no metamodel version raise: every model change is an added optional slot,
  an added class, an annotation or a mapping.
- No change to a stored predicate or class IRI of the toolkit.
- No change to how an aggregate's `id` is minted or checked; `Session.find` and membership rules do
  not expand compact IRIs (`listing-curie-filter` DEC-4 stands).
- No new route family beyond `GET {member}/history`; the comment and file routes are B6's, widened
  only by the anchor and the extension's fields.
- No LDP server, no JSON-LD framing of the history, no SPARQL (B9), no search (B13).
- No consumer terms in package code, tests or architecture pages.
- No edit of another change's folder; what B6 and B10 must know is in the report and the design.

---

## What Changes

- `rdf_persistence/model/rp_discussion.yaml`: `Comment.anchor`; new classes `Anchor`, `Selector`
  (abstract), `TextQuoteSelector`, `TextPositionSelector` and their slots; `Comment` annotated
  `rp_extensible: true`.
- `rdf_persistence/model/rp_files.yaml`: mappings on `StoredFile` and its slots; prefixes `ldp`,
  `dcat`, `spdx`, `prov`.
- `rdf_persistence/model/rp_core.yaml`: `RpAnnotation` gains `rp_extensible`, `rp_extends`.
- `rdf_persistence/collaboration/services/discussion.py`: anchor checks and store; extension built
  and decoded; `comment(..., anchor=, fields=)`.
- `rdf_persistence/collaboration/services/collaboration.py`: `Collaboration.comment(...,
  anchor=, fields=)` and new `Collaboration.history`; its body and the files it touches
  (`aggregate_activities.py`, `history_routes.py`) per design D-6.
- `rdf_persistence/persistence/services/session.py`: `Session.history(iri)`, a delegate to
  `outbox.py`'s `Outbox.history` and its new SPARQL template (design D-6).
- `rdf_persistence/persistence/services/mapper.py`: `Mapper(..., expand_iri=)`;
  `api/entrypoints/kit.py` (or B6's `kit_wiring.py`) passes it.
- `rdf_persistence/schema/services/schema_structure.py` (after `split-the-themes` stage 3, its
  part `schema_families.py`; design D-19): `extension_of`; `specificity.py`: a declared extension
  is the leaf over its toolkit class.
- `rdf_persistence/api/`: B6's comment body and answer carry `anchor` and `fields`; new
  `GET {member}/history` with a generated `HistoryPage` body, in a new `history_routes.py`.
- `rdf_persistence_generation/`: new `checks/extension.py`; `extensions/shacl.py` (the extension's
  shape replaces its toolkit class's); `extensions/asciidoc.py` (mappings rendered);
  `uml/services/links/link_slots.py` and `model/rp_generation.yaml` (`ReportKind`
  `toolkit-link-not-generated`).
- Docs (there is no `user-manual/` folder): `howto/discussion.adoc` and
  `howto/serve-collaboration-routes.adoc` (anchors, history), `reference/http-api.adoc`, a new how-to
  `howto/extend-a-toolkit-class.adoc`, `howto/uml-to-linkml.adoc` (the new report kind), the
  reference pages (mappings), `questions.adoc`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-discussion`: anchored comments; a declared extension of the comment.
- `rp-metamodel`: the anchor classes; the extension tags; the files' W3C mappings.
- `rp-aggregate-store`: compact IRIs expanded on write.
- `rp-generation`: the extension check and shape; mappings in the reference.
- `rp-uml-import`: a drawn link of a toolkit class is reported.
- `rp-service-api`: the history route.

## Impact

- Code: the files above and their tests (`tests/unit/collaboration/test_collaboration_discussion*.py`,
  `tests/unit/persistence/test_mapper_values.py`, `tests/unit/persistence/test_session_activity_adversarial.py`,
  `tests/generator/unit/test_ext_shacl.py`, `test_ext_asciidoc.py`, `test_uml_toolkit.py`, a new
  `tests/generator/unit/test_check_extension.py`), the toy schema (`tests/fixtures/library/`).
- **Every consumer:** the toolkit's generated models change (new classes and an optional slot), so
  a consumer's `rp-generate --check` is stale once after upgrading; one `rp-generate` run clears it.
  A Python writer that relied on `ex:a` being stored as `<ex:a>` now stores the full IRI (RISK-2).
- **Backlog position:** tenth, after B6 and B10 (both on `develop` before stage 1: B6's comment
  routes and bodies, B10's reading interface), beside B13 and B14. Needs B4 and B5 merged (their
  moves of `session.py` and the access check are re-read in task 0.2). Consumed by B11 (an anchor
  is a form field) and B17 (docs). Stage 1 delivered (#972); stages 2 and 3, deferred on
  2026-12-06, are back on the owner's priority since 2026-12-09, stage 3 after
  `split-the-themes` stage 3 (design D-12, D-19).
