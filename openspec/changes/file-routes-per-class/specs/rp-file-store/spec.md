## ADDED Requirements

### Requirement: The file routes are adopted class by class

A service SHALL be able to decline the `files` family for named `StoredFile` classes only
(`declined_file_classes`, DEC-2), keeping the toolkit's file routes on the other classes, and a
`StoredFile` class SHALL be able to set its own byte limit (`rp_max_file_bytes`, DEC-1), which
falls back to `max_file_bytes` when absent.

#### Scenario: one class declined, the others served
- **GIVEN** two `StoredFile` classes and a service that declines the files family for the first
- **WHEN** the service starts
- **THEN** it serves no upload route on the first class and the toolkit's file routes on the second

#### Scenario: a per-class limit
- **GIVEN** a class with `rp_max_file_bytes` below the service's `max_file_bytes`
- **WHEN** a file larger than the class limit is uploaded
- **THEN** the upload is refused unread on its `Content-Length` and nothing is stored

#### Scenario: no annotation keeps today's limit
- **GIVEN** a class without `rp_max_file_bytes`
- **WHEN** a file up to `max_file_bytes` is uploaded
- **THEN** it is stored as before
