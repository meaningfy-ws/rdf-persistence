# P8 Synthesis

> Pass question: what do we do, in what order? Written by the lead (task 5.1) from all verified
> passes, with four drafting members (S-12): D1 and D2 scored every finding on one rubric, D3
> drafted the docs restructure, D4 gathered the open owner questions. The owner approves, edits or
> cuts the backlog and the docs restructure (task 5.2); the decisions are recorded at the end.

## Summary

The review found 183 findings over nine passes (P0 to P7 and the docs inventory): 3 critical,
27 high. After merging the same work reported by several passes, **130 distinct open findings**
remain ranked (Appendix A); the other 53 are `info` (28), refuted (3) or merged into another
finding (24: 3 by their passes, 21 here), a few in two of these groups.

What the toolkit has is built, declared and documented to an unusual degree (P3: 228 of 277
catalogue rows). Its problems are elsewhere, in four places:

1. **It stops at REST, and REST covers only half of the library's collaboration features**
   (F-P5-001, F-P5-002). Comments,
   assignments, files and dump have no route; there is no MCP, SPARQL or GraphQL surface. Stories
   S2, S3, S4, S6 and S7 break.
2. **Enforcement sits in the REST gate, not the core** (F-P5-005, F-P1A-003). Every new surface
   would re-implement access; the library's own defaults switch invariants off (F-P1A-002); any
   token holder can create a tenant (F-P5-009).
3. **Generation helps where consumers write least** (F-P6-002). MWBv2 hand-writes ~44k front-end
   lines against ~9k back end; the toolkit gives the front end types only (F-P5-003, F-P5-004).
   The owner chose option B: generate contracts, configure behaviour in W3C forms.
4. **The cost of change is in a few hotspots and in test set-up** (F-P0-001, F-P0-002, F-P7-001).
   `session.py` and four API modules carry the size, churn and coupling; per-test service builds
   carry up to 40 % of unit time; the nightly generator lane has been red since 2026-12-02
   (F-P2-001).

The backlog answers them in 17 follow-up EPICs (three of them docs), ordered dependencies first,
then value. The first three need no other EPIC and can start at once, in parallel.

## How the findings were ranked

- **Rubric** (one for all passes): V value 1 to 5 (how far it moves the toolkit to the target, or
  removes a defect callers hit); C cost to the toolkit, S ≤ 2 days, M ≤ 2 weeks, L ≤ 6 weeks, XL
  more; R risk if left 1 to 5 (5 security, data loss or a wrong result); priority P = (V + R) / w,
  w = 1, 2, 3, 5 for S, M, L, XL.
- **Order of the ranking:** severity first (D-3), then P. P alone favours cheap fixes over target
  work (F-P5-002, critical but XL, scores 1.4); severity keeps the critical gaps on top, and the
  backlog splits XL work into EPICs of LARGE or less.
- **Duplicates:** the same work reported by several passes is ranked once, at the id that states
  it best; the others are listed under it ("same work as"). Thirteen groups, 21 ids, among them
  tenant creation (F-P5-009 ← F-P1B-005, F-P3-005), the session hotspot (F-P0-001 ← F-P1A-001,
  F-P2-013, F-P7-015) and the API hotspot (F-P0-002 ← F-P1B-001, -002, -027, F-P7-016).
- **Limits:** V, C and R are the drafting members' judgement on the verified evidence, not
  measurements; the costs are estimates; every EPIC re-checks its findings against develop when
  it starts (RISK-1).

### The top of the ranking

| # | Id | Sev | P | Epic | Claim |
|---|---|---|---|---|---|
| 1 | F-P5-005 | critical | 3.3 | B5 | Enforcement lives in the REST gate; `Session` and `UnitOfWork` check nothing |
| 2 | F-P5-001 | critical | 3.0 | B6 | Comments, threads, assignments, files, dump and restore have no REST route |
| 3 | F-P5-002 | critical | 1.4 | B8, B9 | Only REST exists: no MCP, gated SPARQL or GraphQL |
| 4 | F-P5-009 | high | 9.0 | B1 | Any caller with a valid token can create a tenant |
| 5 | F-DOC-003 | high | 8.0 | B15 | Getting-started installs `v0.7.0` while current is `0.27.0` |
| 6 | F-P6-001 | high | 7.0 | B2 | Generation and start-up configuration mixed with no stated rule |
| 7 | F-P1A-002 | high | 4.5 | B1 | `open_session` defaults switch invariants off |
| 8 | F-DOC-004 | high | 4.0 | B15 | The adopter's first hour ends printing one object in memory |
| 9 | F-P2-001 | high | 4.0 | B1 | Nightly generator lane red since 2026-12-02; no generator lane on PRs |
| 10 | F-P4-002 | high | 4.0 | B8 | MCP 2026-07-28 makes a server an OAuth 2.1 resource server |
| 11 | F-P5-006 | high | 4.0 | B5 | No service agent can act for a user with at most the user's rights |
| 12 | F-P1A-003 | high | 3.3 | B5 | Session, Transaction, UnitOfWork check no access; bus handlers get full reach |
| 13 | F-P4-001 | high | 3.3 | B8 | MCP platforms run every tool call under the connecting user's permissions |
| 14 | F-DOC-005 | high | 3.0 | B17 | No page shows a client application |
| 15 | F-P4-013 | high | 3.0 | B9 | The SPARQL Protocol leaves authorisation to the implementation |
| 16 | F-P7-001 | high | 3.0 | B3 | Per-test service builds cost up to ~1,120 s, 40 % of unit time |
| 17 | F-P1B-013 | high | 2.7 | B10 | The EA-first path is one-way; LinkML edits drift or are lost |
| 18 | F-P5-003 | high | 2.3 | B7 | The generated client is types only |
| 19 | F-P0-001 | high | 2.0 | B4 | `session.py` is the hotspot on size, complexity and churn |
| 20 | F-P0-002 | high | 2.0 | B6 | The API is the largest, most coupled theme |
| 21 | F-P6-002 | high | 1.6 | B11 | Generation sits where MWBv2 writes least |
| 22 | F-P5-004 | high | 1.4 | B11 | No form or view schema is generated |

The full ranking, every finding with V, C, R, P, MWBv2 cost and EPIC, is Appendix A.

## Backlog of follow-up EPICs

Ordered dependencies first, then value. Size is the appetite (SMALL ≤ 2 weeks, MEDIUM ≤ 6 weeks,
LARGE more, split before it reaches HUGE). MWBv2 cost is the highest of its findings', with the
reason. "Questions" are the open owner questions of § Open questions that the EPIC settles when it
is shaped. The in-flight changes carry on (DEC-7); where one overlaps, the row says how.

