# Demo M1 of graphql-rest-coverage, 2026-12-29

**Result: pass.** All 11 requests of the When steps answered without an error, and each Then line holds.
This is the second run: the first had a mistake in its set-up, told under "The first run".

- Commit: `6ad40c683`, branch `feature/graphql-rest-coverage`.
- Service: the library fixture (`tests/fixtures/library`, through `tests/toy_service.py`) under uvicorn on
  `127.0.0.1:38493`, with `graphql` set to `enabled`, `allow_writes` and `allow_deletes`; every other
  setting at its default.
- Store: a real Fuseki 5.6.0, in a container of its own from the testkit's compose file. The file store and
  the identity provider are the testkit's fakes, so people have no display names.
- Machine load at the run (`uptime`): `10:34:42 up 18:56, 1 user, load average: 18.25, 18.64, 18.83`.

## Set-up, not part of the demo

Done over the HTTP API by a separate script, before the demo's client started.

| Person | Roles on the tenant | Origin of the role |
|---|---|---|
| `libby` | `librarian` | the model |
| `edda` | `editor` (read, modify, annotate) | added for the demo |
| `rene` | `reader` and `reviewer` | the model; `reviewer` is held only as an assignee |
| `autumn` | `author` (read, annotate) | added for the demo |
| `noor` | `reader` | the model |

- The book "Dune", with two titles, an author and a chapter: `libby` created it, `edda` changed its
  description, `libby` assigned it to `rene` and wrote an open comment on it.
- "Dune Messiah", which is a sequel of it and so refers to it.
- "Weeding shelf", a shelf with two members, "Old Atlas" and "Old Almanac".

## The Then lines

| Then | Result | What shows it |
|---|---|---|
| each step answers without an error | pass | No answer under a "Step" heading has `errors`, and each is HTTP 200 |
| an author who reads the book's comments does not see the reviewer's comment | pass | `autumn` is answered `total: 1`, the open comment only; `rene` is answered `total: 2`, with "The second chapter is weak." |
| the shelf and its members are gone | pass | `shelf`, `one` and `two` are each `null` with a 404 `not-found` problem; the errors of that check are the expected ones |

No call to the HTTP API: the demo's client counts each request it sends, by address, and sent 15, all
`POST` to the tenant's `rp-graphql`. The access log of the server holds the same 15 lines for the time of
the demo, and no other. 11 are steps and 4 are checks.

## The first run

The first run, a minute earlier on the same commit, had the same 11 steps without an error, but the
reviewer did not see their own comment: `caller_roles` was empty, and `rpComment` had answered `creator`
and `created` as `null`. The cause was the set-up. It had defined a second role `reviewer`, held without
an assignment, beside the model's own, which is held only by an assignee of the book (`relation: assignee`).
The service took both definitions, let the person comment, and did not count the role as held. For the second run the
extra definition was removed and `rene` was assigned to the book, on new data. The demo script changed in
one place: the editor's hand-over keeps the other assignees, as `rpAssign` replaces the whole set.

## The steps and the checks

In the order of the scenario. A "Step" belongs to a When line, a "Check" to a Then line, except the last,
which shows the book as the demo leaves it. The answers are whole.

### Step: the editor finds the book on a page

Caller: `edda`. HTTP 200.

```graphql
{ bookPage(where: {label: {in: "Dune"}}) { total items { id label } } }
```

Variables: `{}`

```json
{
 "data": {
  "bookPage": {
   "total": 1,
   "items": [
    {
     "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436",
     "label": "Dune"
    }
   ]
  }
 }
}
```

### Step: the editor opens the book and reads which actions are allowed

Caller: `edda`. HTTP 200.

```graphql
query($id: ID!) { book(id: $id) { id label version description workflow_status assigned_to
  chapters { number } written_by { label } allowed_actions held_roles } }
```

Variables: `{"id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436"}`

```json
{
 "data": {
  "book": {
   "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436",
   "label": "Dune",
   "version": "6504a982-2069-4d65-bc19-ac418234cd01",
   "description": "A desert planet and its spice.",
   "workflow_status": "review:draft",
   "assigned_to": [
    "https://idp.test/users/rene"
   ],
   "chapters": [
    {
     "number": 1
    }
   ],
   "written_by": {
    "label": "Frank Herbert"
   },
   "allowed_actions": [
    "read",
    "modify",
    "annotate"
   ],
   "held_roles": [
    "editor"
   ]
  }
 }
}
```

### Step: the editor reads who changed it and what refers to it

Caller: `edda`. HTTP 200.

