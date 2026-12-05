## ADDED Requirements

### Requirement: A theme module's concerns live in parts behind its face

A module of `rdf_persistence/` that held several concerns and was split by `split-the-themes`
SHALL keep, at its old path, its face: the public classes and functions other code imports from
it, each public member of a class keeping its name and signature. Each concern it held SHALL live
in a part, a module of at most 300 lines beside the face, and the face itself SHALL hold at most
300 lines. A part SHALL be a class built with what it uses, never with its face, or a module of
functions over one concept; a face SHALL compose its parts, not inherit from them. No part SHALL
import its face but for a type hint under `TYPE_CHECKING`. A name moved to a part SHALL be
imported from the part; the face SHALL NOT re-export it, but a test-control tool's face SHALL keep
every name of its `__all__`. The root names of
`rdf_persistence` SHALL stay the same objects, but for `Tenancy`'s constructor (`rp-tenancy`).

#### Scenario: a face keeps its members
- **GIVEN** the names, kinds and parameters of the public members of a face, recorded before its split
- **WHEN** its face test runs after the split
- **THEN** every recorded member is there with its recorded parameters

#### Scenario: a face does not list a moved name
- **GIVEN** a name moved from a face to a part, and a face module that defines `__all__`
- **WHEN** the face test reads that `__all__`
- **THEN** the moved name is not in it, but in the two test-control tool faces, and the CHANGELOG names the name's new module; for a face with no `__all__`, review and the importer lists hold the rule

#### Scenario: a tool face keeps its public names
- **GIVEN** the `__all__` of the `selection_data` and `changed_tests` tools, recorded before the split
- **WHEN** a consumer imports each recorded name from the tool's module after the split
- **THEN** every import succeeds

#### Scenario: a part imports its face
- **WHEN** a part imports its face's module outside `TYPE_CHECKING`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: the size guard after the split
- **WHEN** the size check runs after the last stage of `split-the-themes`
- **THEN** no module of the tenancy, migrations, iris, schema, core, access, collaboration, messaging or testkit themes, nor of the test-control distribution, is listed with a ceiling
