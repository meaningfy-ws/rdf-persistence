## ADDED Requirements

### Requirement: The store suite holds the scoped read

The store conformance suite SHALL hold each store to `query_within`'s promises: no graph named is
a `ValueError`, only the named graphs are read, and an answer past `max_bytes` is `QueryRefused`.

#### Scenario: a graph that is not named
- **WHEN** a case reads with `query_within` naming one of two graphs
- **THEN** no triple of the other graph is answered

#### Scenario: no graph named
- **WHEN** `query_within` is called with no graph
- **THEN** it raises `ValueError` and reads nothing

#### Scenario: an answer past the limit
- **WHEN** the answer is larger than `max_bytes`
- **THEN** it raises `QueryRefused`

### Requirement: The file-store suite holds the streamed forms

The file-store conformance suite SHALL hold each store to `write_from` and `read_into`: the bytes
written come back, and reading a missing blob is `NotFound`.

#### Scenario: a streamed blob
- **WHEN** a case writes a blob with `write_from` and reads it with `read_into`
- **THEN** the sink holds the same bytes