| Order | EPIC | Size | Why | Findings answered | MWBv2 cost | Depends on | Questions |
|---|---|---|---|---|---|---|---|
| 1 | **B1 Close the open doors and the red nightly** | SMALL | a security hole, unsafe defaults and a nightly red every night, all cheap | F-P5-009 (F-P1B-005, F-P3-005), F-P1A-002, F-P2-001, F-P2-002 (F-P3-007), F-P7-010 | medium: safe session defaults may break MWBv2 code that relies on them off; tenant creation needs one rule | none | Q-01, Q-14, Q-17 |
| 1 | **B2 Write down the rules, repair the record** | SMALL | option B is decided but written nowhere; decisions reversed without record; specs and archive drift | F-P6-001, F-P2-004 to -007, F-P2-009, F-P3-001, -002, -008 to -010, -013 to -015, F-P0-016, F-P2-014, F-DOC-002, F-P7-013, F-P1B-021 | none: records and specs (medium only if typed queries were built, Q-05) | none | Q-04 to Q-07, Q-16 |
| 1 | **B15 Docs: restructure and first hour** | MEDIUM | the adopter's first hour fails today and needs no code to fix | F-DOC-003, F-DOC-004 (F-P4-018), F-DOC-006, -008, -009, -011 to -014, F-P2-012, F-P0-010, F-P3-011 | none | none | D-Q1 to D-Q5 (D-Q1 is Q-08), Q-09 |
| 2 | **B3 Faster tests and CI lanes** | MEDIUM | set-up, not redundancy, is the cost; every later EPIC runs these tests | F-P7-001, -002, -003, -004, -006 to -009, -011, -021, F-P0-008, -009, -011, -012, -017, F-P2-003, -008, -010, -017, -019, F-P1A-026 | low: test-only, the testkit fixture may change | B1 (the nightly green first) | Q-10 to Q-15, Q-18 |
| 3 | **B4 Split the session** | LARGE | the strongest hotspot on every axis; enforcement (B5) needs its seams | F-P0-001 (F-P1A-001, F-P2-013, F-P7-015), F-P3-003, F-P1A-007, -009 to -011, -020, -023, -029, F-P0-003 to -005, -015, F-P7-019, -020 | medium: import paths of session parts may move | B3; in-flight `module-size-and-layers` (its "splits later" is this EPIC; it already delivers the size guard and the owner's layer direction, F-P0-014, F-P2-011, F-P3-006, and answers Q-03) | none |
| 4 | **B5 Enforcement in the core, one policy** | LARGE | every surface after REST needs one enforcement point (DEC-13) | F-P5-005 (F-P4-004), F-P1A-003, F-P5-006, F-P5-011, F-P1A-008, F-P4-005, F-P4-015, F-P3-012, F-P1A-004, -016, -030, F-P1B-022, -023, F-P3-004 | medium: access set-up moves from the API kit to the core; one policy file replaces YAML roles | B4; in-flight `fine-grained-access` (per-property access, in process) decides per property what this EPIC enforces below every surface: its checks must land on the same point (Q-27) | Q-20, Q-21, Q-27 |
| 5 | **B6 Split the API kit, serve every library feature** | LARGE | half the collaboration has no route; the API is the second hotspot | F-P5-001, F-P0-002 (F-P1B-001, -002, -027, F-P7-016), F-P7-012, F-P1B-003, -006 to -009, -011, -012, -025, -026, F-P2-018, F-P4-011, -012, -016, F-P1A-027 | medium: MWBv2 routes for comments, files and dump may be replaced (unverified, Q-25) | B5, B3 | Q-04, Q-25 |
| 5 | **B10 The generator boundary, option B** | LARGE | option B needs UI hints, derived roles and workflows, and a generator off library internals | F-P1A-005 (F-P0-006, F-P1B-017, F-P7-017), F-P1B-013 to -016, -018, -019, F-P6-003, F-P1A-022, F-P0-007 | medium: the EA path gains a drift check; LinkML-first roles and workflows become derived | B2 (the rule written); runs beside B5 and B6 (another package) | Q-02 |
| 6 | **B7 Typed TypeScript client** | MEDIUM | a vibe-coder's agent should not write the client | F-P5-003 (F-P4-006), F-P1B-020 | medium: replaces ~5.7k lines of MWBv2 services, page by page | B6 (all routes in the OpenAPI) | none |
| 7 | **B8 MCP surface** | LARGE | the LLM requirement of DEC-13, second in order | F-P5-002 (MCP part), F-P4-001, F-P4-002, F-P4-003 | none: new surface | B5 | none |
| 8 | **B11 Generic React layer, and a real React attempt** | LARGE | the follow-up of DEC-17: prove stories S1 to S8 on a real app; a generic list, detail and form layer from SHACL UI | F-P6-002, F-P5-004, F-P6-004 | high if adopted wholesale; adopted page by page, never forced | B7, B10 | none (F-P6-004 measured inside) |
| 9 | **B9 Gated SPARQL, GraphQL on the same policy** | MEDIUM | third and fourth surfaces of DEC-13 | F-P5-002 (SPARQL part), F-P4-013 | none | B5; in-flight `graphql-read-api` moves onto B5's point | none |
| 10 | **B12 Model extension and W3C vocabularies** | MEDIUM | consumers cannot extend toolkit classes; comments, files and provenance lack their W3C forms | F-P5-010, F-P5-007 (F-P4-008), F-P5-012 (F-P4-009), F-P4-007, -010, -014, -021, F-P1A-015 | low: additive | B10; in-flight `class-hierarchy-parts` (#669) fixes the subclass half of F-P1A-015 (the CURIE half stays here) and settles F-P2-016 | Q-23, Q-24 |
| 11 | **B13 Search** | MEDIUM | story S5 needs words in text; lookup is an unindexed substring match | F-P5-008 (F-P4-022), F-P1A-019 | low: lookups keep working | B5 (search runs under the policy) | Q-22 |
| 12 | **B14 Run-time robustness** | MEDIUM | in-process events, in-memory dumps, locks and extra round trips limit scale | F-P1B-024, F-P1A-012 to -014, -017, -018, -021, -024, -025, -028, F-P1B-004, -010, F-P2-015, F-P7-018, F-P4-017 | medium: a same-id restore or store move changes tenant handling (Q-19) | none; overlaps in-flight `second-store` (stores) and `ldes-view` (events) | Q-18, Q-19 |
| 13 | **B16 Docs: generated reference and docs for agents** | MEDIUM | reference half hand-written; no docs for agents | F-DOC-007 (F-P4-019), F-DOC-010 (F-P4-020), F-DOC-016 | none | B15 (the tree fixed) | none |
| rolling | **B17 Docs: the client side and configured artefacts** | MEDIUM, rolling | each page ships with its code EPIC | F-DOC-005 | none | B7, B10, B11, B8, B9 | none |

Order at a glance: B1, B2, B15 now, in parallel → B3 → B4 → B5 → B6 and B10 in parallel → B7
→ B8 → B11 → B9 → B12, B13, B14 as capacity allows; B16 after B15; B17 rolls with the code.

Cut lines if capacity is short: B1, B2, B3 and B15 alone fix every security, red-CI and
first-hour finding. B4 to B7 make the toolkit sound for a second surface. B8 onwards builds the
target.

The `info` findings named in a row are context for that EPIC; they carry no work of their own.
Findings the in-flight changes deliver (F-P0-014, F-P2-011, F-P3-006 by `module-size-and-layers`;
F-P2-016 by `class-hierarchy-parts`) are marked so in Appendix A. A finding whose recommendation turns
out already met (D2 names F-P3-009, F-P4-010, F-DOC-002) is closed by the EPIC of its row when it
re-checks against develop.

## Docs restructure (DEC-15)

Drafted by D3 from `docs-inventory.md`, P4's docs benchmark and P5's stories; edited by the lead. It is the scope of B15, B16 and B17 in the backlog. This EPIC changes no page. Sizes are D3's estimates from page counts.

### 1. Problem

1. The first hour ends with one object printed from an in-memory script; serving the API comes
   at manual step 12, or in a tutorial that needs Enterprise Architect (F-DOC-004, F-DOC-015).
2. No page shows a client: no React or TypeScript use of the generated types or the HTTP API
   (F-DOC-005; the target needs it for S1 and S8, F-P5-003).
3. 17 of 55 product pages mix genres, 7 of the 13 manual pages among them, with release notes
   inside how-tos (F-DOC-006); the reference is half hand-written from machine-readable sources
   and has no signatures, OpenAPI, metamodel tables or TypeScript reference (F-DOC-007).
4. Freshness is not visible: the one tutorial pins `v0.7.0` against `0.27.0` (F-DOC-003), and
   `:page-revised:` no longer means reviewed (F-DOC-008).
5. 34 of 89 pages are the background study, in the product navigation (F-DOC-009); decision
   history sits in explanation pages (F-DOC-012); no docs serve agents (F-DOC-010, F-P4-020).

### 2. Target structure

#### 2.1 What we copy from the benchmark (P4 § Docs benchmark)

| Pattern | Who does it | Source | What we do |
|---|---|---|---|
| Newcomer path separate from the reference | Django, FastAPI, Hasura | F-P4-018; B1, B3, B7 | A "Start" section with the first-hour path; reference in its own section |
| First hour ends with something running | Django polls app, FastAPI "First Steps", Hasura local supergraph | F-P4-018 | First tutorial ends with the generated API answering over HTTP |
| One continuous build, not a tour of concepts | Django parts 1 to 8, FastAPI tutorial chapters | P4 patterns, B1, B3 | Tutorial parts build one application |
| Each chapter a runnable, tested file | FastAPI | B3 to B5 | Tutorial code under `examples/`, tested against the release it names (F-DOC-003) |
| The four kinds named on the index | Django, PostgREST ("Diátaxis by name") | B1, B2, R1 | The start page names tutorials, how-to, reference, explanation |
| Reference generated from code | FastAPI (mkdocstrings); Hasura CLI pages likely generated (`unverified`) | F-P4-019; B5, B6 to B8 | Generate API, CLI, HTTP, settings and model reference |
| Docs for agents | Directus `llms.txt` and docs MCP, TerminusDB `/llms.txt`, FastAPI library-skills, Supabase docs tool group | F-P4-020; D2, D5, T3, B3, S2 | Publish `llms.txt` and raw pages for adopters' agents |

Django hand-writes its reference (B2); we do not copy that.

#### 2.2 The tree, by audience

Three doors on the start page. "New" marks a gap (section 4); "from X" marks a split target.

**Adopter / vibe-coder** (builds an app from a model; P5 S1, S8)

| Quadrant | Pages |
|---|---|
| Tutorials | `tutorials/first-api` (new, G1, from `getting-started`); `tutorials/first-react-app` (new, G2); `tutorials/toy-service` (the EA-first path, DEC-18) |
| How-to | Model: `howto/model`, `howto/generate`, `howto/generated-classes`, `howto/change-model`, `howto/uml-to-linkml`, `howto/linkml-from-diagrams` (new, G6); Client: `howto/typescript-client` (new, G3) |
| Reference | as for the consumer developer |
| Explanation | `explanation/generate-and-configure` (new, G8); `architecture/index` |

**Consumer developer** (an application team like MWBv2's; S2 to S7)

| Quadrant | Pages |
|---|---|
| How-to | Set up: `howto/install`, `howto/serve`, `howto/settings`, `howto/iri-policy`, `howto/test`. Data: `howto/store-and-read`, `howto/tenants`, `howto/files`, `howto/reverse-references`, `howto/reference-collections`, `howto/summaries-lookup-and-streams`, `howto/application-data`, `howto/prefix-registry`, `howto/migrate`. Collaborate: `howto/access`, `howto/discussion`, `howto/workflow`, `howto/event-driven`. Operate: `howto/dump-restore`, `howto/tenant-stores`, `howto/observability`. Later: one per new surface (G9) |
| Reference | `reference/index` (Python API, generated); `reference/rp-generate` (from `generate`); `reference/rp-uml2linkml` (from `uml-to-linkml`, generated, G4); `reference/http-api` (generated from OpenAPI); `reference/settings` (from `settings`, `iri-policy`, generated); `reference/schema-rules` (from `model`); `reference/migration-files` (from `migrate`); `reference/access-rules` (from `access`); `reference/tenant-archive` (from `dump-restore`); `reference/telemetry` (from `observability`); `reference/models` (diagrams plus slot tables, G5); `reference/uml-conventions`; `reference/capabilities`; `reference/upgrade-notes` (from `change-model`, `store-and-read`, `settings` §4); `reference/typescript` (new, G7); configuration file formats (new, G10) |
| Explanation | `architecture/index`, `architecture/data-flows`, `architecture/commits`, `architecture/generation`, `architecture/api`, `architecture/access-control`, `requirements/use-cases` |

**Toolkit contributor** (and agents working on the toolkit)

| Quadrant | Pages |
|---|---|
| How-to and reference | `develop/index`, `develop/generator`, `develop/testing`, `develop/agents` (paths unchanged: `AGENTS.md` links to the last two) |
| Explanation | `adr/index` and ADR-001 to 005, plus new ADRs from the decision log (G11) |
| Archive | `background/soa/*` (34 pages) and `architecture/open-decisions`, outside the product navigation, banner kept |

Cross-cutting: `index.adoc` (three doors, four kinds named) and `questions.adoc` (the FAQ stays
the complete index, F-DOC-014). Every page carries its quadrant and the date it was last checked
against the code, as DEC-15 asks (D-Q4).

#### 2.3 The first-hour path (adopter)

1. `index.adoc`: pick "build an app from a model".
2. `tutorials/first-api` part 1: install the current release, write a one-class LinkML model,
   run `rp-generate` (today's `getting-started` steps, pin fixed, F-DOC-003).
3. `tutorials/first-api` part 2: serve it with `install_service`, create and read a resource over
   HTTP, open the OpenAPI page (F-DOC-004, F-P4-018; today's `user-manual/serve.adoc` content).
4. `tutorials/first-react-app`: a React page that lists and creates the resource through the
   generated TypeScript client (F-DOC-005, F-P4-006; needs the typed client of F-P5-003, D-Q3).
5. Next: `howto/index` (by task) and `architecture/index` (why it is built this way).

### 3. Page map

Actions: keep (same path, maybe a new nav section), move (new path), split (reference or
history parts out; the rest stays or moves as shown), merge into <page>, rewrite, retire to
background (archive section, out of product nav), delete.

#### Start

| Page | Action | Target | Evidence |
|---|---|---|---|
| `index.adoc` | rewrite | `index.adoc`: three doors, four kinds named, first-hour link | F-DOC-004, B1 |
| `questions.adoc` | keep | `questions.adoc` (update links after moves) | F-DOC-014 |

#### Tutorials

| Page | Action | Target | Evidence |
|---|---|---|---|
| `tutorials/getting-started.adoc` | rewrite | `tutorials/first-api.adoc` part 1, extended to serve HTTP; example tested against its pin | F-DOC-003, F-DOC-004 |
| `tutorials/toy-service.adoc` | keep | `tutorials/toy-service.adoc`, labelled the EA-first path | F-DOC-015, DEC-18 |

#### How-to: model and generate

| Page | Action | Target | Evidence |
|---|---|---|---|
| `user-manual/model.adoc` | split | `howto/model.adoc`; schema rules to `reference/schema-rules.adoc` | F-DOC-006 |
| `user-manual/generate.adoc` | split | `howto/generate.adoc`; options, exit codes, fragment format to `reference/rp-generate.adoc` | F-DOC-006, F-DOC-007 |
| `user-manual/generated-classes.adoc` | move | `howto/generated-classes.adoc` | F-DOC-006 |
| `user-manual/change-model.adoc` | split | `howto/change-model.adoc`; upgrade notes to `reference/upgrade-notes.adoc` | F-DOC-006 |
| `howto/uml-to-linkml.adoc` | split | stays; options and exit codes to generated `reference/rp-uml2linkml.adoc` | F-DOC-007 |
| `howto/migrate.adoc` | split | stays; rules and file format to `reference/migration-files.adoc` | F-DOC-006 |

#### How-to: set up and serve

| Page | Action | Target | Evidence |
|---|---|---|---|
| `user-manual/install.adoc` | move | `howto/install.adoc` | F-DOC-006 |
| `user-manual/serve.adoc` | split | `howto/serve.adoc`; route list to `reference/http-api.adoc` | F-DOC-006, F-DOC-007 |
| `howto/settings.adoc` | split | stays; groups and defaults to generated `reference/settings.adoc`; upgrade map to `reference/upgrade-notes.adoc` | F-DOC-006, F-DOC-007 |
| `user-manual/iri-policy.adoc` | split | `howto/iri-policy.adoc`; fields to `reference/settings.adoc` | F-DOC-006 |
| `user-manual/test.adoc` | move | `howto/test.adoc` | F-DOC-006 |

#### How-to: data

| Page | Action | Target | Evidence |
|---|---|---|---|
| `user-manual/store-and-read.adoc` | split | `howto/store-and-read.adoc`; "Changed in 0.3.0" to `reference/upgrade-notes.adoc` | F-DOC-006 |
| `user-manual/tenants.adoc` | move | `howto/tenants.adoc` | F-DOC-006 |
| `user-manual/files.adoc` | move | `howto/files.adoc` | F-DOC-006 |
| `howto/reverse-references.adoc` | keep | same | inventory row |
| `howto/reference-collections.adoc` | keep | same | inventory row |
| `howto/summaries-lookup-and-streams.adoc` | keep | same | inventory row |
| `howto/application-data.adoc` | keep | same | inventory row |
| `howto/prefix-registry.adoc` | keep | same | inventory row |

#### How-to: collaborate

| Page | Action | Target | Evidence |
|---|---|---|---|
| `user-manual/access.adoc` | split | `howto/access.adoc`; "what the check answers" to `reference/access-rules.adoc` | F-DOC-006 |
| `howto/discussion.adoc` | keep | same | inventory row |
| `howto/workflow.adoc` | keep | same | inventory row |
| `howto/event-driven.adoc` | keep | same | inventory row |

#### How-to: operate

| Page | Action | Target | Evidence |
|---|---|---|---|
| `howto/dump-restore.adoc` | split | stays; archive format to `reference/tenant-archive.adoc` | F-DOC-006 |
| `howto/tenant-stores.adoc` | keep | same | inventory row |
| `howto/observability.adoc` | split | stays; spans and attributes to `reference/telemetry.adoc` | F-DOC-006, F-DOC-007 |

#### How-to: indexes

| Page | Action | Target | Evidence |
|---|---|---|---|
| `howto/index.adoc` | rewrite | `howto/index.adoc`: grouped by task, with the manual's order as one "build an application" list | F-DOC-006 |
| `user-manual/index.adoc` | merge into `howto/index.adoc` | page alias to `howto/index.adoc` | F-DOC-006, D-Q2 |

#### Reference

| Page | Action | Target | Evidence |
|---|---|---|---|
| `reference/index.adoc` | rewrite | landing of the generated references; per-symbol signatures (G5 table, F-DOC-007) | F-DOC-007, F-P4-019 |
| `reference/http-api.adoc` | rewrite | generated from the service's OpenAPI document (`tests/dump_openapi.py`) | F-DOC-007 |
| `reference/uml-conventions.adoc` | keep | same | inventory row |
| `requirements/capabilities.adoc` | move | `reference/capabilities.adoc` | inventory row (reference) |
| `architecture/models.adoc` | move | `reference/models.adoc`, include `rp_prefixes.mmd`, add slot tables | F-DOC-016, F-DOC-007 |

#### Explanation

| Page | Action | Target | Evidence |
|---|---|---|---|
| `architecture/index.adoc` | split | stays; public API theme map to `reference/index.adoc` | F-DOC-006 |
| `architecture/data-flows.adoc` | split | stays; its reference part to `reference/` (page chosen on reading) | F-DOC-006 |
| `architecture/generation.adoc` | split | stays on the current design; how-to part to `howto/generate.adoc`; dated revision section to ADRs (G11) | F-DOC-006, F-DOC-012 |
| `architecture/commits.adoc` | keep | same | inventory row |
| `architecture/api.adoc` | keep | same | inventory row |
| `architecture/access-control.adoc` | keep | same | inventory row |
| `requirements/use-cases.adoc` | keep | same, nav under Explanation | inventory row |

#### Contributor

| Page | Action | Target | Evidence |
|---|---|---|---|
| `develop/index.adoc` | split | stays; measurement log to the archived changes, current numbers kept | F-DOC-011 |
| `develop/generator.adoc` | keep | same | inventory row |
| `develop/testing.adoc` | keep | same (linked from `AGENTS.md`) | inventory row |
| `develop/agents.adoc` | keep | same (linked from `AGENTS.md`) | inventory row |
| `adr/index.adoc` | keep | same, nav under Contributor | inventory row |
| `adr/adr-001-sparql-client.adoc` | keep | same | inventory row |
| `adr/adr-002-jwks-cache.adoc` | keep | same | inventory row |
| `adr/adr-003-fastapi-not-connexion.adoc` | keep | same | inventory row |
| `adr/adr-004-signing-algorithms.adoc` | keep | same | inventory row |
| `adr/adr-005-representations.adoc` | keep | same | inventory row |

#### Archive (out of the product navigation)

All rows: action **retire to background**, target `background/soa/` path unchanged (or
`architecture/open-decisions.adoc` unchanged), nav section "Archive", evidence F-DOC-009 (and
F-DOC-012 for the decision log). D-Q1 decides whether the archive stays in the site.

| # | Page |
|---|---|
| 1 | `architecture/open-decisions.adoc` (still-valid decisions become ADRs first, G11) |
| 2 | `background/soa/angles/authz.adoc` |
| 3 | `background/soa/angles/codegen.adoc` |
| 4 | `background/soa/angles/ddd.adoc` |
| 5 | `background/soa/angles/dx.adoc` |
| 6 | `background/soa/angles/evolution.adoc` |
| 7 | `background/soa/angles/jsclient.adoc` |
| 8 | `background/soa/angles/lpg.adoc` |
| 9 | `background/soa/angles/service.adoc` |
| 10 | `background/soa/angles/stores.adoc` |
| 11 | `background/soa/architecture-analysis.adoc` |
| 12 | `background/soa/building-blocks.adoc` |
| 13 | `background/soa/build-vs-reuse.adoc` |
| 14 | `background/soa/catalogue.adoc` |
| 15 | `background/soa/decisions.adoc` |
| 16 | `background/soa/design-implications.adoc` |
| 17 | `background/soa/feature-taxonomy.adoc` |
| 18 | `background/soa/index.adoc` |
| 19 | `background/soa/integration.adoc` |
| 20 | `background/soa/libraries/ldkit.adoc` |
| 21 | `background/soa/libraries/neomodel.adoc` |
| 22 | `background/soa/libraries/oldman.adoc` |
| 23 | `background/soa/libraries/owlready2.adoc` |
| 24 | `background/soa/libraries/prez.adoc` |
| 25 | `background/soa/libraries/pydantic-rdf.adoc` |
| 26 | `background/soa/libraries/rdfmapper.adoc` |
| 27 | `background/soa/libraries/rdfproxy.adoc` |
| 28 | `background/soa/libraries/semantic-works.adoc` |
| 29 | `background/soa/libraries/sparqlmodel.adoc` |
| 30 | `background/soa/libraries/surf.adoc` |
| 31 | `background/soa/libraries/triplemodel.adoc` |
| 32 | `background/soa/method.adoc` |
| 33 | `background/soa/risks.adoc` |
| 34 | `background/soa/variants.adoc` |
| 35 | `background/soa/walkthrough.adoc` |

#### Count

| Action | Pages |
|---|---|
| keep | 25 |
| move | 7 |
| split | 16 |
| rewrite | 5 |
| merge into | 1 |
| retire to background | 35 |
| delete | 0 |
| **Total** | **89** (55 product + 34 background, as in the inventory) |

Every moved or merged page gets an Antora `page-aliases` entry, so old URLs and links from
archived changes keep resolving (F-DOC-002 shows such links exist).

### 4. Gaps: pages the target needs that do not exist

| Id | Page | Quadrant | Why | Depends on code |
|---|---|---|---|---|
| G1 | `tutorials/first-api.adoc` part 2: serve and call the API over HTTP | tutorial | F-DOC-004, F-P4-018, S1 | no (`install_service` serves CRUD today, S1 step 3) |
| G2 | `tutorials/first-react-app.adoc` | tutorial | F-DOC-005, F-P4-006, S1, S8 | typed client (F-P5-003); forms later (F-P5-004) |
| G3 | `howto/typescript-client.adoc`: call the API from TypeScript | how-to | F-DOC-005 | types exist; calls need F-P5-003 |
| G4 | `reference/rp-uml2linkml.adoc`, generated | reference | F-DOC-007 | no |
| G5 | Per-symbol Python signatures; metamodel class and slot tables in `reference/models.adoc` | reference | F-DOC-007, F-P4-019 | no |
| G6 | `howto/linkml-from-diagrams.adoc`: the LinkML-first path, revising from generated diagrams | how-to | F-DOC-015, DEC-18 | no |
| G7 | `reference/typescript.adoc`: types and client | reference | F-DOC-007 | F-P5-003 |
| G8 | `explanation/generate-and-configure.adoc`: what is generated, what is configured at run time | explanation | P6 option B (owner decision); F-P5-004 | the P6 code EPICs |
| G9 | How-tos for MCP, gated SPARQL, GraphQL, in DEC-13's order; comments, assignments, file routes | how-to | F-P5-001, F-P5-002, S2, S3, S4, S6, S7 | the surface and route EPICs |
| G10 | Reference for the run-time files of P6 option B: SHACL UI form shapes, JSON-LD frames, the ODRL-vocabulary policy file, workflow files | reference | P6 option B; F-P5-004, F-P5-011, S4 | the P6 code EPICs |
| G11 | New ADRs for the still-valid decisions in `open-decisions.adoc` and `generation.adoc:120` | explanation | F-DOC-012 | no |
| G12 | `llms.txt` and raw page export for adopters' agents | (site artefact) | F-DOC-010, F-P4-020 | no |

### 5. Cut into docs EPICs

Sizes are D3's estimate from the page counts above; no effort figure exists in `A/`.

| Order | EPIC | Size | Scope | Answers | Depends on |
|---|---|---|---|---|---|
| 1 | **Docs: restructure and first hour** | M | New nav and start page; manual dissolved into how-to (7 moves, 1 merge); the 16 splits; archive section (35 pages); quadrant and checked-date tags with a `check-docs` rule; `tutorials/first-api` (G1) with the example tested against its pin; `reference/upgrade-notes`; ADRs from the decision log (G11); `rp_prefixes` include; LinkML-first how-to (G6) | F-DOC-003, 004, 006, 008, 009, 011, 012, 015; F-P4-018 | none |
| 2 | **Docs: generated reference and docs for agents** | M | HTTP reference from OpenAPI; settings, `rp-uml2linkml`, metamodel tables, per-symbol signatures (G4, G5); `check-docs` flags an unused partial (F-DOC-016); `llms.txt` (G12) | F-DOC-007, 010, 016; F-P4-019, 020 | none; can start once EPIC 1 has fixed the tree (same files otherwise) |
| 3 | **Docs: the client side and the configured artefacts** | M, rolling | `tutorials/first-react-app` (G2), TypeScript how-to and reference (G3, G7), the generate-or-configure explanation (G8), run-time file references (G10), surface how-tos (G9) as each lands | F-DOC-005; F-P4-006; F-P5-001 to 004 (docs side) | typed client (F-P5-003) for G2, G3, G7; UI schema (F-P5-004) and the P6 code EPICs for G8, G10; route and surface EPICs (F-P5-001, F-P5-002) for G9. Each page ships with its code EPIC or right after |

Why three: EPIC 1 needs no code and fixes the two high adopter findings that do not wait on code
(F-DOC-003, F-DOC-004); EPIC 2 is tooling work in `docs/tools/`, a different skill; EPIC 3 cannot
run ahead of the code it describes. Simplest alternative (R-0021): fold EPIC 2 into EPIC 1 as one
L EPIC (D-Q5).

### 6. Questions for the owner

**D-Q1. Where does the background study go?** 34 pages (38 %) sit in the product navigation and
are linked from nowhere in the FAQ (F-DOC-009); P4 still cites them (for example
`angles/service.adoc:241`).
- a) Keep them in the site under an "Archive" section outside the product navigation.
  **Recommended:** cheapest, and the citations from P4 and the archived changes keep resolving.
- b) Move them out of the site into the archived `soa-python-rdf-orm` change.
- c) Delete them.

**D-Q2. What becomes of the user manual?** Its 13 pages run steps 1 to 14; 7 of them mix genres
(F-DOC-006).
- a) Dissolve it into how-to pages and keep its order as one ordered list on the how-to index.
  **Recommended:** the tutorial takes over the guided path, and Diátaxis has no "manual" kind.
- b) Keep the manual as a sequence and only split the reference parts out.

