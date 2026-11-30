## ADDED Requirements

### Requirement: The type check's cache stays bounded

The type check of `rp-generate --check` SHALL keep mypy's cache in the user's cache folder, one
folder per git repository (keyed on its common git folder, so every worktree of a repository shares
it), and SHALL use, for a project in no git repository, a cache removed when the check ends.

#### Scenario: a project in no git repository
- **GIVEN** a project folder outside any git repository, such as a temporary folder
- **WHEN** the type check runs on it
- **THEN** no folder is left in the user's cache folder after the check

#### Scenario: two worktrees of one repository
- **GIVEN** a repository and a second worktree of it
- **WHEN** the type check runs on each
- **THEN** both use the same cache folder
