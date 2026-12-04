# EPIC: A critical review of the toolkit, from its code to a target data-centric middleware

## Appetite

LARGE. Analysis only: nine passes, each a document in `analysis/`, ending in a sequenced backlog
of follow-up EPICs. Several capabilities are examined (the library, the generator, the service
kit, the tests, the docs) and a target is drawn, but no library code, test, spec or doc page
changes here. The refactors and the docs rewrite are the follow-up EPICs.

## Why

The toolkit grew to 324 Python modules (about 52,000 lines), 698 test files, 27 living specs and
123 archived changes in two months, driven by its first consumer's needs one change at a time.
No one has yet read it whole, from the code up, to ask whether its architecture, its reliance on
code generation and its test suite are the simplest that would do, or what it lacks to be a
general toolkit for data-centric applications. That reading must come before more refactors and
before the docs are rewritten for adopters, or both will rest on what the specs claim rather than
on what the code does.

**Golden-thread parents:** the archived `soa-python-rdf-orm` (DEC-1 to DEC-39, the original bet
and the library survey in `docs/.../background/soa/`), the archived `toolkit-v1-foundation`
(PD-1 to PD-28), and `docs/.../requirements/` (use cases and capabilities). The owner's brief is
in [`inputs/seeds/`](inputs/seeds/seed-1-owner-brief.md); every decision below traces to
[`inputs/qa.md`](inputs/qa.md).

## Solution outline

The review reads the toolkit at one pinned commit (DEC-8) in passes. Each pass writes one
document in the finding format (DEC-10), and each is sample-verified before the next starts
(DEC-11).

| Pass | Question it answers | Reads |
|---|---|---|
| P0 Baseline | How big, how coupled, how much is generated, how long the tests take | code, tests, git history, existing timings |
| P1 Code | What can the code do, and what requirements does it imply? (blind, DEC-3) | code only: GitNexus, Serena, ast-grep |
| P2 History | What was intended, decided, dropped; where did the code drift? | the 123 archived changes |
| P3 Declared | What do the specs, ADRs and architecture pages claim, and where do they differ from P1 and P2? | `openspec/specs/`, `docs/` |
| P4 Landscape | What do comparable libraries, application platforms and W3C standards cover that we do not? | the earlier survey, platform docs, standards |
| P5 Target | What must a middleware offer so that a semi-skilled person can vibe-code a React app on it? | P1 to P4 |
| P6 Generate or configure | Should model artefacts be generated code or configuration read at run time? | P1, P4, P5, MWBv2 |
| P7 Maintainability and tests | Where to split or merge; which tests prove what; how to need fewer full runs | P0, P1 |
| P8 Synthesis | What do we do, in what order? | all passes |

Outcomes:

1. **A requirements catalogue** (DEC-12): every functional requirement by capability, every
   non-functional one by ISO 25010 characteristic, each tagged code, spec or doc, so the gaps
   between what is built, declared and documented are visible.
2. **A target model and gap list** (DEC-5, DEC-13, DEC-17): the target middleware's concepts,
   modelled in EA and derived into LinkML, covering transactions, CRUD, access control,
   discussions, tracing and provenance, and native exposure to LLMs; its API surfaces in order;
   proved on paper against three reference applications (DEC-6).
3. **A decision paper on generation versus configuration** (DEC-14), assessed for MWBv2 and for
   this toolkit's own code, preferring W3C standards where one fits.
4. **A maintainability and test report** (DEC-16) with concrete splits, redundant tests mapped to
   scenarios, and a run strategy that needs fewer full runs.
5. **A backlog of follow-up EPICs** (DEC-1), ranked by value, cost and risk, each with its MWBv2
   cost (DEC-4), plus the docs restructure (DEC-15).

## Key decisions

- **DEC-1**: Analysis only; the EPIC ends in a sequenced backlog of follow-up EPICs for refactors
  and the docs rewrite. Reason: the full brief is beyond HUGE and the refactors need the evidence
  first. Rejected: analysis plus first refactors.
- **DEC-2**: The materials live in `openspec/changes/toolkit-critical-review/analysis/`; the
  docs-rewrite EPIC promotes what lasts into Antora. Reason: they are drafts until decided.
  Rejected: writing straight into `docs/background/`.
- **DEC-3**: P1 reads code only, no specs or docs. Reason: a reader given the specs first finds
  what they claim. Rejected: reading everything at once.
- **DEC-4**: Every recommendation is open, breaking ones included; each states its migration cost
  for MWBv2. Reason: the review must be free to question the architecture. Rejected: only changes
  MWBv2 absorbs without rework.
