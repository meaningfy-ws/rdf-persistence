## ADDED Requirements

### Requirement: A TypeScript target may hold the React layer

An entry that sets `react-layer = true` SHALL get the folder `rp_react/`, the generic React layer, in
its TypeScript folder, the same on every run, the same for every model, and not exported from
`index.ts`. The key SHALL be refused, before any step runs, on an entry without `typescript-client`.
Without the key nothing a target writes SHALL change. The module name `rp_react` SHALL be reserved.

#### Scenario: the toy asks for the layer
- **GIVEN** the toy's domain entry with `typescript-client = true` and `react-layer = true`
- **WHEN** `rp-generate` runs twice
- **THEN** its folder holds the same `rp_react/` both times, beside `rp_client.ts`, and `index.ts`
  does not name it

#### Scenario: the layer without the client
- **GIVEN** an entry with `react-layer = true` and no `typescript-client`
- **WHEN** `rp-generate` runs
- **THEN** it fails before writing anything, naming the entry and `typescript-client`

### Requirement: A reference names its target class in the shapes

The SHACL step SHALL mark each property shape of a slot that refers to another aggregate with a
non-validating hint naming the class of its range, and SHALL NOT add it to an owned part or a
literal slot. It SHALL also give the read-only hint to every internal slot and, on a class that
follows a workflow, to its state and assignee slots. Validation SHALL be unchanged.

#### Scenario: the sequel of a book
- **WHEN** the toy's shapes are generated
- **THEN** the property shape of a book's sequel names the book class as its reference target, and
  the property shapes of its label and its chapters name none

#### Scenario: a class under a workflow
- **WHEN** the toy's shapes are generated
- **THEN** the property shapes of a book's workflow state and assignees carry the read-only hint,
  as do those of every internal slot

#### Scenario: validation is unchanged
- **GIVEN** a book whose sequel is a book stored as another aggregate
- **WHEN** it is written
- **THEN** it validates as it did before the hint
