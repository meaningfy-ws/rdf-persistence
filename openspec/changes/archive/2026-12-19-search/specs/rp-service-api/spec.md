## ADDED Requirements

### Requirement: The router serves a search across types

The router SHALL serve `GET /{tenant_segment}/{t}/rp-search`, under the `read` permission on the
tenant that a listing needs, taking `text`, the repeatable `type=<rp_path>`, `lang`, `limit` from 1
to 200 (20 when not given) and `offset` from 0 (0 when not given), and SHALL answer, as JSON only,
the `items` of the search (capability `rp-catalogue`), each with `iri`, `type`, `rp_path`, `id`
and `label`, and `next_offset` when a further match follows, with no `total` and no
`hidden_count`.

#### Scenario: a search across books and pamphlets
- **GIVEN** a book labelled "Dune" whose description is "The desert planet", and a pamphlet
  labelled "Planets" whose description is "a desert guide"
- **WHEN** a reader sends `rp-search?text=desert%20planet`
- **THEN** the items are the book and then the pamphlet, each with `iri`, `type`, `rp_path`, `id`
  and `label`, and no `next_offset`

### Requirement: The search route refuses a bad query

An empty or missing `text`, a `text` of white space only or over 200 characters, more than 8
distinct words, a `type` that is not the `rp_path` of a served type, a `lang` that is not a
language tag, a `limit` or `offset` that is not an integer in its range, and `offset + limit` over
1,000 SHALL answer `400 bad-query`.

#### Scenario: a window too deep
- **WHEN** a reader sends `rp-search?text=desert&offset=990&limit=20`
- **THEN** the answer is 400 `bad-query`

#### Scenario: not a language tag
- **WHEN** a reader sends `rp-search?text=desert&lang=en_GB`
- **THEN** the answer is 400 `bad-query`

### Requirement: The search route answers JSON, and only to a caller with a grant

Any `Accept` other than JSON, JSON-LD included, SHALL answer 406. A caller with no grant in the
tenant SHALL be answered 404.

#### Scenario: JSON only
- **WHEN** a reader sends `rp-search?text=desert` with `Accept: application/ld+json`
- **THEN** the answer is 406
