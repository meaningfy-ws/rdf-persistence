# Demo M1 of graphql-read-write, 2026-12-27

Run on the tutorial's service (`examples/toy-library`, copied) with GraphQL, writes and deletes on, commit `4f812af7c`, by the script below.

## Output

```text
## second terminal: follow the changes
## create
{"data":{"createBook":{"id":"https://example.org/library/libraries/32a91f8d-089a-44e2-a9ea-c857a1f85881/books/8f5cf03f-f9e8-4480-a385-a5838cd145d9","version":"3dce2e5c-91fc-4017-813d-37b9371dae88","label":"Dune"}}}
## read back with a typed condition
{"data":{"bookPage":{"total":1,"items":[{"id":"https://example.org/library/libraries/32a91f8d-089a-44e2-a9ea-c857a1f85881/books/8f5cf03f-f9e8-4480-a385-a5838cd145d9","label":"Dune","author":["Frank Herbert"]}]}}}
before: {"data":{"book":{"id":"https://example.org/library/libraries/32a91f8d-089a-44e2-a9ea-c857a1f85881/books/8f5cf03f-f9e8-4480-a385-a5838cd145d9","version":"3dce2e5c-91fc-4017-813d-37b9371dae88","label":"Dune","description":"A novel.","author":["Frank Herbert"],"workflow_status":"lib:review/draft"}}}
## update only the title
{"data":{"updateBook":{"version":"22c10bb1-9ca0-4289-bf2d-406449006c19","label":"Dune Messiah"}}}
after:  {"data":{"book":{"id":"https://example.org/library/libraries/32a91f8d-089a-44e2-a9ea-c857a1f85881/books/8f5cf03f-f9e8-4480-a385-a5838cd145d9","version":"22c10bb1-9ca0-4289-bf2d-406449006c19","label":"Dune Messiah","description":"A novel.","author":["Frank Herbert"],"workflow_status":"lib:review/draft"}}}
everything but label and version unchanged: true
## the same update with the old version
{"data":{"updateBook":null},"errors":[{"message":"Version conflict","path":["updateBook"],"extensions":{"problem":{"type":"https://example.org/library/problems/conflict","title":"Version conflict","status":409}}}]}
## delete
{"data":{"deleteBook":{"id":"https://example.org/library/libraries/32a91f8d-089a-44e2-a9ea-c857a1f85881/books/8f5cf03f-f9e8-4480-a385-a5838cd145d9"}}}
{"data":{"book":null},"errors":[{"message":"Not found","path":["book"],"extensions":{"problem":{"type":"https://example.org/library/problems/not-found","title":"Not found","status":404}}}]}
## what the second terminal showed
data: {"data":{"activities":{"id":"urn:uuid:0600064f-dc44-44d2-bcce-017c4db19b00","kind":"Add","changed":[{"id":"https://example.org/library/libraries/32a91f8d-089a-44e2-a9ea-c857a1f85881/books/8f5cf03f-f9e8-4480-a385-a5838cd145d9","version":"3dce2e5c-91fc-4017-813d-37b9371dae88","aggregate":{"id":"https://example.org/library/libraries/32a91f8d-089a-44e2-a9ea-c857a1f85881/books/8f5cf03f-f9e8-4480-a385-a5838cd145d9","version":"3dce2e5c-91fc-4017-813d-37b9371dae88","label":"Dune"}}]}}}
data: {"data":{"activities":{"id":"urn:uuid:5f00509f-f3a2-43aa-bd76-87a096179aae","kind":"Replace","changed":[{"id":"https://example.org/library/libraries/32a91f8d-089a-44e2-a9ea-c857a1f85881/books/8f5cf03f-f9e8-4480-a385-a5838cd145d9","version":"22c10bb1-9ca0-4289-bf2d-406449006c19","aggregate":{"id":"https://example.org/library/libraries/32a91f8d-089a-44e2-a9ea-c857a1f85881/books/8f5cf03f-f9e8-4480-a385-a5838cd145d9","version":"22c10bb1-9ca0-4289-bf2d-406449006c19","label":"Dune Messiah"}}]}}}
data: {"data":{"activities":{"id":"urn:uuid:2cbed4fe-d0e8-4c25-83f0-550257015ccb","kind":"Remove","changed":[{"id":"https://example.org/library/libraries/32a91f8d-089a-44e2-a9ea-c857a1f85881/books/8f5cf03f-f9e8-4480-a385-a5838cd145d9","version":null,"aggregate":null}]}}}
```

