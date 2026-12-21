# rp-metamodel Specification

## Purpose
The toolkit's own LinkML metamodel that consumer schemas import: its separate modules, the description of roots and owned classes, write tracking stated about the graph, and access modelled with an ODRL subset.

## Requirements

### Requirement: The metamodel ships as separate modules

The toolkit SHALL ship its metamodel as the LinkML modules `rp_core`, `rp_annotations`,
`rp_provenance`, `rp_access`, `rp_tenancy` and `rp_files`, plus `rp.yaml`, which imports them all.
An application SHALL be able to import `rp.yaml` or only the modules it uses.

#### Scenario: an application imports only what it uses
- **WHEN** an application schema imports `rp_core` and `rp_annotations` only
- **THEN** generation succeeds and no access, tenancy or file class appears in its output

### Requirement: Instances of aggregate roots and owned classes are described

Every aggregate root and every owned class SHALL include the `Described` mixin, so its instances
carry an IRI, a label (`skos:prefLabel`) and MAY carry a description (`dcterms:description`). An
owned class MAY opt out of the label with the annotation `rp_unlabelled: true`. Every generated
artefact SHALL treat the description as optional, on roots and on their `is_a` subclasses alike.

#### Scenario: an instance without a label is refused
- **WHEN** a `Book` instance without a label is validated against the generated shapes
- **THEN** validation fails and names the missing `skos:prefLabel`

#### Scenario: an owned value class opts out
- **WHEN** the owned class `Chapter` is annotated `rp_unlabelled: true`
- **THEN** a chapter without a label validates

#### Scenario: a root and its subclass need no description
- **GIVEN** an abstract class mixing in `AggregateRoot` and `Described`, and a served subclass of it by `is_a`
- **WHEN** `rp-generate` runs and both generated classes are built with only an id and a label
- **THEN** both validate, and the JSON Schema of each lists only `id` and `label` as required

### Requirement: Write tracking is stated about the graph

The session SHALL write `dcterms:created`, `dcterms:modified` and `dcterms:creator` of each commit
about the aggregate's graph IRI, never about the root entity. PROV-O derivation slots
(`Provenanced`) SHALL be written by the application only.

#### Scenario: a commit records who and when
- **WHEN** a principal commits a new aggregate
- **THEN** its graph IRI carries `dcterms:created` and `dcterms:creator` with that principal's IRI,
  and the root entity carries neither

### Requirement: Access is modelled with an ODRL subset

`rp_access` SHALL model `Policy` (`odrl:Set`), `Permission`, `Prohibition`, the `Action` enum (meanings `odrl:read`, `odrl:modify`, `odrl:delete`
and `rp:administer`, extensible) and `RoleDefinition`, using `rp_core`'s `Principal` (`prov:Agent`, `odrl:Party`) as assignee. A
grant SHALL be a `Permission` whose target
is a tenant IRI or an aggregate's graph IRI; the system level SHALL come only from global roles in
the token.

#### Scenario: a grant is ODRL
- **WHEN** a grant of the role `librarian` in a library tenant is stored
- **THEN** the store holds an `odrl:Permission` with the principal as assignee, the tenant's IRI as
  target and `rp:role` `librarian`

### Requirement: A root may depend on another root

An aggregate root class, or an abstract class whose concrete subclasses are aggregate roots, MAY
carry the annotation `rp_dependent_on: <slot>`, naming its pointer slot to its whole. Such a class SHALL be a dependent aggregate: an aggregate in every respect (own
graph, version token, `rp_path`, API resource, access) that, while its pointer is set, cannot
exist without its whole and is deleted with it; with an optional pointer left empty, it stands
alone. The annotation SHALL be read from the first class of the `is_a` chain that
carries it; a mixin's annotation SHALL NOT count.

#### Scenario: a dependent result
- **GIVEN** `AuditResult` annotated `rp_dependent_on: of_audit`, `of_audit` ranging over `Audit`
- **WHEN** the schema is generated
- **THEN** `AuditResult` is an aggregate root dependent on `Audit` through `of_audit`

