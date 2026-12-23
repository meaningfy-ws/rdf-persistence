# Spike: GraphDB as the second store (task 1.2)

> Carried on 2026-12-22 from `feature/second-store` at `bdb8ab832` (PR #1200, which PR #1201 replaces),
> unchanged below this note. It was run under the old `second-store` PLAN (GraphDB with streaming,
> in git at `eb4fb2537`): "task 1.2", "task 1.3", "D-8", "OQ-3", "OQ-4" and "DEC-1" are that
> PLAN's ids, not this EPIC's.

Date 2026-12-22. One container of `ontotext/graphdb:10.8.14`, and our own Fuseki 5.6.0
(`rdf-persistence-test/fuseki:5.6.0`) for comparison. Ports on 127.0.0.1, random host port,
test-only credentials. Probe scripts: `.worktrees/second-store-spike/temp/scripts/` (not
committed). They use a throwaway `GraphDbStore` subclass of `SparqlProtocolStore`, so the requests
are the ones the library builds.

## Verdict

| Point | Result | In short |
|---|---|---|
| S-1 | pass | create 204, existing 409, drop 204, missing 404 |
| S-2 | pass | only the named graph is replaced |
| S-3 | pass | the suite's own text fails at run time and nothing is applied |
| S-4 | pass | streamed out, chunked in, one blank node |
| S-5 | pass | 404 for all five requests |
| S-6 | **fail** | `STRUUID()` in the migration's rotation gives one token to every graph |
| S-7 | **fail** | a started answer cut by the timeout: with `identity`, a 200 with a well-formed, partial result; with gzip, the probe saw a 503 whose body does not decode |
| S-8 | licence pass (with notes for the owner); measured | non-production use is allowed; no licence file |
| S-9 | pass | 401 anonymous and wrong password |
| S-10 | pass | 200 of 200 rounds: exactly one applied |
| S-11 | pass | ruleset `empty` adds nothing |
| S-12 | recorded | the drop succeeds and the database stays gone on both |

**A fail of S-6 or S-7 stops the EPIC by the rule of task 1.2.** Both may have a fix (below); that
is the owner's decision (OQ-4 for S-6).

Besides the points, all 22 cases of `store_conformance.CASES` passed on GraphDB with the throwaway
subclass, and on Fuseki. They use the whole-bytes quads members and do not cover S-6's or S-7's
failures.

## What the adapter needs

| Operation | Request | Status and media type seen |
|---|---|---|
| create | `PUT /repositories/{id}`, `Content-Type: text/turtle`, body below | 204; existing id 409 `REPOSITORY EXISTS: ...` |
| drop | `DELETE /repositories/{id}` | 204; missing 404 `Unknown repository: {id}` |
| list | `GET /repositories`, `Accept: application/sparql-results+json` | 200, SPARQL results; the name is the `id` binding |
| query | `POST /repositories/{id}`, `application/sparql-query` or a form | 200 `application/sparql-results+json` or `text/turtle`; bad text 400 `MALFORMED QUERY: ...` |
| update | `POST /repositories/{id}/statements`, `application/sparql-update` | 204; bad text 400; run-time failure 500 |
| graph put | `PUT /repositories/{id}/rdf-graphs/service?graph=<iri>`, `text/turtle` | 204 |
| export | `GET /repositories/{id}/statements`, `Accept: application/n-quads` | 200 `application/n-quads;charset=UTF-8`, `transfer-encoding: chunked` |
| import | `POST /repositories/{id}/statements`, `Content-Type: application/n-quads` | 204 |

The protocol half's status mapping (404 to gone or `NotFound`, 409 to `Conflict`, 400 to
`BadQuery`, other to `StoreUnavailable`) needs no override.

Do not use `/rest/repositories` for drop: `DELETE` of a missing id answers **200** there, and a
create of an existing id answers 400. Its list is JSON (`[{"id": ..., "type": "graphdb", "state":
"INACTIVE", ...}]`).

**Ruleset:** `empty`. **Configuration document, verbatim** (`%s` is the repository id):

