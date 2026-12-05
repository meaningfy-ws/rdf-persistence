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
