## ADDED Requirements

### Requirement: A converted schema names the package it is generated into

When the converter's settings file gives `python_package`, `rp-uml2linkml` SHALL write it as the
`python_package` annotation on every module and on the root schema it writes, so that another
`rp-generate` target can import the converted classes from `<python_package>.<module>` instead of
generating them again. The value SHALL be a dotted Python name; any other value SHALL be a usage
error (exit 2) naming the key and the value, with nothing written. When the settings file gives
no `python_package`, the output SHALL be as without this requirement.

#### Scenario: a value target holds a converted class
- **GIVEN** a settings file with `python_package: app.domain.generated`, a UML package `records` holding the class `Notice` (converted to the module `app_records`), and a value target whose module imports `app_records` and has a class `Preview` with a list of `Notice`
- **WHEN** the model is converted and `rp-generate` runs over both targets
- **THEN** every converted schema carries `python_package: app.domain.generated`, the value target's code imports `Notice` from `app.domain.generated.app_records` and defines no `Notice`, and the generated code passes the import check

#### Scenario: no package in the settings file
- **GIVEN** a settings file without `python_package`
- **WHEN** the model is converted
- **THEN** no converted schema carries `python_package`, and the output is the same as before

#### Scenario: a package that is not a dotted name
- **GIVEN** a settings file with `python_package: app/domain`
- **WHEN** `rp-uml2linkml` runs
- **THEN** it exits with 2, naming `python_package` and `app/domain`, and writes nothing
