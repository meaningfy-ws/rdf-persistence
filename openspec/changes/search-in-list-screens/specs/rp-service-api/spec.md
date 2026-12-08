## ADDED Requirements

### Requirement: A listing matches a text in any of several string slots

An aggregate listing SHALL take `q=<text>` with `q_in=<slot>,<slot>`: it keeps the roots whose
value in any named slot contains the text, case-insensitively, combined with the other filters by
AND, counted in `total`, paged and sorted like any filter. A named slot that is not a listable
string slot of the listed class SHALL answer 422 naming it (DEC-2).

#### Scenario: one box over a name and a file name
- **GIVEN** A named `x` in file `f1` and B named `f-y` in file `f2`
- **WHEN** the listing is asked for `q=f` over both slots
- **THEN** it lists A and B with `total` 2

#### Scenario: one slot only
- **GIVEN** the same two roots
- **WHEN** the listing is asked for `q=f` over the name slot only
- **THEN** it lists B with `total` 1

#### Scenario: a slot that cannot be searched
- **GIVEN** a listing of a class
- **WHEN** `q_in` names a slot the class does not list as a string
- **THEN** the answer is 422 naming the slot
