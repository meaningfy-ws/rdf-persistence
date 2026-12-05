## ADDED Requirements

### Requirement: An activity id is minted in one place

The toolkit SHALL mint every activity id, whether for a command, a toolkit-written activity or the
activity a commit records when it serves no command, through one function of the provenance theme,
and SHALL hold the `urn:uuid:` prefix in one constant, below the iris theme, that the iris policy,
the provenance theme and commit markers share. A developer check SHALL fail, naming module and
line, on a UUID drawn in a module of `rdf_persistence/` (generated code and the testkit excluded)
that is not listed with the kind of id it draws: activity ids (the one provenance module),
resource ids (the IRI policy), blank-node skolem ids, commit markers and aggregate versions; and
on a `urn:uuid:` string constant outside the iris domain, docstrings and generated code excluded.

#### Scenario: a second mint site
- **WHEN** a module of the collaboration theme builds an activity with an id from `uuid.uuid4()`
- **THEN** the developer checks fail and name the module and line

#### Scenario: a second prefix literal
- **WHEN** a module outside the iris domain writes the literal `urn:uuid:`
- **THEN** the developer checks fail and name the module and line

#### Scenario: ids are unchanged
- **WHEN** a commit serves a command, and another commit serves none
- **THEN** each recorded activity's IRI has the form it had before this change: the command's `urn:uuid:` id, and the policy's activity template filled with a fresh UUIDv4
