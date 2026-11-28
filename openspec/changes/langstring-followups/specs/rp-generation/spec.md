<!-- Capability: rp-generation. Change: langstring-followups (PD-2: langstring-support D-1 and the
     derived decimal types, tested and stated). -->

## MODIFIED Requirements

### Requirement: A decimal number has one form in JSON and TypeScript

A slot ranged `decimal` or `float` SHALL be read as a JSON string holding its lexical form, and its
TypeScript and OpenAPI types SHALL say string; a slot ranged `double` SHALL be read as a JSON number
under its own JSON name, and its TypeScript and OpenAPI types SHALL say number. A write SHALL keep
each slot's datatype whether the client sends a number or a string. A slot ranged over a type
derived from `decimal` or `float` SHALL be typed as they are, and an OpenAPI property rewritten to
string SHALL keep its description (and its title, where the generated schema gives one).

#### Scenario: reading the three ranges
- **GIVEN** a stored aggregate with `dec` `"1.5"^^xsd:decimal`, `flt` `"1.5"^^xsd:float` and `dbl`
  `"1.5"^^xsd:double`
- **WHEN** it is read as plain JSON and as JSON-LD
- **THEN** both show `"dec": "1.5"`, `"flt": "1.5"` and `"dbl": 1.5`, and the generated TypeScript
  says `dec: string`, `flt: string`, `dbl: number`

#### Scenario: a number or a string written to a double slot
- **GIVEN** a plain-JSON write with `"dbl"` set to `3`, `3.0` or `"3"`, or a JSON-LD write with
  `"dbl"` set to `3` or `"3"`
- **WHEN** it is stored
- **THEN** the store holds `dbl` as an `xsd:double`, and the SHACL datatype check passes

#### Scenario: a boolean written to a double slot
- **GIVEN** a plain-JSON or JSON-LD write with `"dbl": true`
- **WHEN** it is written
- **THEN** it is refused as an invalid body naming `dbl`

#### Scenario: a type derived from decimal, and the property's text
- **GIVEN** a slot ranged over a type whose `typeof` is `decimal`, with a description
- **WHEN** the model is generated
- **THEN** its TypeScript type is `string`, and its OpenAPI property is `{"type": "string"}` with the
  slot's description