```turtle
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix rep: <http://www.openrdf.org/config/repository#> .
@prefix sr: <http://www.openrdf.org/config/repository/sail#> .
@prefix sail: <http://www.openrdf.org/config/sail#> .
@prefix graphdb: <http://www.ontotext.com/config/graphdb#> .

[] a rep:Repository ;
    rep:repositoryID "%s" ;
    rdfs:label "" ;
    rep:repositoryImpl [
        rep:repositoryType "graphdb:SailRepository" ;
        sr:sailImpl [
            sail:sailType "graphdb:Sail" ;
            graphdb:ruleset "empty" ;
            graphdb:disable-sameAs "true"
        ]
    ] .
```

**Auth setup** (S-9): basic auth. Security is off at first start and is switched on over REST. The
fixture or compose service needs a step after start. A way to set it at boot was not looked for.

## S-1 Repository create, list, drop: pass

Ids `sspike-t-{32 hex}` and `sspike-system`.

```
PUT /repositories/sspike-t-860d2468cfd9473586ce880f1732ffb6 -> 204
PUT /repositories/sspike-system -> 204
PUT /repositories/sspike-t-860d...  (again) -> 409 'REPOSITORY EXISTS: repository already exists: sspike-t-860d...'
GET /repositories (Accept sparql-results+json) -> 200
    head.vars [uri, id, title, readable, writable]; one binding per repository
DELETE /repositories/sspike-t-860d... -> 204
DELETE /repositories/sspike-t-860d...  (again) -> 404 'Unknown repository: sspike-t-860d...'
GET /repositories -> 200, bindings []
```

## S-2 Graph Store PUT: pass

Graphs before: `<.../g?x=1&y=2#z>` "old", `<.../other>` "elsewhere", `<.../g?x=1>` "prefix-twin".

```
PUT /repositories/{id}/rdf-graphs/service?graph=http%3A%2F%2Fexample.org%2Fg%3Fx%3D1%26y%3D2%23z -> 204
after: g?x=1 "prefix-twin" | g?x=1&y=2#z "new" | other "elsewhere"
```

## S-3 Atomicity: pass

`LOAD` of a local file **is allowed** by the server, so the suite's own text is valid evidence.
OQ-3 is not raised.

```
INSERT DATA {first} ; LOAD <file:///tmp/exists.ttl>        -> 204; first applied: true; loaded: 1
INSERT DATA {first} ; INSERT DATA {other}                  -> 204; first applied: true
INSERT DATA {first} ; LOAD <file:///nonexistent/none.ttl>  -> 500 '/nonexistent/none.ttl (No such file or directory)'
                                                              first applied: false
log: [WARN] o.e.r.r.s.SailUpdate exception during update execution:
     java.io.FileNotFoundException: /nonexistent/none.ttl (No such file or directory)
```

## S-4 Whole-repository N-Quads: pass

```
GET /repositories/{id}/statements, Accept application/n-quads -> 200, transfer-encoding: chunked
  <.../a> <.../p> "bonjour"@fr <.../g1> .
  <.../a> <.../p> "7"^^<http://www.w3.org/2001/XMLSchema#integer> <.../g1> .
  _:genid2dbe... <.../p> <.../b> <.../g2> .
  _:genid2dbe... <.../p> "x" <.../g2> .
POST .../statements, transfer-encoding: chunked, chunk sizes [4, 16, 105356, 105376, 105113, 263],
  0.2 s apart; the two `_:blank1` lines are 3000 lines apart, cuts inside lines and inside the label -> 204
  g2: 1 distinct subject, 2 triples; graphs g1, g2, pad isomorphic to what was sent; default graph 0 triples
POST of the export itself into an empty repository -> 204, the same quads, one blank node
```

Streaming at size: 300,000 quads imported in 3.7 s as one chunked body; export first byte after
0.06 s, all after 1.42 s (920,251 bytes on the wire, gzip).

## S-5 Dropped repository: pass

Query (both forms), update, graph `PUT`, export, import (empty and chunked): each
`-> 404 'Unknown repository: {id}'`.

## S-6 Evaluation against Fuseki: fail

Same data in both, same text sent to both.

