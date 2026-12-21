# rp-react-layer Specification

## Purpose
The generated React layer, `rp_react/`, written for a TypeScript entry that sets `react-layer`: what it reads from the service at run time (the shapes and the workflows), what it renders (fields, lists, details, forms and the panels), how a consumer overrides it, the service's rules it keeps (versions, allowed actions, refusals), and the stories it is proved on.

## Requirements

### Requirement: The layer reads the model from the service

The generic React layer SHALL build one ordered field list per served class from the shapes, the
JSON-LD context and the workflows the service publishes, read at run time, so that a property the
model adds reaches the layer's screens without a change to the application's code. A field's JSON
key SHALL be the context term whose IRI is the property's path, and a path that two terms share
SHALL be refused, naming both, unless the application names the key.

#### Scenario: the toy's book
- **GIVEN** the toy service's published shapes and context
- **WHEN** the layer reads them
- **THEN** the book's fields include its label as required text, its titles as language-tagged
  text, its genre as a choice of `fiction`, `nonfiction` and `poetry`, its publication date as a
  date, its sequel as a reference to a book and its chapters as owned parts, in the model's order

#### Scenario: a field added to the model
- **GIVEN** a page that shows the book form
- **WHEN** the shapes it reads gain an optional text property with its context term
- **THEN** the same page shows an input for it, and a create sends its value

#### Scenario: two terms for one property
- **GIVEN** a context in which two terms name the same IRI
- **WHEN** the layer reads a shape with that path
- **THEN** it refuses, naming both terms

### Requirement: Forms keep the service's rules

A form SHALL check each value against its shape's constraints before sending, SHALL replace an
aggregate by sending back the body it read, without the keys its shape marks read-only, with only
the edited values changed and the version it read, and SHALL show a stale write, a refusal and a forbidden write each with its own
message.

#### Scenario: a required value is missing
- **WHEN** a person creates a book without a label
- **THEN** the form says the label is required and sends nothing

#### Scenario: an edit keeps what the form does not show
- **GIVEN** a book with chapters, read at version `v3`
- **WHEN** a person changes its genre and saves
- **THEN** the service receives the book as read less its read-only keys, with the new genre and
  its chapters, conditional on `v3`

#### Scenario: Outline of the answers a save may get
- **GIVEN** a person editing a book
- **WHEN** the service answers the save with <answer>
- **THEN** the form shows <message>

  | answer | message |
  | 409, a version conflict | that the book changed since it was opened, with a way to reload |
  | 412 | that the book changed since it was opened, with a way to reload |
  | 422 with a detail | the detail, above the form, keeping the values |
  | 403 | that the person may not change it |

### Requirement: Screens show only what the caller may do

The detail SHALL offer editing only when the read allows `modify` and deleting only when it allows
`delete`, and the moves panel SHALL offer only the moves out of the current state whose roles the
caller holds on that aggregate. A delete refused because the aggregate is referenced SHALL list the
referrers the caller may read and count the others.

#### Scenario: a reader opens a book
- **GIVEN** a caller whose read of a book allows only `read`
- **WHEN** it opens the book's detail
- **THEN** it sees no way to edit or delete it

#### Scenario: an assigned and an unassigned reviewer
- **GIVEN** a book in review, two reviewers, one of them assigned to it
- **WHEN** each opens the book
- **THEN** the assigned reviewer is offered to accept it or send it back, and the other is offered
  no move

#### Scenario: a referenced author is deleted
- **GIVEN** an author whose class refuses deletion while referenced, and two books written by it
- **WHEN** a librarian confirms its delete
- **THEN** the delete is refused and the dialog lists the two books, each opening its detail

### Requirement: Lists page, filter and open through the service

The list SHALL page with the service's cursor, filter with the listing's own parameters (a `~`
parameter as a contains search), keep its state where the application puts it, and open an item
through the application's callback, never through a router of its own.

#### Scenario: a filtered second page
- **GIVEN** five fiction books and one poetry book, a list of twenty per page set to two per page
- **WHEN** a person filters on fiction and goes to the next page
- **THEN** the second page holds two fiction books and the first page is one step back

### Requirement: Every field can be the application's own

An application SHALL be able to render any field with its own component, chosen by the field's key
before its editor name, and the editor name before the default; a field the model names an editor
for SHALL be editable even when the model also marks it read-only.

#### Scenario: a field rendered by the application
- **GIVEN** an application that renders the book's label with its own component
- **WHEN** the book form shows
- **THEN** the label is that component, and every other field the default

### Requirement: The layer is proved story by story on a real app

The layer SHALL be proved on an application over the toy service by one browser journey for each
of the review's stories S1 to S6, each page of which passes an accessibility check with no
critical or serious finding, and a ledger SHALL give for each story step whether it is proved in
the app, proved elsewhere by a named test, or waits for a named later change, with the page code the
step needed beyond the layer.

#### Scenario: a librarian puts a book through review
- **GIVEN** a library with a librarian and a reviewer, and the reviewer able to comment
- **WHEN** the librarian creates a book through the generic form, uploads a scan of it, assigns the
  reviewer and sends it to review, and the reviewer comments on it and accepts it
