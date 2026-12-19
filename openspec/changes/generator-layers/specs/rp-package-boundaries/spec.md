## ADDED Requirements

### Requirement: A split of the generator leaves its generated files unchanged

A change that only splits modules of `rdf_persistence_generation/` SHALL leave every file
the generator writes byte for byte as it was. Only the `inputs` entries of the `rp-manifest.json`
files MAY change, since every module of the generator is an input.

#### Scenario: a split is regenerated
- **GIVEN** a stage of `generator-layers` merged into a worktree, and `make generate` run there
- **WHEN** `git diff` is read
- **THEN** it shows no change to any file but the `rp-manifest.json` files, and in them only the
  `inputs` entries

#### Scenario: the size guard after the last stage
- **WHEN** the size check runs after the last stage of `generator-layers`
- **THEN** no module of `rdf_persistence_generation/` is listed with a ceiling