| Form | Answer on GraphDB and Fuseki |
|---|---|
| date filter (`store_conformance.py:95-105`) | pass on both: only `2021-01-01` |
| three escape texts (`:84-92`) | pass on both: come back as sent |
| history: paths, sub-select with an unbound start first (`outbox.py:41`) | same 7 rows, activities a2, a3 |
| relayed since: dateTime in mixed zones, one non-time mark (`outbox.py:69`) | same 7 rows, activities a2, a3 |
| `NOT EXISTS` in `FILTER`, stale markers (`tenant_sweep.py:57`) | same markers left |
| `COALESCE` listing by modified, else created (`listing_query.py`) | same 21 triples, total 4, order book4, book3, book1 |
| language filter, search (`search_query.py`) | same 3 roots in the same order: book1, book4, book3 |
| `NOW()` mark | a zoned `xsd:dateTime` on both |
| `STRUUID()` rotation in a migration (`step_operations.py:45`) | **differs** |

The difference:

```
migration request (operations() joined with ';'), 4 version triples:
  graphdb tokens '5147de68-20cd-42e7-a793-8fa1267909df' x4     distinct 1 of 4
  fuseki  tokens '991b5b97-...', '00c3a6f1-...', ...           distinct 4 of 4
```

Reduced, one update on 4 graphs. The baseline is:

```
DELETE {...} INSERT { GRAPH ?g { ?g <urn:v> ?new } }
WHERE { GRAPH <urn:stamps> { <urn:s> <urn:stamp> "1" } GRAPH ?g { ?g <urn:v> ?old }
        FILTER (?g != <urn:stamps>) BIND (STRUUID() AS ?new) }
```

| Variant (all keep the `FILTER` unless said) | GraphDB distinct | Fuseki distinct |
|---|---|---|
| baseline | 1 of 4 | 4 of 4 |
| stamp pattern after `GRAPH ?g` | 1 of 4 | 4 of 4 |
| `DELETE` left out | 1 of 4 | 4 of 4 |
| `BIND (CONCAT(STRUUID(), SUBSTR(STR(?g), 1, 0)) AS ?new)` | **4 of 4** | 4 of 4 |
| without the ground stamp pattern | 4 of 4 | not run |
| without the `FILTER` | 4 of 4 | not run |

The same rewrites on the real `operations()` text of the migration (`_ROTATION` changed in the probe,
the whole request sent, 4 version triples):

| `_ROTATION` | GraphDB | Fuseki |
|---|---|---|
| as it is | 1 of 4 | 4 of 4 |
| stamp pattern after `GRAPH ?rp_graph` | 1 of 4 | 4 of 4 |
| `BIND (CONCAT(STRUUID(), SUBSTR(STR(?rp_graph), 1, 0)) AS ?rp_new)` | **4 of 4** | 4 of 4 |

On every run of the second table no old token was left, each token was 36 characters, the stamp was
`2` and the 4 titles were renamed.

SPARQL 1.1 asks for a fresh value on each call, so this is a GraphDB defect. The `SELECT` forms and
the updates without a ground pattern or `FILTER` that were tried are not affected. Effect: after a
migration every aggregate has the same version token. Guards are per graph, so they still hold, but
the repository states that no two graphs share a new token
(`tests/unit/migrations/test_migration_files_adversarial.py:560`). The adapter cannot fix it
(DEC-1). Possible ways, both the owner's: the `CONCAT` form in the service's `_ROTATION` (worked on
both stores here; the test suite was not run with it), or accept the difference.

## S-7 `query_within`: fail

The protocol dataset is honoured (`graphs=[in]`, data also in graph `out`):

```
SELECT ?o { ?s ?p ?o }                         -> ['in']
SELECT ?g ?o { GRAPH ?g { ?s ?p ?o } }         -> ['in']
SELECT ?o { GRAPH <out> { ?s ?p ?o } }         -> []
... FROM <out> FROM NAMED <out> ...            -> ['in', 'in']
```

The `timeout` form field stops the evaluation. What the client sees depends on whether the answer
has started:

```
aggregate over a cross product, timeout=3
    -> 503 'Query interrupted: Query evaluation took too long' after 3.0 s; query_within: QueryRefused
steady rows (12,341 solutions), timeout=3, Accept-Encoding identity
    -> 200, chunked body ENDS NORMALLY with 861 rows after 3.0 s; JSON, XML (closed) and CSV alike
       log: [ERROR] TupleQueryResultView Query interrupted
    5 repeats: 861 rows, 3.008 to 3.014 s
steady rows, Accept-Encoding gzip (httpx's default)
    -> 503 with a body that does not decode (DecodingError); query_within: StoreUnavailable
```

