<!-- Parents: backlog EPIC B16 of the archived review `2026-12-04-toolkit-critical-review`
     (analysis/p8-synthesis.md § Backlog row B16, § Docs restructure gaps G4, G5, G12 and § 5 row 2;
     DEC-15 of that review); findings F-DOC-007 (F-P4-019), F-DOC-010 (F-P4-020), F-DOC-016, all
     still open (inputs/recheck.md). Hand-off from `docs-first-hour` (B15) DEC-5, DEC-6 and its
     "Open issues". Requirements: `rp-developer-checks` (the generated reference, the docs checks),
     `rp-service-api` (the OpenAPI document). No consumer change waits on it (D-12): the need is the
     adopter's, and their agent's. MWBv2 cost: none in code; an OpenAPI golden it keeps changes on
     upgrade (Impact, unverified). Seeds: inputs/seed.md. -->

# EPIC: Docs: generated reference and docs for agents

> **Status 2026-12-18 (portfolio review):** stage 1 is delivered (#825). Stage 2 is built on the
> branch `feat/docs-generated-reference-2` (ten commits, no PR open) and waits for its merge turn;
> its PR is the next step. Every change this text waits for is archived: `docs-first-hour`,
> `enforcement-in-the-core`, `split-the-api-kit`, `docs-client-side`.

> Shaped 2026-12-05 by a planner of the lead's shaping session. Q-1 to Q-6 were answered by the owner
> on 2026-12-05, each as recommended ([inputs/qa.md](inputs/qa.md)): DEC-1, DEC-4 to DEC-7, DEC-9.

**Golden-thread parent:** backlog EPIC B16 of
`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`.

**Order.** Second of three docs EPICs (`docs-first-hour` DEC-5): starts once B15 is archived (its
stage 4 adds the page tags every new page here carries). B17 (client side) rolls with the code
EPICs and adds its TypeScript reference to the tree this EPIC leaves.

## Appetite

**MEDIUM.** One existing generator (`docs/tools/reference.py`) grows six tables and one index file;
one config key turns on a writer `rp-generate` already has; one `check-docs` rule; one new reference
page and one new page for agents; seven hand-written tables replaced by includes. One code edit
outside the docs tooling: the OpenAPI operation descriptions (stage 2). Two stages, one PR each.

## Why

Half the reference is copied by hand from sources the code already holds: the routes, the settings
and their defaults, the `rp-uml2linkml` options, the `[tool.rp-generate]` keys (F-DOC-007). A copy
drifts silently; B15 had to move these tables verbatim and mark them for replacement. There are no
signatures for the 218 public names and no slot tables for the metamodel (F-P4-019: FastAPI
generates its reference). One generated class diagram is never shown (F-DOC-016). And the docs
speak to agents only as contributors: an adopter's coding agent has no entry point, no reading
order and no rules (F-DOC-010; Directus, TerminusDB, FastAPI and Supabase all ship one, F-P4-020).
Adopters increasingly build through such agents.

## Solution outline

- **Stage 1, the reference from code.** `reference.py` writes, besides its three partials: the
  options of both CLIs from their parsers; the `[tool.rp-generate]` keys from `GenerationTarget`;
  the settings groups and the IRI policy fields from the generated settings models (default, bounds,
  description); a new page's worth of Python API, one section per public name with its signature
  and docstring, grouped by theme. The metamodel's class, slot and enum tables come from
  `rp-generate`'s own `docs` writer, switched on for the toolkit's metamodel target. Where the hand
  text says more than the code, the text moves into the schema description or help string, so
  nothing is lost and the code is the one source. `check-docs` fails on a partial no page includes.
- **Stage 2, routes and agents.** Each OpenAPI operation states what the caller needs; the routes
  table is generated from the toy service's served document, generalised to `{rp_path}`. A
  generated `llms.txt` at the repository root lists the product pages with their descriptions and
  relative paths to the AsciiDoc sources; a new page, `for-agents.adoc`, says what an adopter's
  agent reads first and the rules it follows, each citing its page.

## How it succeeds, how it fails, and how that is checked

| It succeeds when | It fails when | Checked by |
|---|---|---|
| Every replaced table is generated and its facts survive | a default, option, key, route or permission of the old table is missing from the new one | the stage checker compares old and new row by row (`evidence/docs-owed.md`, M2) |
| A generated table cannot go stale unseen | the code changes and the page does not | `make check-docs` (`reference.py --check`, every PR in CI); a unit test per table plants a change and sees the stale message |
| The metamodel tables match the schemas | a slot changes and its fragment does not | `make check-generation` (the fragments are `rp-generate` output) |
| No generated partial lies unused | a partial is written that no page includes | the new `check-docs` rule, with a planted partial |
| An adopter's agent finds and uses the docs | it cannot tell what to read first, or reads pages of another release | M1: a fresh agent given only the `llms.txt` URL at a tag answers three adopter questions from the right pages |
| The routes table says who may call each route | an operation has no "Needs" sentence | the routes generator refuses the document, naming the operation (unit test) |
| Nothing consumer-specific enters | a consumer term in a generated or new page | the existing consumer-term scan of `check-docs` |

## Key decisions

- **DEC-1 (owner, Q-1 (a), 2026-12-05).** The Python API, CLI, settings, keys and routes tables are written by
  the existing `docs/tools/reference.py`, with the standard library's `inspect`, as AsciiDoc
  partials included by hand-written pages; staleness stays one check (`reference.py --check` in
  `make check-docs`). Rejected: Sphinx autodoc or mkdocstrings (they build their own site in another
  markup, a second docs toolchain); pdoc (HTML pages outside Antora's nav, search and links); griffe
  (a new dependency for what `inspect` already reads from the installed package).
- **DEC-2.** The metamodel's class, slot and enum tables are `rp-generate`'s own model reference
  fragments: a `docs` key on the metamodel's `[[tool.rp-generate]]` entry, written beside the
  diagrams and kept fresh by `make check-generation`. Rejected: a second renderer in `reference.py`
  (two formats for one thing); LinkML `gen-doc` (Markdown, one page per element).
- **DEC-3.** Settings and `[tool.rp-generate]` keys are read from the generated pydantic models
  (default, bounds, description); a better sentence goes into the LinkML description, never into the
  page. Rejected: extending the `docs` writer with defaults for this one page.
- **DEC-4 (owner, Q-2 (a), 2026-12-05).** The routes table is generated from the served OpenAPI document of the
  toy service (its golden file), generalised to `{tenant_segment}` and `{rp_path}`; each operation's
  `description` gains what the caller needs and, for a route not on every root, which roots have it.
  An adopter's exact contract stays their own service's `/openapi.json` and `/docs`; the toy's
  document is not published. Rejected: a hand-kept permission map beside the generated list (a copy
  again); dropping the column (the permission is what a client asks first).
- **DEC-5 (owner, Q-3 (a), 2026-12-05).** `llms.txt` lives at the repository root, generated from `nav.adoc` and
  each page's `:description:`, linking the AsciiDoc sources by relative path, so the copy at a tag
  points at that tag's pages. The raw pages are the AsciiDoc sources as they are; one line of
  `llms.txt` says where `partial$` and `example$` files live. Rejected: Markdown copies of every page
  (a second tree to keep); publishing the site to get a site root (a deploy, and a publication the
  owner has not asked for); a docs MCP server.
- **DEC-6 (owner, Q-4 (a), 2026-12-05).** A new page, `for-agents.adoc`, beside the start page: the reading order
  for an adopter's agent and the rules it follows (change the LinkML, never a generated file;
  regenerate and check; import public names only; read the release you installed), each rule citing
  the page it comes from. `llms.txt` lists it first. Rejected: rules inside `llms.txt` only (not on
  the site); an installable agent skill for adopters' repositories (a later step, after M1 shows
  what agents miss).
