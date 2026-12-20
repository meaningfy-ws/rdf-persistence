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