**D-Q3. When does the first hour reach React?** The target first hour ends in a React page
(F-P4-018), but the generated client has types only, no calls (F-P5-003).
- a) EPIC 1 ends the first hour at the API over HTTP; the React tutorial waits for the typed
  client (EPIC 3). **Recommended:** we do not teach a hand-written client the target replaces.
- b) Write the React tutorial now on the types plus hand-written `fetch`, and rewrite it later.

**D-Q4. How is freshness shown?** DEC-15 asks for each page's quadrant and the date last checked
against the code; today's `:page-revised:` has lost its meaning (F-DOC-008).
- a) Replace `:page-revised:` by two attributes, quadrant and last-checked date, which
  `check-docs` requires on every product page. **Recommended:** it is what DEC-15 states, and a
  check keeps it true. Note: `AGENTS.md` names `:page-revised:`, so the EPIC updates that line.
- b) Keep `:page-revised:` and show "edited since review" beside it (F-DOC-008's own fix).

**D-Q5. Two or three docs EPICs?**
- a) Three, as in section 5. **Recommended:** EPIC 1 can start now with no code dependency and
  stays M.
- b) Two: fold the generated reference into EPIC 1 (one L EPIC), client side separate.

## Open questions for the owner

Gathered from every pass by D4 and checked by the lead. None blocks this EPIC's close: each is
settled when the EPIC named in "Blocks" is shaped, and each becomes a todo in `tasks.md` (R-0012).
Q-03 is answered since the passes ran: the in-flight `module-size-and-layers` takes the owner's
direction (entrypoints → services → adapters → domain), so it is kept only as a record. The docs
questions D-Q1 to D-Q5 are in § Docs restructure (Q-08 is D-Q1).

