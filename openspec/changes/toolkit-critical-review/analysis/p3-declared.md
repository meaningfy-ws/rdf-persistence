# P3 (declared): the specs, ADRs and architecture pages against P1 and P2

Pass P3, member M5, task 3.3. Pinned commit `1431881bb`; paths relative to the repository root,
docs paths relative to `docs/modules/ROOT/pages/` where the catalogue says so.

## Summary

**What the pass asked.** What do the specs, ADRs and architecture pages claim, and where do they
differ from the code (P1) and the history (P2)?

**What was done.** Every requirement of the living specs was placed in
[`requirements-catalogue.md`](requirements-catalogue.md): 341 requirements in 26 spec folders (25
`rp-*` capabilities with 338 requirements, and `soa-review` with 3). Each of the 187 P1 rows got its
spec and docs evidence; 63 rows were added for requirements no P1 row stated (Origin `P3`), and 27
rows from P2's dropped scope (Origin `P2`). The catalogue now holds 277 rows, each with a status
derived from its sources by D-4.

**Fix pass (D-12, after V2).** F-P3-011 recounted from page bodies (12 → 6 undocumented);
F-P3-015 restated as a map gap (5 of the 16 have a test elsewhere); P2 rows that cite only a no-go
marked (12); NFR-flexibility-02 restated; FR-persistence-91 lost its `D` and is `historical only`.

**The headline.** The declared and the built agree almost everywhere: 228 of 277 rows (82 %) are
`built, declared, documented`, and of the 341 requirements only three have no code behind them: a
manual release step and a documentation requirement, both by design, and a repository hook the
repository does not ship (F-P3-002). Every P1 capability row except
eight has a spec requirement; no P1 row is refuted outright. What the specs leave unsaid matters
more than what they contradict.

**Top five findings by severity.**

1. F-P3-005 (medium, security): no requirement says who may create a tenant; the create route checks
   no action, while `rp-access` says "anything not permitted SHALL be denied" before every handler.
2. F-P3-003 (medium): the catalogue port is not replaceable for session reads: `Session.catalogue`
   builds `SparqlCatalogue` itself, so P1's NFR-flexibility-02 ("an index-backed catalogue can
   replace the SPARQL one") is refuted in part.
3. F-P3-015 (low): 16 requirements have no row in the scenario map; 5 of them have a test mapped
   elsewhere, and for 6 with code no test was found.
4. F-P3-009 (low): P1's capability grouping (by module) differs from the 25 spec capabilities (by
   concern); one P1 capability spreads over up to four specs.
5. F-P3-002, F-P3-006, F-P3-007 (low): three contradictions, all between a doc or a spec and the
   repository's tooling, none in the library's behaviour.

**Unexpected.**

- The brief's "27 living specs" is the entry count of `openspec/specs/` (README.md included);
  `soa-review` is a spec folder without the `rp-` prefix (F-P3-014). The 341 count holds.
- No spec states the tenant listing (`GET /{tenant_segment}`), although it is a public route
  documented in `user-manual/tenants.adoc` (F-P3-010).
- Slot-level read access is neither declared nor built, yet P1B's FR-listing-05 says summaries are
  "limited to slots it may read" (F-P3-004).

**Limits of the pass.**

- `D` evidence is page level: a page counts when its section headings cover the behaviour
  (headings read for every page outside `background/`); the rows without a `D` were searched in
  page bodies too (fix pass). A `background/` page is not a `D` source: it is marked "not a
  commitment". A page that states a behaviour wrongly is caught only where a contradiction was checked.
- `C` evidence on P3 rows is a symbol found by grep or Serena plus the count of scenario-map rows;
  the code was read only to settle a disagreement (five places, named in the findings).
- The `H` status came from P2's table as given; M5 searched the living specs for each P2 row's key
  terms (`GraphQL`, `Oxigraph`, `PyPI`, `down-migration`, `metrics`, `commit policy`: no match) and
  did not re-read the archived changes.
- GitNexus was not used; Serena `find_symbol` and grep sufficed for the five checks.

## Status counts per capability (RISK-6)

Rows are counted under the first rp- spec they name. A row may state several requirements, and a
requirement may be stated by several rows.

