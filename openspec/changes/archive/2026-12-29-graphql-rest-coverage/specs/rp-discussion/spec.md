## ADDED Requirements

### Requirement: A role held as an assignee counts for the comments of the assigned aggregate

A role defined with `relation: assignee` SHALL count among the roles that decide which comments of an
aggregate a caller sees only while the caller is an assignee of that aggregate. The thread, the check
of the comment a reply answers, the referrers and their hidden count SHALL follow this one rule.

#### Scenario: an audience the caller is in only as an assignee
- **GIVEN** a role `reviewer` with `relation: assignee`, comments with audience `reviewer` on books b1 and b2, and a principal granted `reader` and `reviewer` who is an assignee of b1 only
- **WHEN** the principal reads the threads of b1 and b2
- **THEN** the comment on b1 is in its thread, and the comment on b2 is not

#### Scenario: a former assignee
- **GIVEN** the same role and comments, and a principal granted `reader` and `reviewer` who is no longer an assignee of b1
- **WHEN** the principal reads b1's thread
- **THEN** the comment is not in the thread

#### Scenario: a comment for assignees among the referrers
- **GIVEN** the same role, comments and principal, an assignee of b1 only, and both comments reference book b3
- **WHEN** the principal lists the referrers of b3
- **THEN** the comment on b1 is listed, and the comment on b2 is only counted as hidden
