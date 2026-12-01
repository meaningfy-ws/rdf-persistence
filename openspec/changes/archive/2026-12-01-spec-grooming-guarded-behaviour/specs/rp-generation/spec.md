## ADDED Requirements

### Requirement: A generation run parses each schema file once and never serves a stale parse

Within one generation run, `rp-generate` SHALL parse a schema file at most once while the file is
unchanged, however many schema views the run builds. A file whose size or modification time changed
during the run SHALL be parsed again, and every run SHALL start with nothing parsed, so an edit
made between two runs is seen by the next run even when it keeps the file's size and modification
time. Each view SHALL hold its own copy of the schemas it reads: a change made to the schemas of one
view SHALL NOT show in another. Outside a generation run, LinkML SHALL load schemas as it does
without the toolkit. Whether a parse was reused SHALL NOT change the output (Requirement: Generated
output is reproducible).

#### Scenario: a second view of an unchanged import
- **GIVEN** a root schema that imports a leaf schema
- **WHEN** a generation run builds two views of the root
- **THEN** the root and the leaf are each parsed once

#### Scenario: an import edited during the run
- **GIVEN** a run that has built a view of the root
- **WHEN** the leaf is rewritten with a longer description and a second view is built
- **THEN** the leaf is parsed again and the second view holds the new description

#### Scenario: an edit between two runs
- **GIVEN** a run that parsed the leaf and has ended
- **WHEN** the leaf is rewritten to the same size and given back its modification time, and the
  next run builds a view
- **THEN** that view holds the new description

#### Scenario: two views of one import
- **GIVEN** two views of the root built in one run
- **WHEN** the leaf's class description is changed through the first view
- **THEN** the second view still holds the description of the file

#### Scenario: outside a run
- **WHEN** a generation run ends
- **THEN** LinkML's own schema loading is back in place, and a view built afterwards loads the root

### Requirement: An annotation the toolkit reads takes only its allowed values

`rp-generate` SHALL refuse, naming the element, the annotation and the value, an annotation the
toolkit reads whose value is not one the annotation allows. A flag annotation, `rp_loaded_graph`
among them, SHALL take `true` or `false` only.

#### Scenario: a loaded-graph flag that is not a boolean
- **GIVEN** a class whose slot `graphs` carries the annotation `rp_loaded_graph: maybe`
- **WHEN** the schema is checked
- **THEN** a problem names `graphs`, `rp_loaded_graph` and `maybe`
- **AND** the same slot with `rp_loaded_graph: true` or `rp_loaded_graph: false` raises no
  annotation problem