| rp- spec | built, declared, documented | built, declared, undocumented | built, documented, unspecified | built only | declared, unbuilt | historical only | contradicts | Rows |
|---|---|---|---|---|---|---|---|---|
| `rp-access` | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 10 |
| `rp-aggregate-store` | 22 | 2 | 0 | 0 | 0 | 0 | 0 | 24 |
| `rp-catalogue` | 11 | 1 | 0 | 0 | 0 | 0 | 0 | 12 |
| `rp-developer-checks` | 6 | 0 | 0 | 0 | 0 | 0 | 2 | 8 |
| `rp-discussion` | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| `rp-events` | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 10 |
| `rp-file-store` | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| `rp-generation` | 21 | 0 | 0 | 0 | 0 | 0 | 0 | 21 |
| `rp-identity` | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| `rp-iri-policy` | 5 | 1 | 0 | 0 | 0 | 0 | 0 | 6 |
| `rp-messages` | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 6 |
| `rp-metamodel` | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 6 |
| `rp-observability` | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| `rp-package-boundaries` | 4 | 0 | 0 | 0 | 0 | 0 | 1 | 5 |
| `rp-prefix-registry` | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| `rp-reference-collections` | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 5 |
| `rp-release` | 2 | 0 | 0 | 0 | 1 | 0 | 0 | 3 |
| `rp-reverse-references` | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| `rp-schema-migrations` | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 7 |
| `rp-service-api` | 44 | 2 | 0 | 0 | 0 | 0 | 0 | 46 |
| `rp-settings` | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| `rp-tenancy` | 23 | 0 | 0 | 0 | 0 | 0 | 0 | 23 |
| `rp-testkit` | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 11 |
| `rp-uml-import` | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 9 |
| `rp-workflow` | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 10 |
| `soa-review` | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| none (`-`) | 0 | 0 | 3 | 8 | 0 | 27 | 0 | 38 |
| **All** | **228** | **6** | **3** | **8** | **2** | **27** | **3** | **277** |

Requirements per spec (for scale): rp-service-api 59, rp-generation 54, rp-testkit 31,
rp-developer-checks 26, rp-aggregate-store 22, rp-tenancy 16, rp-uml-import 16, rp-workflow 12,
rp-catalogue 11, rp-iri-policy 11, rp-access 9, rp-metamodel 8, rp-package-boundaries 8,
rp-reference-collections 8, rp-messages 7, rp-schema-migrations 7, rp-events 6, rp-observability 5,
rp-prefix-registry 5, rp-discussion 4, rp-identity 4, rp-release 3, rp-reverse-references 3,
soa-review 3, rp-settings 2, rp-file-store 1: 341.

The rows outside any spec: 8 `built only` (FR-session-06, NFR-interaction-capability-01,
NFR-maintainability-03, NFR-performance-efficiency-01, -03, -04, -05, NFR-security-06), 3 `built,
documented, unspecified` (FR-tenancy-04, FR-tenancy-10, NFR-security-08) and 27 `historical only`.
FR-persistence-91 is among the 27: its only page, `background/soa/decisions.adoc`, is marked
"Background, not a commitment" (`:5`), so it is no `D` source.

Of the 27 `historical only` rows, 12 cite only a no-go or a rejected option (marked "(no-go)" in
their evidence): FR-api-92, FR-api-93, FR-collaboration-91, FR-collaboration-92, FR-events-90,
FR-migrations-90, FR-observability-90, FR-operations-90, FR-tenancy-90, FR-tenancy-91,
FR-tenancy-92, FR-tenancy-93. They were never intended. Four more mix an intent with a no-go
(FR-api-90, FR-access-90, FR-api-91, FR-persistence-90). One P2 citation was wrong:
FR-collaboration-92 cited `delete-refuses-referenced/proposal.md:88-89`; the no-go is at `:50`.

The 6 `built, declared, undocumented` rows, after a search of page bodies (Grep) for each:
FR-iris-04, FR-service-07, FR-session-12, NFR-performance-efficiency-06,
NFR-performance-efficiency-07, NFR-security-01. Six rows first listed here are documented and moved:
FR-collaboration-02 (`howto/reference-collections.adoc:191`), FR-dependence-03
(`user-manual/store-and-read.adoc:742-744`), FR-files-02 (`user-manual/store-and-read.adoc:113`),
FR-transaction-03 (`architecture/data-flows.adoc:562-563`), FR-transaction-04
(`architecture/data-flows.adoc:570-579`), NFR-compatibility-04 (`architecture/generation.adoc:655-656`).

