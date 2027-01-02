## MODIFIED Requirements

### Requirement: GraphQL serves a file's document

A file class SHALL have an update behind the write switch and a delete behind the delete switch, each
the HTTP API's own, and no create. Its type SHALL have `content_url`, the HTTP API's address of the
file's content, which SHALL grant no access by itself. File content SHALL NOT travel over GraphQL.
The update's input SHALL have no field for a filled slot (`rp_derived`) and the update SHALL keep its
stored value; an input left with no field SHALL give no update.

#### Scenario: a file's document is changed and deleted
- **GIVEN** a stored scan, writes and deletes switched on
- **WHEN** a librarian updates its title over GraphQL, and then deletes it
- **THEN** after the update the content is unchanged, and after the delete the document and the content are gone, as over the HTTP API

#### Scenario: the address needs the caller's own right
- **GIVEN** the `content_url` of a scan
- **WHEN** it is fetched without a token
- **THEN** the HTTP API refuses it as it refuses any request without a token

#### Scenario: a filled slot is not in the update
- **GIVEN** a file class that names `description` as filled, and a stored file of it
- **WHEN** a librarian updates its label over GraphQL
- **THEN** the update's input has no field `description`, and the answer holds the new label and the stored description

#### Scenario: a file class with only filled slots
- **GIVEN** a file class whose every slot a client could send is filled
- **WHEN** the schema is built
- **THEN** it has the class's delete and no update for it
