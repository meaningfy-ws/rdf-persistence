## ADDED Requirements

### Requirement: A test can plant a change between a read and a write

`FakeStore.after_read(iri, callback, nth=1)` SHALL await the async `callback` once, after the
`nth` successful read of the aggregate `iri` counted from the registration and before that read
returns, where a read of `iri` is the query `Session.get_graph(iri)` sends. The hook SHALL be
disarmed before its callback runs, and the store calls a callback makes SHALL neither count
towards nor fire any hook. A read that fails SHALL neither count nor fire.

#### Scenario: a change planted after a read
- **GIVEN** an aggregate at version `v1` over `FakeStore`, and `after_read` armed on it with a callback that moves it through the kit
- **WHEN** a service reads the aggregate and then moves it at the version it read
- **THEN** the read returns `v1`, the move raises `Conflict`, and this holds on every run

#### Scenario: the nth read
- **GIVEN** `after_read(iri, callback, nth=2)`
- **WHEN** the aggregate `iri` is read three times
- **THEN** the callback runs once, after the second read and before it returns

#### Scenario: a callback does not trigger itself
- **GIVEN** `after_read(iri, callback)` whose callback reads and writes the aggregate `iri`
- **WHEN** the aggregate is read
- **THEN** the callback runs once, its own reads count for no hook, and they are listed in `sent("query")`

#### Scenario: a failed read fires nothing
- **GIVEN** `after_read(iri, callback)` and a fault armed on the next `query`
- **WHEN** the aggregate is read twice
- **THEN** the first read raises the fault and the callback runs after the second read only

#### Scenario: a mistaken hook
- **GIVEN** `nth` below 1 or an empty `iri`
- **WHEN** `after_read` is called
- **THEN** it raises `ValueError` and nothing is armed