## P1 claims, confirmed or refuted

### Capability rows (RISK-2)

Of the 187 P1 rows, 179 gained a spec requirement, which confirms them as declared; 8 stay `built
only` (listed above), confirmed as built and unspecified. Two P1 rows are refuted in part, and their
evidence says so:

| P1 row | Verdict | Evidence |
|---|---|---|
| NFR-flexibility-02 "an index-backed catalogue can replace the SPARQL one" | refuted in part: reads do go through the `Catalogue` interface, but `Session.catalogue` builds `SparqlCatalogue` itself and offers no injection; the spec promises no replacement ("whose only adapter is SPARQL"). The row's Statement is restated to what is built; spec and code agree, so its status stays `built, declared, documented` | `rdf_persistence/persistence/services/session.py:666-669` (Serena `find_symbol`, Read); `rp-catalogue` "Reads that find aggregates go through the Catalogue" |
| FR-listing-05 "limited to slots it may read" | refuted in part: `readable_slots` always answers `None`, and no spec declares slot-level read access | `rdf_persistence/access/services/access.py:363-373`; grep of `openspec/specs` for slot-level read: no match |

`Session.find` going through the catalogue (P1A, area 2) was checked and holds:
`Session.find` returns `self.catalogue.walk(plan)` (`session.py:1139-1170`, Serena `find_symbol`).

### P1 findings a spec or the code settles

