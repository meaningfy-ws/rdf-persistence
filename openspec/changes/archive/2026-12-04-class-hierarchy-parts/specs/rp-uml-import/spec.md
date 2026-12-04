## ADDED Requirements

### Requirement: One role of a class ranges over one class

The converter (conversion and `--check`) SHALL refuse a class that draws two or more associations
of one role to different classes, whatever their relation, with a problem naming the class, the
role and the target classes, and suggesting one association to an abstract parent of them. The
model SHALL then not be converted, and `--check` SHALL fail. A model that draws one association
to an abstract parent SHALL convert as before.

#### Scenario: one role drawn to two classes
- **GIVEN** a class that draws the role `format` once to `PrintFormat` and once to `DigitalFormat`
- **WHEN** the model is checked with `--check`
- **THEN** the check fails with a problem naming the class, `format`, `PrintFormat` and
  `DigitalFormat`, suggesting an abstract parent

#### Scenario: one association to an abstract parent
- **GIVEN** the same model drawn with one association `format` to an abstract `Format`, the
  parent of both
- **WHEN** the model is converted
- **THEN** it converts, the slot ranges over `Format`, and no class narrows it
