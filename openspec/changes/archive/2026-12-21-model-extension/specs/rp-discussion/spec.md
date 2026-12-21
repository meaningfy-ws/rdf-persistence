## ADDED Requirements

### Requirement: A comment may be anchored to part of its target

A comment SHALL accept at most one anchor, a Web Annotation specific resource (`oa:SpecificResource`)
held in the comment's graph through `rp:anchor`, with its source (`oa:hasSource`), optionally the
property whose text it selects (`rp:anchoredProperty`) and optionally one selector
(`oa:TextQuoteSelector` or `oa:TextPositionSelector`). The comment's `oa:hasTarget` SHALL stay the
aggregate's IRI. The toolkit SHALL refuse, as an invalid body naming the field and storing nothing,
an anchor on a reply, a source that is neither the target nor a subject of the target's graph, a
selector without an anchored property, an anchored property that holds no text on the source, a
position selector whose start is after its end, and a blank quote. It SHALL NOT compare a quote or a
position with the current text.

#### Scenario: a quote in a description
- **GIVEN** a book whose description reads "A tale of two shelves. Later, a third."
- **WHEN** a reviewer comments on it, anchored to its description with the quote "a third"
- **THEN** the comment is stored, the book's thread shows it with its anchor, and the comment's
  target is the book

#### Scenario: the text changes after the comment
- **GIVEN** the anchored comment of the scenario above
- **WHEN** the book's description is replaced
- **THEN** the comment and its quote stay as they were

#### Scenario: an anchor the toolkit refuses
- **WHEN** a reviewer comments on the book with <anchor>
- **THEN** the comment is refused as an invalid body naming <reason>, and nothing is stored

  | anchor | reason |
  |---|---|
  | a source that is another book | the source |
  | a selector without an anchored property | the anchored property |
  | a position from 5 to 2 | start after end |
  | a quote of spaces only | the blank quote |
  | an anchor on a reply | the reply |

### Requirement: A comment may be committed with the aggregate it comments on

`collaboration.comment` SHALL accept an open transaction of the collaboration's session, and a unit
of work's commit SHALL accept a step that collects further writes in its transaction. Given one,
the comment SHALL be checked as any comment, on a target that is stored or written in that
transaction, and SHALL be stored in the same commit as the caller's writes: both or neither. The
caller's commit SHALL be judged as the caller's own, the comment counting as an aggregate it
creates.

#### Scenario: a new aggregate and its comment in one commit
- **GIVEN** a reader who may create aggregates and annotate them
- **WHEN** they add a book and, in the same commit, comment on it
- **THEN** the book and the comment are both stored, and the book's thread shows the comment

#### Scenario: the commit fails
- **GIVEN** a book added and commented on in one commit
- **WHEN** the commit is refused
- **THEN** neither the book nor the comment is stored

#### Scenario: a caller who may not create
- **GIVEN** a reader who may annotate a stored book but not create aggregates
- **WHEN** they comment on it within their own commit
- **THEN** the commit is refused as forbidden and no comment is stored

### Requirement: A declared extension of the comment adds the consumer's slots

When a schema declares a class with `rp_extends: Comment` that passes the generator's extension
check, the toolkit SHALL build, store and read every comment as that class: a post SHALL accept
values for the extension's own slots and refuse, as an invalid body naming the key, a key that is
not one of them or a value the class refuses; a comment stored before the extension SHALL read as
the extension with those slots empty. A schema without an extension SHALL refuse such values.

#### Scenario: a severity on a comment
- **GIVEN** a schema that extends the comment with an optional severity
- **WHEN** a reviewer comments with the severity "major"
- **THEN** the thread shows the comment with the severity "major", and a comment stored before the
  extension shows no severity

#### Scenario: a toolkit field sent as an extension value
- **GIVEN** the same schema
- **WHEN** a reviewer comments with an extension value for the comment's text
- **THEN** the comment is refused as an invalid body naming that key