#### Scenario: a subclass is dependent too
- **GIVEN** a subclass of `AuditResult` by `is_a` without the annotation
- **WHEN** the runtime reads the schema
- **THEN** the subclass is dependent on `Audit` through `of_audit`

### Requirement: The metamodel declares the annotation tags the toolkit reads

The metamodel's enum `RpAnnotation` SHALL declare, each with a description, the annotation tags
the library reads from a schema and the tags the UML converter writes into one, `rp_loaded_graph`
among them, so that the generated `RpAnnotation` holds them.

#### Scenario: the loaded-graph tag
- **WHEN** the metamodel's `RpAnnotation` is read
- **THEN** it holds `rp_loaded_graph` with a description, and the generated
  `RpAnnotation.RP_LOADED_GRAPH` is `rp_loaded_graph`

### Requirement: The toolkit's own predicates keep fixed IRIs

The IRIs the toolkit uses that no schema slot declares SHALL each be a fixed IRI in the
metamodel's default namespace, `https://meaningfy.ws/ns/rdf-persistence#`: the relay's marks on an
activity (`pendingSince`, `relayedAt`, `publicationFailed`), which stored activities hold, and the
marker of an absent value in a unique key (`absentKeyValue`), which the key-duplicates report shows.

#### Scenario: a plumbing predicate
- **WHEN** the toolkit's IRI for the relay's pending mark is read
- **THEN** it is `https://meaningfy.ws/ns/rdf-persistence#pendingSince`, in the metamodel's
  default namespace, and likewise `relayedAt`, `publicationFailed` and `absentKeyValue`

### Requirement: A class marks its summary and lookup slots

The metamodel SHALL define the slot annotations `rp_summary` and `rp_lookup`. A slot, or its
`slot_usage` in a class, annotated `rp_summary: true` SHALL be a summary slot of that class; a
subclass SHALL inherit its parent's marks. A class that marks no summary slot SHALL have as summary
slots its identifier slot (shown as `iri`) and its label slots (`slot_uri` `rdfs:label` or
`skos:prefLabel`). The lookup slots of a class SHALL be its label slots and, added to them, the
slots it marks `rp_lookup: true`: a mark adds a slot and never replaces the label slots. Whatever a
class marks, the lookup SHALL also match an aggregate's IRI exactly (capability `rp-catalogue`);
the identifier slot SHALL NOT be a lookup slot. A service built from the schema SHALL take both
sets from it, so that its summaries and its lookup use them. Generation SHALL refuse, naming the
class and the slot, a summary slot that the class's listing does not take (an owned part, an
internal or a bookkeeping slot), and a lookup slot that the class's listing does not take or whose
range is not a string or a language string.

#### Scenario: marked summary slots
- **GIVEN** `Loan` with `lends` and `description` annotated `rp_summary: true` in its `slot_usage`
- **WHEN** a service is built from the schema and a loan's summary is read
- **THEN** it holds `lends` and `description` beside its identity

#### Scenario: the default
- **GIVEN** `Author`, which marks no slot
- **WHEN** a service is built from the schema
- **THEN** an author's summary holds its identity and `label` only, and the lookup matches an
  author on its IRI and its `label` only

#### Scenario: a mark adds a lookup slot to the labels
- **GIVEN** `Pamphlet` with `description` annotated `rp_lookup: true` in its `slot_usage`
- **WHEN** a service is built from the schema
- **THEN** the lookup matches a pamphlet on its `label` and on its `description`

#### Scenario: a language-string lookup slot
- **GIVEN** `Term`, whose label slot `term_labels` is a language string, with the language-string
  slot `definition` annotated `rp_lookup: true`
- **WHEN** a service is built from the schema
- **THEN** the lookup matches a term on its `label` and its `definition`, in every language

