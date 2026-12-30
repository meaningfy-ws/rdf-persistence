## ADDED Requirements

### Requirement: A file class names the slots its fill hook fills

The annotation `rp_derived` MAY also sit on a file class (a served root that is or derives from
`StoredFile`, a class of its family or an `is_a` ancestor of one), the one exception to the
placement rule of "A class names the slots its writes derive"; its other rules hold. The slots are
the class's filled slots: its component SHALL declare each read-only, and it SHALL get no write
form. A service-written root that is no file class SHALL still be refused.

#### Scenario: on a file class
- **GIVEN** a schema whose file class `Scan` carries `rp_derived: label`
- **WHEN** `rp-generate` runs
- **THEN** it reports no problem for the annotation, the component `Scan` declares `label` read-only, and the property shape of `label` carries the read-only hint

#### Scenario: the file key cannot be filled
- **GIVEN** a schema whose file class carries `rp_derived: file_key`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a problem naming the class and the value

#### Scenario: a client-written class keeps its component
- **GIVEN** a schema whose client-written `Book` carries `rp_derived: label`
- **WHEN** `rp-generate` runs
- **THEN** the component `Book` does not declare `label` read-only
