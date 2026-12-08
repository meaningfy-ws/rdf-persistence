> Derives from: EPIC `react-layer` (proposal.md), backlog B11 of the toolkit critical review.
> Decisions DEC-1 to DEC-14 are the EPIC's ([proposal.md#key-decisions](proposal.md#key-decisions));
> D-1 to D-13 below are the PLAN's. Q-B11-1 to Q-B11-6 are answered by the developer, option (a)
> each, 2026-12-05 ([inputs/qa.md](inputs/qa.md)). The word-for-word specifications (signatures,
> tables, messages) sit in the task that builds each part, in [tasks.md](tasks.md). Clarity gate:
> [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Re-checked on `develop` at `9e2de5aa6` ([inputs/recheck.md](inputs/recheck.md)). The shapes carry
names, descriptions and order but are not served; B10 adds groups and the read-only, editor and
viewer hints (`FORM_TERMS`), B7 the client `rp_client.ts` and the `client` lane. Both are plans on
`develop`; each stage's task 0 re-reads what they delivered. Facts that shape the design:

- **References carry no class**: no `sh:class` in the toy's shapes; a reference is `sh:nodeKind
  sh:IRI` (`shapes.ttl:1895-1899`); an owned part is `sh:node <shape>` (`:2186-2190`).
- **Keys come from the context**: `sh:name` is a title; the JSON key is the context term whose IRI
  is `sh:path` (none shared in the toy); an enum's JSON values are its scoped context's names while
  `sh:in` holds IRIs.
- **Reads say what the caller may do** (`Allowed-Actions`, `Held-Roles`); a refused delete names its
  referrers (`InUseProblem`, with `referrer_label`, `referrer_class`, `referrer_id`); a validation
  refusal is one `detail` string (`problems.py:282`).
- **The first consumer** writes 31.6 % of its app as generic list, detail and form code
  ([inputs/generic-share.md](inputs/generic-share.md)).

## Goals / Non-Goals

**Goals:** one key gives a consumer list, detail, form and delete screens for any served class, read
from the served shapes, context and workflows, through B7's client; three panels for moves, thread
and live events; any field overridable; proved story by story on a real app over the toy.

**Non-Goals:** the EPIC's no-gos; a theme; a sign-in flow; editing owned parts; per-field server
errors.

## Decisions

### D-1

**Two public routes** (DEC-5, DEC-6; task 1.1). `GET /shapes.ttl` serves `kit.documents.shapes` as
Turtle and `GET /workflows.json` a generated `ServedWorkflows` body, both built once with the
router, beside `GET /context.jsonld` in `route_assembly.py` (B6), both without a token, both in the
OpenAPI document. `ServedWorkflows` holds `workflows` (the toolkit's `Workflow` documents) and
`followed_by` (one `ServedWorkflowClass` per served root class that follows a workflow: `class_name`,
`workflow_name`, `moves_served`, false for a class in `declined_moves`). The served roots are the
values of `documents.aggregates`, whose keys are `rp_path`s (`documents.py:158-163`): each value's
`name` is the class name used. The body's keys are pinned by a test, so a slot added to `Workflow`
later does not become public unseen (TC-1.1-8). `install_service(publish_behaviour: bool = True)`
lets a deployment drop both routes; the layer then cannot run there (RISK-7).

### D-2

**The key `react-layer`** (DEC-2, DEC-12; task 1.2). A per-entry boolean beside B7's
`typescript-client`, refused without it. For an entry with it, the TypeScript step stages the files
of `templates/typescript/rp_react/` (plain TypeScript, copied, not Jinja) under the folder
`rp_react/` with a second `stage(run, folder / REACT_MODULE, files)` call, since `stage` refuses a
name holding a separator (`pipeline.py:89-101`) and promotion is recursive (`:166`). Each file gets
one header line naming the tested pins (after `"use client";` in `.tsx`, so Next.js can import it).
The files are manifest outputs; `rp_react` is a reserved module name; `index.ts` does not export it.

### D-3

**The shape reader and two shape hints** (DEC-1, DEC-13, DEC-14; tasks 1.3, 1.4).
`rp_react/shapes.ts` turns the Turtle and the context into one `ClassForm` per node shape (class
name = the shape IRI's local name), each a list of `Field`s (key, title, help, order, group, kind,
constraints, hints), ordered by group then `sh:order`. A field's kind follows the first matching rule:
`sh:node` → part; `sh:in` → choice; `sh:nodeKind sh:IRI` → reference; else by datatype; else
`other`. A path two context terms share is refused unless the app names the key.

The SHACL step adds two non-validating hints, as `FORM_TERMS` rows:

- **`rp:references <class>`** (DEC-13) on a slot whose range is a class and that `is_held`
  (`schema_structure.py:808`) says is neither owned nor inlined, so a picker knows what to list.
  `sh:class` is rejected: it validates and would refuse writes whose target lives in another graph.
- **The read-only hint** (DEC-14) also on `is_internal` slots (`schema_structure.py:267`, never in a
  plain JSON body) and, on a class that follows a workflow, on its state and assignee slots (refused
  on a write, `workflows.py:307-317`). "Follows a workflow" is the rule `Workflows.for_class` keeps:
  the class or an `is_a` ancestor carries the `workflow` annotation (`books.yaml:52`); the
  `UnderWorkflow` mixin alone does not count.

B10's contract table ("What B7 and B11 receive") lists `sh:class` among the shapes' constraints; it
holds none, and task 1.3's PR corrects the row and adds `rp:references` (RISK-13).

### D-4

**Data and the provider** (DEC-1, DEC-4; task 2.1). `RpLayerProvider` loads the three public files
once and gives the app's B7 client, the registry of classes (`defineResources<paths>`, each path
checked against B7's `paths` at compile time), the path parameters and the renderers to hooks:
`useBehaviour`, `useResourceList`, `useResource` (body, version, allowed actions, held roles), and
mutations that invalidate the class's queries. Path templates are filled from `params` and the id;
an item's id is the last segment of its `id` IRI. The layer sends no HTTP of its own but the three
public reads and the event stream. A listing filter is sent once per key (DD-5: the service reads a
repeated filter as any of its values; the layer does not repeat one).

### D-5

**Fields** (DEC-4, DEC-7; task 2.2). A field renders through `renderers.byKey`, else
`renderers.byEditor` (when it names an editor), else the default for its kind: plain labelled HTML
inputs, one per value with Add and Remove for a list, a label search for a registered reference. A
named editor makes a read-only field editable (DEC-7). Every `FORM_TERMS` editor and viewer name maps
to a kind, held equal by a test.

### D-6

**The form** (task 2.3). Create shows the editable fields and posts only keys with values. Edit sends
back the whole body read, edited, with `If-Match` the version read; keys it does not show go back
unchanged (`rp-service-api` "A read body goes back unchanged"). The shape's constraints are checked
before sending. A version conflict (409 `…/problems/conflict`, or 412) offers Reload; 422 and 400
show the problem's detail; 403 says the caller may not.

### D-7

**The list** (task 2.4). Server-paged by cursor (Next pushes, Previous pops), filtered by the
listing's own parameters (`~` as "contains"), default columns the first four single-valued simple
fields, rows opened through the app's `onOpen`; its state lives where the app puts it (URL helpers
exported).

### D-8

**The detail and the delete** (task 2.5). Fields by group, viewers honoured; Edit and Delete shown by
`Allowed-Actions`; a delete refused as in use lists the referrers (each opening its detail) and
counts the more and hidden ones. A referrer the service could not locate has no `referrer_id`: it
shows its IRI as text, with no button (DD-5).

### D-9

**The panels** (task 2.6). `Transitions`: moves out of the current state whose roles meet
`Held-Roles`, a comment where required, the move history; no buttons when `moves_served` is false.
`Discussion`: the thread, post and reply; a comment shows its text, not its author or time, which
the service does not serve (DD-5). `useLiveRefresh`: the tenant's event stream read with
`fetch` (the token header `EventSource` cannot send) and `eventsource-parser`, invalidating the
layer's queries; one retry, then offline.

### D-10

**Tests and lanes** (DEC-10; tasks 1.4, 3.1). `tests/fixtures/library/web/` becomes the Node project
of the app and the component tests (Vitest, Testing Library, jsdom, a fake `fetch`). The tests import
the generated copy `rp_react/` (what a consumer gets): UI-1 would put them beside the code, but the
code is a template in the Python package whose every file is a manifest input. One pytest test runs
them in B7's `client` lane. The journeys run in a new `ui` lane (pytest-playwright, pytest-bdd,
Chromium 1280 by 720, two workers, retries 0, axe on every page), the app and the toy served on one
origin over the fakes. A second Node project touches neighbours: B7's tsconfig excludes `rp_react/`,
the pins of the shared tools are held equal across the two locks, and every tree walker over `tests/`
skips `node_modules` (RISK-12).

### D-11

**The app** (DEC-8, DEC-11; tasks 3.2 to 3.5). In `tests/fixtures/library/web/src/app/`: one
registry line per served root class, four generic route pages, and three bespoke pages (scan upload
for S2, assignees for S4, export for S6). Its builders get only the public docs, the generated files
and the layer's reference, and log their friction; its lines are counted by kind.

### D-12

**What is proved, story by story** (DEC-9; tasks 3.2 to 3.6). "Proved in the app" means a browser
journey; a component test proves "elsewhere".

| Story | Proved in the app (journey) | Proved elsewhere | Waits |
|---|---|---|---|
| S1 one model gives API, types, screens | `s1_screens.feature`: lists, create, edit, delete, a picked reference, generic pages | API and types: B7's tests | none |
| S2 submit with a file | `s2_submit.feature`: create, upload a scan, form refusal, stale edit | sign-in: `tests/e2e/test_library.py` | none |
| S3 comment, reply | `s3_discuss.feature` | audience filter: B6's thread tests | anchor to a paragraph: B12 (F-P5-007) |
| S4 approve only while open, if assigned | `s4_decide.feature`: assign, move, assigned vs unassigned, none after accepted | assignee condition: B5's features | none |
| S5 live status, text search | `s5_live.feature`: live update; `s6_history.feature`: `label~` filter | delete event's cut: B5 | words in the text: B13 (F-P5-008) |
| S6 history, export | `s6_history.feature` | dump and restore: B6, B7 | cross-document audit: B9; provenance read: B12 (F-P5-012) |
| S7 assistant | none: no screen | none in this change (DD-1) | B8's MCP tests: checked when B8 lands (open issue) |
| S8 add a field | none | the page picks up a new property: component test TC-2.3-7; migration: `rp-schema-migrations` tests; shapes served at run time: DEC-6, loaded by the S1 journey | a journey over a second model version (todo) |

`evidence/story-ledger.md` holds it as delivered, with each step's test id or EPIC and its bespoke
lines. A served step left unproved stops stage 3's close.

### D-13

**Docs** (task 3.7): `reference/react-layer.adoc` and `howto/react-layer.adoc` (code by tag from the
app), their questions; the routes in `architecture/api.adoc`; the key in `howto/generate.adoc`; the
lane in `develop/testing.adoc`; the two hint rows in `reference/form-hints.adoc`; CHANGELOG.

## Algorithm / approach

Data first (routes, key, reader, hints: nothing changes for a consumer without the key), then the
components on the toy's shapes, then the app, the journeys, the ledger and the docs.

### Worked example 1: a list, a create and an edit

The app registers `Book` (collection, member, comments and transitions paths). The reader gives
`label` (text, required), `titles` (language-tagged, several), `genre` (choice `fiction`,
`nonfiction`, `poetry`), `published` (date), `sequel_of` (reference to `Book`), `chapters` (part),
`workflow_status` and `assigned_to` (read-only). Apply `genre = fiction` → `GET
/libraries/t1/books?genre=fiction&limit=20`. Create with no label → "Label is required", nothing
sent; with one → `POST {label, genre}`. Edit at `ETag "v3"` → `PUT` of the whole body read with
`genre` replaced, `If-Match: "v3"`, chapters untouched.

### Worked example 2: two editors

A and B open at `"v3"`; A saves (`"v4"`); B's save gets 409 `…/problems/conflict`; B's form says the
book changed and offers Reload, which re-reads at `"v4"` (B's edits are lost, and it says so).

### Worked example 3: a move the caller may make

A book in `in_review`: the assigned reviewer's read answers `Held-Roles: reviewer`, so "Move to
accepted" and "Move to draft" (with a required comment) show; an unassigned reviewer gets an empty
`Held-Roles` and "No move is open to you."; the service would refuse it anyway (403).

### Anti-patterns

| Do not | Instead | Why |
|---|---|---|
| bundle the shapes or workflows into the app | fetch them (D-4) | S8 without a rebuild (DEC-6) |
| key a field by `sh:name` | the context term of `sh:path` | a title changes with wording |
| send only the edited keys on a replace | the whole body read, edited | a `PUT` replaces; parts would be lost |
| `PUT` without the version read | `If-Match` from the read | 428, or a stale write wins |
| hide buttons by role names in the app | `Allowed-Actions`, `Held-Roles` | the policy is the service's |
| a class name, key or role in `rp_react/` | read them from the served data | one copy for every model |
| `EventSource` for the events | `fetch` and `eventsource-parser` | no `Authorization` header |
| a component kit or router in `rp_react/` | plain HTML, `onOpen` | any consumer adopts a page |
| CSS or position selectors; fixed waits | role, label, `data-testid`; retrying assertions | UI-3, UI-4 |
| log in through the screen in a journey | the token set before load | UI-2 |
| `sh:class` for a reference target | `rp:references` | `sh:class` validates |
| Vitest on the template source | the generated copy | what a consumer gets |

## Error matrix

| # | Condition | Where | Behaviour |
|---|---|---|---|
| 1 | `react-layer` without `typescript-client` | `config.py` | `ConfigError`, nothing written |
| 2 | a schema module named `rp_react` | TypeScript step | "reserved by the served types" |
| 3 | an edited `rp_react/` copy | `rp-generate --check` | reported as edited |
| 4 | no workflow in the service | `/workflows.json` | both lists empty; no Transitions panel |
| 5 | `publish_behaviour=False` | service | the two routes absent (404); the layer's provider shows its error |
| 6 | a behaviour file fails or is malformed | `useBehaviour` | "The service's model could not be read.", no screen |
| 7 | a path shared by two context terms | `readShapes` | `ShapeError` naming both, unless `keys` names one |
| 8 | a path no term has | `readShapes` | skipped, one warning |
| 9 | a node shape without `sh:targetClass`, a property without `sh:path` | `readShapes` | `ShapeError` naming it |
| 10 | an unknown editor or viewer name | fields | the datatype's default, one warning |
| 11 | an unregistered class or one without a shape | hooks | `Error` naming it (an app bug) |
| 12 | a path parameter missing from `params` | hooks | `Error("no value for {<name>} in <path>")` |
| 13 | a value breaks a shape constraint | form | the field's message; nothing sent |
| 14 | 422 or 400 | form | the problem's detail above the form; values kept |
| 15 | 409 `…/problems/conflict`, or 412 | form, delete, move | "changed since you opened it", Reload |
| 16 | 409 `…/problems/in-use` | delete | referrers listed, more and hidden counted |
| 17 | 409 of another type | form | its title above the form |
| 18 | 401 | every hook, the stream | the title in an alert; `onUnauthorised()`; the stream offline, no retry |
| 19 | 403 | form, delete, move, comment | "You may not …" |
| 20 | 404 on a read | detail, form | the title in an alert; no form |
| 21 | no `Allowed-Actions` | detail | no Edit, no Delete |
| 22 | `moves_served` false | Transitions | history only |
| 23 | a reference target not registered | form, detail, list | an IRI input; the IRI as text |
| 24 | the stream fails twice | `useLiveRefresh` | status `offline`; the application shows "Live updates are off" (DD-7) |
| 25 | no browser installed | `ui` lane | "run make ui-browsers" |
| 26 | no Node on `PATH` | component runner, `ui` lane | "install Node 20 or later" |
| 27 | an unaccepted axe critical or serious finding | a journey step | fails listing rules and targets |
| 28 | a journey red now and then on unchanged code | `ui` lane | quarantined (rule 14, UI-9), never retried |
| 29 | a pin differs from a lock, or the two locks differ | `test_react_pins.py` | fails naming both versions |
| 30 | a `FORM_TERMS` name missing from the layer's tables | TC-2.2-6 | fails naming it |
| 31 | a key the form does not show | edit | sent back unchanged |

## Risks / Trade-offs

Asked: what outside this work could change, who is hurt and how badly, what we do, what we accept
(R-0002).

- **RISK-1** SHACL 1.2 UI changes a term. Medium; a hint missed. Accepted by the owner (F-P4-014);
  TC-2.2-6 fails on a name drift.
- **RISK-2** B7 or B10 deliver another surface. Medium; D-2 to D-5 re-pointed. Tasks 1.0 and 2.0
  read the delivered code first.
- **RISK-3** Template edits stale every manifest and stop pytest sessions. Certain. Own worktrees,
  `make react-copy` in the loop, `make generate` at the end; stage-2 tasks one at a time.
- **RISK-4** Journeys slow or flaky on the shared machine. Medium. Six features, Chromium only, two
  workers, a CI `timeout-minutes` of 20, retrying assertions, rule-14 quarantine, never retries; the
  lane's duration joins the durations table (task 3.1).
- **RISK-5** The layer is not good enough and agents write pages anyway (P6's risk). Medium. The
  friction log and the app-share count report it; overrides keep any page adoptable.
- **RISK-6** A consumer adopts it wholesale. Low. DEC-12; the how-to says page by page; 45 % of the
  first consumer's code stays bespoke.
- **RISK-7** The public routes tell an outsider the constraints and role names. Certain, low impact:
  the OpenAPI document already publishes every class and route, and a role name is not who holds
  it. Accepted by the developer (Q-B11-4 (a)); a deployment can turn them off
  (`publish_behaviour=False`, TC-1.1-9).
- **RISK-8** React, TanStack or react-hook-form majors move on. Medium over a year. The header names
  the pins; the pin test; no React 19-only API, so 18.3 may work, untested.
- **RISK-9** The toy's delivered workflow has no `reviewer` edge (today only `librarian`). Medium;
  S4 has no move to show. Task 3.0 adds `reviewer` to the two `in_review` edges before wave D and
  records it. Under B5 the reviewer comments only as an assignee, so S3 assigns first.
- **RISK-10** The new routes change every consumer's OpenAPI document. Certain; one regeneration of a
  committed `paths.ts`. The changelog says so.
- **RISK-11** jsdom lacks a feature (dialog, streams). Low. A `div role="dialog"`; the stream tested
  with a fake `ReadableStream` (Node 20).
- **RISK-12** Tree walkers over `tests/` meet `node_modules`. Certain. Task 1.4 adds the skips.
- **RISK-13** B10's contract promises `sh:class`, which the shapes do not carry. Certain; a builder
  of a later EPIC trusts the contract. Task 1.3's PR corrects the row (in B10's change if still
  open, else in `reference/form-hints.adoc`); a todo until then.

## Open Questions

None open: Q-B11-1 to Q-B11-6, with their context and options, are in
[inputs/qa.md](inputs/qa.md), answered (a) each by the developer on 2026-12-05.

## Delivery decisions

- **DD-1 Stage 3 no longer waits for B8; S7 waits for B8 instead** (owner, 2026-12-06). The owner
  re-prioritised the backlog: the React layer (B11) and model extension stage 1 come before MCP
  (B8) and gated SPARQL/GraphQL (B9), which move to the end. On the coordinator's recommendation
  the owner decided: "reprioritisation makes sense". So task 3.0 confirms B3 only, not B8; story
  S7 (the assistant over MCP) is no longer "proved elsewhere" by B8's tests at stage 3's close but
  "waits" for B8 (DEC-9), and is checked when B8 lands (an open issue in tasks.md). This replaces
  the proposal's "Stage 3: … B8 delivered" and "after B8" in its Dependencies and position.
- **DD-2 Stage 1's drift, read at task 1.0** (RISK-2; `develop` at `f3e195f61`). B10 stage 3,
  B7 stage 1 and B6 stage 3 are on `develop`; B7's key `typescript-client` is there (`config.py:159`
  `_refuse_client_owner`, `extensions/typescript.py:66` `CLIENT_MODULE`, `:350`
  `reserved_modules`, `steps.py:267` `_write_typescript`). Folded into D-1 to D-3 and D-10:
  - **There is no `FORM_TERMS` table.** B10 delivered the terms in
    `rdf_persistence_generation/form_terms.py` (`SHUI`, `READ_ONLY`, `EDITOR`, `VIEWER`; the editor
    and viewer names are the generator model's enums `FormEditor` and `FormViewer`, each value's
    `meaning` its term) and writes the hints in `extensions/form_hints.py` `add_form_hints`, tested
    in `tests/generator/unit/test_ext_form_hints.py` with the golden
    `tests/fixtures/library/golden/form_hints/hints.ttl`. Wherever the PLAN says "a `FORM_TERMS`
    row", read: a constant in `form_terms.py` (task 1.3: `REFERENCES`, `rp:references`), the triple
    written in `add_form_hints`, its tests in `test_ext_form_hints.py`; "the `FORM_TERMS` IRIs"
    (1.4's `HINT_IRIS`, TC-2.2-6) are those of `form_terms.py` and the two enums.
  - D-3's line numbers: `is_held` is `schema_structure.py:515`, `is_internal` `:189`; "follows a
    workflow" is `schema_structure.py:78` `workflow_name_of(view, class)`, which
    `Workflows._by_class` already uses (`workflows.py:426`), a `READING` module the generator may
    call.
  - D-1 holds: `route_assembly.py` `add_context_route` and `build_router(kit, declined_moves)`; B6
    stage 4 adds route modules there next (rebase onto it). The golden OpenAPI document is
    refreshed by `make refresh-served-golden` (`Makefile:173`, which also rewrites the TypeScript
    golden), not `Makefile:160`. The toy's workflow (`domain/generated/workflows/review.workflow.yaml`)
    has the keys `id`, `workflow_name`, `workflow_states`, `initial_state`, `workflow_transitions`
    (`from_state`, `to_state`, `transition_roles`, `comment_required`); `Workflow` also has
    `assignable` and a transition `clears_assignees`, unset in the toy (TC-1.1-8 pins what the
    body serialises).
  - D-10's walkers: also `tests/unit/package/test_no_old_module_paths.py:286` (every `*.py` under
    `tests/`); the line numbers moved (`test_timeouts.py:148`, `test_no_cross_test_imports.py:62`,
    `test_library_tests_stay_apart.py:86`, `test_markers.py:41`, `docs/tools/check_docs.py:62`).
    The toy copy of `tests/generator/feature/toy_run.py` already ignores `web`. B7's
    `tests/client/tsconfig.json` includes `web/src/domain/generated/**/*.ts`, so the exclude of
    `rp_react` stays needed.
  - `tests/unit/api/test_api_faces.py` pins the signatures of `build_router` (`:244`) and
    `install_service`: task 1.1 updates their faces for `publish_behaviour`.
- **DD-3 An adversarial tester after task 1.2** (developer, 2026-12-06). GitNexus rates
  `config.py` `_toml_entries`, which 1.2 extends with `_refuse_react_owner`, HIGH: it is on every
  `rp-generate` run and every pytest session's freshness check (1 direct caller, 13 reached). The
  developer accepted the edit with an adversarial tester right after 1.2 (tests only: entries,
  flags and TOML shapes around the two keys). `build_router` was not in the index yet (B6 stage 3
  added it); its callers by text search are `install_service` (LOW) and two unit tests.
- **DD-4 Stage 1's review: three Critical, the rest under the floor** (lead, 2026-12-06). Five
  single lenses (risk recorded) found no Critical by their own rating; the lead raised three:
  - F1 (L1 W1): with `publish_behaviour=False` the OpenAPI document still describes
    `ServedWorkflows`; the rp-service-api requirement says "describe neither". Fixed.
  - F2 (L2 S3): TC-1.1-2 passed on an empty `review` workflow. Fixed with the `Book` row and
    non-empty states and transitions.
  - F3 (L2 W1): `reference/http-api.adoc` said every route but the context needs a token. Fixed,
    with the two routes and `publish_behaviour`.

  The first full gate then failed five repository checks (module ceilings, the shape snapshot,
  the model guard on the `rp_react` templates, an rdflib short format name, the pins test in the
  library's pyramid); one fixer cleared them, moving `test_react_pins.py` to `tests/generator/unit/`.

  The stage checker found the rp-generation tests traced to requirements only, TC-1.1-2 blind to
  a missing class, and `form-hints.adoc`'s `:page-checked:` unmoved. The developer accepted the
  lead's recommendation of one small fix (2026-12-07): scenario markers on six tests, TC-1.1-2
  over every served class, the date moved.

  Under the floor (one line each, not fixed in this stage):
  - L2 W2: `generation.adoc`, `howto/generate.adoc` and `reference/typescript.adoc` say nothing of
    `react-layer` or the reserved `rp_react`; owed to task 3.7 (the docs).
  - L4 W1: `shapes.ts` `readField` (~65 lines) mixes key, hints, constraints and kind, and ends in a
    double cast; split it when stage 2 touches the reader.
  - L4 W2: `add_workflows_route` builds and registers in one function (~37 lines).
  - L5 W1: the Makefile's `REACT_TEMPLATES` variable is unused (`react-copy` calls `react_files()`).
  - L5 W2: the `node_modules` skip is written three ways (`tests/conftest.py`, `check_docs.py`,
    `test_technical_split.py` `SKIPPED_PARTS`).
  - L1 S1: `workflows.json` lists every workflow, `followed_by` only served classes; accepted:
    workflows are public by design (RISK-7).
  - L1 S2: `shapes.ts` passes `sh:pattern` through raw and lets an n3 parse error escape unwrapped;
    stage 2's form compiles the pattern inside a `try` and wraps the parse error in `ShapeError`.
  - L2 S4 to S6: TC-1.4-1's order check is self-referential; the `rp:references` fallback to a raw
    IRI is untested; an expanded `@prefix: true` term is read as a plain term.
  - L3 S1, L5 S4: `WORKFLOWS_FILE` lives beside the routes, not in `core.services.artifacts` (a
    manifest input); the namespaces in `shapes.ts` copy `form_terms.py` with no test tying them.
  - L4 S1 to S8, L5 S3, S5, S6: naming, constants and signature suggestions (keyword-only
    `publish_behaviour`, a datatype table, `pickKey`'s mixed return).
  - Before the review: `rp-generate --check` ignores a stray file added to a generated folder
    (pre-existing; a strict xfail in `test_react_layer_config_adversarial.py`); `react_files()` has
    no seam for its templates folder (no speculative parameter).
- **DD-5 Stage 2's drift, read at task 2.0** (RISK-2; lead, 2026-12-07; `develop` at
  `b552fd2cf`, listing-queries stage 1 merged). B7 stage 2, B6 stage 5 and B5 are on `develop`.
  Read in the toy's golden OpenAPI document and the code; folded into D-4, D-8 and D-9:
  - **Paths:** the tenant parameter is `{t}` (`/libraries/{t}/books`); `params` gives `t`. The
    event stream is `GET /libraries/{t}/rp-events` with `Last-Event-ID`.
  - **Listing item `id`:** without `fields` a page holds full bodies (`items`, `next_cursor`,
    `total`, `limit`, `offset`) whose `id` is the IRI; with `fields=` a summary whose `id` is
    already the address id, beside `iri` and `rp_path`. "The last segment of `id`, URI-decoded"
    gives the address id for both. The layer sends no `fields`.
  - **Filters:** every slot filter is repeatable and read as any of its values (`76dccf3c1`), and a
    string slot has its `~` form; `sort` and `id` filters exist. The layer's one value per key
    stays valid; no repeat, no sort control (out of this change).
  - **`workflow_status`:** the state's IRI, `<workflow id>/<state>` (`workflows.py:87`
    `state_iri`); the state name is its last segment, as D-9 says.
  - **Transitions:** `POST …/transitions` with `If-Match` and `{target_state, comment?}` answers
    200 with the body and `ETag`; `GET …/transitions?limit&offset` answers `TransitionPage`
    (`transitions`, oldest first), each with `from_state_iri`, `to_state` (`to_state_iri` on a
    stored record), `ended_at_time` and `body_value`.
  - **Comments:** `POST …/comments` with `{body_value, replies_to?}` answers 201 and `Location`;
    `GET …/comments?limit&offset` answers `ThreadPage` (`comments`, oldest first), each with `id`,
    `body_value`, `replies_to`, `motivated_by`. **No author and no time are served**, so D-9's
    "text, author, time" becomes "text" (the lead's choice; the developer may overrule). Serving
    them is an open issue in tasks.md.
  - **`Held-Roles`** (B5, DEC-6): the roles held on the aggregate, sorted, comma separated, empty
    when none (`negotiation.py:26`); nothing else is needed from B5.
  - **In use:** the 409's `referrers` carry `referrer`, `referrer_class`, `referrer_slot`, and
    `referrer_id` with `referrer_rp_path` only when located; `in_use_problem` sets no
    `referrer_label`. D-8's fallback "<referrer_class> <referrer_id>" is the toy's case; without an
    id the IRI shows as text.
  - **Impact:** the templates are globbed by `react_files()` (LOW, one caller), so stage 2 edits no
    Python symbol but adds `tests/generator/unit/test_react_hint_tables.py`.
- **DD-6 Stage 2's choices the PLAN left open** (lead, 2026-12-07; the developer may overrule any):
  - **401:** the hooks return the `problem` and call `onUnauthorised` once; each component shows
    the alert, the provider renders nothing of its own.
  - **Hint tables** (`fields.tsx`): editors `numberField` → `decimal`; `subClass`, `autoComplete`,
    `instancesSelect` → `reference`; `blankNode`, `details` → `part`. Viewers `valueTable` →
    `other`; `html` → `multiline`. TC-2.2-6's negative case is proven by parametrized rows, not by a
    temporary edit.
  - **Datetime:** a value with `Z` or an offset is shown in the local `datetime-local` input and
    sent back unchanged when not edited; an edited value is sent as the input gives it, with no
    zone (valid `xsd:dateTime`). A reference chip shows the id until a pick.
  - **Hook returns:** `useResource` reads nothing without an `id` (a create form); `useReplace`
    gives the new version from `ETag`; `submit` resolves to `{created}` or `{saved}`.
  - **List state in the URL:** `listStateToSearch` writes `f.<name>=<value>` per filter and `c` once
    per cursor, oldest first (the last is the page shown); a filter with no matching field is a
    text input; an unchecked boolean filter is not sent.
  - **Detail:** a `part` shows "<count>: <labels>", each label its `label` else the last segment of
    its `@id`; the delete dialog's buttons are "Confirm" and "Cancel"; the detail reuses the form's
    `refusalOf` and the list's `asText` and `referenceId`.
  - **Panels and live:** a move asks a comment only on a `comment_required` edge; comments are a
    flat list (no nesting by `replies_to`); `useLiveRefresh` gives `live`, `connecting` or
    `offline` (offline, no request, without `events`), its one retry reset when a stream opens;
    `events` is a path template filled with `params`. The application mounts `useLiveRefresh`.
- **DD-7 Stage 2's review: L2 and L3 in one pass, seven raised, the rest under the floor** (lead,
  2026-12-07). The reviewer rated none Critical; the lead raised those where a spec line had no
  test or a test could not fail, and one public-API risk that would cost a breaking change later:
  - L2 W1, W3, W7, W8: no test for a cleared value removing its key on edit; `aria-invalid` and
    `aria-describedby` on an error; submit disabled while a request runs, create omitting
    read-only fields without an editor, Cancel; a row opened by click. Tests added.
  - L2 W2: TC-2.1-8's "once" passed without the latch; two consumers answered 401 now.
  - L2 W4: a panels test asserted `length > -1` after a fixed sleep; it now waits on the read.
  - L3 W1: `index.ts` re-exported every module whole; it now names the public API, the helpers
    stay inside the layer. L3 W3: the duplicated `asText` is one.

  Decided, no code: error-matrix row 24's "Live updates are off" is the application's text
  (`useLiveRefresh` gives the status only, DD-6); the history is shown in the service's order
  (oldest first, DD-5); `live.ts` retries once per opened stream (DD-6), kept. The Vitest files
  run under `test_the_component_tests_pass`, whose scenario-map row stands.

  Under the floor (one line each, owed to the epic's full review or stage 3):
  - L2 W5: "oldest first" relies on the service's order, as decided above.
  - L2 W6: several-value inputs per kind, the reference chips, `part`/`other` giving no input.
  - L2 W9: see row 24 above. L2 S10: the mutation table checks method and `If-Match`, not body
    and result. L2 S11: the HTML `pattern` attribute is anchored, the form's check is not.
  - L3 W2: components import helpers from each other (`refusalOf`, `referenceId`).
  - L3 W3 (rest): `SILENT` thrice, `Json` five times, `noForm` repeating `kindFor`.
  - L3 W4: `resources.tsx` (454 lines) holds six concerns; split by routes, behaviour, hooks.
  - L3 W5: the context rebuilds when the app passes inline `params` or `renderers`; document or
    memoise by value.
  - L3 W6: `panels.tsx`, `detail.tsx` and `Behaviour.workflows` hand-write types that
    `rp_service.ts` generates (`ServedWorkflows`, `TransitionPage`, `ThreadPage`,
    `InUseProblem`), then cast (principle 2).
  - L3 S7 to S9: narrowing instead of casts; `form.tsx` and `panels.tsx` splits; one
    `ReferenceButton`.
- **DD-8 An edit leaves the read-only keys out of its body** (lead, 2026-12-07, after the
  coordinator's note on #933). Since #741 a body that gives a `toolkit_filled` slot a value is
  answered 422, and one that names an `internal` slot is refused; D-6's edit body was "the body
  read, edited keys replaced", so it echoed every read-only key. A feature test
  (`tests/feature/test_replace_keeps_read_only.py`) proves that a replace keeps the stored values of
  the read-only keys a body leaves out (`Book`'s `workflow_status` and `assigned_to`; `Review`'s
  toolkit-filled slots; `Library`'s internal ones). Probed, not kept: an unchanged echo is accepted,
  a changed state or assignee is answered 403, a toolkit-filled value 422. On the toy no GET body
  holds a toolkit-filled or internal value, so the old body was refused on no served class: the
  change is a safeguard, not a fix of a failure seen. D-6's edit body now reads "the body read
  without its read-only keys, edited keys replaced".
  - **Tools:** builders do not use Serena: its project is the main checkout, not the stage's
    worktree; they read and edit by absolute worktree paths.
- **DD-9 The toy gets an assignee-bound reviewer and an assignable review workflow** (owner,
  2026-12-08; RISK-9, task 3.0; `develop` at `150b9dc04`). Task 3.0 read B3 on `develop`
  (`faster-tests-and-ci-lanes`, archived 2026-12-05; the lanes are `test-unit`, `test-feature`,
  `test-generator`, `test-client`, `test-containers`) and found more drift than RISK-9 named: the
  toy has no `reviewer` role at all, not only no edge naming it, and its review workflow is not
  `assignable`, so no one can be assigned through the API. Tests that need a reviewer build a
  variant (`tests.toy` `ASSIGNED_REVIEWER`, `transition_scene.py` `REVIEW_FOR_REVIEWERS`,
  `test_relation_roles.py` `REVIEWER`). The lead recommended configuring only the `ui` lane's
  server; the owner chose to change the toy itself: the policy gains `reviewer` (tenant level,
  `relation: assignee`, `annotate` only: the toolkit refuses `read` on a relation role, since it
  would reveal an object the caller cannot see), the librarian gains `annotate` (S3's reply), the
  two `in_review` edges name `reviewer` beside `librarian`, and the review workflow is
  `assignable: true`; then `make generate`. A journey's reviewer is granted `reader` beside
  `reviewer`, so that it can open the book. The toy's
  OpenAPI document gains `PUT …/assignees`, so the app's Assignees page goes through the typed
  client. The tests that built their own variant are reconciled (no role defined twice); GitNexus
  rates `ToyService` CRITICAL (185 direct users), accepted by the owner with this choice. The
  comment role is `annotate` (B5); the librarian keeps every edge.
- **DD-10 Stage 3's choices the PLAN left open** (lead, 2026-12-08; the developer may overrule any):
  - **`test-ui`'s recipe:** task 3.1's literal `PYTEST_N=2 $(PYTEST)` gives one worker and fails
    the queue-prefix rule; the lane runs `$(PYTEST) … $(PARALLEL)` with `test-ui: export
    PYTEST_N = 2`, so it is a parallel lane like the others.
  - **The loopback server:** `tests/loopback.py` holds `start_on_loopback` (a handle with the
    built service, which B7's client fixture needs for its tokens) and `serve_on_loopback(build)`
    (the base URL, for the `ui` conftest); B7's conftest is unchanged and its `start_toy` wraps
    the first.
  - **The web project:** `package.json` gains `"build": "vite build"`; `index.html` holds a stub
    page until task 3.2 adds the app's script.
  - **The journeys open `/app/libraries/{t}/`**, not `/app/` (TC-3.2-0): the app has no tenant
    picker and no sign-in (non-goals), so the tenant comes with the address.
  - **A reference shows its id, not its label**, in the detail's button and the delete dialog's
    referrers: the service serves no label for either (DD-5), and the layer does not read the
    target to find one. Kept; an open issue in tasks.md.
- **DD-11 What the app's builders read, and DD-7's floor as its own task** (lead, 2026-12-08).
  DEC-11 gives the app's builders "the layer's reference page", which task 3.7 writes after the
  app. Until then the reference is the generated `rp_react/` files (generated files are allowed by
  DEC-11), read through `index.ts`'s named exports, the public API (DD-7); the builders log what
  they had to look up in `evidence/friction.md`, and 3.7 writes the page from that log. For the
  journeys (pytest), they may read `tests/` (the toy service, the `ui` conftest); never
  `rdf_persistence/`, `rdf_persistence_generation/` or the templates. DD-7's floor (generated types,
  the `resources.tsx` split, shared helpers, a stable context, the several-value and chip tests)
  edits the templates, so it is a builder task of its own in its own worktree, beside 3.2, merged
  before wave D; the public API does not change, so the app is not affected.
- **DD-12 Two defects the attempt found in our own code** (lead, 2026-12-08; task 3.4's journeys,
  red on both; DEC-9: the attempt is there to find them). No workaround in the app:
  - **A, the layer:** the service serves `workflow_status` compacted by the context, as the CURIE
    `review:draft`, not the IRI DD-5 read in the OpenAPI document; `Transitions` takes the state
    after the last `/` or `#`, so it matches no edge and offers no move to anyone. Fix: the state
    name is the part after the last `/`, `#` or `:`; a component test with the CURIE form, failing
    first. Stage 2's tests fed the IRI form only.
  - **B, the service:** an assigned reviewer whose read answers `Allowed-Actions: read, annotate`
    and `Held-Roles: reader,reviewer` is answered 403 on `POST …/comments`; the librarian gets 201.
    The relation role (B5, DD-9) reaches the read's actions but not the comment's check. Root cause
    first (a debugger, stopping at a failing test), then impact before any library edit.
  - **C, the layer (suspected):** TC-3.3-3 ("two pages edit one book") failed once in four runs:
    the second page saved with no conflict shown. Suspected cause: the live refresh refetches
    the open book, and the edit form takes the new version (or resets) instead of keeping the
    version it was opened with; then a stale save either overwrites the first save unseen (a lost
    update, D-6, worked example 2) or drops the user's edits silently. Fix: an open edit form keeps
    the body and version it read until Reload, whatever the refresh brings; a component test that
    refetches the resource mid-edit, failing first.
    A second path to C, found by the stage's full gate (2026-12-08, the C test red 2 of 6 runs):
    the live refresh invalidates every `["rp"]` query, the behaviour files too; their reread built
    new parsed forms, so the form's baseline changed and it reset. Fix: the behaviour query keeps
    its parsed objects while the served files are the same (structural sharing on their text);
    the C test waits for every refetch, so it fails every time without the fix.
  - **A file's content** is not offered by `ResourceDetail` (TC-3.3-1): the app adds a bespoke
    page (counted in the ledger); the layer's gap is an open issue in tasks.md.
  - **B's root cause and the owner's decision** (2026-12-08): the route gate
    (`api/entrypoints/auth.py` `Gate.check`) and `Discussion.comment` (`discussion.py:238`)
    decide the action with no `relations`, while the read's `CallerGuard.held` computes them from
    the aggregate's assignees (`guard.py` `_relations`); `transitions.py` already does. The same
    pattern sits at `kit_access.py:104` and `transaction_routes.py:111`, `:123` (modify, delete).
    GitNexus rates `Gate.check` HIGH (every per-aggregate route; 2 callers not resolved). The
    owner chose to fix all of them in this stage: each decides with the caller's relations to the
    aggregate, as `rp-access` "A role may hold only for the aggregate's assignees" already says
    ("for every action it permits"); each with a test failing first (an assignee let through, a
    non-assignee refused). It widens access only for a role that carries a relation, and only as
    far as the spec says; the epic's full review (L1) reads it. Delivered at the gate, the comment
    and the transaction routes through a new `CallerGuard.decide`; the create check is on the
    tenant (no assignees) and stays. `ServiceKit.authorise` is synchronous and public, and the
    relation needs an async read: the owner chose (2026-12-08) an async variant beside it that
    decides with the relations, the synchronous one documented as not counting a relation role,
    and an open issue to deprecate it later. Task 3.0 missed two discussion test files whose own
    `reviewer` now clashes with the toy's (DD-9): fixed with this pass.
  - **D, the layer:** the History shows `body_value`, but a stored move carries
    `transition_comment`, the IRI of the comment posted with it, and no text (DD-5 read the
    command's payload, not the record). Fix: the History shows a move's comment by finding
    `transition_comment` in the aggregate's thread (when the class's routes name `comments` and the
    caller may read it), else no text.
  - **E, the layer:** a move's optional comment cannot be sent: the panel shows the comment box
    only on a `comment_required` edge (DD-6), so TC-3.5-1's "accepts with the comment `fine`" has
    no screen. Fix: every move offers a comment box, required only on a `comment_required` edge;
    DD-6's "a move asks a comment only on a `comment_required` edge" is narrowed to "requires".
- **DD-13 The stage close's full gate** (lead, 2026-12-08). Task 3.0's toy change (DD-9) left 34
  tests with the old roles and edges (two generator, 32 unit), unseen since builders run only their
  own files (P-0049); updated to DD-9's model. One case was a defect, not a stale test: the 201 of
  `POST …/comments` answers the comment with `created` and `creator`, which the generated
  `Comment` schema hides as bookkeeping (`components.py` `_hidden_properties`) and closes with
  `additionalProperties: false`; no toy role could comment before DD-9, so no contract test
  reached it. The owner chose (2026-12-08) to list them in the schema: the served answer stays,
  and the contract says what it carries (read-only, not required). GitNexus rates
  `_hidden_properties` LOW. Delivered from the model, no class named: a class marked
  `rp_writes: toolkit` shows every optional bookkeeping slot its answer may carry (`created`,
  `modified`, `creator`, `contributor`), since the toolkit answers it as its model; a document's
  answer is framed without them and still hides them. `components.py`'s ceiling rose to 342.
- **DD-14 The epic's full review: L1, L2, L3 single, L4 with L5; five raised, the rest under the
  floor** (lead, 2026-12-08; PR #1003). No lens rated a finding Critical; the lead raised five, each
  with its reason:
  - **C1** (L5 W1): the layer's query keys carry no path parameters, so an app that moves from one
    library to another in one `QueryClient` (the toy's does) shows the first library's list and
    member under the second's address until the refetch lands. Fix: every key carries the filled
    path parameters; a test that switches tenants in one client.
  - **C2** (L1 W2, L5 W2, one defect): the live refresh invalidates every `["rp"]` query, the
    behaviour files too, so each event refetches three static files, and a transient failure turns
    an open form into "model could not be read" mid-edit (matrix row 6). Fix: the behaviour query
    sits outside the live refresh's invalidation; DD-13's structural sharing stays as the guard.
  - **C3** (L1 W1): the toy's `Assignees.tsx`, a how-to sample, saves with the book's refetched
    version over assignees it read earlier: a lost update, and a refetch resets the typed text.
    Fix: send the version read with the assignees; keep the typed text while editing.
  - **C4** (L2 W4): `reference/react-layer.adoc` says `publish_behaviour=False` drops
    `context.jsonld`; it drops `shapes.ttl` and `workflows.json`.
  - **C5** (L2 W5): DD-13 changes the published `Comment` schema with no CHANGELOG entry.

  Under the floor (one line each; open issues in tasks.md where named):
  - L1 W3: the gate reads relations for `read`, which they never decide (a store round trip, a
    changed error type; fails closed). L1 S1 relation read before a trusted write (one comment);
    S2 object URL not revoked in `ScanUpload.tsx`; S3 `itemId`'s `decodeURIComponent` may throw.
  - L2 W1, W2, W3: scenarios named on the aggregate Vitest run or a module-wide mark, not on the
    test that proves each (open issue). L2 S1 the ledger test does not resolve Vitest titles; S2
    no test for matrix rows 11 and 19; S3 a magic index in the DD-13 test.
  - L3 W1: three readers of an aggregate's relations (`CallerGuard`, `Discussion`, `transitions`;
    open issue). W2 the tenant branch in `Gate.check`. W3 `authorise` not marked deprecated (open
    issue exists). W4 the app copies an internal query key (added to the typed-client issue).
    L3 S1 to S4.
  - L4 W1 `useResourceForm` size; W2 `Moves` size; S1 to S3 (one `lastSegment`, casts, problem
    types).
  - L5 W3 a write invalidates the whole class; W4 no debounce in `Suggestions`; W5 live refresh
    gives up after one retry; W9 the refusal and reload copied in three components; S1 to S6.

  Result lines: `lens=L1 critical=0 warning=3 suggestion=3`, `lens=L2 critical=0 warning=5
  suggestion=3`, `lens=L3 critical=0 warning=4 suggestion=4`, `lens=L4 critical=0 warning=2
  suggestion=3`, `lens=L5 critical=0 warning=6 suggestion=6`; `accepted=5` (raised by the lead).