| Q-id | Source | Question (plain words, with context) | Options | Recommended and why | Findings it touches | Blocks | Theme |
|---|---|---|---|---|---|---|---|
| Q-01 | `handover.md` "Open questions for the owner"; `p1-code-api-generator.md` F-P1B-005; `p3-declared.md` F-P3-005; `p5-target.md` F-P5-009; `verification/stage-A.md` "Across the four documents" (the high grade itself is answered) | Who may create a tenant? Today any caller with a valid token creates one (a database and a bucket), and no requirement says who may. | (a) a policy rule in `rp-access`, closed by default, the consumer sets who is allowed; (b) a global role checked by the toolkit; (c) a consumer hook only, as today; (d) open by default, documented | (a). M2 (F-P1B-005) and M5 (F-P3-005) both recommend it: it fits the policy file of option B and costs MWBv2 one rule | F-P1B-005, F-P3-005, F-P5-009, F-P1A-003 | The `rp-access` spec change and the enforcement-core EPIC | T1 |
| Q-02 | `handover.md` "Open questions"; `p1-code-api-generator.md` F-P1B-013 | On the Enterprise Architect (EA) first path, which file is the master: the EA file, the LinkML after the first conversion, or both? Nothing writes back to the EA file, so a LinkML edit is lost at the next conversion. | (a) EA is master, LinkML is output only; (b) LinkML is master after the first conversion; (c) both, with a drift check (LinkML against a fresh conversion); (d) write back to EA | (c), M2: cheapest and keeps both paths of DEC-18 | F-P1B-013, F-P6-003 | Generator-boundary EPIC (roles and workflows on both paths) | T4 |
| Q-03 (answered: `module-size-and-layers`) | `p2-history.md` F-P2-011; `p3-declared.md` F-P3-006 | Which direction do the layers run, as issue 630 asks? `AGENTS.md` and the UML converter's contract read entrypoints, services, adapters, domain; the library's contract and `rp-package-boundaries` read entrypoints and adapters, then services, then domain. | (a) keep the `AGENTS.md` direction and change the library contract and spec; (b) keep the spec and library contract and change `AGENTS.md` and the UML contract; (c) leave both until a layer refactor | Sources say only "settle #630 before any layer refactor". D4: decide (a) or (b) before the `session.py` and API splits start, since both write new import rules | F-P2-011, F-P3-006, F-P7-015, F-P7-016 | Module-split EPICs (session, tenancy, API) | T5 |
| Q-04 | `p2-history.md` F-P2-018 and drift D20; `handover.md` "Stage B and C"; `verification/stage-B.md` section 2 | Should a malformed prefix body answer 422 (delivered) or 400 (decided)? The change that built it marked the 422 "for the owner to validate". The catalogue's exact-match lookup is not part of this question: the owner already answered that. | (a) keep 422 and record it; (b) change to 400 | D4: (a), since 422 is the usual code for a well-formed request with a bad body and the spec text is the only thing to fix. Source gives none | F-P2-018 | none | T2 |
| Q-05 | `p2-history.md` F-P2-005; `handover.md` "Stage B and C" | Are typed query fields (decision DEC-37's second half, a typed `Person_` over one runtime `Field`) still wanted? They were never built and no change records dropping them. | (a) record the drop; (b) keep as a target feature and plan it | (a), M3: unless a story needs typed queries, and P5's stories S1 to S8 do not | F-P2-005 | none (a decision record only) | T9 |
| Q-06 | `p3-declared.md` F-P3-013; `handover.md` "Stage B and C"; `verification/stage-B.md` section 4 (FR-persistence-91) | How should a requirement met by a document or a manual step be shown? Today the catalogue reads `declared, unbuilt` for FR-soa-review-01 and FR-release-03 though nothing is missing, and a "background, not a commitment" page may or may not count as declaring. | (a) keep `declared, unbuilt` with a note; (b) add a status such as `declared, by process` | (a), M5: it costs no change to the method (D-4) | F-P3-013 | none | T7 |
| Q-07 | `p3-declared.md` F-P3-014; `handover.md` "Stage B and C" | Keep `soa-review` in the living specs? It is a spec folder with three requirements and no `rp-` prefix, and no code behind it. | (a) keep as is; (b) rename; (c) archive it | F-P3-014 says rename or archive so the specs name only toolkit capabilities. D4: (c) if the three requirements are met by the background study page | F-P3-014, F-P3-015 | Spec-upkeep todo | T7 |
| Q-08 | `docs-inventory.md` F-DOC-009; `handover.md` "Stage A" (M4 docs inventory) | What happens to the 34 background-study pages (38 % of the site, linked from no FAQ entry)? | (a) an archive section of the site; (b) move out of the product site | (a), M4: keeps the record at the lowest cost | F-DOC-009, F-DOC-012 | Docs restructure EPIC (DEC-15) | T8 |
| Q-09 | `docs-inventory.md` F-DOC-006; `handover.md` "Stage A" | Where do release and upgrade notes go, now that they sit inside how-to pages ("Changed in 0.3.0")? | (a) one upgrade page; (b) a changelog | (a), M4: an adopter needs the steps, not the history | F-DOC-006 | Docs restructure EPIC | T8 |
| Q-10 | `p7-maintainability-tests.md` section 3.7 and section 5 (S1, S3, S7) | Do you approve the reductions that lose no proof: the shared service fixture (R-1), one set-up per grant case (R-2), parametrised tables (R-5), structure guards as configured checks (R-7), plus refreshing the duration file (S3) and one generation in the lock-step tests (S7)? | (a) approve all as one test-speed EPIC; (b) approve R-1 first and measure; (c) none | (b) or (a), M6 recommends S1 "yes, first" with an estimate of 20 to 40 % off unit serial time (unmeasured). D4: (a) with a measure after R-1 | F-P7-001, F-P7-006, F-P7-007, F-P7-008, F-P7-010 | Test-speed EPIC | T6 |
| Q-11 | `p7-maintainability-tests.md` "Open questions" 1 (R-3) | For the 151 scenarios proven both by a feature test and by a unit test, which side do you keep by default? | (a) keep the feature scenario (on the PR gate); (b) keep the unit test (cheaper); (c) decide per scenario | Not given. D4: (c) with (b) as default where both drive the same HTTP path (F-P7-003 wording) | F-P7-003 | R-3 pruning | T6 |
| Q-12 | `p7-maintainability-tests.md` section 3.7 R-4 and S6 | Drop container-test twins of scenarios that unit tests prove over a fake the conformance suites hold to the adapter (102 of 389 tests)? | (a) per scenario only; (b) wholesale; (c) none | (a), M6: avoids losing store-specific proof; no CI effect, so low priority | F-P7-004, F-P7-005 | none | T6 |
| Q-13 | `p7-maintainability-tests.md` "Open questions" 2 (S2) | Do you accept more runner-minutes (free GitHub tier) to shard the feature and generator jobs? Estimated PR gate 16.8 to about 5 to 7 minutes. | (a) yes, 3 shards; (b) yes, but only the generator job; (c) no | (a), M6, "after the owner accepts the minutes" | F-P7-011, F-P2-003, F-P0-010 | S2 and S8(c) | T6 |
| Q-14 | `p7-maintainability-tests.md` "Open questions" 3 (S8); `p2-history.md` F-P2-001; `handover.md` "Open questions" (nightly) | Where does the generator test lane run? It fails nightly and no longer runs on PRs, so a generator regression shows up a day late. | (a) nightly only, with a named owner of red runs; (b) every PR; (c) PRs that touch generator paths, sharded, with explicit timeouts | (c), M6: catches regressions before merge at no cost for PRs that cannot break it | F-P2-001, F-P2-002, F-P2-019, F-P7-010, F-P7-014 | CI-lane EPIC; Q-13 for the shards | T6 |
| Q-15 | `p7-maintainability-tests.md` "Open questions" 5 (S4) | Should a selection seed cached per commit in CI let a stage replace its second full run with a change-based run? Rules P-0022 and P-0049 forbid a seed in a stage today. | (a) no, until seeds are cached; (b) build the cached seed, then allow it | (a), M6 ("no, until ... cached per commit in CI; owner decision") | F-P0-012 | none | T6 |
| Q-16 | `p7-maintainability-tests.md` "Open questions" 6 | Is a per-test marker naming its spec scenario acceptable as the source of the scenario map (now 7,034 rows kept by hand, 63 % stopping at the requirement)? | (a) yes, generate the map; (b) keep the hand map and a refresh script | (a), M6 (F-P7-013 recommendation) | F-P7-013, F-P7-007 | Spec-and-process EPIC | T7 |
| Q-17 | `p7-maintainability-tests.md` "Open questions" 7 | Is the nightly timeout a regression in the TypeScript step (56 commits between two heads) or runner load? A timed run settles it; this review runs none. | (a) a follow-up task to time it; (b) accept S7 as the fix and skip the diagnosis | (a), D4: cheap, and it decides whether the fix is a test change or a code fix. Source states only the need | F-P7-010, F-P2-001 | The S7 fix | T6 |
| Q-18 | `p7-maintainability-tests.md` "Open questions" 4 (F-P7-018); `p2-history.md` F-P2-010 | Should the test-control tooling (about 1,600 lines of run queue, selection and reaper) stay in the runtime wheel or become an optional extra? The tooling itself is a documented consumer feature (answered). | (a) keep in the wheel; (b) an optional extra | F-P7-018 leaves it to the owner. D4: (b), since a runtime install carries tooling most consumers do not use; cost low | F-P7-018, F-P2-010 | Packaging todo | T10 |
| Q-19 | `p1-code-library.md` F-P1A-021 | Is same-id restore or store rebalancing needed? A tenant never moves between stores and a restore makes a new tenant id, so its IRIs change and links that hold them break. | (a) build same-id restore; (b) build store move; (c) both; (d) neither, document it | M1 gives no side. D4: (a) if MWBv2 holds tenant IRIs in links (unverified, see Q-25), else (d) | F-P1A-021, F-P1A-014 | Data-and-operations EPIC | T10 |
| Q-20 | `p1-code-library.md` F-P1A-008 | Is SHACL shape validation a library capability? Today it lives only under `api`, so the library alone validates with pydantic and consumer rules. | (a) yes, move it into the core; (b) no, fix the docstring path and say so | Not stated beyond "decide". D4: (a), since P5 moves enforcement below all surfaces and every new surface needs the same validation | F-P1A-008, F-P5-005 | Enforcement-core EPIC | T5 |
| Q-21 | `p4-landscape.md` F-P4-005; `p5-target.md` S5 walk-through ("unverified at the pin") | What may a delete event reveal to a subscriber, and what delivery guarantee does the stream state? Platforms leak here and the toolkit's behaviour is unchecked. | (a) filter deletes through the same policy and state "at least once with resume"; (b) leave and document | (a), P4 (F-P4-005 recommendation) | F-P4-005, F-P1A-012 | Enforcement-core EPIC | T1 |
| Q-22 | `p4-landscape.md` F-P4-022; `p5-target.md` F-P5-008 | How far does search go: text only, or also vector search? Story S5 needs words in text, which has no support today (a contains lookup on labels). | (a) text index port now, vector later; (b) text only; (c) both now | (a), P5 (F-P5-008 recommendation) | F-P5-008, F-P1A-019, F-P4-022 | Search EPIC | T9 |
| Q-23 | `p5-target.md` F-P5-010 | How does a consumer extend a toolkit class? Fifteen of the target's 51 associations start at a toolkit class, which a consumer model cannot extend. | (a) a declared mixin or slot set; (b) move such links into the toolkit | Source gives both with no choice. D4: (a), the toolkit stays generic | F-P5-010 | Model-standards EPIC | T9 |
| Q-24 | `handover.md` "Stage A" (M4 open, to P5: tenancy beyond policy) | Is the tenant a first-class concept beyond a policy rule? No platform surveyed has first-class tenants; the target model has a Tenant class. | (a) yes, as modelled; (b) policy only | D4: (a), since the toolkit already has tenancy as a capability and the model shows it. M4 gave none | F-P4 matrix rows, F-P5-009 | none (confirmed by the EA check, Q-26) | T10 |
| Q-25 | `handover.md` "Stage A" (M1 open: MWBv2 cost unverified); `p1-code-library.md` F-P1A-021; `p1-code-api-generator.md` F-P1B-006, F-P1B-020; `p3-declared.md` F-P3-005 | Do the MWBv2 cost cells marked "unverified" hold? For example: does MWBv2 rely on a tenant root validator, hold its own routes for comments, files and dump, write its own client, or keep tenant IRIs in links? | (a) the lead reads MWBv2 at `3adb83ce` and fills them; (b) accept "unverified" in the backlog | (a), M1 left it "for P6"; P6 read the front end but not these cells | F-P1A-021, F-P1B-006, F-P1B-020, F-P3-005, F-P7-018 | MWBv2 cost column of the backlog | T2 |
| Q-26 | `handover.md` "Owner item still open"; `p5-target.md` line 101; `tasks.md` 4.4 | Your Enterprise Architect check of `model/target.qea`: run Project Integrity Check, check the six package diagrams, revise. | (a) check now; (b) after p8; (c) record as a todo | (c) or (a): handover says record it and go on; D4: keep as a todo in `tasks.md` | F-P5-010 | Re-read and regeneration of `target*.yaml` | T9 |

### Already answered

| Item | Answer | Where |
|---|---|---|
| P6 generate or configure | Option B: generate contracts, configure behaviour in W3C forms | `p6-generate-or-configure.md` "Owner's decision" |
| User stories | S1 to S8 confirmed | `handover.md` S-11 |
| F-P1B-005 severity | Kept high | `handover.md` PR 2 |
| Agent cap | Raised (nine spawns, S-9) | `handover.md` |
| Testkit test control | A documented consumer feature (F-P0-013, F-P1A-006 refuted). Only its packaging is still open, Q-18 | `verification/stage-A.md` |
| Nightly failures of 2026-12-02 and 03 | Explained: one slow test past 120 s in a lane that runs slow tests (F-P2-001, F-P2-002); where the lane runs is Q-14 | `p2-history.md` |
| Typed TS or React client in scope (F-P1B-020) | Yes in effect: option B and S1 name a generated client | `p6` option B, `p5-target.md` F-P5-003 |
| Generic routes for comments, assignments, files, dump (F-P1B-006) | Yes in effect: S2, S3, S4, S6 need them (F-P5-001) | `p5-target.md` |
| Roles and workflows from the model on both paths (F-P1B-015) | Yes in effect: option B table and F-P6-003 | `p6` |
| Workflow as a target concept (F-P4-010, M4 open to P5) | In the target model (`rp:Workflow`, `rp:Transition`); to be confirmed with Q-26 | `p5-target.md` |
| Exact vs contains catalogue lookup (F-P2-018 second half) | Owner's own earlier answer: exact for the identifier, contains for labels | `verification/stage-B.md` |
| Task 4.4 | Open: listed as Q-26 | `handover.md` |

### Todos that need no decision

F-P2-004 (mark DEC-21 superseded on the decisions page), F-P2-006 and F-P2-007 (cite decisions as
`<change-id> DEC-n`, name reversals), F-P6-004 (measure the generic share of MWBv2 pages in the
React EPIC), F-P1A-029 and F-P3-009 (spec capabilities as the key, P1 names as aliases). The lead
files these as ordinary todos.

Added by the lead:

| Q-id | Source | Question | Options | Recommended and why | Blocks |
|---|---|---|---|---|---|
| Q-27 | backlog B5; `fine-grained-access/proposal.md` | The in-flight `fine-grained-access` adds per-property access in today's REST-side checks; B5 moves enforcement into the core. Which goes first? | (a) finish `fine-grained-access` as planned, B5 moves it later; (b) reshape `fine-grained-access` to land on B5's enforcement point; (c) pause it until B5 | (b), lead: the property checks are written once, where every surface reaches them; its own proposal puts it last in the backlog anyway | B5, `fine-grained-access` |

## Owner's decision (task 5.2)

Decided by the owner on 2026-12-04, on this document as V4 verified it:

- **Backlog: approved as ordered.** The 17 EPICs B1 to B17 and their order stand. They are
  proposed, not opened (No-gos); each is shaped by `epic-planning` when its turn comes and
  re-checks its findings against develop then (RISK-1).
- **Docs restructure: accepted as a bundle**, the five recommendations: the background study in
  an Archive section of the site (D-Q1, Q-08); the user manual dissolved into how-to pages (D-Q2);
  the first hour ends at the API over HTTP until the typed client exists (D-Q3); `:page-revised:`
  replaced by a quadrant tag and a last-checked date that `check-docs` enforces (D-Q4); three docs
  EPICs, B15, B16, B17 (D-Q5).
- **Open questions Q-01 to Q-27: carried as todos** in `tasks.md` (R-0012), each with the EPIC
  that settles it; the owner decides each when that EPIC is shaped. Q-03 is answered by
  `module-size-and-layers`; Q-08 is decided with D-Q1.

## Appendix A: every finding, ranked

`#` is the rank among the 130 distinct open findings (severity, then P); `-` marks an `info`,
refuted or merged row, kept so no finding is lost. Columns as in § How the findings were ranked.

| # | Id | Sev | V | C | R | P | MWBv2 | Epic | Claim |
|---|---|---|---|---|---|---|---|---|---|
| 1 | F-P5-005 | critical | 5 | L | 5 | 3.3 | medium | B5 | Enforcement lives in the REST gate; `Session` and `UnitOfWork` check nothing |
| 2 | F-P5-001 | critical | 5 | L | 4 | 3.0 | low | B6 | Comments, threads, assignments, files, dump and restore have no REST route; S2, S3, S4, S6 break |
| 3 | F-P5-002 | critical | 5 | XL | 2 | 1.4 | none | B8 | Only REST exists: no MCP, gated SPARQL or GraphQL, so S6 and S7 cannot be built |
| 4 | F-P5-009 | high | 4 | S | 5 | 9.0 | low | B1 | Any caller with a valid token can create a tenant (a database and a bucket) |
| 5 | F-DOC-003 | high | 4 | S | 4 | 8.0 | none | B15 | Getting-started installs `v0.7.0` while current is `0.27.0`; its test never runs the pinned tag |
| 6 | F-P6-001 | high | 4 | S | 3 | 7.0 | none | B2 | Toolkit mixes generation and start-up configuration with no stated rule |
| 7 | F-P1A-002 | high | 5 | M | 4 | 4.5 | medium | B1 | `open_session` defaults switch invariants off: no keys, guards, removal refusal or dependence |
| 8 | F-DOC-004 | high | 5 | M | 3 | 4.0 | none | B15 | Adopter's first hour ends printing one object in memory; serving comes at step 12 or needs EA |
| 9 | F-P2-001 | high | 4 | M | 4 | 4.0 | low | B1 | Nightly generator lane red since 2026-12-02 on one test past 120 s; no generator lane on PRs |
| 10 | F-P4-002 | high | 4 | M | 4 | 4.0 | none | B8 | MCP 2026-07-28 makes a server an OAuth 2.1 resource server, with no protocol session |
| 11 | F-P5-006 | high | 4 | M | 4 | 4.0 | none | B5 | No service agent can act for a user with at most the user's rights |
| 12 | F-P1A-003 | high | 5 | L | 5 | 3.3 | medium | B5 | Session, Transaction, UnitOfWork check no access; bus handlers get full reach |
| 13 | F-P4-001 | high | 5 | L | 5 | 3.3 | none | B8 | MCP platforms (Supabase, Directus) run every tool call under the connecting user's permissions |
| 14 | F-DOC-005 | high | 4 | M | 2 | 3.0 | none | B17 | No page shows a client application using the generated TS types or HTTP API |
| 15 | F-P4-013 | high | 4 | L | 5 | 3.0 | none | B9 | The SPARQL Protocol leaves authorisation to the implementation |
| 16 | F-P7-001 | high | 3 | M | 3 | 3.0 | none | B3 | Per-test service builds cost up to about 1,120 s, 40 % of recorded unit time |
| 17 | F-P1B-013 | high | 4 | L | 4 | 2.7 | medium | B10 | EA-first path is one-way: the `.qea` is read-only, so LinkML edits drift or are lost |
| 18 | F-P5-003 | high | 5 | L | 2 | 2.3 | medium | B7 | The generated client is types only: no calls, no hooks |
| 19 | F-P0-001 | high | 3 | L | 3 | 2.0 | medium | B4 | `session.py` is the hotspot on size (2,235 lines), summed CC 334 and churn (104 commits) |
| 20 | F-P0-002 | high | 3 | L | 3 | 2.0 | medium | B6 | API is the largest, most coupled theme; router, kit, openapi, documents about 1,000 lines each |
| 21 | F-P6-002 | high | 5 | XL | 3 | 1.6 | medium | B11 | MWBv2 hand-writes about 44k front-end lines against 9k back end; toolkit generates only types |
| 22 | F-P5-004 | high | 5 | XL | 2 | 1.4 | high | B11 | No form or view schema is generated; every page is hand-written |
| 23 | F-P7-010 | medium | 3 | S | 4 | 7.0 | none | B1 | The nightly fails every night on one generator test timing out in the TypeScript step |
| 24 | F-P2-004 | medium | 2 | S | 4 | 6.0 | none | B2 | DEC-21 (strict commit policy) was reversed without a record; the docs still state it |
| 25 | F-P7-006 | medium | 3 | S | 3 | 6.0 | none | B3 | One parametrised test costs 190 s: 54 cases, each a fresh service and grants |
| 26 | F-P1B-024 | medium | 2 | S | 3 | 5.0 | none | B14 | Every write runs pyshacl in a thread; safety rests on a per-digest warm-up |
| 27 | F-P2-012 | medium | 3 | S | 2 | 5.0 | none | B15 | Tutorial still carries two workarounds; the rewrite was deferred to open #597 |
| 28 | F-P3-003 | medium | 3 | S | 2 | 5.0 | none | B4 | `Session.catalogue` builds `SparqlCatalogue` with no injection point; NFR-flexibility-02 refuted in part |
| 29 | F-P7-012 | medium | 2 | S | 3 | 5.0 | low | B6 | Public facade names kept in three hand lists, checked by 228 parametrised cases |
| 30 | F-DOC-008 | medium | 2 | S | 2 | 4.0 | none | B15 | `:page-revised:` on 14 pages, each edited 2 to 61 times since, so no longer means reviewed |
| 31 | F-DOC-010 | medium | 3 | S | 1 | 4.0 | none | B16 | Docs address agents only as contributors; no `llms.txt` or docs MCP for adopters |
| 32 | F-P0-010 | medium | 2 | S | 2 | 4.0 | none | B15 | Testing page says PR gate takes "a few minutes"; the feature job takes 16.8 min |
| 33 | F-P1A-009 | medium | 2 | S | 2 | 4.0 | none | B4 | Three rule registries repeat one structure in a 694-line module |
| 34 | F-P2-002 | medium | 2 | S | 2 | 4.0 | none | B1 | Testing page says nightly leaves slow tests out; the generator lane runs them |
| 35 | F-P2-005 | medium | 2 | S | 2 | 4.0 | medium | B2 | DEC-37's typed metamodel (`Person_` over `Field`) was never built nor recorded as dropped |
| 36 | F-P2-007 | medium | 2 | S | 2 | 4.0 | none | B2 | At least eleven decisions were reversed later, mostly without naming the reversal |
| 37 | F-P2-010 | medium | 2 | S | 2 | 4.0 | low | B3 | Test-control tooling reversed three times in three weeks; it now ships in the wheel |
| 38 | F-P1A-015 | medium | 3 | M | 4 | 3.5 | low | B12 | Mapper reads an owned subclass as its parent; CURIEs in `uri` slots not expanded |
| 39 | F-P4-003 | medium | 3 | M | 4 | 3.5 | none | B8 | Supabase and Directus add LLM guardrails on permissions: read-only, tool groups, deletes off |
| 40 | F-P4-005 | medium | 3 | M | 4 | 3.5 | none | B5 | Supabase Realtime authorises inserts and updates per subscriber but not deletes, no delivery guarantee |
| 41 | F-P5-010 | medium | 4 | M | 3 | 3.5 | none | B12 | A consumer model cannot add links to a toolkit class (15 of 51 target associations) |
| 42 | F-P5-011 | medium | 4 | M | 3 | 3.5 | low | B5 | "Only the assignee" cannot be a rule: no condition on the caller's relation to the resource |
| 43 | F-DOC-007 | medium | 3 | M | 3 | 3.0 | none | B16 | Four reference contents generated; routes, settings, CLI options hand-written; several references missing |
| 44 | F-P0-003 | medium | 1 | S | 2 | 3.0 | none | B4 | CC gate caps every block at 10, so per-function CC cannot rank hotspots |
| 45 | F-P0-009 | medium | 3 | M | 3 | 3.0 | none | B3 | Unit time concentrates in API tests (56 %) and a few slow files |
| 46 | F-P0-011 | medium | 3 | M | 3 | 3.0 | none | B3 | Generator lane is the slowest CI job, unrecorded, red in 2 of 3 nightlies |
| 47 | F-P1A-005 | medium | 3 | M | 3 | 3.0 | none | B10 | Generator-only schema functions live in the library's `schema_structure.py` |
| 48 | F-P1A-008 | medium | 4 | M | 2 | 3.0 | none | B5 | Core validates with pydantic only; SHACL lives in `api`; a docstring points to a missing module |
| 49 | F-P1A-012 | medium | 3 | M | 3 | 3.0 | low | B14 | Live events are single-process; Redis bus allows one consumer per deployment |
| 50 | F-P1A-013 | medium | 3 | M | 3 | 3.0 | low | B14 | Message bus delivers in process, at most once; observer work is lost on a stop |
| 51 | F-P1A-014 | medium | 3 | M | 3 | 3.0 | none | B14 | Tenant dump and restore hold everything in memory and do synchronous I/O |
| 52 | F-P1A-018 | medium | 3 | M | 3 | 3.0 | low | B14 | HTTP base never retries; S3 adapter retries through boto |
| 53 | F-P1A-020 | medium | 3 | M | 3 | 3.0 | low | B4 | `Tenancy` takes 20 constructor parameters; its module mixes five concerns |
| 54 | F-P1B-004 | medium | 3 | M | 3 | 3.0 | low | B14 | A generic `PUT` opens up to three sessions and reads the graph three times, then again to answer |
| 55 | F-P1B-008 | medium | 3 | M | 3 | 3.0 | low | B6 | Entrypoints import library services directly instead of one application-service port |
| 56 | F-P1B-015 | medium | 4 | M | 2 | 3.0 | low | B10 | On the LinkML path roles and workflow files are hand-written; only EA derives them |
| 57 | F-P1B-022 | medium | 3 | M | 3 | 3.0 | low | B5 | A failed assignee release is logged and left; the principal stays assignee |
| 58 | F-P2-003 | medium | 3 | M | 3 | 3.0 | none | B3 | PR gate decided at about 3 min now takes 16.8 min; the feature lane grew nine-fold |
| 59 | F-P2-008 | medium | 3 | M | 3 | 3.0 | none | B3 | Merges without the full gate were routine: admin merges, generator lane skipped |
| 60 | F-P2-019 | medium | 3 | M | 3 | 3.0 | none | B3 | Generator lane doubled in a week (14:32 to 27-29 min) |
| 61 | F-P4-010 | medium | 2 | S | 1 | 3.0 | none | B12 | Directus offers workflow; no RDF library or W3C standard covers it beyond ODRL duties |
| 62 | F-P4-015 | medium | 2 | S | 1 | 3.0 | none | B5 | No W3C or Solid standard expresses row- or class-level policies; ODRL has no evaluation algorithm |
| 63 | F-P7-011 | medium | 3 | M | 3 | 3.0 | none | B3 | CI runs 6 to 10 times slower per test than local; test counts also grew |
| 64 | F-P7-013 | medium | 3 | M | 3 | 3.0 | none | B2 | Scenario map kept by hand; 63 % of rows stop at the requirement |
| 65 | F-P1B-006 | medium | 5 | L | 3 | 2.7 | medium | B6 | Discussions, assignments, files, dump/restore and app data have no generic route |
| 66 | F-P1B-020 | medium | 5 | L | 3 | 2.7 | medium | B7 | Client output is TypeScript types only: no HTTP client, fetch functions or React hooks |
| 67 | F-DOC-006 | medium | 3 | M | 2 | 2.5 | none | B15 | 17 of 55 product pages mix genres, 7 of 13 user-manual pages; release notes in how-tos |
| 68 | F-P0-004 | medium | 3 | M | 2 | 2.5 | medium | B4 | Root `__init__.py` is a 527-line facade into 12 themes, third most churned |
| 69 | F-P1A-007 | medium | 3 | M | 2 | 2.5 | low | B4 | Library public face cannot be separated from `api`; testkit imports `api` |
| 70 | F-P1B-003 | medium | 3 | M | 2 | 2.5 | medium | B6 | `install_service` takes 23 keywords; `ServiceKit.__init__` repeats them |
| 71 | F-P1B-014 | medium | 3 | M | 2 | 2.5 | none | B10 | LinkML-first diagrams cover classes only: no enums, mixins, workflow states or module imports |
| 72 | F-P2-011 | medium | 3 | M | 2 | 2.5 | none | module-size-and-layers | Layer direction stated two ways: AGENTS.md and converter against the library contract |
| 73 | F-P4-007 | medium | 3 | M | 2 | 2.5 | none | B12 | Files are a first-class platform area; LDP models them as Non-RDF Sources |
| 74 | F-P4-011 | medium | 3 | M | 2 | 2.5 | none | B6 | LDP and Web Annotation Protocol require ETags and expect If-Match on updates |
| 75 | F-P6-003 | medium | 3 | M | 2 | 2.5 | low | B10 | LinkML-first path hand-writes roles and workflows; EA path derives them |
| 76 | F-P7-003 | medium | 2 | M | 3 | 2.5 | none | B3 | 151 of 248 feature-tier scenarios are also proven by 204 unit tests (134.7 s) |
| 77 | F-P7-019 | medium | 2 | M | 3 | 2.5 | low | B4 | Split `tenancy.py` into routing, lifecycle and restore |
| 78 | F-P1A-019 | medium | 4 | L | 3 | 2.3 | low | B13 | Lookup and contains filters are unindexed SPARQL substring matches; cost grows with the tenant |
| 79 | F-P0-005 | medium | 2 | M | 2 | 2.0 | low | B4 | `tenancy.py` and `iris.py` are large; renames hide their churn |
| 80 | F-P1A-021 | medium | 3 | L | 3 | 2.0 | medium | B14 | Tenants never move between stores; a restore makes a new tenant id, so IRIs change |
| 81 | F-P2-006 | medium | 2 | M | 2 | 2.0 | none | B2 | Decision ids are not unique across changes; code cites bare ids |
| 82 | F-P5-007 | medium | 3 | M | 1 | 2.0 | none | B12 | A comment cannot be anchored to part of a document: no Web Annotation selector |
| 83 | F-P5-012 | medium | 3 | M | 1 | 2.0 | none | B12 | No general provenance read: only move history and the live stream reach a client |
| 84 | F-P1A-004 | medium | 3 | L | 2 | 1.7 | none | B5 | Property-level read access is a seam that always answers "every slot" |
| 85 | F-P1A-022 | medium | 3 | L | 2 | 1.7 | low | B10 | Migrations are hand-written SPARQL in YAML, not derived from a schema difference |
| 86 | F-P5-008 | medium | 3 | L | 1 | 1.3 | none | B13 | No full-text or vector search: lookup is `contains` over labels and marked slots |
| 87 | F-P7-008 | low | 2 | S | 3 | 5.0 | none | B3 | `.test_durations` is stale: 1,438 of 5,180 unit functions lack an entry; shards balanced on old data |
| 88 | F-DOC-009 | low | 2 | S | 2 | 4.0 | none | B15 | 34 of 89 pages are the background study, in the product navigation |
| 89 | F-DOC-012 | low | 2 | S | 2 | 4.0 | none | B15 | Decision history sits inside explanation pages beside the ADRs |
| 90 | F-P0-012 | low | 2 | S | 2 | 4.0 | none | B3 | Only the unit tier has recorded durations; other tiers only CI job totals |
| 91 | F-P0-017 | low | 2 | S | 2 | 4.0 | none | B3 | Nightly unit shards are unbalanced by up to 1.7 × |
| 92 | F-P1A-011 | low | 2 | S | 2 | 4.0 | none | B4 | An activity has two identities: a provisional `urn:uuid:` minted in three places, then the policy IRI |
| 93 | F-P1A-025 | low | 2 | S | 2 | 4.0 | none | B14 | SPARQL parsing and JSON-LD run under process-wide locks |
| 94 | F-P1B-009 | low | 2 | S | 2 | 4.0 | none | B6 | `prefix_routes` imports private `openapi` names and breaks a cycle with a local import |
| 95 | F-P1B-011 | low | 2 | S | 2 | 4.0 | none | B6 | Move and transaction routes gate on `read`; the real check is inside |
| 96 | F-P1B-021 | low | 2 | S | 2 | 4.0 | none | B2 | Package description omits the generator and service kit |
| 97 | F-P1B-026 | low | 2 | S | 2 | 4.0 | none | B6 | A tenant created over HTTP is always on the default store |
| 98 | F-P2-009 | low | 2 | S | 2 | 4.0 | none | B2 | Ten archived changes carry unticked tasks; one ticks a task not done |
| 99 | F-P2-015 | low | 2 | S | 2 | 4.0 | low | B14 | Catalogue port half-closed: `Session` holds the concrete class; NDJSON does not escape line separators |
| 100 | F-P3-004 | low | 2 | S | 2 | 4.0 | none | B5 | Slot-level read access neither declared nor built, yet listings pass through `readable_slots`, which answers every slot |
| 101 | F-P3-006 | low | 2 | S | 2 | 4.0 | none | module-size-and-layers | `AGENTS.md` states the opposite layer direction to the spec, import contract and architecture pages |
| 102 | F-P3-010 | low | 2 | S | 2 | 4.0 | none | B2 | Public behaviour without spec: tenant listing route, context URL from service base, six internal guarantees |
| 103 | F-P3-011 | low | 2 | S | 2 | 4.0 | none | B15 | Six built and declared behaviours appear on no docs page |
| 104 | F-P3-012 | low | 2 | S | 2 | 4.0 | none | B5 | Specs say the event stream respects access but not how soon a revoked grant takes effect |
| 105 | F-P3-015 | low | 2 | S | 2 | 4.0 | none | B2 | 16 requirements have no scenario-map row; 5 have a test mapped elsewhere, 6 no test found |
| 106 | F-P1A-010 | low | 1 | S | 2 | 3.0 | none | B4 | Two `served_root` functions answer different questions with different failure modes |
| 107 | F-P1A-016 | low | 1 | S | 2 | 3.0 | none | B5 | A collection modifier learns whether an IRI is a registered aggregate of a member class |
| 108 | F-P1A-023 | low | 1 | S | 2 | 3.0 | none | B4 | Three write paths with overlapping signatures: Session, Transaction, UnitOfWork |
| 109 | F-P1B-010 | low | 1 | S | 2 | 3.0 | none | B14 | `Lookups` and `stored_file_class` are rebuilt per request or per operation |
| 110 | F-P2-016 | low | 1 | S | 2 | 3.0 | none | class-hierarchy-parts | Two "most specific class" rules remain after the change that made one |
| 111 | F-P2-017 | low | 1 | S | 2 | 3.0 | none | B3 | Redis test-container image floats on a tag, though the plan pinned by digest |
| 112 | F-P2-018 | low | 1 | S | 2 | 3.0 | low | B6 | A malformed prefix body answers 422, not the decided 400; awaits the owner |
| 113 | F-P3-002 | low | 1 | S | 2 | 3.0 | none | B2 | A spec requirement names a repository hook the repository does not ship |
| 114 | F-P3-014 | low | 1 | S | 2 | 3.0 | none | B2 | The spec store holds 25 `rp-*` capabilities plus a `soa-review` folder, not 27 |
| 115 | F-P4-012 | low | 2 | S | 1 | 3.0 | none | B6 | Hydra is a CG draft; LinkML 1.12 adds `gen-openapi` |
| 116 | F-P7-009 | low | 1 | S | 2 | 3.0 | none | B3 | 423 non-slow ids record 2 s or more each, 59 % of recorded time |
| 117 | F-P7-018 | low | 2 | S | 1 | 3.0 | low | B14 | About 1,600 lines of documented test-control tooling ship in the runtime wheel |
| 118 | F-P1B-018 | low | 2 | M | 3 | 2.5 | none | B10 | Lint step patches LinkML's `Linter` at run time with `mock.patch` |
| 119 | F-DOC-002 | low | 1 | S | 1 | 2.0 | none | B2 | Archived OpenSpec changes link four docs targets that do not exist |
| 120 | F-DOC-011 | low | 1 | S | 1 | 2.0 | none | B15 | A running measurement log of about 75 lines sits inside `develop/index.adoc` |
| 121 | F-DOC-016 | low | 1 | S | 1 | 2.0 | none | B16 | `models.adoc` includes 8 of 9 generated class diagrams; `rp_prefixes.mmd` never shown |
| 122 | F-P0-014 | low | 2 | M | 2 | 2.0 | none | module-size-and-layers | 20 adapter imports of services: allowed by `themes-layered`, forbidden by AGENTS.md direction |
| 123 | F-P1A-024 | low | 1 | S | 1 | 2.0 | none | B14 | Every commit costs a second round trip: an `ASK` confirms the version token |
| 124 | F-P1A-029 | low | 2 | M | 2 | 2.0 | none | B4 | Library themes do not follow feature areas; provenance split across three places |
| 125 | F-P3-008 | low | 2 | M | 2 | 2.0 | none | B2 | Requirement altitude varies: some state one function's detail, others a whole route family |
| 126 | F-P3-009 | low | 1 | S | 1 | 2.0 | none | B2 | P1's module grouping differs from the 25 spec capabilities |
| 127 | F-P7-004 | low | 2 | M | 2 | 2.0 | none | B3 | 89 of 106 container-tier scenarios are also proven at unit over conformance-held fakes |
| 128 | F-P7-007 | low | 2 | M | 2 | 2.0 | none | B3 | 57 tests map to no requirement, 46 generator structure guards; 731 rows map only to a capability |
| 129 | F-P7-020 | low | 2 | M | 2 | 2.0 | none | B4 | Three rule registries; provenance and activity ids have no one home |
| 130 | F-P4-016 | low | 2 | M | 1 | 1.5 | none | B6 | JSON-LD Framing shapes a graph into a predictable tree |
| - | F-DOC-013 | info | 1 | - | 1 | - | none | B15 | All toolkit names cited by product pages exist at the pin |
| - | F-DOC-014 | info | 1 | - | 1 | - | none | B15 | Every product page except the start page is linked from `questions.adoc` |
| - | F-P0-007 | info | 1 | - | 1 | - | none | B10 | Generated artefacts (49,748 lines) outweigh hand-written Python (47,349 lines) |
| - | F-P0-008 | info | 1 | - | 1 | - | none | B3 | Tests are 3.2 × the hand code; 78 % of test functions are unit tests |
| - | F-P0-015 | info | 1 | - | 1 | - | none | B4 | Theme import graph is acyclic; core and schema carry most fan-in; library never imports generator |
| - | F-P0-016 | info | 1 | - | 1 | - | none | B2 | Path churn undercounts because files moved often; history spans one month |
| - | F-P1A-017 | info | 1 | - | 1 | - | none | B14 | List cursors are not signed; a forged one moves only within readable data |
| - | F-P1A-026 | info | 1 | - | 1 | - | none | B3 | Every port has a conformance suite run against fake and real adapter |
| - | F-P1A-027 | info | 3 | - | 1 | - | none | B6 | Library core holds no LLM, MCP or GraphQL code |
| - | F-P1A-028 | info | 1 | - | 1 | - | none | B14 | One store adapter (Fuseki), one identity adapter (Zitadel), one token type (JWT) |
| - | F-P1A-030 | info | 1 | - | 1 | - | none | B5 | Access check answers 404 when the caller sees nothing; refused writes look like absence |
| - | F-P1B-007 | info | 3 | - | 1 | - | none | B6 | Service exposes REST and SSE only: no SPARQL, GraphQL, MCP or LLM surface |
| - | F-P1B-012 | info | 2 | - | 1 | - | none | B6 | Reads negotiate seven representations; writes take JSON and JSON-LD only |
| - | F-P1B-016 | info | 1 | - | 1 | - | none | B10 | The generator models its own data in LinkML (79 classes and enums) |
| - | F-P1B-019 | info | 1 | - | 1 | - | none | B10 | Generation is all-or-nothing per run, with staging, manifest hashes and safe stale-file removal |
| - | F-P1B-023 | info | 2 | - | 2 | - | none | B5 | Event stream re-reads access only after `access_ttl_seconds` |
| - | F-P1B-025 | info | 2 | - | 1 | - | none | B6 | Routes are fixed at start-up; a schema change needs a restart |
| - | F-P2-014 | info | 2 | - | 1 | - | none | B2 | 27 intended capabilities are neither built nor declared |
| - | F-P3-001 | info | 1 | - | 1 | - | none | B2 | Specs and code agree: 338 of 341 requirements have code; 228 of 277 catalogue rows built, declared, documented |
| - | F-P3-013 | info | 1 | - | 1 | - | none | B2 | D-4 has no status for a requirement met by a document or manual step |
| - | F-P4-014 | info | 2 | - | 1 | - | none | B12 | SHACL 1.2 Core is a Working Draft; UI and rules are separate specs |
| - | F-P4-017 | info | 1 | - | 1 | - | none | B14 | Change feeds lag even on mature platforms (Hasura, TerminusDB) |
| - | F-P4-021 | info | 1 | - | 1 | - | none | B12 | Of 12 surveyed RDF libraries, none covers discussions, workflow, files or LLM exposure |
| - | F-P6-004 | info | 2 | - | 1 | - | none | B11 | The generic share of MWBv2's bespoke pages is not measured |
| - | F-P7-002 | info | 1 | - | 1 | - | none | B3 | Spec scenarios are rarely proven many times: 614 of 1,060 have one test |
| - | F-P7-021 | info | 1 | - | 1 | - | none | B3 | 45 adversarial files hold 38 % of unit time but are a role split, not duplication |
| - | F-DOC-015 | medium | - | - | - | - | none | - | Both tutorials need a model path a semi-skilled adopter may lack; none serves LinkML-first (merged) |
| - | F-P0-013 | medium | - | - | - | - | low | - | Shipped testkit holds 1,236 lines of this repository's test-selection tooling (refuted) |
| - | F-P1A-006 | medium | - | - | - | - | low | - | Shipped testkit holds this repository's test-run tooling, about 1,600 lines (refuted) |
| - | F-P7-005 | low | - | - | - | - | none | - | 27 scenarios are proven at three tiers (merged) |
| - | F-P7-014 | low | - | - | - | - | none | - | Testing page says the nightly skips slow tests, but the generator lane runs them (merged) |
| - | F-DOC-001 | info | - | - | - | - | none | - | Anchor `#how-long-the-checks-take` defined nowhere (refuted) |
| - | F-P1B-005 | high | 5 | M | 5 | 5.0 | low | B1 | Any caller with a valid token can create a tenant (a database and a bucket) (same work as F-P5-009) |
| - | F-P4-004 | high | 5 | L | 5 | 3.3 | none | B5 | Mature platforms express access as a pre-pagination query filter keyed on the caller (same work as F-P5-005) |
| - | F-P1B-002 | high | 3 | M | 3 | 3.0 | low | B6 | `Documents` holds parsing, framing, part IRIs, SHACL, seven renderings and summaries (same work as F-P0-002) |
| - | F-P4-006 | high | 5 | L | 2 | 2.3 | none | B7 | Vibe-coder platforms ship a typed client generated from the schema (same work as F-P5-003) |
| - | F-P7-016 | high | 4 | L | 3 | 2.3 | medium | B6 | Split the API modules with the fixture change and a use-case port; 56 % of unit time (same work as F-P0-002) |
| - | F-P1A-001 | high | 3 | L | 3 | 2.0 | low | B4 | `session.py` holds six concerns in `Session` and `Transaction` (same work as F-P0-001) |
| - | F-P1B-001 | high | 3 | L | 3 | 2.0 | medium | B6 | `ServiceKit` is both composition root and a façade of about thirty consumer operations (same work as F-P0-002) |
| - | F-P7-015 | high | 3 | L | 3 | 2.0 | low | B4 | Split `session.py` first: the strongest hotspot on every axis, its tests cheap (same work as F-P0-001) |
| - | F-P3-005 | medium | 4 | S | 5 | 9.0 | low | B1 | No requirement says who may create a tenant; the create route checks no action (same work as F-P5-009) |
| - | F-P7-017 | medium | 3 | S | 3 | 6.0 | none | B10 | Generator-only functions in `schema_structure.py` make edits touch a manifest input that stops every pytest session (same work as F-P1A-005) |
| - | F-P4-020 | medium | 3 | S | 1 | 4.0 | none | B16 | Docs now serve agents: `llms.txt`, raw Markdown, docs MCP (same work as F-DOC-010) |
| - | F-P0-006 | medium | 3 | M | 3 | 3.0 | low | B10 | `schema_structure.py` is large, churned and a generator input; each edit stops pytest (same work as F-P1A-005) |
| - | F-P4-018 | medium | 4 | M | 2 | 3.0 | none | B15 | Benchmark docs separate newcomer path from reference; first hour ends running (same work as F-DOC-004) |
| - | F-P4-008 | medium | 3 | M | 2 | 2.5 | none | B12 | W3C Web Annotation covers comments, replies, tags on any resource or part (same work as F-P5-007) |
| - | F-P4-009 | medium | 3 | M | 2 | 2.5 | none | B12 | History and tracing are product features; PROV-O is the standard vocabulary (same work as F-P5-012) |
| - | F-P1B-017 | medium | 3 | L | 3 | 2.0 | low | B10 | Generator depends on library internals: 28 `schema_structure` imports, listing internals, API `Documents` (same work as F-P1A-005) |
| - | F-P2-013 | medium | 3 | L | 3 | 2.0 | medium | B4 | `session.py` was restructured once, only for the cascade, and has regrown (same work as F-P0-001) |
| - | F-P3-007 | low | 2 | S | 2 | 4.0 | none | B1 | Testing page says the nightly leaves slow tests out; `make test-generator` does not (same work as F-P2-002) |
| - | F-P4-022 | low | 2 | S | 1 | 3.0 | none | B13 | Supabase pairs vector storage with similarity search for AI and RAG (same work as F-P5-008) |
| - | F-P4-019 | low | 3 | M | 2 | 2.5 | none | B16 | FastAPI generates its reference from docstrings; Django hand-writes it (same work as F-DOC-007) |
| - | F-P1B-027 | info | 1 | - | 1 | - | none | B6 | API layer is 7,227 hand lines, four modules over 900 lines (same work as F-P0-002) |