| Finding | Verdict | How it is settled |
|---|---|---|
| F-P1A-002 `open_session` defaults switch invariants off | not settled: no spec requirement names `open_session` defaults | - |
| F-P1A-003 session, transaction and unit of work check no access | confirmed, and declared: `Session.find` "SHALL ignore prohibitions"; access is decided in the collaboration and the routes | `rp-aggregate-store` "find filters through references"; `rp-reverse-references` "A session lists the referrers of a resource" ("a collaboration is the access-aware service") |
| F-P1A-004 property-level read access is a seam | confirmed; neither declared nor built; P2 lists it as dropped scope (FR-access-90) | `access.py:363-373`; P2 section 4 |
| F-P1A-006 shipped testkit holds test-run tooling | confirmed, and declared on purpose: twelve `rp-testkit` requirements and seven `rp-developer-checks` requirements specify the queue, planner and seed | `rp-testkit` "A project queues and selects its tests with the testkit" and eleven more (FR-testkit-05) |
| F-P1A-007 testkit imports `api` | confirmed, and allowed by the spec: "`testkit` MAY import any layer" | `rp-package-boundaries` "Layers import downward only" |
| F-P1A-008 SHACL only under `api` | confirmed and consistent: shape validation is declared for the service only | `rp-service-api` "One generic router serves every aggregate type" ("Bodies SHALL be validated with the generated shapes") |
| F-P1A-012 live events are single-process | confirmed; the spec is silent on scale-out, and P2 lists relay leases as dropped (FR-events-90) | P2 section 4 |
| F-P1A-013 message bus delivers in process, at most once | confirmed, consistent with the spec, which promises at-least-once only for the relay | `rp-messages` "One message per commit reaches observers along the class hierarchy"; `rp-events` "Events reach the bus at least once, in order per aggregate" |
| F-P1A-017 cursors are not signed | confirmed, consistent: the spec asks for an "opaque cursor" only | `rp-catalogue` "A cursor walks a listing without repeating or skipping" |
| F-P1A-021 a restore makes a new tenant id | confirmed, and declared | `rp-tenancy` "A tenant can be dumped and restored into a new tenant" |
| F-P1A-024 every commit costs an `ASK` | confirmed, and declared | `rp-aggregate-store` "Stale writes are refused" ("SHALL confirm the outcome with an `ASK`") |
| F-P1A-025 SPARQL parsing and JSON-LD under process-wide locks | confirmed; the JSON-LD lock is declared, the SPARQL one is not | `rp-service-api` "Concurrent requests never fail on the JSON-LD processor"; NFR-maintainability-03 `built only` |
| F-P1A-026 every port has a conformance suite | confirmed, and declared | `rp-testkit` "Adapters are tested against real containers" |
| F-P1A-027, F-P1B-007 no LLM, MCP or GraphQL | confirmed; GraphQL was intended and dropped (P2 FR-api-90); no spec declares any of them | grep of `openspec/specs` for `GraphQL`: no match |
| F-P1A-028 one store, one identity adapter, JWT | confirmed, and declared; the second store (Oxigraph) is dropped scope (P2 FR-persistence-90) | `rp-file-store`, `rp-identity` "Accounts are administered through the identity port" |
| F-P1A-029 P1A grouping differs from the feature areas | confirmed, and it differs from the spec capabilities too | F-P3-009 |
| F-P1A-030 404 when the caller can see nothing | confirmed, and declared | `rp-access` "Tenants without a grant stay hidden" |
| F-P1B-005 any caller with a token creates a tenant | confirmed in the code (`router.py:878-879`, `as_caller` only, Read); the specs are ambiguous on it | F-P3-005 |
| F-P1B-006 discussions, assignments, files, dump and application data have no route | confirmed, and declared that way: their requirements name the collaboration or the service kit, not a route; an application-data route is P2 dropped scope (FR-tenancy-92) | `rp-discussion` "A comment can be posted on any aggregate"; `rp-tenancy` "A tenant can be dumped and restored into a new tenant" ("The service kit SHALL …") |
| F-P1B-011 the move and batch routes gate on `read` | confirmed, and declared: the batch route is "under `read` on the tenant", each operation checked as its own route | `rp-service-api` "Several aggregates are written in one transaction" |
| F-P1B-012 reads in seven representations, writes in two | confirmed, and declared and documented | `rp-service-api` "Plain JSON by default, RDF serialisations on request"; `adr/adr-005-representations.adoc` |
| F-P1B-013 the EA path is one-way | confirmed, and declared: the converter reads the `.qea` "without creating, changing or leaving any file" | `rp-uml-import` "The model is read without change and the output is written whole or visibly not" |
| F-P1B-015 roles and workflow files are hand-written on the LinkML path | confirmed, and declared | `rp-workflow` "A workflow is defined in a file and validated" |
| F-P1B-020 the client output is TypeScript types only | confirmed; a client was intended and closed unbuilt (P2 FR-sdk-90) | `rp-generation` "TypeScript targets get the service's types" |
| F-P1B-022 a failed assignee release is logged and left | confirmed, and declared: the release "SHALL NOT undo [the grant change] when it fails", logged at ERROR | `rp-workflow` "Losing read access releases an assignment" |
| F-P1B-023 the stream re-reads access after a TTL | confirmed; the spec declares the filtering but no interval | F-P3-012 |
| F-P1B-025 routes are fixed at start-up | confirmed, and declared | `rp-service-api` "One generic router serves every aggregate type" |
| F-P1B-026 a tenant created over HTTP is always on `default` | confirmed, consistent with the spec ("`default` when none is named"; the HTTP body names none) | `rp-tenancy` "A tenant's database may live on another wired store" |

The other P1 findings (F-P1A-001, -005, -009, -010, -011, -014, -015, -016, -018, -019, -020, -022,
-023; F-P1B-001 to -004, -008 to -010, -014, -016 to -019, -021, -024, -027) are about structure,
size or cost; no spec requirement states or denies them, so P3 leaves them `open`.

## Contradictions

| Row | Reading A | Reading B | Kind |
|---|---|---|---|
| NFR-maintainability-08 | `rp-developer-checks` "Agents' shell commands do not poll": "The repository's Claude Code settings SHALL run a `PreToolUse` hook …" | `.claude/settings.json` has no `hooks` key; `AGENTS.md` says the hooks come from `meaningfy-core` and "this repository ships none of its own" | spec against code and doc |
| NFR-maintainability-14 | `rp-package-boundaries` "Layers import downward only" and `.importlinter:25-99`, `architecture/index.adoc:523`, `develop/index.adoc:41`: `entrypoints \| adapters > services > domain` | `AGENTS.md:49`: `entrypoints → services → adapters → domain`; alignment waits on #630 (P2 D9) | doc against spec and code |
| NFR-maintainability-06 | `develop/testing.adoc:104-108`: the nightly "leaves the slow tests out too" | `Makefile:289` `test-generator` selects `(unit or feature or integration)` without `not slow` (P2 D5, re-read) | doc against code |