- **DEC-7 (owner, Q-5 (a), 2026-12-05).** Scope: Python API, `rp-generate` and `rp-uml2linkml` options,
  `[tool.rp-generate]` keys, routes, settings, metamodel. Stay hand-written: exit codes, the
  fragment format, spans and attributes, Make targets, headers and bodies of the HTTP API. The
  TypeScript reference is B17's.
- **DEC-8.** `check-docs` fails on a file under `partials/` that no page or included partial
  includes (F-DOC-016); `rp_prefixes.mmd` gets its section on `reference/models.adoc`.
- **DEC-9 (owner, Q-6 (a), 2026-12-05).** Two stages, one PR each: stage 1 the reference from code (no change to
  served behaviour), stage 2 the routes and the docs for agents (an OpenAPI change).
- **DEC-10.** B15's tree and tags hold (`docs-first-hour` DEC-4, D-11, D-12): no page moves; every
  new page carries `:page-quadrant: reference` and `:page-checked:`; every page this EPIC edits gets
  the whole-page check against the code before its `:page-checked:` moves.

## Rabbit-holes

- **Rendering docstrings as AsciiDoc.** Docstrings are written in Markdown-ish backticks; rendering
  them risks broken markup on 218 entries. They go in a literal block, as written (design D-6).
- **Generalising every OpenAPI detail.** Only the route list is generated: path, method, summary,
  what it needs. Headers, bodies and paging stay prose (DEC-7).
