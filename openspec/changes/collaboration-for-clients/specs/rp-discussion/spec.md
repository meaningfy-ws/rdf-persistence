## ADDED Requirements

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
