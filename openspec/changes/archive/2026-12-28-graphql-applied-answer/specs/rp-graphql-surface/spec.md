## ADDED Requirements

### Requirement: An applied mutation is answered as applied

A mutation that was applied SHALL be answered as applied when its answer cannot be made: with its
identifier and version, and an error that says so and nothing of the cause. This holds once the store
has given back what it holds; until then a failure MAY be answered as an error. A mutation that was
not applied SHALL NOT be answered as applied, also beside one that was.

#### Scenario: an applied mutation whose answer fails
- **GIVEN** a librarian of a library tenant, and a service that fails to make the answer of a book
- **WHEN** the librarian creates a book
- **THEN** the book is stored once, and the answer holds its identifier and version, with an error that says it is applied
