## ADDED Requirements

### Requirement: The identifier keeps its JSON-LD term

In a generated JSON-LD context, the term of a slot marked `identifier: true` SHALL map to `@id`,
whatever the order of the slots and of the imports. A slot that is not an identifier and whose
term (its alias, or its name under `field_name: slot`) equals an identifier's term SHALL take its
slot name as its term instead, also in a class-scoped term; its JSON field name and its generated
Python field SHALL stay as they are. When that slot's name is itself the identifier's term,
`rp-generate` SHALL fail with an error naming the slot and the term. A schema with no identifier
slot SHALL keep the alias as the term.

#### Scenario: a field named id beside the identifier
- **GIVEN** a schema whose identifier slot `id` has the term `id`, and a slot `result_id` with
  `alias: id`, declared before or after the identifier
- **WHEN** the context is generated
- **THEN** `id` maps to `@id`, and `result_id` maps to the slot's IRI

#### Scenario: the new term in a class that makes it a list
- **GIVEN** the same schema, where one class makes `result_id` multivalued
- **WHEN** the context is generated
- **THEN** `id` maps to `@id`, and that class's scoped context holds `result_id` as a set

#### Scenario: a class that narrows the field keeps the identifier's term
- **GIVEN** the same schema, where one class narrows `result_id` in its `slot_usage`
- **WHEN** the context is generated
- **THEN** `id` maps to `@id`, `result_id` maps to the slot's IRI, and the narrowed copy adds no
  term of its own

#### Scenario: a field named like the identifier is refused
- **GIVEN** a schema whose identifier slot `iri` has `alias: id`, and a slot named `id` that is not
  an identifier
- **WHEN** the context is generated
- **THEN** generation fails naming the slot `id` and the term `id`

#### Scenario: a model with no identifier keeps its id field
- **GIVEN** a schema with no identifier slot and a slot `sse_id` with `alias: id`
- **WHEN** the context is generated
- **THEN** `id` maps to the IRI of `sse_id`

#### Scenario: the toolkit's API context
- **WHEN** the toolkit's API schema, which imports the core, or a schema that imports the API
  schema, is generated
- **THEN** its context maps `id` to `@id`, `operation_id` to `operationId` and `result_id` to
  `resultId`
