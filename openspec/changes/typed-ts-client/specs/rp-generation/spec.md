## ADDED Requirements

### Requirement: A TypeScript target may hold the client runtime

An entry that sets `typescript-client = true` SHALL get `rp_client.ts`, the client runtime, in its
TypeScript folder, written the same on every run and not exported from `index.ts`. The key SHALL be
refused, before any step runs, on an entry without `typescript`, on an entry that does not hold
`rp_service.ts` when several entries write TypeScript, and on more than one entry. Without the key
nothing a target writes SHALL change. The module name `rp_client` SHALL be reserved.

#### Scenario: the toy asks for the runtime
- **GIVEN** the toy's domain entry with `typescript-client = true`
- **WHEN** `rp-generate` runs twice
- **THEN** its folder holds the same `rp_client.ts` both times, beside `rp_service.ts`, and
  `index.ts` does not name it

#### Scenario: the key on the wrong entry
- **GIVEN** two TypeScript entries, the first owning the toolkit's TypeScript
- **WHEN** the second sets `typescript-client = true` and `rp-generate` runs
- **THEN** it fails before writing anything, naming the second entry and `toolkit-typescript`

#### Scenario: no key, no change
- **GIVEN** a consumer that does not set `typescript-client`
- **WHEN** `rp-generate` runs
- **THEN** it writes the same files as before this change

### Requirement: The components follow the LinkML types

The OpenAPI components and the TypeScript that `rp-generate` writes SHALL describe a value the same
way: a slot ranging over `linkml:Any` SHALL hold any JSON value (an unconstrained schema, `unknown`
in TypeScript); a slot fixed to one string SHALL be typed as that string in TypeScript; a
bookkeeping slot SHALL be left out of a component unless the class requires it; and the component of
an abstract class SHALL not refuse additional properties, since it is only ever the base of another
schema.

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

#### Scenario: an abstract component is open
- **GIVEN** an abstract class and a concrete class
- **WHEN** `rp-generate` writes their components
- **THEN** the abstract one does not refuse additional properties, and the concrete one does
