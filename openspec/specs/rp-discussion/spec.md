# rp-discussion Specification

## Purpose
Comments on an aggregate: who may post one (the `annotate` action), who may see one (its audience),
how a thread is read, and that a delete of the aggregate takes its comments with it.

## Requirements

### Requirement: A comment can be posted on any aggregate

`collaboration.comment(iri, text, audience, references, reply_to)` SHALL store a comment as an
aggregate of its own (an `oa:Annotation` targeting `iri`, with a textual body) carrying the
session's principal as author, the time, an optional audience of roles, optional references to
other resources of the tenant and an optional comment it replies to. Posting SHALL require the
`annotate` action on the target and SHALL leave the target's graph and version token unchanged. A
reply SHALL name a comment on the same target. An audience SHALL name only roles a tenant can
grant, defined at tenant or aggregate level; any other name, a role defined at system level only
included, SHALL be refused as an unknown role (422 on the route) and nothing stored.

#### Scenario: a reader who may annotate
- **GIVEN** a principal holding `read` and `annotate` but not `modify` on book b
- **WHEN** it comments on b
- **THEN** the comment is stored and b's version token is unchanged

#### Scenario: no annotate permission
- **GIVEN** a principal holding only `read` on book b
- **WHEN** it comments on b
- **THEN** the comment is refused as forbidden and nothing is stored

### Requirement: A thread shows only what the caller's roles may see

`collaboration.thread(iri)` SHALL return the comments targeting `iri`, oldest first, with their replies,
leaving out every comment whose audience names none of the caller's roles on the tenant or the
aggregate, nor a role defined at system level that the caller's token carries (an audience that
names one can only be a comment stored before audiences were limited to roles a tenant can
grant). A role name in a token that is not defined at system level SHALL NOT count. A comment with no audience SHALL be
visible to every caller who may read the target. A comment SHALL NOT be readable, replaceable or
deletable through a generic aggregate route, whatever the IRI policy.

#### Scenario: an audience the caller is not in
- **GIVEN** a comment on book b with audience `librarian`
- **WHEN** a principal granted only `reader` reads b's thread
- **THEN** the comment is not in the thread

#### Scenario: a token role with the name of a tenant role
- **GIVEN** a comment on book b with audience `librarian`, a role defined at tenant level only
- **WHEN** a principal granted only `reader`, whose token carries a role named `librarian`, reads b's thread
- **THEN** the comment is not in the thread

### Requirement: A comment follows its audience whatever class it names

A stored record SHALL be told of by the event stream, the history and the referrers as a comment, to
its audience and that of the comments it answers, when it names a class at or below `Comment`, no class
or one the schema does not know, and has a target, a text and a motivation. One that lacks these and
names an audience or a parent, or that is no longer stored, SHALL be told to nobody. A thread SHALL
list web annotations only.

#### Scenario: a record that is no valid comment
- **GIVEN** two annotations of a book with no text, one of them naming the audience `librarian`
- **WHEN** a librarian and a reader ask for the book they reference
- **THEN** each is listed the other one as a referrer, and the one with an audience is counted as hidden

### Requirement: A comment asked for by its IRI follows its thread

`Collaboration.history`, `transitions` and `comment` SHALL answer for the IRI of a comment that no
thread shows the caller as for one that is not stored, with `NotFound`. An annotation with no
audience and no parent, on what is neither an aggregate of the tenant nor below one, has no thread:
they SHALL answer it for every caller who may read it.

#### Scenario: an annotation on what is no aggregate of the tenant
- **GIVEN** an annotation the application stored on a web page, with no audience and no parent
- **WHEN** a librarian and a reader ask for its history or its moves, or comment on it
- **THEN** each is given its history, no moves, and the refusal of a comment on a comment

#### Scenario: a comment asked for by its IRI
- **GIVEN** a comment of any class for librarians, a reply to it, and an IRI that is not stored
- **WHEN** a reader asks for the history or the moves of each, or comments on it
- **THEN** each is refused as `NotFound` in the same words
- **AND** a librarian is given the comment's history, no moves, and the refusal of a comment on a comment

### Requirement: Comments are found through what they reference

A comment's references SHALL be stored as slots of the comment aggregate, so that the referrers
of a referenced resource include the comment, filtered by the caller's access like any referrer.
Deleting an aggregate SHALL delete the comments that target it and keep the comments that only
reference it.

