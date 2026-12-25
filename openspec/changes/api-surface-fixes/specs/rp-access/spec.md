## MODIFIED Requirements

### Requirement: A write rule learns of hidden aggregates only what refers to its own root

A consumer rule's reader SHALL keep every answer that takes a value (`find`, `classes_of`,
`aggregate`) blind to the aggregates the writer may not read. The one answer about hidden aggregates
SHALL be whether an aggregate of a class and slot the rule names refers to the root the rule
guards; the writer SHALL NOT be able to choose the IRI or value it is asked about, and no IRI,
number, class or slot of a hidden aggregate SHALL be given to the rule.

#### Scenario: a value probe stays blind
- **GIVEN** a stored `Book` with isbn `v` that the writer may not read, and a rule for `Book` that refuses when `reader.find(Book, isbn=new.isbn)` is not empty
- **WHEN** the writer creates a `Book` with isbn `v`
- **THEN** the rule does not refuse (the unique key, if declared, decides). A tenant-wide unique key that refuses the write reveals that some hidden aggregate holds `v`, never which one

#### Scenario: the question is about the guarded root only
- **GIVEN** a reader built for the write of shelf `s1`
- **WHEN** a rule calls `reader.any_hidden_referrer(Book, "shelf")`
- **THEN** the answer is about references to `s1`, and the call takes no IRI or value that would ask about another