#### Scenario: marked in one class only
- **GIVEN** `description` annotated `rp_summary: true` in the `slot_usage` of `Loan` only
- **WHEN** a service is built from the schema
- **THEN** a loan's summary holds `description`, and an author's does not

#### Scenario: a subclass inherits the marks
- **GIVEN** `Magazine` with `description` annotated `rp_summary: true` in its `slot_usage`, and its
  subclass `SpecialIssue` marking none
- **WHEN** a service is built from the schema
- **THEN** a special issue's summary holds `description`

#### Scenario: the identifier marked as a lookup slot
- **GIVEN** a schema in which `id` is annotated `rp_lookup: true` in the `slot_usage` of `Book`
- **WHEN** the schema is generated
- **THEN** generation fails, naming `Book` and `id`

#### Scenario: a nested part marked as a summary slot
- **GIVEN** a schema in which `chapters`, an owned part of `Book`, is annotated `rp_summary: true`
- **WHEN** the schema is generated
- **THEN** generation fails, naming `Book` and `chapters`

#### Scenario: a slot the listing does not take marked as a lookup slot
- **GIVEN** a schema in which `chapters`, an owned part of `Book` that its listing does not take,
  is annotated `rp_lookup: true`
- **WHEN** the schema is generated
- **THEN** generation fails, naming `Book` and the slot

#### Scenario: a date marked as a lookup slot
- **GIVEN** a schema in which `published`, ranged `date`, is annotated `rp_lookup: true`
- **WHEN** the schema is generated
- **THEN** generation fails, naming `Book` and `published`

### Requirement: A class marks its search slots

The metamodel SHALL define the slot annotation `rp_search`. The search slots of a class SHALL be
its lookup slots and, added to them, the slots it marks `rp_search: true`, on the slot or in a
`slot_usage`; a subclass SHALL inherit its parent's marks. Only the root's own slots SHALL be
search slots. A service built from the schema SHALL read the search slots from it at start-up.

#### Scenario: a mark adds a search slot to the lookup slots
- **GIVEN** `Book` with `description` annotated `rp_search: true` in its `slot_usage`
- **WHEN** a service is built from the schema
- **THEN** a book's search slots are its label slots and `description`, and its lookup slots are
  still its label slots only

#### Scenario: no mark
- **GIVEN** `Author`, which marks no slot
- **WHEN** a service is built from the schema
- **THEN** an author's search slots equal its lookup slots

### Requirement: Generation refuses a misplaced search mark

Generation SHALL refuse, naming the class and the slot, an `rp_search` mark on the identifier, on
a slot the class's listing does not take, or on a slot whose range is not a string or a language
string.

#### Scenario: a date marked as a search slot
- **GIVEN** a schema in which `published`, ranged `date`, is annotated `rp_search: true`
- **WHEN** the schema is generated
- **THEN** generation fails, naming `Book` and `published`

### Requirement: The metamodel declares the file-class tags

The metamodel's `RpAnnotation` SHALL declare the class annotations `rp_max_file_bytes` (a positive
integer), `rp_media_type_from_extension` and `rp_load_as_graph` (each `true` or `false`), each with a
description that starts `Class annotation` (DEC-1). The generator SHALL refuse a value outside these
and a tag on a class that neither is nor derives from `StoredFile`, naming the class.

#### Scenario: the tags are declared
- **WHEN** the metamodel's `RpAnnotation` is read
- **THEN** it holds the three tags, each with a description starting `Class annotation`

#### Scenario: a limit that is not a positive integer
- **WHEN** a schema gives a file class `rp_max_file_bytes: 64k`
- **THEN** the generator reports a problem naming the class and the value

#### Scenario: a file tag on a class that keeps no file
- **WHEN** a schema gives a class without `StoredFile` `rp_load_as_graph: true`
- **THEN** the generator reports a problem naming the class

### Requirement: A dependent's reference slot may go with the root it names

