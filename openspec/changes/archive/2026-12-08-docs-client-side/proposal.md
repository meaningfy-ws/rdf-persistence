<!-- Parents: backlog EPIC B17 of the archived review `2026-12-04-toolkit-critical-review`
     (analysis/p8-synthesis.md § Backlog row B17, § Docs restructure § 4 gaps G2, G8, G9, G10 and
     § 5 row 3); finding F-DOC-005 (re-checked open, inputs/recheck.md); `docs-first-hour` DEC-3
     (G2 is B17's). Requirements: `rp-developer-checks` (the `check-docs` rules, `check-example`).
     No consumer change waits on it (D-12): the need is the adopter's client. Seeds: inputs/seed.md. -->

# EPIC: Docs for the client side and the configured artefacts

> Shaped 2026-12-05 by a planner subagent. B17-Q1 to B17-Q5 were answered by the developer on
> 2026-12-05, each as recommended ([inputs/qa.md](inputs/qa.md)); they are DEC-1 to DEC-5.

**Golden-thread parent:** backlog EPIC B17 and § Docs restructure of
`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`.

**Order.** Rolling. Stage 1 lands once `docs-first-hour` (B15) is merged; stage 2 once B7
(`typed-ts-client`) and stage 3 of B10 (`generator-boundary`) are on `develop`. Pages of B8, B9, B11
and later EPICs ship with those EPICs, held to it by stage 1's check after this change is archived.

## Appetite

**SMALL.** One rule added to `check-docs` with its data file, one section of
`develop/agents.adoc`, one tutorial on an extended example, one explanation page. Existing structure
is reused: the checker, the example runner, B15's tree. The P8 row said MEDIUM; SMALL fits because
the code EPICs carry their own pages (DEC-1): P8 sized the whole page set (G2, G3, G7 to G10),
of which B17 keeps two pages and one checker rule. Two stages, one PR each.

## Why

No page shows a client application (F-DOC-005): an adopter who finishes `tutorials/first-api` has an
API and no way, in the docs, to call it from a web page. The pages that would fix it depend on code
not yet built (B7, B8, B9, B10, B11), and four of those EPICs plan their own pages already. What is
missing is the frame: which page each EPIC owes and where it goes, a check that an EPIC cannot close
without it, and the two pages no EPIC claims.

## Solution outline

- **Stage 1, the frame.** A register, `docs/pages-owed.toml`, lists each page a change owes: path,
  gap id, nav section, owning change. `make check-docs` fails when an archived change's page is
  missing, when a row names no change, or when a present page sits outside its nav section. The rule
  is written in `develop/agents.adoc#pages-owed`. The first rows are in
  [page-list.md](page-list.md).
- **Stage 2, the two unclaimed pages.** `tutorials/first-react-app.adoc` (G2) continues the first-api
  project: generate the typed client, build a React page that lists and creates books.
  `architecture/generate-and-configure.adoc` (G8, with G10's remainder) explains which artefact is
  generated code and which is configured data, in one table linking each detail page.

## How it succeeds, how it fails, and how that is checked

| It succeeds when | It fails when | Checked by |
|---|---|---|
| A code EPIC cannot be archived without the pages it owes | a change is archived with a page missing, or a row names a typo'd change | the register rule, with a planted case per failure ([design.md#d-2](design.md#d-2)) |
| A reader goes from the first API to a React page calling it | the tutorial skips a step or its code drifts from the client | the example typechecks in `make check-example`; a cold reader (`@manual` M1) |
| A reader can say for each artefact whether it is generated code or configured data | the table misses an artefact the generator writes | the checker compares the table with the generator's steps (M2) |
| No page is planned twice | a register row duplicates a page another change plans | the page list cites each owner's task |

## Key decisions

- **DEC-1 (developer, B17-Q1 (a), 2026-12-05).** B17 writes only the pages no code EPIC plans: G2 and G8. G3, G7
  (B7), the MCP how-to (B8), the form-hints reference (B10) and the collaboration-routes how-to (B6)
  stay with their changes. Rejected: moving G2 into B7 and G8 into B10 (two gated plans reopen).
- **DEC-2 (developer, B17-Q2 (a), 2026-12-05).** Enforcement is a `check-docs` rule on a register, failing when an
  archived change lacks its page. Rejected: a written rule only (nothing fails); a per-PR check
  mapping code to changes (no reliable mapping).
- **DEC-3 (developer, B17-Q3 (a), 2026-12-05).** The React example typechecks in `make check-example`; a cold reader
  runs it once at delivery. Rejected: a Node run against the served example (B7 already proves the
  client at run time); a browser test (a new tool for one page).
- **DEC-4 (developer, B17-Q4 (a), 2026-12-05).** G10's remainder (policy file, workflow files, frames) gets no page of
  its own: once B10 lands those files are generated, so G8's table names each and links the how-to
  that says what to write in the schema. Rejected: one reference page per file format.
- **DEC-5 (developer, B17-Q5 (a), 2026-12-05).** G2 uses plain React on B7's client and does not wait for B11; B11
  owes the update of G2 when its layer lands (its register row). Matches `docs-first-hour` DEC-3.
- **DEC-6.** Pages of B9 and B11 are registered by those changes, not here: a row may name only a
  change on `develop` (D-2 rule 1).

## Rabbit-holes

- **Enforcing per stage.** The rule fires at archive; per stage, the checker reads the register.
- **Writing pages for B8, B9, B11.** Theirs; this change adds no placeholder page.
- **A React app framework.** The tutorial uses Vite's React template, one component, no router or
  state library.

## No-gos

- No page for a feature not on `develop` when its stage starts.
- No edit to another change's folder; the report names what B9 and B11 should register.
- No browser test, no new CI job; no change to `rdf_persistence/` or `rdf_persistence_generation/`.
- No consumer term on any page.

## What Changes

- New: `docs/pages-owed.toml`; the rule in `docs/tools/check_docs.py` with tests;
  `develop/agents.adoc#pages-owed`; `tutorials/first-react-app.adoc`;
  `architecture/generate-and-configure.adoc`; `examples/first-api/web/`.
- Changed: `docs/tools/check_example.py` (a web step), `examples/first-api/pyproject.toml`,
  `.github/workflows/ci.yaml` and `nightly.yaml` (Node in the example jobs), `nav.adoc`,
  `questions.adoc`, `tutorials/first-api.adoc` ("Where next").

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: ADDED "A change cannot be archived without the pages it owes" and "The
  client tutorial's example typechecks against its generated client".

## Impact

- Every later code EPIC: its proposal lists its pages and adds register rows; archiving fails
  without them.
- Docs: two new pages, one nav section ("How-to: clients and surfaces"), `develop/agents.adoc`.
- Tooling: `check_docs.py`, `check_example.py`, their tests in `tests/unit/tooling/`, two workflows.
- MWBv2: none.

## Reconciliation (rolling; final at stage 2's PR)

| Shape item | State | PR | Delivered as / differs because |
|---|---|---|---|
| Stage 1: the register `docs/pages-owed.toml` | delivered | #836 | rows 1 to 7 of page-list.md, as planned |
| Stage 1: the rule in `check_docs.py` with tests | delivered | #836 | rules 0 to 3 of D-2; T1 one table of 15 cases; red run not seen (DD-2) |
| Stage 1: `develop/agents.adoc#pages-owed` | delivered | #836 | as D-3, plus the frame table of page-list.md; question in `questions.adoc` |
| Success row 1: a code EPIC cannot be archived without its pages | delivered | #836 | a planted case per failure (TC-1.1-1 to 15) |
| Success row 4: no page planned twice | delivered | #836 | rule 0 fails a path twice; page-list.md cites each owner's task |
| Spec delta, first requirement | delivered, narrowed | #836 | its last sentence matches D-2's messages (DD-4); scenarios unchanged |
| What Changes, not listed but changed | delivered | #836 | `CHANGELOG.md`, `tests/audit/scenario-map.csv` (one row for T1, DD-3) |
| `nav.adoc` | delivered | #1036 | G2 under `Start here`, G8 under `Explanation`; `How-to: clients and surfaces` already added by `typed-ts-client` |
| Stage 2: `check_example.py` step `web`, T2 | delivered | #1036 | as D-4; the `node_modules` skip of `code_files()` was already on `develop` (DD-6), so 2.1 added only its test rows |
| Stage 2: example `web/`, CI Node | delivered, differs | #1036 | as D-4 plus `toolkit-typescript` (DD-5, redundant with one entry, kept to match the how-to); the typecheck catches a wrong-typed or missing field, not an unknown one (DD-8) |
| Stage 2: G2 tutorial | delivered, differs | #1036 | as D-5 with three departures from the outline: the library's bare id, `npm install`, the whole `vite.config.ts` (DD-9) |
| Stage 2: G8 explanation page | delivered, differs | #1036 | as D-6 plus the rows D-6 did not list and a "neither" side for records, documentation and the migration draft (DD-7) |
| Success rows 2 and 3 (M1, M2) | delivered | #1036 | `evidence/cold-read.md`: M2 pass in round 2, M1 pass end to end with a headless browser, wording fixed in round 2 |
| Under the floor | not fixed | #836, #1036 | stage 1 S1 to S5 and stage 2 W1, S6 to S11 stay listed in design.md; none was taken into a task |
| Not on the plan, added by stage 2 | delivered | #1036 | the `\[[tool.rp-generate]]` escape on five pages (develop's `make build-docs` failed on a duplicate anchor); the S4 assignees row of the scenario map, left out by #1005; the first-api snapshot in `test_generate_config.py` |
