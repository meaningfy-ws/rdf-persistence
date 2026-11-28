# Q&A record: listing-curie-filter

Secondary input, never groomed. The planner ran as a subagent and could not ask; each question
below carries the planner's recommendation, taken as a provisional answer (`DEC-n (provisional:
Q-n)` in the EPIC). The developer's answers replace them.

## Round 1 (provisional, 2026-11-28)

| Q | Question | Options | Recommended, taken provisionally |
|---|---|---|---|
| Q-1 | How do the tests make the toy answer a compact status, as MWB2's service does? | (a) the toy schema declares a prefix over its review workflow's states; (b) unit tests only, on a hand-built context; (c) a second toy schema | (a): one realistic red test through the real route; cost: nine test lines and the toy's generated files change (RISK-1). DEC-6 |
| Q-2 | Does `Session.find` (and a membership rule) expand CURIEs too, or only the HTTP listing? | (a) HTTP listing only; (b) every caller of `Listings.plan` | (a): the compact form is the HTTP API's wire form; in-process callers hold full IRIs from the generated models, and the context lives in the API layer. DEC-4 |
| Q-3 | A value with an undeclared prefix (`foo:bar`): matched as written, or 400? | (a) matched as written, 200 with what matches; (b) 400 `bad-query` "unknown prefix" | (a): `foo:bar` is a valid absolute IRI, and the write path stores it as written; the filter must read a value as a write reads it. DEC-5 |
| Q-4 | Does the OpenAPI say a filter on an IRI slot takes a compact IRI? | (a) one sentence in the description of each IRI-slot equality filter; (b) nothing, docs page only | (a): the client generator and readers see it where they look; the parameter schema is unchanged. DEC-7 |

## Round 1: the developer's answers (2026-11-28, through the coordinator)

Q-1 to Q-4 accepted as recommended: (a) each. DEC-4 to DEC-7 are no longer provisional.

On Q-3 the developer remarked: "if there is an unknown prefix we are not able to parse it then,
are we?" The answer, now in `design.md` (Decisions, DEC-5's rationale): we do not need to.
`foo:bar` is a syntactically valid absolute IRI (scheme `foo`), which cannot be told apart from
`urn:x`. The JSON-LD context leaves it as written on write, so filter and write agree and the
value round-trips. A 400 would need a scheme allow-list (a heuristic) and would refuse values the
write path accepts. Added: an error-matrix row, the spec scenario "an undeclared prefix
round-trips" and TC-3b.

The developer signed off the scenarios.

## Test-scenario interview (answered by the planner from the issue and the code)

What the change must prove: the compact status a read answers, sent back as a filter, lists that
aggregate; the full IRI still does; the same holds for a reference slot and at the end of a path;
an unknown prefix, a `urn:` and an `http:` IRI are matched as written; a value with no colon is
still 400; text, enum, contains and absent filters are untouched; the read's compaction and the
filter's expansion agree for every prefix of the context.

## Risk interview (R-0002, answered by the planner)

What outside could change: a pyld upgrade or a context-generator change could make compaction and
expansion disagree; the consumer could declare a prefix that a slot term shadows. Who is hurt: a
client filtering by what it read gets an empty list, silently. What we do: one round-trip test
over every prefix of the toy context. What we accept: a CURIE stored literally as an IRI by an
in-process write is no longer found by that CURIE over HTTP (RISK-2).