```graphql
query($id: ID!) {
  rpHistory(id: $id, limit: 20) { next_offset items { kind who at } }
  rpReferrers(id: $id, with_label: true) { total hidden_count
    referrers { referrer_class referrer_slot referrer_label aggregate { id } } }
}
```

Variables: `{"id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436"}`

```json
{
 "data": {
  "rpHistory": {
   "next_offset": null,
   "items": [
    {
     "kind": "Add",
     "who": [
      "https://idp.test/users/libby"
     ],
     "at": "2026-12-29T09:34:40.711956Z"
    },
    {
     "kind": "Replace",
     "who": [
      "https://idp.test/users/edda"
     ],
     "at": "2026-12-29T09:34:40.927858Z"
    },
    {
     "kind": "Assignment",
     "who": [
      "https://idp.test/users/libby"
     ],
     "at": "2026-12-29T09:34:41.227787Z"
    }
   ]
  },
  "rpReferrers": {
   "total": 1,
   "hidden_count": 0,
   "referrers": [
    {
     "referrer_class": "Book",
     "referrer_slot": "sequel_of",
     "referrer_label": "Dune Messiah",
     "aggregate": {
      "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/f599d64b-543d-415e-9e85-6d5e8f6cb2ec"
     }
    }
   ]
  }
 }
}
```

### Step: the reviewer writes a comment for reviewers only

Caller: `rene`. HTTP 200.

```graphql
mutation($id: ID!, $comment: RpCommentRequest!) {
  rpComment(id: $id, input: $comment) { id creator created body_value comment_audience } }
```

Variables: `{"id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436", "comment": {"body_value": "The second chapter is weak.", "comment_audience": ["reviewer"]}}`

```json
{
 "data": {
  "rpComment": {
   "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/rp-comments/768649f4-6e3f-4d9e-a385-998068830a32",
   "creator": "https://idp.test/users/rene",
   "created": "2026-12-29T09:34:43.357045Z",
   "body_value": "The second chapter is weak.",
   "comment_audience": [
    "reviewer"
   ]
  }
 }
}
```

### Step: the editor takes the book

Caller: `edda`. HTTP 200.

```graphql
mutation($id: ID!) { rpTake(id: $id) { version ... on Book { assigned_to } } }
```

Variables: `{"id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436"}`

```json
{
 "data": {
  "rpTake": {
   "version": "7af0ca01-44a1-44ff-a1f2-5ea280181f01",
   "assigned_to": [
    "https://idp.test/users/edda",
    "https://idp.test/users/rene"
   ]
  }
 }
}
```

### Step: the editor reads who can be assigned

Caller: `edda`. HTTP 200.

```graphql
{ rpAssignable(limit: 20) { total caller names_read
  principals { principal display_name tenant_roles } } }
```

Variables: `{}`

```json
{
 "data": {
  "rpAssignable": {
   "total": 5,
   "caller": "https://idp.test/users/edda",
   "names_read": true,
   "principals": [
    {
     "principal": "https://idp.test/users/autumn",
     "display_name": null,
     "tenant_roles": [
      "author"
     ]
    },
    {
     "principal": "https://idp.test/users/edda",
     "display_name": null,
     "tenant_roles": [
      "editor"
     ]
    },
    {
     "principal": "https://idp.test/users/libby",
     "display_name": null,
     "tenant_roles": [
      "librarian"
     ]
    },
    {
     "principal": "https://idp.test/users/noor",
     "display_name": null,
     "tenant_roles": [
      "reader"
     ]
    },
    {
     "principal": "https://idp.test/users/rene",
     "display_name": null,
     "tenant_roles": [
      "reader",
      "reviewer"
     ]
    }
   ]
  }
 }
}
```

### Step: the editor hands the book to one of them

Caller: `edda`. HTTP 200.

```graphql
mutation($id: ID!, $version: String!, $people: [ID!]!) {
  rpAssign(id: $id, version: $version, assigned_to: $people) {
    id version ... on Book { assigned_to } } }
```

Variables: `{"id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436", "version": "7af0ca01-44a1-44ff-a1f2-5ea280181f01", "people": ["https://idp.test/users/rene", "https://idp.test/users/noor"]}`

```json
{
 "data": {
  "rpAssign": {
   "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436",
   "version": "417dedf0-b381-4fdb-bd07-33f6f19d3094",
   "assigned_to": [
    "https://idp.test/users/rene",
    "https://idp.test/users/noor"
   ]
  }
 }
}
```

### Step: the editor finds the book through search and reads its title in the same request

Caller: `edda`. HTTP 200.

```graphql
{ rpSearch(text: "spice planet", limit: 5) { next_offset
  items { iri type label aggregate { version ... on Book { label titles } } } } }
```