- **THEN** the librarian's open page shows the book accepted without a reload, its history lists
  both moves, and every page visited passes the accessibility check

#### Scenario: the ledger is complete
- **WHEN** the stage that builds the app closes
- **THEN** every step of stories S1 to S8 has a status, and every step the toolkit serves is proved
  in the app or elsewhere

### Requirement: Adoption is opt-in

Without the generator key that ships it, nothing a consumer generates SHALL change; with it, a
consumer SHALL be able to use any one hook or component beside its own pages.

#### Scenario: a consumer that does not ask
- **GIVEN** a consumer that does not set the key
- **WHEN** it regenerates
- **THEN** no layer file is written and no other file changes

### Requirement: App pages write and refresh through the layer

The layer SHALL export a hook returning the provider's client and a helper that refreshes its reads
of a class or a member, so an app page names no query key (DEC-2). Each write SHALL itself refresh
only what it can change; a delete SHALL refresh every read but the behaviour files (DEC-3). Live
refresh, when the page runs it, is unchanged and still refetches on the write's event.

#### Scenario: a comment refreshes its member and thread only
- **GIVEN** a detail and a list of the same class are open on a page without live refresh
- **WHEN** the caller posts a comment on the member
- **THEN** the member and its thread are read again and the list is not

#### Scenario: a move refreshes what a state change can show
- **GIVEN** a detail, its history, its thread and a list of the same class are open on a page
  without live refresh
- **WHEN** the caller moves the member to another state with a comment
- **THEN** the member, its history, its thread and the list are read again, and the behaviour files
  are not

#### Scenario: an app page refreshes without a key
- **GIVEN** an app page that wrote through `useRpClient`
- **WHEN** it calls the refresh helper with the class and id
- **THEN** the layer's reads of that member are read again

### Requirement: Live refresh recovers from a lost stream

The live stream SHALL reconnect with a growing delay up to a ceiling while the page is open, end on
a 401, and refresh the reads once after a reconnect that followed a failure; a clean end of a stream
that delivered at least one chunk SHALL reconnect at once with `Last-Event-ID` and no refresh, and a
clean end that delivered nothing SHALL count as a failure (DEC-4, DEC-12).

#### Scenario: the service comes back
- **GIVEN** the stream failed three times in a row
- **WHEN** the next attempt connects
- **THEN** the layer's reads are refreshed once and the status is live again

#### Scenario: the routine close
- **GIVEN** an open stream
- **WHEN** the service ends it cleanly at its lifetime
- **THEN** the layer reconnects at once with `Last-Event-ID` and refreshes nothing

#### Scenario: a refused token ends live refresh
- **GIVEN** a stream that failed once
- **WHEN** the next attempt is answered 401
- **THEN** the status is offline and no further attempt is made

### Requirement: Refused writes render through one component

The form, the moves panel, the delete dialog and the Discussion composer SHALL render a refused
write through one shared component, with Reload where the caller gives one (DEC-5).

#### Scenario: a conflict on the form
- **GIVEN** a form whose save is refused as a version conflict (`409` conflict, or `412`)
- **WHEN** the caller presses Reload
- **THEN** the form shows the served member again, as the existing conflict tests expect

### Requirement: The detail shows a workflow state by its name

The detail SHALL show the workflow status field as the state's name for both the CURIE and the IRI
forms (DEC-6).

#### Scenario: a state served as a CURIE
- **GIVEN** a member whose workflow status is served as `review:in_review`
- **WHEN** its detail is shown
- **THEN** the field reads `in_review`

#### Scenario: a state served as an IRI
- **GIVEN** a member whose workflow status is served as an IRI ending in `#in_review`
- **WHEN** its detail is shown
- **THEN** the field reads `in_review`

### Requirement: References and referrers show labels

The detail's reference button and the delete dialog's referrers SHALL show the label the service
has, falling back to the id (DEC-7).

#### Scenario: a delete refused as in use
- **GIVEN** a member referenced by a labelled member
- **WHEN** its delete is refused as in use
- **THEN** the dialog names the referrer by its label

#### Scenario: a reference shown by its target's label
- **GIVEN** a member whose reference names a registered, labelled target
- **WHEN** its detail is shown
- **THEN** the reference button reads the target's label, and the target's id when the target
  cannot be read

### Requirement: The detail offers a file's content

For a class whose routes include `content`, the detail SHALL offer a download fetched with the token,
saved under the file's name, the object URL revoked after use; without `content` it SHALL offer none
(DEC-8).

#### Scenario: a file downloaded
- **GIVEN** the detail of a stored file
- **WHEN** the caller presses Download
- **THEN** the content is fetched with the bearer token and the object URL is revoked

#### Scenario: a class without a content route
- **GIVEN** a class whose routes name no `content`
- **WHEN** the detail of one of its members is shown
- **THEN** it offers no Download

### Requirement: The Discussion panel shows who said what, when and to whom

The panel SHALL show each comment's author (falling back to the creator's IRI), time, audience and
references, and the composer SHALL offer only the audiences in `audience_roles ∩ caller_roles`
(DEC-9).

#### Scenario: a comment with an audience
- **GIVEN** a thread whose page names the comment's author
- **WHEN** the panel renders the comment
- **THEN** it shows the author's name, the time and the audience