**Repository setting `graphdb:throw-QueryEvaluationException-on-timeout`** (Sail config; the name is
in the image's repository templates and the 10.8 page
<https://graphdb.ontotext.com/documentation/10.8/configuring-a-repository.html>, which says it
"Controls whether GraphDB returns only partial results, or an error and no results upon reaching a
timeout"). Two repositories, `"false"` and `"true"`; `GET /rest/repositories/{id}` showed each value
held. `timeout=3`:

| When the cut comes | Encoding | `false` | `true` |
|---|---|---|---|
| nothing to send yet (aggregate) | identity, gzip | 503 `Query interrupted...` | the same |
| 56 rows found, then a long scan | identity, gzip | 503 `Query interrupted...`, no rows | the same |
| 861 rows found, answer started | identity | **200, 861 rows, ends normally** | **the same** |
| 861 rows found | gzip | 503, body does not decode | the same |

So the setting changed nothing in these runs. An error comes only while the answer has not started
(the first two rows, and `query_within` then raises `QueryRefused`). After the start there is no
error with `identity`, with either value.

A partial result that looks complete is not "cut off with an error", so **the S-7 verdict stays
fail**. No request parameter other than `timeout` was tried. On Fuseki the streamed request gives a
200 ending in `##  ****  Incomplete results  ****  ##`.

Possible way (not built, not tested, the owner's): the adapter keeps its own clock and raises
`QueryRefused` when the answer took `timeout_seconds` or longer. The cut happens server side only
after that time, so the client's time is not shorter (seen: 3.008 s and more).

## S-8 Image and licence: licence pass, with notes

- Image `ontotext/graphdb:10.8.14`, digest
  `sha256:506096f8b30c44994d457551f668fa1283596cfc7098bdb915f9b6b708ec2f44`, 858 MB on disk,
  server `GraphDB/10.8.14 RDF4J/4.3.15`, Java 11.
- No licence file, key or account: the log says `License configuration: Embedded license`,
  `Product: GRAPHDB_LITE`, `Licensee: Freeware`, `Expiry date: none`, `Max CPU cores: 1`.
- Start until `/rest/repositories` answers: 10.7 s with the default heap (memory 1.95 GiB at start,
  4.16 GiB after the probes; the JVM took max heap 15 GB on this 62 GB host); with
  `GDB_HEAP_SIZE=1g`: 13.7 s and 1.10 GiB, two runs. The compose service should set the heap.

Licence text. Source in the image: `/opt/graphdb/dist/doc/ONTOTEXT_LICENSE_AGREEMENT.txt`;
current online version (it differs, and Art. 24 of the image text lets Ontotext amend it from that
URL): <https://graphdb.ontotext.com/LICENSE-GraphDB.txt>. Both say:

> (ii) first usage of the Licensed Software by Licensee (the "Effective Date")

> Licensee shall use the free version of the Licensed Software (GraphDB Free) only for
> non-production purposes (development, staging, testing). Any production usage of GraphDB Free is
> explicitly prohibited. (Art. 3.3)

Vendor page <https://graphdb.ontotext.com/documentation/10.8/set-up-your-license.html>: "The Free
Edition is free to use and does not require a license. This is the default mode in which GraphDB
will start." Licensing page (10.8): "supports a limit of two concurrent queries".

So local container test runs are allowed. For the owner:

1. The agreement takes effect by first use, without signature. **This spike's runs are such a
   use.** It runs one year and renews by itself (Art. 4).
2. The online version has a new Art. 21 "Software Analyses": for Free users Ontotext "may compile
   statistical and other information related to the performance, operation and use of the Software"
   and use and publish it in aggregated form. The image text has no such article. Whether this
   image sends anything was not checked.
3. Art. 3.1 and 11 forbid offering it as a service or redistributing it. A consumer of the toolkit
   cannot use Free in production (Art. 3.3).
4. Only the 10.x line runs without registration. The vendor page for 11.x: "Starting from GraphDB
   11.0, GraphDB Free is no longer automatically distributed with GraphDB ... you must first request
   a free license".

**Maintenance:** not established. 10.8.14 was released 5 May 2026
(<https://graphdb.ontotext.com/documentation/10.8/release-notes.html>) and is the newest 10.x tag
on Docker Hub; its notes say "We recommend everyone to upgrade (if not already on GraphDB 11)".
The current line is 12.0.0 (Hub, 15 Dec 2026). No published end-of-support date was found.

## S-9 Basic auth: pass

```
GET  /rest/security -> 200 'false'
PATCH /rest/security/users/admin {"password": "..."} -> 200
POST /rest/security  body true -> 200
anonymous GET /rest/repositories, GET /repositories, POST /repositories/none -> 401 'Unauthorized'
GET /rest/repositories with the old password -> 401
GET /rest/repositories with the new password -> 200
```

All later points ran with security on.

## S-10 Two guarded commits at once: pass

The text is `write_request.replace_parts` + `request_text`: `INSERT { marker } WHERE { graph at
version } ; ... marked operations ... ; DELETE { marker }`. 200 rounds, two connections released by
a barrier, both on the same version.

```
rounds where the requests overlapped and exactly one applied: 200 of 200
answers: 204 to all 400 requests; markers left: 0
```

The loser also gets 204 and changes nothing, as the guard form expects. `test_session.py`'s
rendezvous cases were not run on GraphDB.

## S-11 Inference and default graph: pass

`rdf:type` in graph `data`, two `rdfs:subClassOf` in graph `schema`:

```
SELECT ?g ?s ?p ?o { GRAPH ?g {...} }   -> the 3 inserted quads
LIST_GRAPHS (the sweep's)               -> data, schema
export                                  -> the 3 quads, graphs data and schema
SELECT ?s ?p ?o { ?s ?p ?o }            -> 3 rows: without GRAPH the default graph is the union of the named graphs
```

## S-12 Cut import, then drop (recorded)

200,000 quads sent as chunks, the body never ended.

| Case | GraphDB | Fuseki |
|---|---|---|
| connection closed, database kept | 0 quads at 0 s and at 10 s | 0 at 0 s, **200000 at 10 s** |
| connection closed, drop at once | 204 in 0.12 s; gone at +1 s and +15 s (404) | 200; gone at +1 s and +15 s |
| drop while the request is open | 204 in 0.16 s; the sender then gets a broken pipe; gone | 200; the sender then gets `200 OK` for the ended body; gone |

The drop succeeds and the database stays gone on both. Fuseki commits what arrived of a cut chunked
body when the cut falls between lines.

## Other observations for the adapter

- GraphDB compresses larger answers when asked (`Accept-Encoding: gzip`, httpx's default). This
  breaks `query_within` today: `[query_within graphdb LIMIT 200] httpx.DecodingError`. It rebuilds
  an `httpx.Response` from the decoded body with the original `content-encoding` header
  (`sparql_protocol.py:200-205`).
- The server allows `LOAD <file:...>` of files inside its container.
- Free edition: two concurrent queries, one core. Not measured under parallel test load.

## Re-spike of S-6 and S-7: unfinished, stopped

Run after the owner's first answer (a), then stopped on 2026-12-22 when the owner chose Oxigraph
instead. **Neither verdict above is changed.** Not verified by a checker. Probe scripts and logs:
`.worktrees/second-store-spike/temp/` (not committed); that worktree also holds the uncommitted
throwaway edits to `step_operations.py` and `sparql_protocol.py` used by the probes.

- **S-6 rewrite** (interim report only, no log kept here): with the `CONCAT` form, tokens were all
  distinct at 4 and at 500 graphs, in 5 of 5 runs, on both stores. The migration tests with the
  rewrite: **not confirmed**.
- **S-7 adapter clock** (`re_s7_graphdb3.log`, `re_s7_fuseki2.log`): in the cells read, no cut
  answer came back before `timeout_seconds` on the client's clock, and the clock reported none as
  success. GraphDB also dropped some requests within milliseconds
  (`RemoteProtocolError`, mapped to `StoreUnavailable`; up to 7 of 24 in a cell). The GraphDB matrix
  was **not completed**.
- **GraphDB stopped answering** every query, a two-row one too, once during the second S-7 pass and
  was restarted (`threads.txt` is a thread dump). The later `wedge` probes that tried to reproduce it
  were **not finished**; their cause is unknown.

## Not run

- The exact streamed `HttpAdapter` members of D-8 (they do not exist yet); S-4 used httpx directly.
- A boot-time way to switch security on.
