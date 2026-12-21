## ADDED Requirements

### Requirement: A declared extension of a toolkit class is checked

`rp-generate` SHALL fail, naming the class and the rule, when a class with `rp_extends` names a
class outside the toolkit's metamodel, names a toolkit class without `rp_extensible: true`, does not
have it as its `is_a`, has another class IRI, has a required own slot, a `slot_usage` on an
inherited slot, mixins, a path or is abstract, has an own slot whose IRI is one of the toolkit
class's slot IRIs, or shares its toolkit class with another extension; and when a class that is an
`is_a` of an extensible toolkit class with its IRI carries no `rp_extends`.

#### Scenario: a valid extension
- **GIVEN** a schema whose class extends `Comment` with the IRI `oa:Annotation` and an optional slot
- **WHEN** the developer generates
- **THEN** generation succeeds and the class is generated in the schema's package as a subclass of
  the toolkit's `Comment`

#### Scenario: an extension the generator refuses
- **GIVEN** a schema whose extension of `Comment` <breaks>
- **WHEN** the developer generates
- **THEN** generation fails, naming the class and rule <rule>

  | breaks | rule |
  |---|---|
  | has its own class IRI | E4 |
  | has a required slot | E5 |
  | reuses the IRI `oa:bodyValue` | E6 |
  | is the second extension of `Comment` | E7 |

### Requirement: An extension's shape stands in for its toolkit class's

In a schema with a declared extension, the generated shapes SHALL hold one closed node shape for the
shared class IRI, the extension's, with the inherited and own properties; a schema without an
extension SHALL produce the same shapes as before.

#### Scenario: one shape for the annotation
- **GIVEN** a schema extending `Comment` with a severity
- **WHEN** the shapes are generated
- **THEN** exactly one node shape targets `oa:Annotation`, and a comment with a severity conforms

### Requirement: The reference lists the W3C mappings

The generated reference SHALL list, for each class and slot that has any, its `exact_mappings`,
`close_mappings`, `broad_mappings`, `narrow_mappings` and `related_mappings`, in that order, and
SHALL add nothing for one that has none.

#### Scenario: the stored file
- **WHEN** the reference page of `StoredFile` is generated
- **THEN** it lists `close: ldp:NonRDFSource` and `close: dcat:Distribution`
