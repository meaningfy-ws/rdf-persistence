## ADDED Requirements

### Requirement: A caller takes or drops an aggregate in one request

The `assignees` family SHALL serve `POST {member}/assignees/self` and `DELETE {member}/assignees/self`.
They add or remove the caller in the aggregate's assignee set, need no `If-Match`, write nothing
when the set already holds (or lacks) the caller, and are decided by `Collaboration.assign` as
`PUT {member}/assignees` is. Declining the `assignees` family SHALL decline them too (DEC-1).

#### Scenario: take work without reading the set
- **GIVEN** an assignable aggregate whose set holds another principal
- **WHEN** a caller who may be assigned posts to `assignees/self` without `If-Match`
- **THEN** the set holds both principals and the answer is the `PUT`'s answer

#### Scenario: taking twice writes once
- **GIVEN** the caller is already assigned
- **WHEN** it posts to `assignees/self` again
- **THEN** the answer succeeds and no new version is written

#### Scenario: a caller who may not be assigned
- **GIVEN** a caller whose roles do not allow the assignment
- **WHEN** it posts to `assignees/self`
- **THEN** it is refused as the `PUT` refuses it, and nothing is stored