Variables: `{}`

```json
{
 "data": {
  "rpSearch": {
   "next_offset": null,
   "items": [
    {
     "iri": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436",
     "type": "Book",
     "label": "Dune",
     "aggregate": {
      "version": "417dedf0-b381-4fdb-bd07-33f6f19d3094",
      "label": "Dune",
      "titles": [
       {
        "@language": "de",
        "@value": "Der Wüstenplanet"
       },
       {
        "@language": "en",
        "@value": "Dune"
       }
      ]
     }
    }
   ]
  }
 }
}
```

### Step: the librarian finds the shelf

Caller: `libby`. HTTP 200.

```graphql
{ shelfPage { total items { id version label } } }
```

Variables: `{}`

```json
{
 "data": {
  "shelfPage": {
   "total": 1,
   "items": [
    {
     "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/shelves/2f251cc3-3941-43f8-a9b8-9e0fec126e7a",
     "version": "deab665a-5f85-4fb0-91ea-688e166e6d62",
     "label": "Weeding shelf"
    }
   ]
  }
 }
}
```

### Step: the librarian reads its members

Caller: `libby`. HTTP 200.

```graphql
query($id: ID!) { rpMembers(id: $id) { total items { id ... on Book { label } } } }
```

Variables: `{"id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/shelves/2f251cc3-3941-43f8-a9b8-9e0fec126e7a"}`

```json
{
 "data": {
  "rpMembers": {
   "total": 2,
   "items": [
    {
     "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/9be28111-2cac-40ea-a425-b019cc6f1dcd",
     "label": "Old Almanac"
    },
    {
     "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/ec426de7-318a-40a1-a961-0b28bef71c3a",
     "label": "Old Atlas"
    }
   ]
  }
 }
}
```

### Step: the librarian deletes the shelf with its members

Caller: `libby`. HTTP 200.

```graphql
mutation($id: ID!, $version: String!) {
  deleteShelf(id: $id, version: $version, cascade: true) { id } }
```

Variables: `{"id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/shelves/2f251cc3-3941-43f8-a9b8-9e0fec126e7a", "version": "deab665a-5f85-4fb0-91ea-688e166e6d62"}`

```json
{
 "data": {
  "deleteShelf": {
   "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/shelves/2f251cc3-3941-43f8-a9b8-9e0fec126e7a"
  }
 }
}
```

### Check: the author reads the book's comments

Caller: `autumn`. HTTP 200.

```graphql
query($id: ID!) { rpComments(id: $id) { total caller audience_roles caller_roles
  comments { id creator body_value comment_audience } } }
```

Variables: `{"id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436"}`

```json
{
 "data": {
  "rpComments": {
   "total": 1,
   "caller": "https://idp.test/users/autumn",
   "audience_roles": [
    "author",
    "editor",
    "librarian",
    "reader",
    "reviewer"
   ],
   "caller_roles": [
    "author"
   ],
   "comments": [
    {
     "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/rp-comments/8e3f7211-5594-4b91-9e19-26f25086c579",
     "creator": "https://idp.test/users/libby",
     "body_value": "On the reading list.",
     "comment_audience": null
    }
   ]
  }
 }
}
```

### Check: the reviewer reads the book's comments

Caller: `rene`. HTTP 200.

```graphql
query($id: ID!) { rpComments(id: $id) { total caller audience_roles caller_roles
  comments { id creator body_value comment_audience } } }
```

Variables: `{"id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436"}`

```json
{
 "data": {
  "rpComments": {
   "total": 2,
   "caller": "https://idp.test/users/rene",
   "audience_roles": [
    "author",
    "editor",
    "librarian",
    "reader",
    "reviewer"
   ],
   "caller_roles": [
    "reader",
    "reviewer"
   ],
   "comments": [
    {
     "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/rp-comments/8e3f7211-5594-4b91-9e19-26f25086c579",
     "creator": "https://idp.test/users/libby",
     "body_value": "On the reading list.",
     "comment_audience": null
    },
    {
     "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/rp-comments/768649f4-6e3f-4d9e-a385-998068830a32",
     "creator": "https://idp.test/users/rene",
     "body_value": "The second chapter is weak.",
     "comment_audience": [
      "reviewer"
     ]
    }
   ]
  }
 }
}
```

### Check: the shelf and its members are read again

Caller: `libby`. HTTP 200.

```graphql
query($shelf: ID!, $one: ID!, $two: ID!) {
  shelf(id: $shelf) { id } one: book(id: $one) { id } two: book(id: $two) { id } }
```

