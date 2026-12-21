## ADDED Requirements

### Requirement: A listing matches a text in any of several string slots

An aggregate listing SHALL take `q=<text>` with `q_in=<slot>,<slot>`: it keeps the roots whose
value in any named slot contains the text, case-insensitively, combined with the other filters by
AND, counted once in `total`, paged and sorted like any filter (DEC-2). `q_in` SHALL take its names
comma-separated or repeated. Each name SHALL be a listable string slot of the listed class, one
that takes `<slot>~`; any other name, a path, an empty or repeated `q`, or `q` or `q_in` sent alone
SHALL answer `400 bad-query`, naming the slot when a slot is at fault (D-4, Q-1). A `q_in` slot the
caller may not read SHALL be refused as a filter on it is. A cursor SHALL page only the listing of
the same `q` and `q_in`. The OpenAPI document SHALL show `q` and `q_in` on the listing of each class
that has a `<slot>~` parameter, `q_in` listing exactly those slots.

#### Scenario: one box over a name and a file name
- **GIVEN** A named `x` in file `f1` and B named `f-y` in file `f2`
- **WHEN** the listing is asked for `q=f` over both slots
- **THEN** it lists A and B with `total` 2

#### Scenario: one slot only
- **GIVEN** the same two roots
- **WHEN** the listing is asked for `q=f` over the name slot only
- **THEN** it lists B with `total` 1

#### Scenario: both forms of q_in
- **GIVEN** the same two roots
- **WHEN** the listing is asked for `q=f&q_in=name,file` and for `q=f&q_in=name&q_in=file`
- **THEN** both answers list A and B with `total` 2

#### Scenario: a match in both slots counts once
- **GIVEN** C named `f-z` in file `f3`
- **WHEN** the listing is asked for `q=f` over both slots
- **THEN** C is listed once and counted once

#### Scenario: sorted and paged
- **GIVEN** A and B as above
- **WHEN** the listing is asked for `q=f` over both slots with `sort=name&limit=1`
- **THEN** the page holds B only (`f-y` sorts before `x`) and `total` is 2

#### Scenario: a slot that cannot be searched
- **GIVEN** a listing of a class
- **WHEN** `q_in` names a slot the class does not list as a string, or a path through a reference
- **THEN** the answer is 400 `bad-query` naming the slot

#### Scenario: a q or q_in that cannot be read
- **WHEN** the listing is asked for `q=` with `q_in`, `q` twice, `q` without `q_in`, or `q_in`
  without `q`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a slot the caller may not read
- **GIVEN** a caller who may not read the file slot
- **WHEN** the caller lists with `q=f` over the name and file slots
- **THEN** the listing is refused as a filter on the file slot is

#### Scenario: a cursor of another search
- **GIVEN** a cursor from the listing with `q=f` over both slots
- **WHEN** it is sent with `q=g` over the same slots
- **THEN** the answer is 400 `bad-query`

#### Scenario: the OpenAPI document offers the filter
- **WHEN** the OpenAPI document is read
- **THEN** a listing whose class has `<slot>~` parameters shows `q` and `q_in`, `q_in` naming
  exactly those slots, and a listing whose class has none shows neither
