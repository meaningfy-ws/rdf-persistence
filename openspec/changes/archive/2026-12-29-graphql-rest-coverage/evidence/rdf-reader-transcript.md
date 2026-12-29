# Demo M2 of graphql-rest-coverage, 2026-12-29

**Result: pass, on the second query.** Scenario M2 of `features/graphql_coverage_manual.feature`. A fresh agent that had not
seen this change read a book of the service of [demo M1](demo-transcript.md) as RDF. It had section 8 of
`howto/graphql.adoc`, the address, a token and the id of the book, and it also asked the service for its schema.
Its report follows as it wrote it; `part1-notes.md`, `compare.py` and the `explore` scripts it names were not kept.

## The reader's report

**Part 1 worked: yes, on the second attempt.** The section was enough for the RDF steps. For the field
names I also needed the service's schema, and for the address and token my colleague's notes.

### Query

```graphql
query($i: ID!) { book(id: $i) {
  id __typename version isbn titles authors published genre label description
  workflow_status assigned_to
  written_by { id __typename version label description }
  chapters { id __typename number label description
    notes { id __typename text shade class label description } }
  shelf { id __typename label description }
  sequel_of { id __typename label }
  formats { id __typename label description }
} }
```

**22 triples:** 12 of the book, 3 of its author, 3 of its one chapter, 4 of the chapter's note.
No blank nodes.

Predicates (count): `dcterms:description` 3, `dcterms:title` 2, `bibo:chapter` 1, `schema:author` 1,
`schema:genre` 1, `schema:text` 1, `rdf:type` 4, `skos:prefLabel` 3, `adms:status` 1, `lib:chapter` 1,
`lib:note` 1, `lib:writtenBy` 1, `rp:assignedTo` 2.
(`lib:` is `https://example.org/ns/library#`, `rp:` is `https://meaningfy.ws/ns/rdf-persistence#`.)

Examples, with the long IRIs shortened here (`book.nq` has them in full):

```
<.../books/1ab1fb2b-...> dcterms:title "Der Wüstenplanet"@de .
<.../books/1ab1fb2b-...> schema:genre <http://schema.org/Fiction> .
<.../books/1ab1fb2b-...> adms:status <https://example.org/ns/library/workflows/review/draft> .
<.../authors/59449d02-...> dcterms:description "Wrote Dune." .
<.../parts/90cd0048-...> bibo:chapter "1"^^xsd:integer .
```

### Points, worst first (written before part 2, in full in `part1-notes.md`)

1. **Stuck: the depth limit.** "Ask for the aggregate, with `id` and `__typename` ... on each object, the
   parts too." My first query went book > chapters > notes > about > id, and the service refused it: "the
   query nests deeper than 4". Help: name the limit and say to read the rest in a second query.
2. **Guess: the fields, and a multilingual text.** The example shows neither `titles` nor where the field
   list is. The schema says `LangString` is a scalar, so it takes no sub-selection. Help: put `titles`
   and its triples in the example.
3. **Guess: the host of the context.** `httpx.get("https://example.org/graphql-context.jsonld")` cannot be
   run as it stands, and "after the `prefix` of <<send>>" needs another section. Help: a `SERVICE_URL`
   placeholder, and "at the root of the service, not below `/libraries/...`".
4. **Not said: a null gives no triple.** The section names only `version`, `allowed_actions`,
   `held_roles` and `content_url` as giving none.
5. **Not said: interface types** (`notes`, `shelf`, `formats`): that `__typename` gives the concrete class.
6. **Small: the Python fragment does not show the `POST`** that makes `answer`.

I found no sentence that was wrong.

### Part 2

- Compared: 22 triples. **Without a match: 0.**
- 19 (book, chapter, note) are in the book's HTTP answer, which has exactly 19 triples.
- 3 (author) are in the author's own HTTP answer, which has exactly 3; none is in the book's answer. This
  agrees with "An aggregate you follow ... gives those of its own JSON-LD too".
- Both HTTP answers carried their context inside, so no context had to be fetched from another address.

### Not done, and limits of this check

- Not exercised, as this book has no value for them: `isbn`, `published`, `shelf`, `sequel_of`, `formats`,
  and the chapter's own `label` and `description`. One chapter and one note only.
- Not tried: the page example, objects without `id` or `__typename`, and the cases listed as not covered.
- `about` of the note was not read, because of the depth limit.
- Files read besides `section.adoc` and the token: none that I opened. My session loaded the repository's
  `AGENTS.md` and `CLAUDE.md` and a list of its folders and recent commits by itself. I used none of it
  for the task.