- **DEC-5**: LinkML stays the single source of truth for code, and W3C vocabularies are reused.
  The target model is co-authored in EA (`.qea`): the agent adds and modifies model elements
  there, the owner revises them in EA, and LinkML is derived with the toolkit's own
  `rp-uml2linkml` converter. Reason: the owner models in EA and likes the agent editing there;
  this also exercises the converter. Rejected: LinkML only.
- **DEC-18**: The toolkit serves two modelling paths, and the review treats both as requirements:
  EA-first (author in `.qea`, derive LinkML) and LinkML-first (vibe-model LinkML directly, skip
  `.qea`, revise from UML diagrams generated from the LinkML). Today the converter only reads
  `.qea` and the generator draws Mermaid from LinkML; P1, P4 and P5 assess what each path lacks
  (for example writing back to `.qea`). Reason: the owner and others will use either path.
- **DEC-6**: Three reference applications measure the gaps: MWBv2, the toy library example, and
  one invented application (a review or approval tool with discussions). Reason: three shapes make
  the gaps concrete. Rejected: MWBv2 only.
- **DEC-7**: The in-flight changes (`module-size-and-layers`, `fine-grained-access`,
  `graphql-read-api`, `second-store`, `ldes-view`, `class-hierarchy-parts`) carry on; the review
  reads them as planned and comments on them. Rejected: freezing them until P8.
- **DEC-8**: The review is pinned to commit `1431881bb` (develop, 2026-12-03). Reason: findings
  must stay reproducible while develop moves. Rejected: refreshing before P8.
- **DEC-9**: A lead with about four parallel members, each pass run once, under ten agents in all.
  Rejected: a large multi-agent workflow.
- **DEC-10**: Every finding has an id, a claim, evidence (file:line, a metric or a spec), a
  severity, a recommendation and its MWBv2 cost; each pass adds a one-page summary. Rejected:
  free prose.
- **DEC-11**: Before the next pass starts, an independent agent re-verifies about ten sampled
  findings against their evidence; the owner reads the summary only. Rejected: the owner reviewing
  each pass whole.
- **DEC-12**: One requirements catalogue: functional by capability, non-functional by ISO 25010,
  each tagged with its source. Rejected: Cockburn use cases.
- **DEC-13**: The target exposes its API surfaces in this order, all behind one access policy:
  REST, MCP, gated SPARQL, GraphQL. Reason: REST is what a vibe-coded React app needs first, MCP is
  the LLM requirement, the other two reuse the same policy. Rejected: GraphQL first; order left open.
- **DEC-14**: P6 assesses generation versus configuration twice: for MWBv2 as the sample consumer,
  and for refactoring this toolkit itself. Reason: the owner's addition in round 1.
- **DEC-15**: The docs target is Diátaxis, benchmarked against two or three mature framework docs
  (for example FastAPI, Django, Hasura), each page tagged with its quadrant and the date last
  checked against the code. Rejected: cleaning up the current structure.
- **DEC-16**: P7 answers three questions: which tests are redundant (mapped to scenarios, per
  `test-suite-care`), what could be generated or configured instead of hand-written, and a run
  strategy needing fewer full runs (change-based selection, contract tests at layer boundaries,
  fewer container tests). Rejected: redundancy only.
- **DEC-17**: The vibe-coding scenario is proved on paper: the invented application's 5 to 8
  user stories walked through the target, each break recorded. A real React attempt is a
  follow-up EPIC. Rejected: building one here.

## Rabbit-holes

- **P4 surveying the world.** The landscape is bounded to the libraries already surveyed plus at
  most six application platforms and the standards named in the brief; each claim about another
  product cites a dated source.
- **P5 designing the middleware.** P5 stays at concept and requirement altitude: concepts,
  requirements and gaps, never an API design or a schema to the slot.
- **P6 prototyping.** The decision paper argues from the code and the standards; a spike, if one is
  needed, is a follow-up EPIC.
