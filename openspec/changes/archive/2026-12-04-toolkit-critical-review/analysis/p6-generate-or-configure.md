# P6 Generate or configure

> Pass question: should model artefacts be generated code, or configuration read at run time?
> Assessed twice (DEC-14): for MWBv2 as the sample consumer (at `3adb83ce`) and for this toolkit's
> own code (at `1431881bb`). Written by the lead (task 4.6). W3C standards preferred where one fits
> (DEC-5). The owner decides (task 4.8); the decision is recorded at the end.

## Summary

The toolkit is **already a hybrid**, unplanned: it generates Python classes, SHACL, JSON-LD
contexts, OpenAPI components and TypeScript types at build time, but builds every REST route from
the schema at start-up (F-P1B-025, FR-service-02) and reads roles and workflows as YAML files at
start-up (P1A §8). The real question is where the line runs, and the evidence says it runs in the
wrong place for the vibe-coding scenario: the **front end**, where MWBv2 writes ~44k of its ~53k
hand-written lines, gets only types, while the **back end**, where MWBv2 writes ~9k lines, gets
both generated classes and run-time routes.

Three options:

| Option | Line drawn | MWBv2 | Toolkit |
|---|---|---|---|
| **A. Generate more** | generate everything a consumer would write: classes, routes, typed client, React pages and forms | removes the most code, but adds generated code to review and regenerate on each model change | generator grows from ~15k lines; more templates, golden tests and lock churn |
| **B. Generate contracts, configure behaviour** (recommended) | generate only what a compiler checks (Python and TypeScript types, a typed client from OpenAPI); drive all behaviour at run time from model-derived W3C artefacts (SHACL shapes and SHACL UI hints, JSON-LD frames, a policy file, workflow files) read by a generic server and a generic React layer | keeps its domain code and types; gains a generic list, detail and form layer and a client; its bespoke pages stay | smaller generator (fewer per-class templates); the run-time part the API kit already has grows into the one place behaviour lives |
| **C. Configure everything** | no generated code: the model is loaded at run time, data moves as validated graphs, TypeScript uses a generic JSON-LD client | loses its typed Pydantic models and TS types; a rewrite of every service that reads model attributes | breaks AGENTS principle 2 and PD-24 to PD-28 (data through generated models); removes the generator, rewrites the library's data path |

**Recommendation: B.** It moves the generation boundary to the one place both consumers and the
toolkit gain: generate *contracts* (what a compiler or type checker reads), configure *behaviour*
(what the server and the UI do with a model), and express the configuration in W3C forms (SHACL,
SHACL UI, JSON-LD framing, ODRL vocabulary) so it is data, inspectable and reusable by LLM tools.

## What the evidence shows

### Today's split (toolkit, at the pin)

| Artefact | Generated or configured | Evidence |
|---|---|---|
| Python domain classes (Pydantic) | generated | 56 Python files, 5,024 lines generated (`p0-baseline.md` Summary) |
| SHACL, JSON-LD context, frames, OpenAPI components, TS types, Mermaid, AsciiDoc | generated | 44,724 lines of other generated artefacts (P0); `components.py`, `extensions/typescript.py` (P1B §15) |
| REST routes | configured at start-up from the schema | `router.py:3-4`, `service.py:239` (F-P1B-025); `build_router` `router.py:1134` |
| Roles and grants | configured (YAML at start-up) | `AccessRules`, role definitions from a YAML file (P1A §6) |
| Workflows | configured (YAML at start-up, validated against the schema) | `Workflows.from_files` `workflows.py:215` (P1A §8) |
| SHACL validation on write | configured (shapes read at run time, pyshacl) | `documents.py:705-713` (F-P1B-024) |
| The generator's own data | generated from its own LinkML model | `model/rp_generation.yaml`, 79 classes and enums (F-P1B-016) |
| The public facade lists | hand-written, three lists, 228 test cases | F-P7-012 |

### MWBv2 (at `3adb83ce`)

