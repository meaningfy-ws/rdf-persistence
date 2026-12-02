## ADDED Requirements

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