- **Hosting.** No site deploy, no custom domain, no search service for agents (DEC-5).
- **Prose of generated tables.** A terse schema description is improved in the schema in the same
  task, once; a full prose review of the settings schemas is not this EPIC.

## No-gos

- No TypeScript reference (B17), no docs MCP server, no Markdown export, no site publication.
- No generated reference for spans, Make targets or exit codes (DEC-7; todos in tasks.md).
- No page moved or renamed; no change to B15's tags or their rule.
- No change to served behaviour: stage 2 changes operation descriptions only.
- No new dependency: `inspect`, `argparse`, the generated models and `rp-generate` suffice.
- No consumer term in any generated table or new page.

## What Changes

- `docs/tools/reference.py`: new tables (CLI options for two parsers, `[tool.rp-generate]` keys,
  settings groups, IRI policy fields, Python API by theme, routes) and `llms.txt`.
- `docs/tools/check_docs.py`: the unused-partial rule.
- `pyproject.toml`: `docs` key on the metamodel target; `make generate` writes
  `partials/model/rp_*.adoc`.
- Pages: new `reference/python-api.adoc`, `for-agents.adoc`; tables replaced by includes on
  `reference/{http-api,settings,rp-uml2linkml,rp-generate,models,index}.adoc` and
  `howto/generate.adoc`; `nav.adoc`, `questions.adoc`, `README.md`.
- Code: help strings of `rp-uml2linkml`, descriptions in the settings schemas and
  `rp_generation.yaml` where the hand text says more; operation descriptions of the OpenAPI document
  (stage 2), with the served golden refreshed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: MODIFIED "The generated reference is fresh", "Every docs link resolves to
  a page and an anchor" (anchors and links inside included partials); ADDED "Every docs partial is
  included", "The docs carry an index for agents".
- `rp-service-api`: ADDED "Each operation of the OpenAPI document states what the caller needs".

## Impact

- Readers: the reference pages keep their paths and anchors; seven tables become generated; one new
  reference page; one new start page for agents. Adopters' agents get `llms.txt`.
- Clients: the OpenAPI document's operation descriptions gain one or two sentences (stage 2). No
  path, schema or status changes; TypeScript types from the document are unchanged but for comments.
- In-flight changes: `split-the-api-kit` moves the OpenAPI builders (RISK-2); `graphql-read-api`,
  `mcp-surface`, `ldes-view` add routes, which after stage 2 need a "Needs" sentence in code instead
  of a table row (RISK-3).
- Consumers: a consumer's own service gains the same descriptions, so any golden or snapshot it
  keeps of its OpenAPI document changes on upgrade (unverified: MWBv2's tests were not read); the
  upgrade notes of the release say so. MWBv2 cost otherwise none.
