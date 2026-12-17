## ADDED Requirements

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
a 401, and refresh the reads once after a reconnect that followed a failure; a clean end of a
stream open for at least a second SHALL reconnect at once with `Last-Event-ID` and no refresh, and a
shorter one SHALL count as a failure (DEC-4, design D-3).

#### Scenario: the service comes back
- **GIVEN** the stream failed three times in a row
- **WHEN** the next attempt connects and the stream stays open for a second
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
