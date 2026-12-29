## ADDED Requirements

### Requirement: A page with names says who asks and whether the names were read

`AssignablePage` and `ThreadPage` SHALL carry `caller`, the principal of who asks, on every page, and
`names_read`. `names_read` SHALL be `false` when no identity is wired or the provider is unavailable,
and `true` otherwise, also when no principal on the page can be named; the answer SHALL be `200` in
each case.

#### Scenario: the caller is not on the page
- **GIVEN** a caller who may read the tenant and is not among the assignable principals
- **WHEN** it gets `rp-assignable`, and the comments of a book it did not comment on
- **THEN** the `caller` of each page is its principal, and neither page lists it

#### Scenario: the provider is down or not wired
- **GIVEN** an identity port that is unavailable, or a kit built without one
- **WHEN** a reader gets `rp-assignable`, and the comments of a book
- **THEN** each answer is 200 with `names_read` false

#### Scenario: a principal the provider does not name
- **GIVEN** an identity port that answers and does not name the principals of a page
- **WHEN** a reader gets the page
- **THEN** `names_read` is true, and no principal has a `display_name`

#### Scenario: a page with nobody to name
- **GIVEN** an identity port that is wired
- **WHEN** a reader gets a page past the last principal or comment
- **THEN** `names_read` is true, and the port is not called