The metamodel's `RpAnnotation` SHALL declare `rp_delete_with_referenced`, a slot annotation whose
value is `true` or `false`. It SHALL be allowed only on a single- or multivalued reference slot,
ranging over served aggregate roots, of the class that names `rp_dependent_on`, and not on its
pointer slot (DEC-3); the class's subclasses SHALL inherit the mark, and a subclass whose mark
differs SHALL be refused. `rp-generate` SHALL fail on any other use, naming the class and the slot.
The runtime SHALL read the mark into the class's link of dependence.

#### Scenario: a marked reference
- **GIVEN** `AuditResult` annotated `rp_dependent_on: of_audit` and its slot `checked_by`, ranging
  over the root `Auditor`, marked `rp_delete_with_referenced: true`
- **WHEN** the runtime reads the schema
- **THEN** the link of `AuditResult` lists the predicate of `checked_by` among its marked pointers

#### Scenario: a mark on a class that depends on nothing
- **GIVEN** a slot marked on a class without `rp_dependent_on`
- **WHEN** the schema is generated
- **THEN** generation fails naming the class and the slot

#### Scenario: a mark on a slot that is no reference
- **GIVEN** a marked slot that is owned, inlined, or ranges over a type or a class that is no
  served root
- **WHEN** the schema is generated
- **THEN** generation fails naming the slot and why

#### Scenario: a mark on the pointer slot
- **GIVEN** the pointer slot itself marked
- **WHEN** the schema is generated
- **THEN** generation fails naming the slot

#### Scenario: a subclass marks unlike its base
- **GIVEN** a subclass of the dependent class whose `slot_usage` marks a slot its base does not
- **WHEN** the schema is generated
- **THEN** generation fails naming the subclass, the slot and the base

#### Scenario: a value that is not a boolean
- **GIVEN** `rp_delete_with_referenced: maybe`
- **WHEN** the schema is generated
- **THEN** generation fails naming the annotation and its allowed values

### Requirement: The metamodel holds the Web Annotation anchor

The discussion module SHALL define the classes `Anchor` (`oa:SpecificResource`), the abstract
`Selector` (`oa:Selector`), `TextQuoteSelector` (`oa:TextQuoteSelector`) and `TextPositionSelector`
(`oa:TextPositionSelector`), and the optional owned slot `anchor` (`rp:anchor`) on `Comment`, with
the slot IRIs `oa:hasSource`, `rp:anchoredProperty`, `oa:hasSelector`, `oa:exact`, `oa:prefix`,
`oa:suffix`, `oa:start` and `oa:end`. The metamodel's version SHALL stay unchanged and no migration
SHALL be asked for.

#### Scenario: an anchored comment round-trips
- **WHEN** a comment with an anchor and a quote selector is written to triples and read back
- **THEN** the model read equals the one written, and the triples type the anchor
  `oa:SpecificResource` and the selector `oa:TextQuoteSelector`

### Requirement: A toolkit class says whether a consumer may extend it

The metamodel's `RpAnnotation` SHALL declare `rp_extensible` and `rp_extends`, each with a
description. A toolkit class SHALL be open to a declared extension only when it carries
`rp_extensible: true`; of the metamodel's classes, only `Comment` SHALL carry it.

#### Scenario: the extensible classes
- **WHEN** the metamodel's classes are read
- **THEN** `Comment` alone carries `rp_extensible: true`

### Requirement: The file metadata states its W3C equivalents

The `StoredFile` mixin and its slots SHALL keep their IRIs and SHALL state their W3C equivalents as
LinkML mappings: `StoredFile` close to `ldp:NonRDFSource` and `dcat:Distribution`, `byte_size`
exactly `dcat:byteSize`, `media_type` close to `dcat:mediaType`, `sha256` close to
`spdx:checksumValue`, `uploaded_by` close to `prov:wasAttributedTo`.

#### Scenario: the byte size
- **WHEN** the reference page of the slot `byte_size` is generated
- **THEN** it lists `exact: dcat:byteSize`, and the slot's IRI is still `rp:byteSize`