#### Scenario: a comment that mentions another book
- **GIVEN** a comment on book b1 referencing book b2
- **WHEN** a session lists the referrers of b2
- **THEN** the comment is among them

#### Scenario: deleting the target
- **GIVEN** a comment on b1 referencing b2, and a comment on b2
- **WHEN** b2 is deleted
- **THEN** the comment on b2 is gone and the comment on b1 remains

### Requirement: A transition with a comment posts it into the thread

A workflow transition made with a comment SHALL post that comment into the aggregate's thread,
naming the source and target states, with no audience restriction, in the same update as the
transition.

#### Scenario: a review decision in the thread
- **WHEN** a `librarian` moves book b from `in_review` to `accepted` with comment "fine"
- **THEN** b's thread ends with a comment "fine" by that principal naming `in_review` and
  `accepted`

### Requirement: A thread page carries what a screen needs to render it and its composer

A page of a thread SHALL carry, beside its comments: `authors`, the principal and display name of
each distinct `creator` of the page's comments that the identity port names (`rp-identity`),
sorted by principal, read in one call of the port per page, and empty when the port is not wired
or unavailable; `audience_roles`, the names of the roles a comment may address (those defined at
tenant or aggregate level), sorted; and
`caller_roles`, the roles the caller holds on the target (`Collaboration.roles_held`), sorted. The
comments, their order and the total SHALL be those of the thread as before. No email SHALL be part
of the page (DEC-3).

#### Scenario: names and roles beside the comments
- **GIVEN** comments on book b1 by p1 and p2, an identity port naming p1 "Ada" and not knowing p2, roles `librarian` and `reviewer` defined at tenant level and `owner` at aggregate level, and a caller granted `reviewer`
- **WHEN** the caller reads b1's thread
- **THEN** `authors` is p1 named "Ada" only, `audience_roles` is `librarian`, `owner`, `reviewer`, and `caller_roles` is `reviewer`

#### Scenario: the identity provider is down
- **GIVEN** an identity port that is unavailable
- **WHEN** a caller reads a thread
- **THEN** the page is answered with its comments and roles, and `authors` is empty

#### Scenario: one call per page
- **GIVEN** a page of fifty comments by three principals
- **WHEN** a caller reads it
- **THEN** the identity port is called once

### Requirement: A thread is read and posted by its target's IRI

A caller SHALL read and post the thread of an aggregate knowing only its IRI, with the same access
checks, paging, page fields and refusals as the thread of the aggregate's own path. An IRI that is
not an aggregate of the tenant, names no stored aggregate, names an aggregate of no served class,
or names one the caller can see nothing of SHALL be refused as not found, with one answer for all
four, naming neither the class nor the cause (DEC-4).

#### Scenario: the same thread by IRI
- **GIVEN** book b1 with two comments and a caller who may read it
- **WHEN** it reads the thread of b1's IRI
- **THEN** the answer equals that of b1's own thread for the same caller

#### Scenario: an unknown IRI and a hidden one answer alike
- **GIVEN** an IRI of the tenant that names no aggregate, and book b2 the caller can see nothing of
- **WHEN** the caller reads the thread of each IRI
- **THEN** both are refused as not found with the same answer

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

### Requirement: A role held as an assignee counts for the comments of the assigned aggregate

A role defined with `relation: assignee` SHALL count among the roles that decide which comments of an
aggregate a caller sees only while the caller is an assignee of that aggregate. The thread, the check
of the comment a reply answers, the referrers and their hidden count SHALL follow this one rule.

#### Scenario: an audience the caller is in only as an assignee
- **GIVEN** a role `reviewer` with `relation: assignee`, comments with audience `reviewer` on books b1 and b2, and a principal granted `reader` and `reviewer` who is an assignee of b1 only
- **WHEN** the principal reads the threads of b1 and b2
- **THEN** the comment on b1 is in its thread, and the comment on b2 is not

#### Scenario: a former assignee
- **GIVEN** the same role and comments, and a principal granted `reader` and `reviewer` who is no longer an assignee of b1
- **WHEN** the principal reads b1's thread
- **THEN** the comment is not in the thread

#### Scenario: a comment for assignees among the referrers
- **GIVEN** the same role, comments and principal, an assignee of b1 only, and both comments reference book b3
- **WHEN** the principal lists the referrers of b3
- **THEN** the comment on b1 is listed, and the comment on b2 is only counted as hidden
