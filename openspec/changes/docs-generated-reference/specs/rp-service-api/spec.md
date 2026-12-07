## ADDED Requirements

### Requirement: Each operation of the OpenAPI document states what the caller needs

Every operation of the service's OpenAPI document SHALL have a `description` that starts with one
sentence `Needs: <what>.`, naming what the caller must hold (`nothing`, `a token`, a global role of
the service's tenant creator or restorer roles, or an action on the tenant or on the aggregate),
followed, where the route's code checks more than its gate, by what that code checks. The sentence
SHALL be built from the same value that builds the route's access check, so the two cannot
disagree. An operation served on some roots only SHALL add one sentence `Served on <which roots>.`
Text the description held before SHALL follow these sentences unchanged, but for a clause that
stated the need, which the `Needs:` sentence replaces.
No path, parameter, schema or status SHALL change for this.

#### Scenario: reading one aggregate
- **GIVEN** the toy service is served
- **WHEN** a client reads `/openapi.json`
- **THEN** the operation `GET` on a book's path has a description starting `Needs: read on it.`

#### Scenario: a route on some roots only
- **GIVEN** the toy service is served
- **WHEN** a client reads the `GET` operation of a shelf's `members` path
- **THEN** its description is `Needs: read on it. Served on the classes that mix in ReferenceCollection.`

#### Scenario: the stated need is the checked need
- **GIVEN** every route of the toy service
- **WHEN** each operation's `Needs:` sentence is compared with the action its access check requires
- **THEN** they are the same for every operation

#### Scenario: a listing keeps its filter text
- **GIVEN** the toy service is served
- **WHEN** a client reads the `GET` operation of the books listing
- **THEN** its description starts with the `Needs:` sentence and then holds the filter text it held before
