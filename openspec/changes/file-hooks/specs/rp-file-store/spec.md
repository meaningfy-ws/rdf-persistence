## MODIFIED Requirements

### Requirement: A callback runs after a file commit

`install_service` SHALL take `after_commit`, keyed as `file_validators`, whose callables receive a
`FileCommit` (tenant, aggregate IRI, version, principal, the change: `upload`, `replace` or
`document`, and `previous`) after an upload, a replacement of the bytes or a document-only change
through the kit has committed, in class order, before the answer. `previous` SHALL be the file
aggregate as it was before the change, as the model of its stored class, read by the write itself;
it SHALL be absent after an upload, and absent with a `warning` logged when the earlier aggregate
does not decode. Each callback SHALL receive its own copy of the record, `previous` included. A
callback that raises SHALL be logged at `warning` and SHALL change neither the answer nor the
callbacks after it. A refused write SHALL call none, and a removal SHALL call no `after_commit`
callback. A callback SHALL run at most once and is lost if the process stops between the commit and
the call (DEC-3).

#### Scenario: an upload calls the callback once
- **GIVEN** a callback on a file class
- **WHEN** a file is uploaded
- **THEN** the callback runs once with the change `upload`, the version the answer's `ETag` names and no `previous`

#### Scenario: a failing callback does not change the answer
- **GIVEN** a callback that raises
- **WHEN** a file is uploaded
- **THEN** the answer is 201 and a warning is logged

#### Scenario: a refused upload calls nothing
- **WHEN** an upload is refused
- **THEN** no callback runs

#### Scenario: a change names what it left behind
- **GIVEN** a callback on a file class and a stored file whose label is "first"
- **WHEN** its bytes are replaced with a document whose label is "second", and then its document is changed
- **THEN** the callback's record of the replacement holds a `previous` whose label is "first", and that of the document change one whose label is "second"

#### Scenario: an earlier aggregate that does not decode
- **GIVEN** a callback on a file class and a stored file whose aggregate does not decode as its model
- **WHEN** its document is changed
- **THEN** the answer is 200, the callback runs with no `previous`, and a warning is logged

#### Scenario: a removal calls no after_commit callback
- **GIVEN** an `after_commit` callback on a file class
- **WHEN** a file of that class is removed
- **THEN** the callback does not run

## ADDED Requirements

### Requirement: A callback runs after a file is removed

`install_service` SHALL take `after_removal`, keyed and checked as `after_commit`, whose callables
receive a `FileCommit` with the change `remove`, the version removed, the principal and, as
`previous`, the removed aggregate, once a file's removal through the kit has committed, before the
answer. A refused removal SHALL call none, and so SHALL a file removed with its referenced root,
with its tenant or through a session used directly. A failing callback SHALL be logged and SHALL
change nothing.

#### Scenario: a removal calls its callback
- **GIVEN** an `after_removal` callback on a file class and a stored file
- **WHEN** the file is deleted over the HTTP API
- **THEN** the answer is 204, and the callback runs once with the change `remove`, the version the file had and the removed aggregate as `previous`

#### Scenario: a removal over GraphQL
- **GIVEN** the same callback and a stored file, deletes switched on
- **WHEN** the file is deleted over GraphQL
- **THEN** the callback runs once with the change `remove`

#### Scenario: a refused removal calls nothing
- **GIVEN** the same callback
- **WHEN** a delete names a stale version
- **THEN** the answer is 409 and no callback runs

#### Scenario: a failing removal callback does not change the answer
- **GIVEN** an `after_removal` callback that raises, and a second one
- **WHEN** a file is deleted
- **THEN** the answer is 204, a warning is logged and the second callback runs

#### Scenario: a key that is no file class
- **WHEN** `install_service` is called with `after_removal` keyed by a class that is not a file class
- **THEN** it raises `ValueError` naming the key

### Requirement: A fill hook fills a file's slots from its bytes

