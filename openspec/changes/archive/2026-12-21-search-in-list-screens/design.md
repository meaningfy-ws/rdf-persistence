# Design: a listing matches one text in any of several string slots

> Derives from: EPIC `search-in-list-screens` (proposal.md), DEC-1 to DEC-3; #992, #880.
> Capability `rp-service-api`. SMALL, one stage, after `listing-queries` stage 2 merges (RISK-2).

## Context

A list screen needs a count, pages and a column sort while its search box is active; `rp-search`
gives none (DEC-1). The listing gives all three, but `~` reads one slot. This change adds
`q=<text>&q_in=<slot>,<slot>`, joined to the other filters by AND, so `total`, paging, sort, cursor
and access work as they do.

### Anchors (develop 875155c58; Read, Grep)

| Anchor | What holds there |
|---|---|
| `persistence/services/listing.py:_root_patterns` | Part of `condition_patterns`, which `Session.matches`, `aggregate_reads` and the commit guard also render through. The proposal names it; the new condition goes elsewhere ([D-2](#d-2)). |
| `listing.py:Listings.plan`, `_contains`, `_slot` | Builds the plan; checks a `~` slot; resolves a family listable slot or raises `BadQuery`. The file is at its size ceiling (`test_module_size.py` `CEILINGS`). |
| `any_of_patterns.py` | Any-of conditions kept apart in `ListPlan.any_of` (`listing-queries` D-7): the pattern to copy. |
| `listing_query.py:_condition_parts`, `plan_terms` | Feed `MATCHING`: count, page, keyset walk and stream. |
| `list_parameters.py:http_list_request`, `PARAMETERS`, `_split` | HTTP-only parameters, taken out before filters are read; REST and MCP use it. In `library_interface.READING`: a generator input. |
| `scope_guard.py:_asked_predicates` | Predicates a plan filters by, refused when the caller may not read them. |
| `cursor.py:fingerprint` | Ties a cursor to its listing; `position_after` raises `BadQuery` otherwise. |
| `api/entrypoints/aggregate_openapi.py:_query_parameters` | Declares each slot's `=` and `<slot>~` parameter, paging, `id`, `fields`, `cursor`, `sort`, `absent`. |
| Typed client | openapi-typescript over the served document (`howto/typescript-client.adoc`): no client code changes. |
| `rdf_persistence_generation/checks/hard.py:warning_problems` | Warns for a listable slot named `fields` or `cursor`. |
| `api/entrypoints/problems.py:BAD_QUERY` | `BadQuery` answers `400 bad-query`, as every listing filter refusal does. |
| `tests/perf/store/test_catalogue_budgets.py` | 1,226 books with `label` and `description`; medians asserted, p95 recorded. |

## Goals and non-goals

Goals: `q`/`q_in` on every aggregate listing (REST, `ListRequest`, OpenAPI and so the typed
client; the MCP list call through the same `http_list_request`); its refusals; the docs answer to
#992. Non-goals: the proposal's no-gos; `q` without `q_in` meaning every text slot; a text length
limit (`~` has none).

## Decisions

<a id="d-1"></a>**D-1: request and plan.** `ListRequest` gains `match_text` (string) and
`match_slots` (string, multivalued); `ListPlan` gains `plan_match_any` (alias `match_any`, range
`Condition`, multivalued, inlined as list): one contains condition per slot, same text, any of
which holds. Reusing `Condition` (over a new class) reuses the cursor dump and the guard loop.

<a id="d-2"></a>**D-2: rendering.** New module `persistence/services/text_match.py` renders
`match_any` as `FILTER EXISTS { VALUES ?root_qp { <p1> <p2> } ?root ?root_qp ?root_q . FILTER
(CONTAINS(LCASE(STR(?root_q)), LCASE("text"))) }`, terms through `core.domain.sparql.term`
(P-0041). `listing_query._condition_parts` appends it when `match_any` is set. One `EXISTS` gives one
row per root and no unbound variable. A listing without `q` renders today's text (the term-models
golden is unchanged).

<a id="d-3"></a>**D-3: resolving `q_in`.** `text_match.py` takes `Listings._contains` as a function,
used by `~` and `q_in`. `Listings.plan` resolves each name through `_slot` and that function.
listing.py ends at or under its ceiling, which is lowered. A refusal names the slot and `q_in`: no
listable slot, not a string, language strings, a dotted path.

<a id="d-4"></a>**D-4: the HTTP form.** `q` and `q_in` join `PARAMETERS`. `q` once, non-empty;
`q_in` once or repeated, each value split on commas, stripped, distinct in order sent (`q_in=a,b`
per DEC-2, `q_in=a&q_in=b` as openapi-fetch sends an array). `BadQuery`, so `400 bad-query` (Q-1):
`q` twice, `q=`, `q` alone, `q_in` alone, an empty name.

<a id="d-5"></a>**D-5: access.** `_asked_predicates` yields each `match_any` predicate with the
listed family, so a hidden `q_in` slot is refused as a filter on it is.

<a id="d-6"></a>**D-6: cursor.** `fingerprint` hashes `match_any` sorted, as `any_of`: another
text or slot set refuses the cursor; the same slots in another order do not.

<a id="d-7"></a>**D-7: OpenAPI.** A class with a `<slot>~` parameter gets `q` (string, `minLength`
1) and `q_in` (array of an enum of exactly those slots, `minItems` 1, form, explode); a class with
none gets neither.

<a id="d-8"></a>**D-8: reserved names.** `warning_problems` also warns for `q` and `q_in`.
`RESERVED` in `schema_structure.py` is unchanged (`listing-queries` RISK-7).

<a id="d-9"></a>**D-9: docs.** `howto/summaries-lookup-and-streams.adoc`: a "Choose the call" row
and section `[#list-screen]` "Which route serves a list screen" (the listing with `q` for a list
screen; `rp-search` for relevance across classes, no total, DEC-1). `reference/http-api.adoc`,
`questions.adoc`, `:page-checked:`, CHANGELOG *Added*.

## Anti-patterns

| Do not | Because |
|---|---|
| Render `match_any` through `condition_patterns` or `_root_patterns` | Rules, `Session.find` and the commit guard would read an HTTP-only filter (`listing-queries` D-7). |
| Build the match as `\|\|` over `OPTIONAL` patterns | Rows multiply per optional value and unbound variables enter the filter ([D-2](#d-2)). |
| Grow listing.py and raise its ceiling | The size guard allows only lowering a ceiling ([D-3](#d-3)). |

## Error matrix

| Input | Answer |
|---|---|
| `q=f&q_in=label,description` | roots whose label or description holds "f", any case; each counted once |
| with `sort`, paging, `cursor`, `fields`, `id`, other filters | each as without `q`; AND |
| `q_in=label&q_in=description` / `q_in=label,label` | as `label,description` / as `label` |
| `q=`, `q` twice, `q` alone, `q_in` alone, `q_in=label,` | 400 bad-query |
| `q_in`: no listable slot, non-string, language strings, path | 400 bad-query naming the slot |
| `q_in` slot the caller may not read | refused as a filter on it is |
| cursor with another `q` or `q_in` | 400 bad-query |
| text with quotes or SPARQL | matched as text |
| subclass root lacking one slot | matches on the slots it has |

## Risks

- **RISK-1, cost** (low, medium). A perf test times a page of 100 with `q` over `label,description`
  and with `label~`, in one run; asserts the `q` median at most 2× the `~` median (an assumed
  bound); records both. Over: back to the planner.
- **RISK-2, `listing-queries` s2.** It edits the same files; the stage starts after its merge and
  re-anchors (tasks.md, stage start).
- **RISK-3, a slot named `q` or `q_in`** loses its HTTP equality filter. Accepted: [D-8](#d-8)
  warns, the CHANGELOG says so.

## Migration

Additive: optional slots; a listing without `q` plans, renders, fingerprints and costs as before.

## Test strategy

Succeeds: `q` over two slots lists and counts either match, paged and sorted, in-process and on
Fuseki; every matrix refusal answers 400; guard, cursor and OpenAPI see the filter; cost within
RISK-1. Fails: a double count; `q` alone listing everything; a hidden slot probed; a cursor
surviving a changed `q`; a listing without `q` changing its text. Each is a red-first test in
tasks.md (unit, generator, integration, perf). No test is moved or rewritten.
