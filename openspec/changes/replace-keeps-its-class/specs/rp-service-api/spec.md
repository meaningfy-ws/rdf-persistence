## ADDED Requirements

### Requirement: A replace keeps the class of the aggregate it replaces

A generic replace, through the single route or as a `PUT` operation of a batch, SHALL store the
aggregate as the class it is stored as, the most specific class of the route's class and its
descendants among its stored types. A body that names no `type` SHALL be read as that class, its
slots included. A body whose `type` names any other class SHALL answer 422 `invalid-body` and
change nothing. A route whose class has no descendant SHALL read the store no more than before.

#### Scenario: a subclass replaced without type stays the subclass
- **GIVEN** a special issue, a kind of magazine with no path of its own, stored under the magazines' path
- **WHEN** a client replaces it through the magazines' path with a body that names no `type`
- **THEN** the answer is 200 and the aggregate is still a special issue

#### Scenario: the subclass's own slot without type
- **GIVEN** the special issue
- **WHEN** a client replaces it through the magazines' path with a body that sets its `theme` and names no `type`
- **THEN** the answer is 200 and the special issue holds the new `theme`

#### Scenario: a type naming another class of the family
- **GIVEN** the special issue
- **WHEN** a client replaces it with a body whose `type` names `Magazine`
- **THEN** the answer is 422 `invalid-body` and the special issue is unchanged

#### Scenario: in a batch
- **GIVEN** the special issue
- **WHEN** a batch holds one `PUT` operation of it through the magazines' path, with a body that names no `type`
- **THEN** the answer is 200 with one result of status 200, and the aggregate is still a special issue
