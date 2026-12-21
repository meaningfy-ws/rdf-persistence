## ADDED Requirements

### Requirement: The generic delete takes the marked dependents along

The generic delete of a root SHALL remove the dependents that name it through a slot marked
`rp_delete_with_referenced` (capability `rp-reverse-references`) and answer 204. A caller without
the right to delete one of them SHALL get 403 `forbidden` naming no aggregate; a referrer that does
not go with the root SHALL give 409 `in-use` naming only the referrers the caller may read; a
removal above `max_roots` SHALL answer 413 `payload-too-large`. Each refusal SHALL leave every
aggregate as it was. The OpenAPI document SHALL list the 413 on the delete route of each class a
marked slot ranges over.

#### Scenario: the 413 of a swept delete is documented
- **WHEN** the toy's OpenAPI document is read
- **THEN** the DELETE of `/auditors/{id}` lists the 413 answer

#### Scenario: the route deletes an auditor with its results
- **GIVEN** a result of audit A1 whose marked `checked_by` names auditor X, and nothing else
  referring to X
- **WHEN** a caller with delete on X and on the result deletes X through the generic router
- **THEN** the answer is 204, X and the result are gone, and A1 remains

#### Scenario: the route refuses without the right on a result
- **GIVEN** the same result, and a caller holding delete on X only
- **WHEN** it deletes X through the generic router
- **THEN** the answer is 403 with the problem type ending `problems/forbidden`, and X and the
  result remain

#### Scenario: the route refuses for an unmarked referrer
- **GIVEN** the same result, and audit A2 whose `led_by` names X
- **WHEN** a caller deletes X through the generic router
- **THEN** the answer is 409 `in-use` naming A2 only, and X and the result remain
