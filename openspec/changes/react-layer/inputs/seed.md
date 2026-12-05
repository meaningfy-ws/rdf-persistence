<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of react-layer (backlog B11)

The seed is backlog row 8, **B11 Generic React layer, and a real React attempt**, of the toolkit
critical review, approved by the owner on 2026-12-04:
`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog.

| Field | Value (as P8 states it) |
|---|---|
| Wave | 8, after B7 and B8; before B9, B12, B13, B14 |
| Appetite | LARGE |
| Why | the follow-up of DEC-17: prove stories S1 to S8 on a real app; a generic list, detail and form layer from SHACL UI |
| Findings | F-P6-002 (high), F-P5-004 (high), F-P6-004 (info, "measured inside") |
| Risk | high if adopted wholesale; adopted page by page, never forced |
| Depends on | B7 (`typed-ts-client`, `rp_client.ts`), B10 (`generator-boundary`, form hints on the shapes) |
| Open questions | none |

The findings, as their stage reports word them:

- **F-P6-002** (`analysis/p6-generate-or-configure.md`): "The generation boundary sits where the
  consumer writes least: MWBv2 hand-writes ~44k front-end lines against ~9k back-end lines, and the
  toolkit generates only types for the front end." Recommendation: "Generate a typed client and add
  a generic, SHACL-UI-driven React layer (F-P5-003, F-P5-004)."
- **F-P5-004** (`analysis/p5-target.md`): "No form or view schema is generated, so every list,
  detail and form page is hand-written." Recommendation: "Generate a UI schema from the shapes and
  let a generic React layer render it; decided in P6."
- **F-P6-004** (`analysis/p6-generate-or-configure.md`): "The share of MWBv2's bespoke pages that is
  generic list, detail and form code is not measured." Recommendation: "Measure it in the follow-up
  React EPIC before choosing how far the generic layer goes." P8 files it as a todo needing no
  decision.

The owner's option B (`p6-generate-or-configure.md`, § Owner's decision; `AGENTS.md` principle 2):
forms and views are "SHACL UI hints on the shapes ... rendered by one generic React layer"; the
risk accepted is that SHACL 1.2 UI is a Working Draft (F-P4-014). P6 names this EPIC: "A generic UI
layer must be good enough that a vibe-coder's agent prefers it to writing pages: that is the
follow-up React EPIC of DEC-17."

The review's DEC-17 (`toolkit-critical-review/proposal.md`): the vibe-coding scenario is proved on
paper, stories S1 to S8 walked (`analysis/p5-target.md` § User-story walk-throughs).

## The lead's brief for this change (2026-12-05)

- Read P5 (stories S1 to S8), P6 (option B), F-P6-004, and the toy example's web part
  (`examples/toy-library/web/`).
- Plan a small generic React layer (list, detail, form) that reads the served shapes and hints at
  run time and calls B7's client; reuse first (P-0008: an existing SHACL form library,
  react-hook-form, TanStack Query) and compare variants; where it ships (a package in this repo, or
  in the example) and how it is tested (component tests, one end-to-end test on the toy).
- "A real React attempt": prove the stories on the toy, page by page; never force a consumer to
  adopt it. Define what "proved" means per story.
- Generic only. Load `meaningfy-building:ui-testing`.

## What B7 and B10 leave this change

- B7 (`typed-ts-client` DEC-6, tasks "Open issues"): no React hooks there; "Hooks belong to the
  React layer B11 shapes; openapi-react-query ... is its candidate."
- B10 (`generator-boundary` DEC-9, DEC-10, design § "What B7 and B11 receive"): the shapes with
  `sh:name`, `sh:description`, `sh:order`, `sh:group`, constraints, and the read-only, editor and
  viewer hints of `FORM_TERMS`; list-column hints left for B11 to ask for (R-0021); RISK-10: "B11
  decides precedence" between the read-only hint and a named editor.
