## ADDED Requirements

### Requirement: An aggregate's history is served in PROV-O

The service SHALL answer `GET {member}/history` on every served root class, under the aggregate's
read rule, with the activities that generated or invalidated a version of that aggregate, each as
the most specific activity class the schema knows and holding only that aggregate's generations and
invalidations, oldest first, ties by IRI, paged by `limit` (1 to 200, default 50) and `offset`
(default 0), with the next page's offset whenever the page was filled to `limit` before an
unreadable activity was left out. An activity that generated another resource only, such as the post of a comment, SHALL
NOT be listed. An absent aggregate SHALL be answered 404, a limit or offset out of range, or any other query parameter, 400.

#### Scenario: who changed a book
- **GIVEN** a book that was added, then approved by a transition, then commented on
- **WHEN** a reader asks for its history
- **THEN** the answer lists the addition and the approval, oldest first, each naming who did it,
  and not the comment's post

#### Scenario: a history request refused
- **WHEN** a reader asks for the history of <member> with <query>
- **THEN** the answer is <status>

  | member | query | status |
  |---|---|---|
  | a book that does not exist | no query | 404 |
  | a book | a limit of 501 | 422 |
  | a book | an offset of -1 | 422 |
