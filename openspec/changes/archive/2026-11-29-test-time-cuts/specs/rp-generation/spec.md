## ADDED Requirements

### Requirement: The freshness check is skipped when nothing it reads changed

The freshness plugin SHALL record, after a clean check, the size and modification time of every
file the check reads, and SHALL skip the check in a later session when every one of them is
unchanged and no file was added to or removed from the inputs. Any difference SHALL run the full
check; a failed check SHALL record nothing. `rp-generate --check` and `make check-freshness`
SHALL always run the full check.

#### Scenario: nothing changed
- **GIVEN** a clean freshness check recorded
- **WHEN** a pytest session starts and no input, manifest or output changed
- **THEN** the check is skipped

#### Scenario: an input changed
- **GIVEN** a clean freshness check recorded
- **WHEN** a schema input is edited, or a template file is added, or a generated output is deleted
- **THEN** the full check runs and a stale target stops the session as before
