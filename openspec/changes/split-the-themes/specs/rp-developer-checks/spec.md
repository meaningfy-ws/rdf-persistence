## MODIFIED Requirements

### Requirement: A module holds at most 300 lines

Every Python module of `rdf_persistence/`, `rdf_persistence_generation/` and the toolkit's
test-control distribution SHALL hold at most 300 lines, counted as the lines of its text. A module
under a `generated` package SHALL NOT be counted, since it is written by the generator. A module MAY
be exempt only when it holds one concern that cannot be split, with the reason written beside the
exemption. A module over the limit MAY be listed with a ceiling, the number of lines it may not
pass, until it is split; a listed module at or under the limit, or no longer present, SHALL be
dropped from the list. The unit tests SHALL check every rule of this requirement.

#### Scenario: a new module over the limit
- **WHEN** a module of 301 lines that is not listed is added to `rdf_persistence/`
- **THEN** the unit tests fail and name the module and its line count

#### Scenario: a module at the limit
- **WHEN** a module of `rdf_persistence_generation/` holds exactly 300 lines
- **THEN** the size check passes

#### Scenario: a module of the test-control distribution over the limit
- **WHEN** a module of 301 lines that is not listed is added to the test-control distribution's package
- **THEN** the unit tests fail and name the module and its line count

#### Scenario: a listed module grows past its ceiling
- **GIVEN** a module listed with a ceiling of 2188 lines
- **WHEN** it grows to 2189 lines
- **THEN** the unit tests fail and name the module, its lines and its ceiling

#### Scenario: a listed module that was split
- **GIVEN** a module listed with a ceiling
- **WHEN** it shrinks to 300 lines or fewer, or is removed
- **THEN** the unit tests fail and say to drop it from the list

#### Scenario: a generated module
- **WHEN** a module under a `generated` package holds 1,135 lines
- **THEN** the size check passes

#### Scenario: an exempt module
- **GIVEN** the package root's table of public names is exempt, with its reason
- **WHEN** it holds more than 300 lines
- **THEN** the size check passes
