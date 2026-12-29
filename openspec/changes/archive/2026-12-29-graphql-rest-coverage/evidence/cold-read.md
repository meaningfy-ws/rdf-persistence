# Cold read: `howto/graphql.adoc`

Documentation step, 2026-12-29. Two fresh readers, each with the page and nothing else, worked the changed
sections on paper; no service was called. The first read 6d51be52f, the second eb2b2ac12. Between them an
adversarial reader checked 6d51be52f against the code: no Critical, three Warnings, all mended. Lines are of
the commit each reader read.

## First reader

| Task | Result | Stuck | Mended |
|---|---|---|---|
| Hand a book over | Stuck for some callers | Blocks: the example names no condition, and an assignee is often refused. Blocks: with a right on this book only, no place gives a colleague's IRI | Yes: who may assign, `rpTake` and `rpDrop` for the others, where the IRI comes from |
| List who can be assigned | Done | Slows: when a role does not count | Yes |
| Read a book as RDF in Python | Done | Slows: a refused query ends in a `KeyError`, an unknown book in a `TypeError` | Yes: the script prints the refusal |
| One more level | Done | Slows: a part has no query of its own | No, in issue 1324 |
| A null and an interface | Done | Misleads: a null may be a refused or protected value | Yes |
| Who can read the names | Done | Misleads: two addresses read as the full list | Yes: a link to the full list |

Of three contradictions, two were mended: the `base` that need not answer, and the `null` of a protected
`assigned_to`. The third, two fragments that need aliases, is in issue 1324.

## Second reader

| Task | Result | Stuck | Mended |
|---|---|---|---|
| Hand a book over, as two kinds of caller | Done | Misleads: "if `assigned_to` was `null`, send the new one alone" stands before its warning. Slows: the example fits a book nobody else has | Yes, both |
| List who can be assigned | Done | Slows: two points on what a role gives | No, in issue 1324 |
| Read a book as RDF in Python | Done | Misleads: a refusal with another status than 200 raises first. Misleads: a partly refused answer prints less and says nothing | Yes, both |
| A null field | Done | Slows: how to tell the cases apart | No, in issue 1324 |
| Who can read the names | Done | Slows: that no setting closes the public names while GraphQL is on | No, in issue 1324 |

Nothing blocks the second reader. The last four sentences were mended after that read and were not read by a
third one; the page test and runs of the script cover them.
