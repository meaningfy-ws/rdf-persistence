## ADDED Requirements

### Requirement: A listing filter reads a compact IRI as a body does

An equality filter of an aggregate listing on a slot that holds IRIs (a `uri` slot, or a
reference to an aggregate, alone or at the end of a path) SHALL read its value with the generated
JSON-LD context, as a JSON body reads a value of that slot: a compact IRI whose prefix the context
declares SHALL match the full IRI it expands to. Any other value SHALL be matched as written. A
value that is not an IRI once read SHALL answer `400 bad-query`, as before. Contains filters,
absent filters, sort keys, enum slots, `Session.find` and membership rules SHALL NOT expand. The
OpenAPI document SHALL say, in the description of each equality filter on an IRI slot, that it
takes a compact IRI with the schema's prefixes.

#### Scenario: the status a read answered
- **GIVEN** a book in the state whose IRI the API answers as `review:draft`
- **WHEN** books are listed with `workflow_status=review:draft`
- **THEN** the book is listed and counted

#### Scenario: the full IRI still matches
- **GIVEN** the same book
- **WHEN** books are listed with `workflow_status` set to the state's full IRI
- **THEN** the book is listed and counted

#### Scenario: at the end of a path
- **GIVEN** a book whose sequel is in the state `review:draft`
- **WHEN** books are listed with `sequel_of.workflow_status=review:draft`
- **THEN** the book is listed

#### Scenario: values matched as written
- **WHEN** books are listed with `workflow_status` set to `foo:bar`, `urn:isbn:0441013597` or `http://example.org/x`
- **THEN** the answer is 200 with no book listed, total 0

#### Scenario: an undeclared prefix round-trips
- **GIVEN** a book written with `sequel_of` set to `foo:bar`, a prefix the schema does not declare
- **WHEN** books are listed with `sequel_of=foo:bar`
- **THEN** that book is listed and counted

#### Scenario: not an IRI
- **WHEN** books are listed with `workflow_status=draft`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a string slot is not expanded
- **GIVEN** a book labelled `review:draft`
- **WHEN** books are listed with `label=review:draft`
- **THEN** that book is listed

#### Scenario: the filter's documentation
- **WHEN** the OpenAPI document is generated
- **THEN** the description of the `workflow_status` filter says it takes a compact IRI
- **AND** the description of the `label` filter does not