Variables: `{"shelf": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/shelves/2f251cc3-3941-43f8-a9b8-9e0fec126e7a", "one": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/9be28111-2cac-40ea-a425-b019cc6f1dcd", "two": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/ec426de7-318a-40a1-a961-0b28bef71c3a"}`

```json
{
 "data": {
  "shelf": null,
  "one": null,
  "two": null
 },
 "errors": [
  {
   "message": "Not found",
   "path": [
    "shelf"
   ],
   "extensions": {
    "problem": {
     "type": "https://example.org/library/problems/not-found",
     "title": "Not found",
     "status": 404
    }
   }
  },
  {
   "message": "Not found",
   "path": [
    "one"
   ],
   "extensions": {
    "problem": {
     "type": "https://example.org/library/problems/not-found",
     "title": "Not found",
     "status": 404
    }
   }
  },
  {
   "message": "Not found",
   "path": [
    "two"
   ],
   "extensions": {
    "problem": {
     "type": "https://example.org/library/problems/not-found",
     "title": "Not found",
     "status": 404
    }
   }
  }
 ]
}
```

### Check: the editor reads the book as the demo leaves it

Caller: `edda`. HTTP 200.

```graphql
query($id: ID!) { book(id: $id) { id label version assigned_to workflow_status } }
```

Variables: `{"id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436"}`

```json
{
 "data": {
  "book": {
   "id": "https://example.org/library/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/books/1ab1fb2b-dc19-4a47-bba4-ec6596090436",
   "label": "Dune",
   "version": "417dedf0-b381-4fdb-bd07-33f6f19d3094",
   "assigned_to": [
    "https://idp.test/users/rene",
    "https://idp.test/users/noor"
   ],
   "workflow_status": "review:draft"
  }
 }
}
```

### Summary

```text
steps with an error: none
steps run: 11
search holds the book: [{'version': '417dedf0-b381-4fdb-bd07-33f6f19d3094', 'label': 'Dune', 'titles': [{'@language': 'de', '@value': 'Der Wüstenplanet'}, {'@language': 'en', '@value': 'Dune'}]}]
author's comments hold the reviewer's: False 1 seen
reviewer's comments hold it: True 2 seen
shelf and members after the delete: {'shelf': None, 'one': None, 'two': None}
requests per address, all of this client's:
   15 POST http://127.0.0.1:38493/libraries/08eaf98a-c071-4688-ac4a-fb454201ef5c/rp-graphql
```

## The demo script

Run as `python demo.py GRAPHQL_URL FOLDER_OF_TOKEN_FILES`, with one token file for each person.