`install_service` SHALL take `file_fills`, mapping a served file class to one callable, called as
`(file_name, media_type, content, graph)` on every upload and replacement of the bytes, after the
validators and before the bytes are put; `graph` SHALL be the parsed bytes of a class that loads a
graph, else `None`. Its answer, a mapping of filled slots' (`rp_derived`) JSON names to values,
SHALL be stored in the file's own commit; a slot it leaves out SHALL be empty.

#### Scenario: an upload fills the slots in its one commit
- **GIVEN** a file class that loads its bytes as a graph and names `label` and `description` as filled, with a fill hook that answers the count of statements and the file's name
- **WHEN** a Turtle file of two statements is uploaded with a document that names neither slot
- **THEN** the answer is 201 with both slots filled, and a read answers the same document at the version the answer's `ETag` names

#### Scenario: a replacement fills the slots again
- **GIVEN** a stored file of that class
- **WHEN** its bytes are replaced with a file of three statements
- **THEN** the filled slots hold the hook's answer for the new bytes, at the version the answer's `ETag` names

#### Scenario: a class with no filled slot behaves as before
- **GIVEN** a file class that names no filled slot, and no fill hook
- **WHEN** a file is uploaded with a document that sets its label
- **THEN** the label is stored as sent

### Requirement: A fill hook that fails stores nothing

A fill hook that raises `InvalidBody` SHALL answer `422`, and a `RuleRefusal` its own problem; any
other exception, an answer that is no mapping or one that names a slot that is not filled SHALL
answer `500` naming the hook; a value the class's shapes refuse SHALL answer `422`. In each case
neither a blob nor an aggregate SHALL be stored, and a replacement SHALL leave the earlier bytes
and values.

#### Scenario: a hook that refuses
- **GIVEN** a fill hook that raises `InvalidBody`
- **WHEN** a file is uploaded
- **THEN** the answer is 422, and neither a blob nor an aggregate is stored

#### Scenario: a hook that crashes or answers another slot
- **GIVEN** a fill hook that raises `KeyError`, or answers a slot that is not filled
- **WHEN** a file is uploaded
- **THEN** the answer is 500, and neither a blob nor an aggregate is stored

#### Scenario: a required filled slot left out
- **GIVEN** a fill hook whose answer leaves out a filled slot the class requires
- **WHEN** a file is uploaded
- **THEN** the answer is 422, and neither a blob nor an aggregate is stored

#### Scenario: a failed fill on a replacement
- **GIVEN** a stored file of a class with filled slots and a fill hook that now refuses
- **WHEN** its bytes are replaced
- **THEN** the answer is 422, and a read shows the earlier values, digest and version

### Requirement: A document does not set a filled slot

A `document` that names a filled slot SHALL be refused with `422` on an upload, a replacement of
the bytes and a document-only change. A document-only change SHALL run no fill hook and SHALL keep
the stored values of the filled slots.

#### Scenario: a document that names a filled slot
- **GIVEN** a file class that names `label` as filled
- **WHEN** an upload, a replacement of the bytes or a document-only change sends a document that names `label`
- **THEN** the answer is 422 naming the slot, and nothing is stored or changed

#### Scenario: a document-only change keeps the filled slots
- **GIVEN** a stored file of that class
- **WHEN** its document is changed
- **THEN** the filled slots hold what they held, and the fill hook has not run

### Requirement: Filled slots and fill hooks are checked at start-up

`install_service` SHALL raise `ValueError` naming the class when a served file class names filled
slots and has no fill hook, when a key of `file_fills` is no served file class that names filled
slots, when a filled slot is one the service sets or one that holds its values, and when a concrete
class of a served file class's family names other filled slots than it.

#### Scenario: filled slots with no hook
- **WHEN** `install_service` is called for a schema whose served file class names filled slots, with no fill hook for it
- **THEN** it raises `ValueError` naming the class and the slots

#### Scenario: a hook for a class that names no filled slot
- **WHEN** `install_service` is called with `file_fills` keyed by a class that names no filled slot, or that is no served file class
- **THEN** it raises `ValueError` naming the key

#### Scenario: a filled slot the service sets
- **WHEN** `install_service` is called for a schema whose served file class names `sha256` as filled
- **THEN** it raises `ValueError` naming the class and the slot