Read from `git archive 3adb83ce` (MWBv2's checkouts untouched); counts in `temp/lead-p6-notes.md`.

| Part | Generated | Hand-written |
|---|---|---|
| LinkML models (`models/`) | - | 5,036 lines (13 domain modules, technical, values, one workflow) |
| Back end Python (`mwb2/`) | 3,292 lines (+ 9,608 JSON) | 9,140 lines: domain flows (import, review, files, fragments, releases), `bootstrap.py` 404 lines of wiring |
| Front end TS/TSX (`frontend/src`) | 4,450 lines (types per module, `services/generated/api.ts`, types only) | 43,888 lines (V3; all of `frontend/` is 47,338 with Cypress tests and config): `app` 270 files / 26,510 lines over 27 pages; `services` 5,652; `components` 3,071; `adapters` 2,759; `layouts` 2,325 |

The 27 pages split into a few generic ones (users 263 lines, members 493, workflow 168, resources
107) and large bespoke ones (collections 9,501, source 4,091, resources 3,261, fragments 1,810,
packages 1,655, conceptual mappings 1,568). How much of each bespoke page is generic list, detail
and form code is **unverified** (not read page by page); the option assessments below say so where
it matters.

## Option A: generate more

Generate the typed client, and React list, detail and form components per class, and per-class
route code.

- **For MWBv2:** the client replaces `frontend/src/services` (38 files, 5,652 lines) and adapters in
  part; generated pages could replace the four generic pages (~1,000 lines) and the generic parts
  of the bespoke ones (unverified share). Every model change regenerates front-end code that is
  then reviewed and committed; customising a generated page means editing generated code or a
  template override. Cost: medium.
- **For the toolkit:** new template families (React components, client) with golden tests, the lock
  and the manifest (F-P1B-019); the generator, already 15,017 lines (P0) and coupled to library
  internals (F-P1B-017), grows. Route code per class would undo the start-up routes that work
  today (F-P1B-025). Cost: high.
- **Standards:** none needed; a React generator is product-specific.

## Option B: generate contracts, configure behaviour (recommended)

Generate only what a compiler or type checker reads; everything else is model-derived data that a
generic component interprets at run time.

| Concern | Generated (contract) | Configured (behaviour), W3C form |
|---|---|---|
| Python data | Pydantic classes (kept, PD-24 to PD-28) | - |
| TypeScript data and calls | types plus a typed client from OpenAPI (F-P5-003) | - |
| Validation | - | SHACL shapes, read at run time (as today) |
| Payload shape | - | JSON-LD frames per view (F-P4-016) |
| Forms and views | - | SHACL UI hints on the shapes (SHACL 1.2 UI, a Working Draft, F-P4-014), rendered by one generic React layer |
| Routes and MCP tools | - | built at start-up from the schema (as REST today), one generic surface per protocol |
| Access | - | one policy file (ODRL vocabulary, own evaluation, F-P4-015), compiled into the enforcement point (F-P5-005) |
| Workflow | - | workflow files (as today), generated from the model's state diagrams on both paths (F-P1B-015) |

- **For MWBv2:** its Pydantic classes and TS types stay, so its 9,140 back-end lines keep working.
  It gains a generated client (replacing ~5.7k lines of services over time) and a generic list,
  detail and form layer it can adopt page by page; bespoke pages stay bespoke. Cost: low to adopt,
  medium to migrate pages, never forced.
- **For the toolkit:** the generator keeps its contract templates (Python, SHACL, context,
  OpenAPI, TS) and drops none it has; it adds a client and SHACL UI hints, both small. The run-time
  part the API kit already has (start-up routes, YAML roles and workflows) becomes the deliberate
  home of behaviour, and MCP, SPARQL and GraphQL are built the same way as REST, from the schema at
  start-up, through one enforcement point. The facade lists (F-P7-012) and the scenario map
  (F-P7-013) become generated or derived. Cost: medium.
- **Risks:** SHACL 1.2 UI is a Working Draft (F-P4-014); the toolkit can pin to the draft's terms
  and keep its own small vocabulary as fallback. A generic UI layer must be good enough that a
  vibe-coder's agent prefers it to writing pages: that is the follow-up React EPIC of DEC-17.

## Option C: configure everything

Load the model at run time; no generated Python or TypeScript.

- **For MWBv2:** every service that reads a model attribute through a Pydantic class (most of its
  9,140 back-end lines) is rewritten against graphs or dicts; its front end loses its types. Cost:
  high.
- **For the toolkit:** contradicts AGENTS principle 2 ("LinkML is the single source ... data goes
  through the generated models, not bare dicts", PD-24 to PD-28) and its main type-safety net;
  removes the generator (15,017 lines) but rewrites the library's data path. Gains: hot model
  reload, no generation step. Cost: high.
- **Standards:** the best fit for W3C purity (SHACL-driven everything), worst for typed clients.

## Findings

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-P6-001 | The toolkit already mixes generation (classes, shapes, contexts, OpenAPI, TS types) and start-up configuration (routes, roles, workflows, validation), with no stated rule for which is which | `router.py:3-4`, `service.py:239` (F-P1B-025); `workflows.py:215`, `access.py` (P1A §6, §8); P0 generated counts | high | Adopt option B's rule: generate contracts, configure behaviour, in W3C forms | none: a rule, applied by later EPICs | open |
| F-P6-002 | The generation boundary sits where the consumer writes least: MWBv2 hand-writes ~44k front-end lines against ~9k back-end lines, and the toolkit generates only types for the front end | `temp/lead-p6-notes.md` (counts from `git archive 3adb83ce`); F-P1B-020 | high | Generate a typed client and add a generic, SHACL-UI-driven React layer (F-P5-003, F-P5-004) | medium: adopted page by page | open |
| F-P6-003 | On the LinkML-first path, roles and workflows are hand-written YAML while the EA path derives them, so the two paths configure behaviour differently | F-P1B-015 (`uml/services/convert.py:225-233`) | medium | Derive roles and workflows from the model on both paths | low | open |
| F-P6-004 | The share of MWBv2's bespoke pages that is generic list, detail and form code is not measured | the page sizes above; not read page by page | info | Measure it in the follow-up React EPIC before choosing how far the generic layer goes | none | open |

## Owner's decision (task 4.8)

**Option B**, decided by the owner on 2026-12-03, on this paper as V3 verified it
(`verification/stage-C.md`). The rule for later EPICs: generate contracts (what a compiler or
type checker reads), configure behaviour (what the server and the UI do with a model), and express
that configuration in W3C forms (SHACL and SHACL UI, JSON-LD framing, the ODRL vocabulary). The
risk accepted with it is that SHACL 1.2 UI is a Working Draft (F-P4-014). F-P6-001 to F-P6-004
feed the backlog in `p8-synthesis.md`.