- Nothing was written to the service. Files in this folder: `read_book.py`, `book.nq`,
  `part1-notes.md`, `compare.py`, `explore.py`, `explore2.py`, `report.md`.

## The script

```python
"""Read one book over GraphQL and write it as N-Quads. Run from the repository root."""
import json
import pathlib

import httpx
from pyld import jsonld

HERE = pathlib.Path(__file__).parent
BASE = "http://127.0.0.1:38493"
LIBRARY = "/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c"
BOOK = f"https://example.org/library{LIBRARY}/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436"
TOKEN = pathlib.Path("temp/acceptance/secret/noor.token").read_text().strip()

QUERY = """query($i: ID!) { book(id: $i) {
  id __typename version isbn titles authors published genre label description
  workflow_status assigned_to
  written_by { id __typename version label description }
  chapters { id __typename number label description
    notes { id __typename text shade class label description } }
  shelf { id __typename label description }
  sequel_of { id __typename label }
  formats { id __typename label description }
} }"""

response = httpx.post(
    f"{BASE}{LIBRARY}/rp-graphql",
    json={"query": QUERY, "variables": {"i": BOOK}},
    headers={"Authorization": f"Bearer {TOKEN}"},
)
answer = response.json()
if response.status_code != 200 or answer.get("errors") or not answer["data"]["book"]:
    raise SystemExit(f"{response.status_code} {json.dumps(answer, indent=1)}")

context = httpx.get(f"{BASE}/graphql-context.jsonld").raise_for_status().json()["@context"]
book = answer["data"]["book"]
quads = jsonld.to_rdf({"@context": context, **book}, {"format": "application/n-quads"})
(HERE / "book.nq").write_text(quads)
print(json.dumps(book, indent=1, ensure_ascii=False))
print(quads)
```

## The triples

```
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/authors/59449d02-6002-4055-8aa4-46735a266bf9> <http://purl.org/dc/terms/description> "Wrote Dune." .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/authors/59449d02-6002-4055-8aa4-46735a266bf9> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <https://example.org/ns/library#Author> .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/authors/59449d02-6002-4055-8aa4-46735a266bf9> <http://www.w3.org/2004/02/skos/core#prefLabel> "Frank Herbert" .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436/parts/90cd0048-def9-4650-ac7c-08eca261cb55> <http://purl.org/ontology/bibo/chapter> "1"^^<http://www.w3.org/2001/XMLSchema#integer> .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436/parts/90cd0048-def9-4650-ac7c-08eca261cb55> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <http://purl.org/ontology/bibo/Chapter> .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436/parts/90cd0048-def9-4650-ac7c-08eca261cb55> <https://example.org/ns/library#note> <https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436/parts/aa3e10fd-4a43-428e-9fd5-eec267f517fc> .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436/parts/aa3e10fd-4a43-428e-9fd5-eec267f517fc> <http://purl.org/dc/terms/description> "A note." .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436/parts/aa3e10fd-4a43-428e-9fd5-eec267f517fc> <http://schema.org/text> "Arrakis." .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436/parts/aa3e10fd-4a43-428e-9fd5-eec267f517fc> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <https://example.org/ns/library#Note> .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436/parts/aa3e10fd-4a43-428e-9fd5-eec267f517fc> <http://www.w3.org/2004/02/skos/core#prefLabel> "Opening" .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <http://purl.org/dc/terms/description> "A desert planet and its spice." .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <http://purl.org/dc/terms/title> "Der Wüstenplanet"@de .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <http://purl.org/dc/terms/title> "Dune"@en .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <http://schema.org/author> "Frank Herbert" .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <http://schema.org/genre> <http://schema.org/Fiction> .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <http://purl.org/ontology/bibo/Book> .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <http://www.w3.org/2004/02/skos/core#prefLabel> "Dune" .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <http://www.w3.org/ns/adms#status> <https://example.org/ns/library/workflows/review/draft> .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <https://example.org/ns/library#chapter> <https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436/parts/90cd0048-def9-4650-ac7c-08eca261cb55> .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <https://example.org/ns/library#writtenBy> <https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/authors/59449d02-6002-4055-8aa4-46735a266bf9> .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <https://meaningfy.ws/ns/rdf-persistence#assignedTo> <https://idp.test/users/noor> .
<https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436> <https://meaningfy.ws/ns/rdf-persistence#assignedTo> <https://idp.test/users/rene> .
```
