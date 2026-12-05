> Derives from: EPIC `catalogue-port` (proposal.md); needs served (AGENTS.md D-12): rdf-persistence #647 and #493, mapping-workbench-v2 #224 and #220. Decisions: DEC-1 to DEC-11 (proposal.md), D-1 to D-21 and RISK-1 to RISK-11 (design.md), Q-1 to Q-26 (inputs/qa.md).

Every task: the failing test first, in the tier named (`tests/unit`, `tests/feature`,
`tests/integration`, `tests/e2e`, `tests/perf`), seen red for the reason the test names; narrow
checks `uv run pytest <file>` and `make lint`; task gate `make lint check-quality` once, after
the edited test files are green (P-0049). Commit body `Refs: catalogue-port <task> <D-n>`.
Builders never commit, never run `make generate` or `uv sync` in a shared worktree, never run by
hand `make test`, `make test-fast`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`, and never wait with `tail --pid`, `tail -f … | grep -m1` or `timeout`; the
lead runs the full lanes (`make check-all`, `make test-containers` when adapters change,
`make test-perf` for stage 4) once per stage before its PR and once after the fix pass. Each
stage is one PR into `develop`; the stages are released together (DEC-11).

**`rp-manifest.json` inputs.** A task marked **[manifest]** edits an input of an
`rp-manifest.json` (`model/technical/**` YAML, `rp_core.yaml`, `schema_structure.py`, the
generator package, the toy schema): until `make generate` runs every pytest session in that
worktree stops. Its builder works in its own worktree, runs `make generate` there after each
edit, and the regenerated code goes into the task's commit. No two [manifest] tasks run at once.

**New code in new modules** ([D-16](design.md#d-16)): new logic goes into new modules;
`listing.py`, `session.py`, `router.py`, `documents.py` and `openapi.py` gain only the calls into
them, and a task that still grows one raises its ceiling in its own diff (`module-size-and-layers`
DEC-3).

**Scenario map.** Every test a task adds, renames or removes gets its row in
`tests/audit/scenario-map.csv` in the same task; each scenario of `specs/` is named by at least
one row by the end of its stage (`make check-map`).

## 0. Before the stages

- [x] 0.1 Wait for `framing-and-context-fixes` to merge into `develop` before stage 2 starts (its
  pyld lock, RISK-8); stages 0 and 1 may start before. Branch each stage from `develop`.
- [x] 0.2 Lead: `make reindex`, then GitNexus impact on `ListPlan`, `Session.page`,
  `Session.find`, `Session.graphs_with`, `items_of`, `DocumentApi.members` and the listing handlers; a HIGH or CRITICAL
  goes to the developer before stage 1.
- [x] 0.3 Lead: no release is cut from `develop` while stages 1 to 3 are merged and stage 4 is
  not (DEC-11); tell whoever cuts releases, and note it in the stage PRs.

## 1. Stage 0: the timing spike (DEC-10, RISK-1)

- [x] 1.1 Tier `tests/perf` (helper, no test): a data builder for 1,226 aggregates writing RDF
  straight to the store against the toy schema, plus two-language label and description triples,
  a code string, six string slots, two references and two owned parts; the perf guard reuses it
  ([the timing spike](design.md#spike)).
- [x] 1.2 The probe `evidence/probes/probe_catalogue_timing.py`: measurements (a) to (g) of
  [the timing spike](design.md#spike), median and p95 of 20 runs after 3 warm-ups, on the Fuseki test container; (e) times
  lookup's two reads together ([D-17](design.md#d-17)); (g) a full keyset walk; (h) jena-text on
  `fuseki_b`, smoke test first, set up, queried per field and skipped on any failure as
  [the timing spike](design.md#spike) says (Q-23).
- [x] 1.3 Run it; write `evidence/spike-timing.md` with the numbers and the verdict against DEC-9.
  By hand, the same measurements on the demo with the first consumer, as context only.
- [x] 1.4 Lead: if (c)+(d) or (g) misses DEC-9, record it in `evidence/spike-timing.md`, tell the
  developer, and continue unchanged (DEC-10, Q-20); the EPIC B todo (7.3) gets the numbers.

## 2. Stage 1: the port, parity, many by IRI, the public read

- [x] 2.1 **[manifest]** The plan models ([D-4](design.md#d-4)) in `model/technical/persistence/`;
  `make generate`. No test of its own; 2.2 covers it. (Stage 1 part only: `ListCursor` comes with
  4.1, `LookupPlan` with 5.1; D-19's generator warning on a listable slot named `fields` or
  `cursor` comes with 3.1, which touches the generator's checks. D-33 S1-10.)
- [x] 2.2 Tiers `tests/unit` (on a fake store) and `tests/integration` (the queries on Fuseki):
  the `Catalogue` protocol and `SparqlCatalogue` in services over the `Store` port
  ([D-1](design.md#d-1) to [D-3](design.md#d-3)). Spec: `rp-catalogue` "Reads that find
  aggregates go through the Catalogue", "One aggregate read by IRI is answered by the store".
- [x] 2.3 No new tier: `Session.page` and `Session.find` delegate to the Catalogue
  ([D-2](design.md#d-2)); the existing listing and `find` tests pass unchanged (port parity).
- [x] 2.4 Tiers `tests/unit` (the parser) and `tests/feature` (the route): any-of-IRIs `id=`
  ([D-9](design.md#d-9)), parsed in the new request-parser module with HTTP-only reserved names
  ([D-19](design.md#d-19), RISK-7), its cap and refusals (error matrix), and its OpenAPI
  parameter. Spec: `rp-catalogue` "Many aggregates are read by IRI", `rp-service-api` "A listing
  takes any of several IRIs", "Reserved listing parameters bind HTTP listings only", the `id`
  part of "The contract shows…".
- [x] 2.5 Tiers `tests/unit` and `tests/integration`: the public read by slot value
  `kit.aggregates_with` ([D-15](design.md#d-15), DEC-7, Q-17), in `graph` projection: failing first
  `test_two_aggregates_sharing_a_subject_each_keep_it` (the setup of
  `tests/unit/persistence/test_listing_query.py:378`; RISK-11); tenant `read` check, hidden
  aggregates left out, generated objects answered, an unknown slot refused naming slot and class
  (error matrix). Spec: `rp-catalogue` "Aggregates are read by slot value".
- [x] 2.6 Tier `tests/feature`: access for stage 1's reads: other tenant, Prohibition, outsider,
  nothing counted (DEC-8, [D-2](design.md#d-2), [D-9](design.md#d-9), [D-15](design.md#d-15)).
  Spec: `rp-catalogue` "What the caller may not read is neither listed nor counted".
- [x] 2.7 Tier `tests/unit`: the per-caller readable-slots seam ([D-18](design.md#d-18), Q-19,
  RISK-10): one function every new read takes its slot set from; today it answers all listable
  slots.
- [x] 2.8 Tiers `tests/unit` (`tests/unit/api/test_collection_members_route.py`, on the
  `FakeStore`) and `tests/integration` (the `graph` projection on Fuseki), after 2.1 to 2.4: a
  members page reads its slice in one query ([D-21](design.md#d-21), #493). Tests, their reasons
  and the rewritten test:
  [inputs/amendment-493.md](inputs/amendment-493.md#how-a-test-proves-one-query-for-the-page).
  Failing first: `test_a_members_page_sends_as_many_queries_for_one_item_as_for_five`,
  `test_a_page_past_the_end_reads_no_graphs`,
  `test_two_members_sharing_a_subject_each_keep_it` (RISK-11, Q-26),
  `test_each_member_item_is_the_document_its_read_answers`,
  `test_a_reader_granted_only_the_collection_and_members_gets_its_page`; on Fuseki,
  `test_the_graph_projection_gives_each_root_its_whole_graph`. Rewritten:
  `test_a_member_deleted_between_the_heads_and_its_graph_is_skipped`. Every other members test passes
  unchanged. Docs: *The cost of a page* in `howto/reference-collections.adoc` (4 queries beyond the
  walk, 2 past the end; D-34). No spec delta (no client-visible change).

## 3. Stage 2: annotations and summaries (after 0.1)

- [x] 3.1 **[manifest]** Tiers `tests/generator/unit` (the hard checks) and `tests/unit` (reading
  the marks): `rp_summary` and `rp_lookup` in `rp_core.yaml` `RpAnnotation`, read in
  `schema_structure.py`, refused where the spec says ([D-5](design.md#d-5)); `make generate`.
  Spec: `rp-metamodel` "A class marks its summary and lookup slots".
- [x] 3.2 **[manifest]** No test of its own: the toy schema `tests/fixtures/library/books.yaml`
  carries the marks the scenarios name, one set per class (marks are schema-wide); `make generate`:

  | Class | Marks |
  |---|---|
  | `Book`, `Author` | none (defaults) |
  | `Loan` | `rp_summary` on `lends` and `description` (`slot_usage`) |
  | `Magazine` | `rp_summary` on `description`; `SpecialIssue` inherits it |
  | `Pamphlet` | `rp_lookup` on `description` |
  | `Term` (new, `rp_path: terms`) | `label` a language string by `slot_usage`; a new language-string slot `definition` marked `rp_lookup` |

  First check that `make generate` accepts the `label` range override; if it refuses, `Term`
  keeps `label` and gains one language-string slot with `slot_uri` `rdfs:label` instead, and the
  lead tells the developer. The marks refused at generation (`id` or `published` marked
  `rp_lookup`, `chapters` marked either) and "a slot named cursor" use throwaway schemas inside
  their tests, not this fixture.
- [x] 3.3 Tiers `tests/unit` and `tests/integration`: summary items, the SELECT of summary slots
  and one framing per page with the body's own context ([D-6](design.md#d-6),
  [D-7](design.md#d-7)); summary equals full body for a language-tagged slot, a compact IRI and a
  multivalued slot. Spec: `rp-catalogue` "A summary carries…", "A summary value equals…".
- [x] 3.4 Tiers `tests/unit` (the parser) and `tests/feature` (the route): `fields=`
  ([D-8](design.md#d-8)): empty gives the default, unknown or unlistable names are
  `400 bad-query`, JSON-LD is 406. Spec: `rp-service-api` "A listing answers summaries on request".
- [x] 3.5 Tier `tests/unit` (the OpenAPI document): `fields`, a per-class summary schema by
  `$ref`; its size before and after recorded in the PR (RISK-6). Spec: `rp-service-api` "The
  contract shows…" (summary part).
- [x] 3.6 Tier `tests/feature`: access for summary listings: a hidden aggregate is neither listed
  nor counted (DEC-8, [D-6](design.md#d-6)). Spec: `rp-catalogue` "What the caller may not
  read…" (summary part).

## 4. Stage 3: cursor and stream

- [x] 4.1 **[manifest]** `ListCursor` in `model/technical/persistence/`
  ([D-11](design.md#d-11)); `make generate`. No test of its own; 4.2 covers it.
- [x] 4.2 Tiers `tests/unit` (the cursor) and `tests/integration` (the keyset on Fuseki): the
  keyset order and cursor ([D-10](design.md#d-10) to [D-12](design.md#d-12)), on summary
  listings only (Q-18): opaque, bound to its canonical query, refused with `offset`, on a
  full-body listing, when tampered with and after a schema change; IRI-valued sort keys compared
  as text; `next_cursor`, `total` and `offset` on each page. Spec: `rp-service-api` "A listing
  pages by cursor".
- [x] 4.3 Tier `tests/integration`: the cursor walk under a create and a delete between pages
  neither repeats nor skips an item present throughout ([D-10](design.md#d-10), RISK-4). Spec:
  `rp-catalogue` "A cursor walks a listing…".
- [x] 4.4 Tiers `tests/unit` and `tests/feature`: the NDJSON stream ([D-13](design.md#d-13)):
  first page read before answering (a failure there is 503), paged inside, stops on client
  disconnect, refuses `limit`, `offset` and `cursor`, aborts on a later store failure, equals the
  concatenated cursor pages. Spec: `rp-service-api` "A listing streams every match as NDJSON",
  the modified "Plain JSON by default…", `rp-catalogue` "The stream gives every match".
- [x] 4.5 Tier `tests/feature`: access for the cursor and the stream (DEC-8,
  [D-13](design.md#d-13), RISK-9).
- [x] 4.6 Tier `tests/unit` (the OpenAPI document) and `tests/feature` (negotiation): `cursor`,
  `next_cursor` and the `application/x-ndjson` answer of the aggregate listing; the tenant
  listing and the members route still refuse NDJSON ([D-13](design.md#d-13)). Spec:
  `rp-service-api` "The contract shows…" (cursor and stream part).

## 5. Stage 4: lookup, the perf guard, docs

- [x] 5.1 **[manifest]** `LookupItem` and `LookupPage` in
  `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` ([D-7](design.md#d-7),
  [D-14](design.md#d-14), [D-17](design.md#d-17)); `make generate`. No test of its own.
- [x] 5.2 Tiers `tests/unit` (ranking and label rule) and `tests/integration` (the queries on
  Fuseki): the lookup service ([D-14](design.md#d-14), [D-17](design.md#d-17), Q-13, Q-16):
  exact IRI (full, compact, path id, case-sensitive) within the served types in scope, label and
  marked slots by contains in every language, the rank order, the label as the body shows it.
  Spec: `rp-catalogue` "Lookup finds aggregates across types by text".
- [x] 5.3 Tier `tests/feature`: the route `GET /{tenant_segment}/{t}/rp-lookup` with `text`
  (its length cap), `type`, `limit` (default 20); JSON only ([D-14](design.md#d-14)). Spec:
  `rp-service-api` "The router serves a lookup across types"; the contract part of "The contract
  shows…".
- [x] 5.4 Tier `tests/feature`: access for lookup: other tenant, Prohibition, outsider, a
  comment's IRI, an IRI outside `type=` (DEC-8, [D-14](design.md#d-14)).
- [x] 5.5 Tier `tests/perf`: the perf guard `tests/perf/store/test_catalogue_budgets.py`
  ([the perf guard](design.md#perf-guard); Q-21): medians asserted, p95 recorded. `make test-perf` is outside
  `make check-all`, so the lead runs it before the stage 4 PR. Spec: `rp-catalogue` "The reads
  meet their targets".
- [x] 5.6 Docs ([docs](design.md#docs)), checked by `make check-docs`: `architecture/api.adoc`; the hidden-things table in
  `architecture/access-control.adoc`; the how-to `howto/summaries-lookup-and-streams.adoc` (note:
  a summary listing answers 406 to JSON-LD while the full-body listing serves it); its question in
  `questions.adoc`; a mu-search paragraph in `background/soa/libraries/semantic-works.adoc`
  (from `inputs/seeds/exploration.md` and `inputs/research.md`).

## 6. Acceptance

- [x] 6.1 `@manual`: on the demo with the first consumer, a summary page of 100 and the stream of
  all field summaries, p95 against DEC-9 (Q-21); numbers in `evidence/acceptance.md`. Spec:
  `rp-catalogue` "The reads meet their targets" (the manual scenario). Settled by the developer on
  2026-12-03 on the perf guard's numbers; the demo measurement is owed (7.12, D-50).
- [x] 6.2 The developer signs off the scenarios and the acceptance numbers (2026-12-03, D-50).

## 7. Follow-ups (R-0012)

- [ ] 7.1 Open the issue "aggregate-only grantees cannot list" (Q-4, No-go), naming `ListPlan`'s
  missing `granted_graphs`; the developer files it.
- [ ] 7.2 Answer #647 point 3 with DEC-7 and [D-15](design.md#d-15), and tell
  mapping-workbench-v2 #224 that the toolkit owns search, naming this change; the developer posts
  both.
- [ ] 7.3 If 1.4 or 5.5 misses DEC-9: open EPIC B `search-index` with the numbers as its trigger,
  jena-text first (DEC-10, `inputs/research.md`).
- [ ] 7.4 Ask `graphql-read-api` to resolve its listings through the Catalogue.
- [ ] 7.5 For EPIC B: an index adapter needs `ListPlan` reachable from `adapters`
  (`module-size-and-layers` DEC-8).
- [x] 7.7 Inject the `Catalogue` into `Session` as the port type and put the body read on the
  port, so EPIC B can swap in an index-backed catalogue (stage 1 review S1-4, D-33; D-1).
  Delivered by `split-the-session` stage 2 (#837, its DEC-8, D-3): `Session` and `open_session`
  take `catalogue: Catalogue`, and the port gains `construct`, which `Session.page` calls. Noted
  here at that change's close (2026-12-05); no issue tracked 7.7.
- [ ] 7.8 Check `_DISCOVERY` (`persistence/services/dependence.py`) and every other grouped or
  aggregate sub-select for rdflib's one unbound row on no match; guard with `HAVING (BOUND(…))`
  and a test with no match (stage 2 review S2-5, D-39).
- [ ] 7.9 Escape U+2028, U+2029 and U+0085 in the stream's lines (`ndjson_lines`,
  `ensure_ascii=False`), with a test of a label holding U+2028: some NDJSON readers split lines on
  them (full review S4-L1-1, D-49).
- [ ] 7.10 Take the label predicates of the lookup's label read from every served class the scope
  matches, not the scope classes only, with a test of a served subclass that declares its own label
  slot under `type=` of its parent (S4-L4-1, D-49).
- [ ] 7.11 Give the stream a count-free keyset query: each page now re-runs the listing's count and
  the `before` count, quadratic in the listing's size (S4-L5-1, D-42, D-49); with EPIC B.
- [ ] 7.12 Measure on the first consumer's demo, once it runs a release with stage 4: a summary
  page of 100 and the stream of all 1,226 field summaries, p95 against DEC-9; numbers into this
  change's `evidence/acceptance.md` (6.1 owed, D-50).
- [x] 7.6 On delivery of 2.8, close #493 naming this change (closed by the lead with the PR links,
  on the developer's grant of 2026-12-03). (Q-24 to Q-26 decided by the developer on 2026-12-01,
  as recommended: 2.8 stands as written.)

7.1, 7.2 and 7.3 are drafted for the developer, who posts them (2026-12-03).

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 0.3 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 2.1 · [x] 2.2 ·
  [x] 2.3 · [x] 2.7 · [x] 2.4 · [x] 2.8 · [x] 2.5 · [x] 2.6 · [x] 3.1 · [x] 3.2 · [x] 3.3 · [x] 3.4 ·
  [x] 3.5 · [x] 3.6 · [x] 4.1 · [x] 4.2 · [x] 4.3 · [x] 4.4 · [x] 4.5 · [x] 4.6 · [x] 5.1 ·
  [x] 5.2 · [x] 5.3 · [x] 5.4 · [x] 5.5 · [x] 5.6 · [x] 6.1 · [x] 6.2 · [ ] 7.1 · [ ] 7.2 ·
  [ ] 7.3 · [ ] 7.4 · [ ] 7.5 · [x] 7.6

## Verification

`openspec validate catalogue-port --strict`; per stage `make check-all` (and `make test-containers`,
`make test-perf` in stage 4) green with every spec scenario mapped (`make check-map`); the clarity
gate logged in `evidence/clarity-gate.md`; DEC-9 measured in `evidence/spike-timing.md` and
`evidence/acceptance.md`.
