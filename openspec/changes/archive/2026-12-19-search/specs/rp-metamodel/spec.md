## ADDED Requirements

### Requirement: A class marks its search slots

The metamodel SHALL define the slot annotation `rp_search`. The search slots of a class SHALL be
its lookup slots and, added to them, the slots it marks `rp_search: true`, on the slot or in a
`slot_usage`; a subclass SHALL inherit its parent's marks. Only the root's own slots SHALL be
search slots. A service built from the schema SHALL read the search slots from it at start-up.

#### Scenario: a mark adds a search slot to the lookup slots
- **GIVEN** `Book` with `description` annotated `rp_search: true` in its `slot_usage`
- **WHEN** a service is built from the schema
- **THEN** a book's search slots are its label slots and `description`, and its lookup slots are
  still its label slots only

#### Scenario: no mark
- **GIVEN** `Author`, which marks no slot
- **WHEN** a service is built from the schema
- **THEN** an author's search slots equal its lookup slots

### Requirement: Generation refuses a misplaced search mark

Generation SHALL refuse, naming the class and the slot, an `rp_search` mark on the identifier, on
a slot the class's listing does not take, or on a slot whose range is not a string or a language
string.

#### Scenario: a date marked as a search slot
- **GIVEN** a schema in which `published`, ranged `date`, is annotated `rp_search: true`
- **WHEN** the schema is generated
- **THEN** generation fails, naming `Book` and `published`
