# Analysis: how the files are written

Every document in this folder follows this page. Decisions: [design.md](../design.md) D-1 to D-4,
D-8; the pinned commit is `1431881bb` (DEC-8), MWBv2 is pinned at `3adb83ce`.

## Files (D-1)

| File | Written by | Holds |
|---|---|---|
| `README.md` | lead | this page |
| `handover.md` | lead, each stage end | the state, the next task, open questions |
| `p0-baseline.md` | M3 | metrics (D-6) |
| `p1-code-library.md`, `catalogue-rows-p1a.md` | M1 | library capabilities and findings, blind; requirement rows |
| `p1-code-api-generator.md`, `catalogue-rows-p1b.md` | M2 | API and generator capabilities and findings, blind; requirement rows |
| `p2-history.md` | M3 | intent, decisions, dropped scope, drift |
| `p3-declared.md` | M5 | declared requirements against the catalogue |
| `docs-inventory.md` | M4 | every docs page: quadrant, revised date, code it describes |
| `requirements-catalogue.md` | lead merges, M5 fills the status column | the one catalogue (DEC-12) |
| `p4-landscape.md` | M4 | products, standards, docs benchmark |
| `p5-target.md`, `model/target.qea`, `model/target_prefixes.yaml`, `model/target.yaml`, `model/target.md` | lead | target concepts, model, story walk-throughs, gaps |
| `p6-generate-or-configure.md` | lead | decision paper |
| `p7-maintainability-tests.md` | M6 | splits, test redundancy, run strategy |
| `p8-synthesis.md` | lead | ranked findings, backlog, docs restructure |
| `verification/stage-<A,B,C>.md` | V1 to V3 | sample checks (D-12) |

One owner per file; nobody writes a file they do not own.

## Shape of a pass document

1. **Summary** (one page at most): what the pass asked, the top five findings by severity, anything
   unexpected, the limits of the pass (for P1: the accepted leaks, below).
2. **Body**: the pass's own content (capabilities, metrics, matrix), each claim with evidence.
3. **Findings**: one table in the format below, ids in order.

## Finding format (D-2)

| Column | Content |
|---|---|
| Id | `F-<pass>-<nnn>`: passes `P0`, `P1A` (M1), `P1B` (M2), `P2`, `P3`, `P4`, `P5`, `P6`, `P7`, `P8`, `DOC` (docs inventory) |
| Claim | one sentence |
| Evidence | one or more of: `path:line` at `1431881bb` (paths relative to the repository root); a metric with the command that produced it; a spec requirement (`rp-<capability>` and its requirement title); a URL with the product version and the date read (`YYYY-MM-DD`). Nothing else counts; a claim without one says `unverified` |
| Severity | D-3 below |
| Recommendation | one sentence; "none" for `info` |
| MWBv2 cost | `none`, `low`, `medium` or `high`, with one line why |
| Status | `open`, `confirmed`, `refuted`, `merged into F-…` |

Example (the shape only, not a claim):

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-P1A-012 | The session service holds three concerns: unit of work, change tracking and event dispatch | `rdf_persistence/persistence/services/session.py:40-410`; `make complexity`: rank E for `Session.commit` | high | split per concern in a follow-up EPIC | low: public API unchanged | open |

A finding is never deleted: a refuted one stays, marked `refuted` with the reason (RISK-2).
Name the tool behind each finding in the evidence when it is not obvious (`GitNexus query`,
`Serena find_referencing_symbols`, `ast-grep`).

## Severity (D-3)

| Severity | Meaning | Example |
|---|---|---|
| `critical` | blocks the target scenario, or risks data loss or a security breach | a write path that skips the access check |
| `high` | a design choice that makes a major capability harder, or a large measured cost | one module of 2,000 lines holding three concerns |
| `medium` | local complexity, duplication, or a gap with a workaround | two helpers that build the same IRI two ways |
| `low` | a polish item | an inconsistent name |
| `info` | an observation, no action | the package uses one store adapter per backend |

## Requirements catalogue (D-4)

Columns: Id, Statement, Sources, Evidence, rp- spec, Status.

- **Id**: `FR-<capability>-nn` for functional requirements, the capability named as the code shows
  it (P1); `NFR-<ISO 25010 characteristic>-nn` for non-functional ones, the characteristic one of
  `functional-suitability`, `performance-efficiency`, `compatibility`, `interaction-capability`,
  `reliability`, `security`, `maintainability`, `flexibility`, `safety`.
- **Statement**: one behaviour a caller sees, at requirement altitude, not one per function
  (RISK-6).
- **Sources**: any of `C` code, `S` spec, `D` doc, `H` history.
- **Evidence**: per source, the symbol or `path:line`, the spec requirement, the doc page, the
  archived change.
- **rp- spec**: the `rp-*` capability the row maps to, or `-`. A P1 grouping that differs from the
  specs is itself a finding.
- **Status**, derived from the sources:

| Status | Sources | Example |
|---|---|---|
| `built, declared, documented` | C + S + D | saving an aggregate in one transaction, specified and on a docs page |
| `built, declared, undocumented` | C + S | the same, with no docs page |
| `built, documented, unspecified` | C + D | a CLI flag described in a how-to, no spec requirement |
| `built only` | C | a helper the code exposes publicly, mentioned nowhere |
| `declared, unbuilt` | S or D, no C | a spec requirement with no code behind it |
| `historical only` | H alone | a capability an archived change intended, neither built nor declared now |
| `contradicts` | C and S or D disagree (overrides the others) | the spec says reject, the code silently drops |

Example row (the shape only):

| Id | Statement | Sources | Evidence | rp- spec | Status |
|---|---|---|---|---|---|
| FR-persistence-04 | A caller saves an aggregate and its parts in one transaction, or nothing is saved | C, S | C: `persistence/services/session.py`, `Session.commit`; S: `rp-aggregate-store` "Atomic save" | `rp-aggregate-store` | `built, declared, undocumented` |

In stage A, M1 and M2 write rows with Sources `C` only and leave Status `-`; M5 fills it in stage B.

## Feature areas (D-8)

P1, P4 and P5 group by these areas, so their results line up:

1. modelling (EA-first and LinkML-first, DEC-18)
2. CRUD and queries
3. transactions and concurrency
4. validation
5. identity and tenancy
6. access control
7. discussions and annotations
8. workflow and state
9. events and change feeds
10. provenance and tracing
11. files
12. search
13. API surfaces (REST, MCP, SPARQL, GraphQL; DEC-13)
14. LLM exposure
15. client types and SDK (TypeScript, React)
16. operations (migrations, observability, deploy)
17. developer experience and docs

Example: a P4 matrix row is one product or standard, one column per area, each cell `yes`,
`partial`, `no` or `n/a`, with the source in a footnote.

## Verification (D-12)

The verifier writes one row per sampled finding: id, verdict (`confirmed`, `wrong` with the
correct reading, `unverifiable`), what it re-read. A pass is accepted with at most one `wrong` and
no `unverifiable`.
