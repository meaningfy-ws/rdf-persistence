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

## MODIFIED Requirements

### Requirement: The components follow the LinkML types

The OpenAPI components and the TypeScript that `rp-generate` writes SHALL describe a value the same
way: a slot ranging over `linkml:Any` SHALL hold any JSON value (an unconstrained schema, `unknown`
in TypeScript); a slot fixed to one string SHALL be typed as that string in TypeScript; a
bookkeeping slot SHALL be left out of a component unless the class requires it or the toolkit
writes the class (`rp_writes: toolkit`), whose answer carries its tracking: such a slot SHALL then
be read-only and not required; and the component of an abstract class SHALL not refuse additional
properties, since it is only ever the base of another schema.

#### Scenario: Any is any JSON value
- **GIVEN** a class with a slot whose range is `linkml:Any`
- **WHEN** `rp-generate` writes its components
- **THEN** the `Any` component states no type, and openapi-typescript renders it `unknown`

#### Scenario: a slot fixed to one string is that string
- **GIVEN** a slot whose value is fixed to one string on a class
- **WHEN** `rp-generate` writes the class's TypeScript
- **THEN** the field is typed as that string literal; a slot not fixed stays `string`

#### Scenario: a bookkeeping slot a class requires is documented
- **GIVEN** a class that requires the bookkeeping slot `version`, and a class that does not list it
- **WHEN** `rp-generate` writes their components
- **THEN** the first component declares `version` and the second does not

#### Scenario: a bookkeeping slot of a class the toolkit writes is shown read-only
- **GIVEN** the toolkit-written class `Comment` and the document class `Book`, both tracked
- **WHEN** `rp-generate` writes their components
- **THEN** `Comment` declares `created` and `creator` read-only and not required, and `Book`
  declares neither

#### Scenario: an abstract component is open
- **GIVEN** an abstract class and a concrete class
- **WHEN** `rp-generate` writes their components
- **THEN** the abstract one does not refuse additional properties, and the concrete one does
