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

## MODIFIED Requirements

### Requirement: A write body is a bounded JSON object that sets no internal slot

A write body, plain JSON or JSON-LD, SHALL be a JSON object: a body that is not valid JSON, or not
an object, SHALL be refused as an invalid body (422), and a body holding more objects and list
values than the limit `max_document_nodes` (default 10000) SHALL be refused as too large (413
`payload-too-large`), before anything is written. A slot annotated `internal` is written by the
toolkit only: the slots a client writes, and so the slots a write transformer may set, SHALL be the
class's slots other than its internal ones, and a body that gives an internal slot a value SHALL be
refused as an invalid body naming the slot, before anything is written. A replace whose body leaves
out a slot the client does not write (the workflow state, the assignees, an activity root's
toolkit-filled slots, an internal slot) SHALL be accepted and SHALL keep that slot's stored value.

#### Scenario: a body that is not a JSON object
- **WHEN** a body `[1, 2]`, or one that is not valid JSON, is read
- **THEN** it is refused as an invalid body; the body `{"label": "x"}` is read as that object

#### Scenario: a body over the bound
- **GIVEN** `max_document_nodes` 3
- **WHEN** a body holding an object whose list holds three objects is read
- **THEN** it is refused as too large, not as an invalid body

#### Scenario: a JSON-LD body that sets an internal slot
- **GIVEN** the scan class, whose `file_key` is internal
- **WHEN** a JSON-LD create body for a scan gives `rp:fileKey` a value
- **THEN** it is refused as an invalid body naming `file_key`

#### Scenario: the slots a client writes
- **WHEN** the slots a client writes are listed for the book class and for the scan class
- **THEN** the book's hold `label`, `written_by` and `chapters`, and the scan's hold `label` and
  not `file_key`

#### Scenario: a replace without the read-only keys keeps their values
- **GIVEN** a book moved to review and assigned, a review (an activity root), and a tenant
- **WHEN** each is replaced with the body read minus its workflow state and assignees, its
  toolkit-filled slots, or its internal slots, and a changed description
- **THEN** the replace is accepted, the description changes, and the left-out slots keep their
  stored values