```python
"""The demo M1 of graphql-rest-coverage: one GraphQL client, no other address.

uv run --no-sync python temp/acceptance/demo.py GRAPHQL_URL FOLDER_OF_TOKEN_FILES
"""

import json
import sys
from collections import Counter
from pathlib import Path

import httpx

URL, SECRET = sys.argv[1], Path(sys.argv[2])
requests: Counter[str] = Counter()
client = httpx.Client(
    timeout=60, event_hooks={"request": [lambda r: requests.update([f"{r.method} {r.url}"])]}
)
step_errors: dict[str, bool] = {}


def ask(title: str, who: str, query: str, step: bool = True, **variables: object) -> dict:
    """Send one GraphQL request as ``who`` and print it with its whole answer."""
    token = (SECRET / f"{who}.token").read_text()
    answer = client.post(
        URL,
        json={"query": query, "variables": variables},
        headers={"Authorization": f"Bearer {token}"},
    )
    body = answer.json()
    print(f"### {'Step' if step else 'Check'}: {title}\n\nCaller: `{who}`. HTTP {answer.status_code}.\n")
    print(f"```graphql\n{query}\n```\n")
    print(f"Variables: `{json.dumps(variables, ensure_ascii=False)}`\n")
    print(f"```json\n{json.dumps(body, indent=1, ensure_ascii=False)}\n```\n")
    if step:
        step_errors[title] = answer.status_code != 200 or "errors" in body
    return body.get("data") or {}


# When an editor opens a book and reads which actions are allowed
found = ask(
    "the editor finds the book on a page",
    "edda",
    '{ bookPage(where: {label: {in: "Dune"}}) { total items { id label } } }',
)
book = found["bookPage"]["items"][0]["id"]
ask(
    "the editor opens the book and reads which actions are allowed",
    "edda",
    "query($id: ID!) { book(id: $id) { id label version description workflow_status assigned_to\n"
    "  chapters { number } written_by { label } allowed_actions held_roles } }",
    id=book,
)
# And reads who changed it and what refers to it
ask(
    "the editor reads who changed it and what refers to it",
    "edda",
    "query($id: ID!) {\n"
    "  rpHistory(id: $id, limit: 20) { next_offset items { kind who at } }\n"
    "  rpReferrers(id: $id, with_label: true) { total hidden_count\n"
    "    referrers { referrer_class referrer_slot referrer_label aggregate { id } } }\n}",
    id=book,
)
# And a reviewer writes a comment for reviewers only
secret = ask(
    "the reviewer writes a comment for reviewers only",
    "rene",
    "mutation($id: ID!, $comment: RpCommentRequest!) {\n"
    "  rpComment(id: $id, input: $comment) { id creator created body_value comment_audience } }",
    id=book,
    comment={"body_value": "The second chapter is weak.", "comment_audience": ["reviewer"]},
)["rpComment"]
# And the editor takes the book, then hands it to someone from the list of assignable people
taken = ask(
    "the editor takes the book",
    "edda",
    "mutation($id: ID!) { rpTake(id: $id) { version ... on Book { assigned_to } } }",
    id=book,
)["rpTake"]
people = ask(
    "the editor reads who can be assigned",
    "edda",
    "{ rpAssignable(limit: 20) { total caller names_read\n"
    "  principals { principal display_name tenant_roles } } }",
)["rpAssignable"]
other = next(p["principal"] for p in people["principals"] if p["tenant_roles"] == ["reader"])
ask(
    "the editor hands the book to one of them",
    "edda",
    "mutation($id: ID!, $version: String!, $people: [ID!]!) {\n"
    "  rpAssign(id: $id, version: $version, assigned_to: $people) {\n"
    "    id version ... on Book { assigned_to } } }",
    id=book,
    version=taken["version"],
    # the whole set: the editor's place goes to the other, whoever else has the book stays
    people=[p for p in taken["assigned_to"] if p != people["caller"]] + [other],
)
# And the editor finds the book again through search and reads its title in the same request
hits = ask(
    "the editor finds the book through search and reads its title in the same request",
    "edda",
    '{ rpSearch(text: "spice planet", limit: 5) { next_offset\n'
    "  items { iri type label aggregate { version ... on Book { label titles } } } } }",
)["rpSearch"]["items"]
# And a librarian deletes a shelf with its members
shelf = ask(
    "the librarian finds the shelf",
    "libby",
    "{ shelfPage { total items { id version label } } }",
)["shelfPage"]["items"][0]
members = ask(
    "the librarian reads its members",
    "libby",
    "query($id: ID!) { rpMembers(id: $id) { total items { id ... on Book { label } } } }",
    id=shelf["id"],
)["rpMembers"]["items"]
ask(
    "the librarian deletes the shelf with its members",
    "libby",
    "mutation($id: ID!, $version: String!) {\n"
    "  deleteShelf(id: $id, version: $version, cascade: true) { id } }",
    id=shelf["id"],
    version=shelf["version"],
)

# Then
THREAD = (
    "query($id: ID!) { rpComments(id: $id) { total caller audience_roles caller_roles\n"
    "  comments { id creator body_value comment_audience } } }"
)
threads = {
    who: ask(f"the {name} reads the book's comments", who, THREAD, step=False, id=book)["rpComments"]
    for who, name in (("autumn", "author"), ("rene", "reviewer"))
}
seen = {who: [c["id"] for c in t["comments"]] for who, t in threads.items()}
gone = ask(
    "the shelf and its members are read again",
    "libby",
    "query($shelf: ID!, $one: ID!, $two: ID!) {\n"
    "  shelf(id: $shelf) { id } one: book(id: $one) { id } two: book(id: $two) { id } }",
    step=False,
    shelf=shelf["id"],
    one=members[0]["id"],
    two=members[1]["id"],
)
ask(
    "the editor reads the book as the demo leaves it",
    "edda",
    "query($id: ID!) { book(id: $id) { id label version assigned_to workflow_status } }",
    step=False,
    id=book,
)

print("### Summary\n\n```text")
print("steps with an error:", [title for title, bad in step_errors.items() if bad] or "none")
print("steps run:", len(step_errors))
print("search holds the book:", [h["aggregate"] for h in hits if h["iri"] == book])
print("author's comments hold the reviewer's:", secret["id"] in seen["autumn"], len(seen["autumn"]), "seen")
print("reviewer's comments hold it:", secret["id"] in seen["rene"], len(seen["rene"]), "seen")
print("shelf and members after the delete:", gone)
print("requests per address, all of this client's:")
for address, count in requests.items():
    print(f"  {count:3} {address}")
print("```")
```