- **Running the test lanes.** Members run no test lane (the repository's guards); P0 and P7 read
  timings from the latest CI run and the durations table. Any measurement the lead needs is one
  run, at the pinned commit.
- **Order of passes.** P1 must finish before its member reads anything else; P2 to P4 may run in
  parallel with each other after P1; P5 to P8 follow in order.

## No-gos

- No change to library or generator code, tests, living specs or docs pages; only the files of
  this change.
- No React application, spike or prototype.
- No edit to the in-flight changes (DEC-7).
- No new dependency.
- Nothing published or sent outside the repository; the backlog EPICs are proposed, not opened.
- No consumer terms leave this change folder (AGENTS.md principle 3).

---

## What Changes

- New `openspec/changes/toolkit-critical-review/analysis/` with one document per pass (P0 to P8),
  the requirements catalogue, the target model (`.qea` and the LinkML derived from it), the
  generation-versus-configuration decision paper and the follow-up backlog.
- No change to the package, its tests or its specs.

## Capabilities

### New Capabilities

None. The follow-up EPICs carry the spec deltas.

### Modified Capabilities

None.

## Reconciliation (as delivered, P-0004)

The shape against what was produced. Owner decisions taken during delivery are S-1 to S-13 in
[`design.md` § Delivery decisions](design.md#delivery-decisions).

| Promised | Delivered | Where | PR |
|---|---|---|---|
| P0 baseline | done; measured 163 library and 105 generator files (47,349 hand-written lines, not the shape's "about 52,000" over 324 modules, which counted generated and test helpers), 562 test files, 17 findings | `analysis/p0-baseline.md` | #754 |
| P1 code, blind (DEC-3) | done by two blind members (library; API and generator), 57 findings, 187 catalogue rows | `analysis/p1-code-*.md`, `catalogue-rows-p1*.md` | #754 |
| P2 history | done over all 123 archived changes, 19 findings, 27 historical and 21 drift rows | `analysis/p2-history.md` | #755 |
| P3 declared | done; 341 of 341 spec requirements in the catalogue (the "27 living specs" are 25 `rp-*` specs, `soa-review` and the README) | `analysis/p3-declared.md` | #755 |
| P4 landscape | done, 30 matrix rows and the docs benchmark, 22 findings | `analysis/p4-landscape.md` | #754 |
| Outcome 1, the catalogue (DEC-12) | done, 277 rows with status | `analysis/requirements-catalogue.md` | #755 |
| Docs inventory (DEC-15) | done, 89 pages with quadrant and revised date, 16 findings | `analysis/docs-inventory.md` | #755 |
| Outcome 2, target model and gap list (DEC-5, DEC-13, DEC-17) | done on paper: 52 concepts, stories S1 to S8 walked, 12 findings. The `.qea` was written by the agent and read back by `rp-uml2linkml`; **the owner's EA revision (task 4.4) is not done**, carried as an open todo | `analysis/p5-target.md`, `analysis/model/` | #756 |
| Outcome 3, generate or configure (DEC-14) | done; the owner decided option B | `analysis/p6-generate-or-configure.md` | #756 |
| Outcome 4, maintainability and tests (DEC-16) | done, 21 findings and a run strategy | `analysis/p7-maintainability-tests.md` | #756 |
| Outcome 5, backlog and docs restructure (DEC-1, DEC-15) | done; approved by the owner (task 5.2) | `analysis/p8-synthesis.md` | PR 5 |
| DEC-9 under ten agents | not held: the owner raised the cap (S-9, S-12); members used read-only helpers, stage D a team of four | `design.md` S-9, S-12 | - |
| DEC-11 verify before the next pass starts | changed: passes were pipelined and each verified as it arrived (S-8); one session for all stages (S-1) | `analysis/verification/` | - |
| D-13 GitNexus index at the pin | not met: the re-index was stopped and not restarted (S-10); evidence rests on symbols, tests and the import graph | `design.md` S-10 | - |
| RISK-4, the `.qea` working copy | the starting copy is MWBv2's model emptied (S-7), rows cloned from EA-written rows; the read-back is clean but for three lines kept on purpose | `analysis/model/target.uml-report.txt` | #756 |

## Impact

None on code, APIs or dependencies. The backlog will shape the next refactors of the library,
the generator and the service kit, the docs rewrite, and MWBv2's migration path.

## Risks

- **RISK-1** (owner): develop moves during the review and findings go stale. Accepted, held by
  DEC-8; the backlog EPICs re-check their findings against develop when they start.
- **RISK-2** (accepted by the owner, round 3): the blind P1 reports a capability that is not
  there or misreads one. Mitigation: every P1 capability cites a symbol and either an execution
  flow (GitNexus) or a test that exercises it; DEC-11's sample favours high-severity findings;
  P3 marks each P1 claim confirmed or refuted, and a refuted claim stays in the record, marked.
- **RISK-3** (accepted): claims about other products come from marketing pages or old versions.
  Mitigation: each claim cites its source URL, the product version and the date read, primary
  sources (official docs, the repository) before marketing pages; a claim without a primary
  source is marked unverified and cannot alone drive a recommendation.
- **RISK-4** (accepted): an agent edit corrupts the `.qea` file or changes more than intended,
  since the toolkit has no `.qea` writer. Mitigation: the agent edits a working copy, never a file
  EA has open; after each edit the converter reads the copy back and the derived LinkML must
  differ only by the intended change; the owner opens and revises the copy in EA before it
  replaces the original; if a write breaks the copy, that iteration falls back to the
  LinkML-first path (DEC-18).