## Script

```bash
#!/usr/bin/env bash
# The demo of graphql-read-write, scenario M1: run from the toy-library folder.
set -u
BASE=http://127.0.0.1:8000
uv run python app.py >../server.log 2>&1 &
SERVER=$!
until curl -s -o /dev/null "$BASE/openapi.json"; do sleep 0.3; done
ADA=$(uv run python sign_token.py ada)
LIB=$(curl -s -o /dev/null -w '%header{location}' -X POST $BASE/libraries \
  -H "Authorization: Bearer $ADA" -H 'Content-Type: application/json' \
  -d '{"label": "Ghent", "root": {"description": "Books for all."}}')
gql() { # query, variables
  jq -n --arg q "$1" --argjson v "$2" '{query: $q, variables: $v}' |
    curl -s "$BASE$LIB/rp-graphql" -H "Authorization: Bearer $ADA" -H 'Content-Type: application/json' -d @-
}
echo "## second terminal: follow the changes"
curl -sN "$BASE$LIB/rp-graphql" -H "Authorization: Bearer $ADA" -H 'Content-Type: application/json' \
  -H 'Accept: text/event-stream' \
  -d '{"query": "subscription { activities { id kind changed { id version aggregate { id version ... on Book { label } } } } }"}' \
  >../follow.txt &
FOLLOW=$!
sleep 2
READ='query($i: ID!) { book(id: $i) { id version label description author workflow_status } }'
echo "## create"
OUT=$(gql 'mutation($b: BookInput!) { createBook(input: $b) { id version label } }' \
  '{"b": {"label": "Dune", "description": "A novel.", "author": ["Frank Herbert"]}}'); echo "$OUT"
ID=$(jq -r .data.createBook.id <<<"$OUT"); V1=$(jq -r .data.createBook.version <<<"$OUT")
echo "## read back with a typed condition"
gql '{ bookPage(where: {label: {contains: "dun"}}) { total items { id label author } } }' '{}'; echo
BEFORE=$(gql "$READ" "{\"i\": \"$ID\"}"); echo "before: $BEFORE"
UPDATE='mutation($i: ID!, $v: String!, $s: BookPatch!) { updateBook(id: $i, version: $v, set: $s) { version label } }'
echo "## update only the title"
OUT=$(gql "$UPDATE" "{\"i\": \"$ID\", \"v\": \"$V1\", \"s\": {\"label\": \"Dune Messiah\"}}"); echo "$OUT"
V2=$(jq -r .data.updateBook.version <<<"$OUT")
AFTER=$(gql "$READ" "{\"i\": \"$ID\"}"); echo "after:  $AFTER"
echo "everything but label and version unchanged: $(jq -n --argjson a "$BEFORE" --argjson b "$AFTER" \
  '($a.data.book | del(.label, .version)) == ($b.data.book | del(.label, .version))')"
echo "## the same update with the old version"
gql "$UPDATE" "{\"i\": \"$ID\", \"v\": \"$V1\", \"s\": {\"label\": \"Dune Messiah\"}}"; echo
echo "## delete"
gql 'mutation($i: ID!, $v: String!) { deleteBook(id: $i, version: $v) { id } }' "{\"i\": \"$ID\", \"v\": \"$V2\"}"; echo
gql "$READ" "{\"i\": \"$ID\"}"; echo
sleep 2
echo "## what the second terminal showed"
grep '^data' ../follow.txt
kill "$FOLLOW" "$SERVER"
```
