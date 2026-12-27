## ADDED Requirements

### Requirement: A listing bounds its contains texts

A listing over HTTP SHALL take at most `limits.max_contains` contains texts (50 by default), counted
over all its slots with repeats included, and SHALL answer more with `400 bad-query`. The MCP tool
`list_aggregates` SHALL refuse the same with that problem.

#### Scenario: too many texts
- **WHEN** books are listed with 25 `label~=` texts and 26 `isbn~=` texts
- **THEN** the answer is 400 `bad-query`, and 25 of each are answered 200
