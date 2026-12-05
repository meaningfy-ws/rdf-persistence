## ADDED Requirements

### Requirement: The behaviour data is published

Beside the JSON-LD context, the service SHALL publish, without a token, the SHACL shapes it validates
with as Turtle at `shapes.ttl`, and its workflows with the served classes that follow each as JSON
at `workflows.json`; both SHALL be described in the OpenAPI document. A service installed with
`publish_behaviour=False` SHALL serve and describe neither.

#### Scenario: the shapes are read
- **WHEN** a caller without a token reads `shapes.ttl` of the toy service
- **THEN** the answer is Turtle with the same triples as the shapes the service validates with

#### Scenario: the workflows are read
- **WHEN** a caller without a token reads `workflows.json` of the toy service
- **THEN** it lists the review workflow with its states and transitions, and names the book as a
  class that follows it

#### Scenario: a deployment that keeps them closed
- **GIVEN** a service installed with `publish_behaviour=False`
- **WHEN** a caller reads `shapes.ttl` or `workflows.json`
- **THEN** the answer is 404, and the OpenAPI document lists neither

#### Scenario: a service without workflows
- **GIVEN** a service whose schema has no workflow
- **WHEN** a caller reads `workflows.json`
- **THEN** both lists are empty
