<!-- Parents: backlog EPIC B15 of the archived review `2026-12-04-toolkit-critical-review`
     (analysis/p8-synthesis.md § Backlog row B15 and § Docs restructure, DEC-15 of that review);
     findings F-DOC-003, F-DOC-004 (F-P4-018), F-DOC-006, F-DOC-008, F-DOC-009, F-DOC-011 to
     F-DOC-014, F-P0-010, F-P3-011 (F-P2-012 already fixed, inputs/recheck.md). Requirements:
     `rp-developer-checks` (the `check-docs` rules, the CI jobs). No consumer change waits on it
     (D-12): the need is the adopter's first hour. MWBv2 cost: none. Seeds: inputs/seed.md. -->

# EPIC: Docs restructure and the adopter's first hour

> Shaped 2026-12-04 by a planner subagent. D-Q1 to D-Q5 are the owner's (2026-12-04). Q-09 and
> B15-Q1 to B15-Q5 were answered by the owner on 2026-12-04, each as recommended
> ([inputs/qa.md](inputs/qa.md)); they are DEC-4 (strictness) and DEC-7 to DEC-11.

**Golden-thread parent:** backlog EPIC B15 and § Docs restructure of
`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md` (the page
map there is this EPIC's inventory, re-checked in [inputs/recheck.md](inputs/recheck.md)).

**Order.** First of three docs EPICs (D-Q5): B16 (generated reference, docs for agents) starts once
this EPIC has fixed the tree; B17 rolls with the code EPICs. Runs in parallel with B1 and B2.

## Appetite

**MEDIUM**, at its top: about 28 working days by the page counts (design.md § Size). One new
check family in `check-docs`, one new tested example and its runs, one new tutorial, one new
reference page, the nav and start page rewritten, 14 moves (7 final, 7 ahead of their split),
1 merge, 16 splits, 35 pages retired to an Archive section (34 in stage 2, `open-decisions` in stage 4), up to 14 ADRs and one how-to. No change to `rdf_persistence/` or
`rdf_persistence_generation/` beyond three docstrings that name a moved page. Four stages, one PR
each (DEC-10); stage 4's ADRs and how-to are the cut line (DEC-11).

## Why

An adopter who opens the docs today installs a release 20 versions old (F-DOC-003), and their first
hour ends with one object printed from an in-memory script; serving the API waits until step 12 of
a 14-step manual, or a tutorial that needs Enterprise Architect (F-DOC-004). The docs mix genres,
with upgrade notes inside how-tos (F-DOC-006); freshness is not visible (F-DOC-008); the background
study fills 38 % of the navigation (F-DOC-009). None of this needs code to fix, and every later EPIC
adds pages to this tree, so it is fixed first.

## Solution outline

- **Stage 1, the first hour.** `tutorials/first-api.adoc` replaces `getting-started`: install the
  current release, write a one-class LinkML model, run `rp-generate` (part 1); serve it with
  `install_service` over the toolkit's fakes, sign a token, create and read a resource over HTTP,
  open the OpenAPI page (part 2). Its code is a tested example, `examples/first-api/`, in the
  `toy-library` pattern: the page includes it, never copies it. The pin it shows equals `VERSION`
  (a `check-docs` rule), release-please moves it, and the example runs on every PR against the PR's
  code and nightly against the pinned tag (DEC-8).
- **Stage 2, the structure.** The start page gets three doors (adopter, consumer developer,
  contributor) and names the four kinds of page; the nav follows the target tree of the synthesis
  (§ 2.2). The user manual dissolves into how-to pages: 14 moves and the manual index merged into
  `howto/index.adoc`, which keeps the manual's order as one "build an application" list (D-Q2). The
  34 background pages leave the product sections for an "Archive" nav section, banner kept (D-Q1).
  Every moved page carries `:page-aliases:` (DEC-9).
- **Stage 3, the splits.** The 16 pages that mix genres lose their reference parts to reference
  pages, and their upgrade notes to one new page, `reference/upgrade-notes.adoc` (DEC-7).
  With them: the measurement log out of `develop/index.adoc` (F-DOC-011), the
  PR-gate time on `develop/testing.adoc` (F-P0-010), and `id_source`, the catalogue's time targets
  and the escaping rule documented (F-P3-011).
- **Stage 4, freshness and decision history.** Every page carries `:page-quadrant:` and
  `:page-checked:`, `check-docs` fails without them (DEC-4), and every product page is checked against the code once to set its date. `:page-revised:`
  goes, with its rule in `develop/agents.adoc#revised` and the line in `AGENTS.md`. The still-valid
  decisions of `open-decisions.adoc` and the dated revision of `generation.adoc` become ADRs (G11).
  A how-to for the LinkML-first path, revising the model from its generated diagrams (G6).

## How it succeeds, how it fails, and how that is checked

Written test-first, in the order the PLAN keeps.

| It succeeds when | It fails when | Checked by |
|---|---|---|
| A reader with no context reaches a running API called over HTTP from the start page, in one tutorial | the tutorial needs a page it does not link, a tool it does not install, or a step it skips | a cold reader (a fresh agent given only the page) carries it out on a clean machine; its stuck points are fixed until none remain (`evidence/cold-read.md`) |
| The tutorial's code is what the page shows, and it runs | the page copies code that drifts, or the example passes while the page differs | every code block is an `include::` of the example; `make check-example` runs it on each PR; the include check already fails a missing tag |
| The pin the reader copies is the current release, and that release runs the page | the pin lags `VERSION`, or the page teaches what the release lacks | the new `check-docs` pin rule (a test plants an old pin and sees it fail); the nightly run against the tag |
| No link breaks: old URLs, xrefs, archived changes and `AGENTS.md` links still resolve | a moved page loses its alias, or an xref names an old path | `check-docs` link check (resolves through aliases); a test of the built site that an old URL redirects, run once at delivery |
| Every product page says its quadrant and when it was last checked | a page is missing a tag, or carries a quadrant outside the five | the new `check-docs` tag rule, with a planted page per failure |
| How-to pages hold steps only; the reference and upgrade notes are found where the start page says | a split leaves a release note or an option table in a how-to | the stage-3 checker reads each split page against its row of [page-map.md#splits](page-map.md#splits) (`evidence/docs-owed.md`) |
| The archive is out of the product sections, still built and linked | an archive page drops from the nav (it would fail `check_nav`) or a product page links into it as current | `check-docs` nav check; the checker lists product pages linking `background/` |
| Nothing consumer-specific enters | a consumer term appears on a new page | the existing consumer-term scan of `check-docs` |

## Key decisions

- **DEC-1 (owner, D-Q1).** The background study stays in the site, in a nav section "Archive"
  after the product sections, paths unchanged, banner kept; `architecture/open-decisions.adoc` joins
  it once its still-valid decisions are ADRs.
- **DEC-2 (owner, D-Q2).** The user manual dissolves into how-to pages; `howto/index.adoc` keeps its
  order as one "build an application" list; `user-manual/index.adoc` merges into it.
- **DEC-3 (owner, D-Q3).** The first hour ends at the API answering over HTTP; the React tutorial
  (G2) waits for the typed client (B7, then B17). The tutorial serves over the toolkit's in-memory
  fakes, as `toy-library` does, and says where a real store comes in (`howto/install`).
- **DEC-4 (owner, D-Q4; strictness B15-Q5 (a), 2026-12-04).** `:page-revised:` is
  replaced by `:page-quadrant:` (tutorial, how-to, reference, explanation, archive) and
  `:page-checked:` (the date the whole page was last checked against the code). `check-docs` fails
  a page under `pages/` without a valid quadrant, and a non-archive page without a date or with a
  future one. Whoever changes a page's claims checks it and moves the date; the stage checker
  verifies it.
- **DEC-5 (owner, D-Q5).** Three docs EPICs. Generated reference work (OpenAPI, settings,
  `rp-uml2linkml`, signatures, metamodel tables, the `rp_prefixes` include, `llms.txt`) is B16's,
  including the page map's rewrites of `reference/index.adoc` and `reference/http-api.adoc`.
- **DEC-6.** A split whose target B16 will generate (`reference/http-api`, `reference/settings`,
  `reference/rp-uml2linkml`, `reference/rp-generate`) moves the hand-written text there now, so the
  how-to is clean in this EPIC; B16 replaces the text with the generated output. Rejected: leaving
  those four splits to B16 (the how-tos stay mixed for another EPIC).
- **DEC-7 (owner, Q-09 (a), 2026-12-04).** One upgrade page, `reference/upgrade-notes.adoc`:
  per version, newest first, only what an adopter does beyond regenerating. `CHANGELOG.md` stays the
  history and links to it. Rejected: steps in the CHANGELOG (not in the site); notes kept in each
  how-to (F-DOC-006 again).
- **DEC-8 (owner, B15-Q3 (a), 2026-12-04).** The first-api example names the release by git
  tag, as a reader would; `check-docs` fails when that tag is not `v` + `VERSION`; release-please
  moves it in the release PR; `make check-example` runs it per PR against the PR's code and a nightly
  job runs it against the tag.
- **DEC-9 (owner, B15-Q4 (a), 2026-12-04).** Every moved or merged page carries
  `:page-aliases:` with its old path; `getting-started` is aliased to `first-api`.
- **DEC-10 (owner, B15-Q1 (a), 2026-12-04).** One EPIC, four stages, one PR each, in the order
  above: the first hour lands first.
- **DEC-11 (owner, B15-Q2 (a), 2026-12-04).** The lead decides at the end of stage 3: if the days
  spent leave less than stage 4 needs within six weeks, G11 (ADRs) and G6 (LinkML-first how-to) move to B16; the tags and their
  check stay.
- **DEC-12.** The page map of the synthesis (§ 3) is the inventory, with the re-check's changes:
  F-P2-012 is dropped (fixed by `toy-library-example`); the two reference rewrites and the
  `rp_prefixes` include go to B16 (DEC-5).

## Rabbit-holes

- **Re-reviewing every page in depth.** Stage 4 checks each product page's claims against the code
  (names, signatures, defaults, routes), not its prose style; a page that needs a rewrite gets a
  todo, not a rewrite.
- **Generating anything.** Every reference page this EPIC creates is hand-written text moved from a
  how-to (DEC-6).
- **A custom Antora UI for the three doors.** The doors are a table on `index.adoc` and nav sections;
  the default UI bundle stays.
- **Re-deciding the decision log.** An ADR records a decision as taken (and any later narrowing,
  such as ADR-005 for D-1); a decision no longer valid is marked superseded in the log, not
  re-argued.
- **The in-flight changes' page edits.** `module-size-and-layers` and `class-hierarchy-parts` edit
  pages this EPIC splits; each stage rebases on `develop` and keeps their text (RISK-2).

## No-gos

- No React tutorial, TypeScript how-to or reference (B17, after B7).
- No generated reference, no `llms.txt`, no new `check-docs` rule beyond the two of this EPIC (B16).
- No change to the toolkit's behaviour; code edits are limited to three docstrings naming a moved
  page and the tooling of the example and `check-docs`.
- No page deleted; no background page moved to another path.
- No staleness threshold on `:page-checked:` (B15-Q5).
- No rewrite of `tutorials/toy-service.adoc` beyond its label as the EA-first path.
- No new docs for features that do not exist yet (G2, G3, G7 to G10).

## What Changes

- New: `tutorials/first-api.adoc`, `examples/first-api/`, `reference/upgrade-notes.adoc`, the
  reference pages the splits create, up to 14 ADRs, `howto/linkml-from-diagrams.adoc`.
- Moved with aliases, merged and split: the tables of [page-map.md](page-map.md).
- Rewritten: `index.adoc`, `howto/index.adoc`, `nav.adoc`.
- `check-docs`: the pin rule (stage 1) and the quadrant-and-date rule (stage 4); the runner of
  `make check-example` takes more than one example; a nightly job for the pinned run.
- `AGENTS.md` and `develop/agents.adoc#revised`: `:page-revised:` replaced by the new rule.
- `README.md`, `questions.adoc`, three testkit docstrings, two test docstrings and one test
  constant follow the moves.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: ADDED "The first tutorial's example runs as the page shows it, against the
  pinned release", "The first tutorial names the current release", "Every docs page states its
  quadrant and when it was checked"; MODIFIED "CI runs the static checks and the tests in parallel
  jobs, without containers" (the nightly gains the pinned example run).

## Impact

- Docs: every page under `docs/modules/ROOT/pages/` gains two attributes; the pages of
  [page-map.md](page-map.md) move, merge or split; `nav.adoc` and `index.adoc` rewritten.
- Tooling: `docs/tools/check_docs.py`, `docs/tools/check_example.py`, `Makefile`
  (`check-example`), `.github/workflows/nightly.yaml`, `release-please-config.json`, their unit tests
  under `tests/unit/tooling/`; `tests/generator/integration/test_getting_started_example.py` moves to
  the new example.
- Readers: old URLs redirect through the aliases. MWBv2: none; any link it holds to a moved page
  redirects (MWBv2's links were not read).
- In-flight changes: `module-size-and-layers`, `class-hierarchy-parts`, `fine-grained-access`,
  `graphql-read-api`, `ldes-view` edit or cite pages here (RISK-2).