P2's other drift rows were checked against the living specs where a spec covers them: D11
(`declined_moves`) and D20 (prefix refusals answer 422) agree with `rp-service-api` "The router
moves an aggregate along its workflow" and "The router serves a tenant's prefix declarations"; the
drift there is between the history and the current specs, not between specs and code. D14 is
F-P3-003. D1 (commit policy) is FR-persistence-91.

## Findings

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-P3-001 | The specs and the code agree: 338 of 341 requirements have code behind them; the three without are a manual release step, a documentation requirement and a repository hook (F-P3-002); and 222 of 277 catalogue rows are built, declared and documented | `requirements-catalogue.md` (status counts above, `python3 -c` count over the table: 228 of 277 after the fix pass); FR-release-03, FR-soa-review-01 | info | none | none: observation | open |
| F-P3-002 | A spec requirement names a repository hook that the repository does not ship | `rp-developer-checks` "Agents' shell commands do not poll"; `.claude/settings.json` (no `hooks`); `AGENTS.md` (Working here) | low | reword the requirement to name the `meaningfy-core` hook, or retire it from the spec | none | open |
| F-P3-003 | Session reads cannot use another catalogue adapter: `Session.catalogue` builds `SparqlCatalogue` with no injection point, so P1's NFR-flexibility-02 is refuted in part | `rdf_persistence/persistence/services/session.py:666-669` (Serena `find_symbol` `Session/find`, Read); `rp-catalogue` "Reads that find aggregates go through the Catalogue" | medium | inject the `Catalogue` into the session (P2 D14 names the open task 7.7) before an index adapter is planned | none | open |
| F-P3-004 | Slot-level read access is neither declared nor built, yet the summary listing passes through `readable_slots`, which always answers every slot | `rdf_persistence/access/services/access.py:363-373`; grep of `openspec/specs`: no slot-level read rule; FR-listing-05; P2 FR-access-90 | low | remove the seam or plan the capability; reword FR-listing-05 meanwhile | none | open |
| F-P3-005 | No requirement says who may create a tenant: the create route checks no action, only a consumer root validator can refuse, while `rp-access` says the check decides every route's action and denies what is not permitted | `rdf_persistence/api/entrypoints/router.py:873-879` (Read); `rp-access` "Access is decided per tenant and per aggregate"; `rp-service-api` "A consumer enforces its own rules on tenant writes"; confirms F-P1B-005 | medium | owner decision: declare the tenant-creation policy in `rp-access` (open, global role, or hook) and test it | low: MWBv2 may rely on a root validator today (unverified) | open |
| F-P3-006 | `AGENTS.md` states the opposite layer direction to the spec, the import contract and both architecture pages | `AGENTS.md:49-53`; `rp-package-boundaries` "Layers import downward only"; `.importlinter:26`; `architecture/index.adoc:523`; `develop/index.adoc:41` | low | settle #630 and align the losing side | none | open |
| F-P3-007 | The testing page says the nightly leaves slow tests out; `make test-generator`, which the nightly runs, does not | `develop/testing.adoc:104-108`; `Makefile:287-289`; P2 D5 | low | add `not slow` to `test-generator` or correct the page | none | open |
| F-P3-008 | Requirement altitude varies widely: some requirements state one function's detail (a tenant IRI as string or `URIRef`; a collaboration naming its tenant), while others state a whole route family | `rp-aggregate-store` "The tenant root is recognised whatever the IRI's type"; `rp-service-api` "A collaboration and a session name their tenant"; `rp-service-api` "One generic router serves every aggregate type" (59 requirements in one spec) | low | groom the low-altitude requirements into scenarios of their parent requirement (RISK-6) | none | open |
| F-P3-009 | P1's capability grouping (by module: session, catalogue, listing, kit, collections, collaboration) differs from the 25 spec capabilities (by concern): P1 `session` rows map to `rp-aggregate-store`, `rp-catalogue`, `rp-reverse-references` and `rp-tenancy`; `tenancy` rows to `rp-tenancy` and `rp-access`; `provenance` rows to `rp-messages`, `rp-metamodel` and `rp-events`; no P1 capability matches `rp-developer-checks`, `rp-package-boundaries`, `rp-release` or `rp-metamodel` | `requirements-catalogue.md` rp- spec column of FR-session-*, FR-tenancy-*, FR-provenance-*; P3 rows NFR-maintainability-05 to -16, FR-release-*, FR-schema-04 to -06 | low | P5 and P8 take the spec capabilities as the key and keep P1 names as aliases | none | open |
| F-P3-010 | Public behaviour with no spec: the tenant listing route, the context URL built from the service base, and six internal guarantees (heads in one query, lazy imports, SHACL off the loop, one-query listing pages, typed refusals, an invalid incoming event acked) | FR-tenancy-04, FR-tenancy-10, NFR-security-08, FR-session-06, NFR-performance-efficiency-01, -03, -04, -05, NFR-interaction-capability-01, NFR-maintainability-03, NFR-security-06 | low | declare the tenant listing and the `Host` rule in `rp-service-api`; leave the internal guarantees to tests | none | open |
| F-P3-011 | Six built and declared behaviours are on no docs page: the ownership rule that ignores IRI nesting, `id_source`, the tenant root as string or `URIRef`, the catalogue's time targets, a service freed by garbage collection, and the one escaping renderer for SPARQL (fix pass: the first count of twelve read headings only; a Grep of page bodies found six documented) | FR-iris-04, FR-service-07, FR-session-12, NFR-performance-efficiency-06, NFR-performance-efficiency-07, NFR-security-01; Grep of `docs/modules/ROOT/pages` outside `background/` for `nesting`, `id_source`, `URIRef`, `300 ms`/`95th`, `garbage`/`freed`, `escap`/`concatenat`: no page states them | low | document the public ones (`id_source`, the time targets, the SPARQL escaping rule); the rest may stay spec-only | none | open |
| F-P3-012 | The specs declare that the event stream respects access but not how soon a revoked grant takes effect; the code re-reads access after `access_ttl_seconds` | `rp-events` "Server-sent events respect access"; `rdf_persistence/api/entrypoints/sse.py:89-108` (F-P1B-023) | low | state the re-read interval in the requirement | none | open |
| F-P3-013 | D-4 has no status for a requirement met by a document or a manual step, so FR-soa-review-01 and FR-release-03 read `declared, unbuilt` though nothing is missing | FR-soa-review-01 (`background/soa/build-vs-reuse.adoc`); FR-release-03 (`.github/workflows/release.yaml:9-10`) | info | owner decision: accept the reading, or add a `declared, by process` status to D-4 | none | open |
| F-P3-014 | The spec store holds 25 `rp-*` capabilities and one `soa-review` folder, not 27 capabilities: the brief's 27 counts `README.md` | `ls openspec/specs` (27 entries, one a file); `python3 -c` count of `### Requirement:`: 338 in `rp-*`, 3 in `soa-review` | low | rename or archive `soa-review` so the living specs name only toolkit capabilities | none | open |
| F-P3-015 | 16 requirements have no row in the scenario map, a gap in the map, not always in the tests: 5 have a test mapped under another requirement or kept apart; 5 have no code to test (the hook, the manual release step, the three `soa-review` requirements); for the other 6 (slot name resolves to the application's slot, mutation on demand, coverage floor, lint selection, every test mapped, the release PR) no test was found | `tests/audit/scenario-map.csv` (`python3 -c` count per requirement). Tests found: `tests/generator/unit/test_ext_shacl.py:55` `test_the_identifier_slot_gives_no_property_shape` (mapped under `rp-generation` "LinkML is the single source of every model artefact") for "The identifier slot is never a property"; `tests/generator/unit/test_lock_adversarial.py:113` `test_two_slots_that_share_an_iri_give_the_same_lock_in_either_o…` (mapped under `rp-schema-migrations` "A schema change that stored data must follow needs a new version and a migration") for "Slots that share an IRI are locked apart"; `tests/generator/unit/test_hard_check.py:143` (`HardRule.TOOLKIT_SLOT_NAME`) for "An application slot does not take the name of a carried toolkit slot"; `tests/unit/tooling/test_check_docs.py:224`, `:234` for "Every docs link resolves to a page and an anchor"; the 11 rows under `rp-service-api` "A listing takes any of several IRIs" for `rp-catalogue` "Many aggregates are read by IRI". Search for the other 6: grep of `tests/` for the symbol or tool name | low | map the 5 tested requirements to their tests; add a test for the slot-name rule; leave process requirements at level `none` in the map | none | open |
