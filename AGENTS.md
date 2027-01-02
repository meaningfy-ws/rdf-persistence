<!-- meaningfy-template-version: 3.1.0 -->

# RDF Persistence

Toolkit for model-driven RDF applications: a library, a code generator and a service kit. A LinkML
model generates the domain classes, shapes, JSON-LD context and frames, TypeScript types and the
API; the library stores the aggregates in triple stores (transactions, tenancy, events, access
control). First consumer: MWBv2, a separate repository that depends on this one, never the reverse:
generic goes here, consumer-specific goes there.

The company standard lives in your global instructions and the installed skills; this file holds
only what is specific to this repository. A request that conflicts with the standard: flag it first.

## Project specifics

- **Archetype:** library. Python 3.12, uv, version in `VERSION`, default branch `develop`.
- **Assurance tier:** critical
- **Packages:** `rdf_persistence/` (the library and service kit) and `rdf_persistence_generation/`
  (the generator), one wheel. Model: the LinkML schemas, `make generate`.
- **Orientation:** `openspec/config.yaml` `context:`. Truth: `rp-*` capabilities in
  `openspec/specs/`. Docs: `docs/` (Antora), start with `questions.adoc`.
- **Where each fact lives:**
  [`develop/index.adoc#fact-homes`](docs/modules/ROOT/pages/develop/index.adoc). A change to a
  planned or present record needs the owner's reading (`make page-read`), and only the owner
  records it.
- **GitNexus repo name:** `rdf-persistence` (the main checkout); in a worktree pass
  `repo=<worktree path>`.
- **UI tests:** Playwright (Python) via pytest-playwright; components: Vitest.

## How it is developed

The global routing applies. Added here: code layers → **cosmic-python**; minimal code →
**ponytail**; the LinkML schemas → **linkml-engineering**.

- **Spine: `openspec/`** (schema `meaningfy`). EPIC ≡ `changes/<id>/proposal.md`; PLAN ≡
  `design.md` + `tasks.md`, clarity-gated ≥ 9/10, `tasks.md` citing its EPIC id on line 1. Drive
  with `/opsx:*`.
- **Consumer needs are planned here** (D-12): the consumer's change names the toolkit change id,
  and the toolkit change names the need it serves.
- **Delivery** → **epic-delivery**; tests follow
  [`develop/testing.adoc`](docs/modules/ROOT/pages/develop/testing.adoc); the lead reads
  [`develop/agents.adoc`](docs/modules/ROOT/pages/develop/agents.adoc) (briefs, gates, review set,
  tools per role, re-indexing) at the start of an epic session.
- **Rules** for agents are in `docs/rules/`, owned by **rulebook**: a subagent never loads them,
  its brief carries them (`rules.py load --activity <a> --brief`). Preferences go to the rulebook,
  never to the CLI's memory; project state goes to the spine and the docs.

## Principles

1. **Layers.** `entrypoints → services → adapters → domain`; only services import adapters, an
   adapter never imports a service or entrypoint. Entrypoints import no adapter code except an
   adapters layer's generated models and `core.adapters.telemetry`; a consumer's composition root
   wires the adapters. `domain` imports no I/O, web, token or validation library. `testkit` sits
   outside the layers. The library never imports the generator. `make check-architecture`
   enforces it.
2. **LinkML is the single source.** Every model artefact is generated from the schemas; never
   write or edit one by hand. Change the schema, run `make generate`; where a stock generator
   falls short, extend it in `rdf_persistence_generation/` with its own test. Data goes through
   the generated models, not bare dicts (PD-24 to PD-28).

   **Generate contracts, configure behaviour** (`toolkit-critical-review` P6, DEC-1). Generated
   code is only what a compiler or type checker reads: Python classes, TypeScript types, a typed
   client. What the server or UI *does* with a model (routes, validation, payload shape, forms,
   access, workflows) is model-derived *data* read at start-up by generic code, in a W3C form
   where one fits (SHACL, JSON-LD contexts and frames, ODRL), still generated from LinkML. Roles
   and workflows come from the schema's `rp_policy` and `rp_workflows` annotations
   (`generator-boundary`). A new artefact names which side it is on.
3. **Generic only.** No consumer terms in the package, tests or architecture pages
   (`make check-docs`).
4. **Test tiers** `unit`, `feature`, `integration`, `e2e`, stamped by folder.

## Working here

- Run everything through `make` (Python through uv); never bare `python` or `pytest`, except
  `uv run pytest <file>`. A gate prints its result, not its log; the `no-poll-loops` and
  `quiet-tools` mods of `meaningfy-core` hold that. Run a long command once in the background and
  wait for its notice.

  | Gate | Who, when | Command |
  |---|---|---|
  | Narrow | builder, each edit | `uv run pytest <edited file>` (red, then green), `make lint` |
  | Task | builder, once per task, background | `make lint check-quality` (no `make test-changed`/`test-seed`, P-0049) |
  | Full | lead, once per stage before the PR and after the fix pass | `make check-all`; `make test-containers` if adapters changed |
  | Docs | checker, when docs change | `make check-docs` |
  | GitNexus | lead, at stage start and after the last code edit (before `make check-all`), once the coordinating session grants the reindex slot; builders and reviewers run none | `make reindex-graph`, then `impact` / `detect_changes` |

- **Guards for builders** (shared machine; lanes share core slots,
  [`develop/testing.adoc#test-control`](docs/modules/ROOT/pages/develop/testing.adoc)): never run
  by hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed`
  or `pytest --testmon`; wait for a long command through its completion notice, never
  `tail --pid`, `tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs
  `make generate` or `uv sync` in a shared worktree; stop a process by PID only, never `pkill -f`
  or any kill by pattern. A task that edits a file listed under `inputs` of an `rp-manifest.json`
  (the generator package and the library modules in `rdf_persistence_generation/library_interface.py`
  `READING`) stops every pytest session until `make generate` runs: its brief says so, and its
  builder works in its own worktree and runs `make generate` there. Every builder brief pastes
  these guards word for word; no hook enforces them, so the lead treats a full lane run, a
  `tail --pid` wait or a `uv sync` in a builder report as trigger T1 (`epic-delivery`): re-brief.
- **Small changes outside an EPIC** skip the stage loop (no reindex, no builders): narrow checks
  while editing, GitNexus `impact` only for a symbol other code uses, `make check-all` once before
  the PR. A change to generated schema files still needs `make generate` first.
- **Code tools:** Serena for symbols (a worktree is its own Serena project), `ast-grep` for one
  shape in many files, Grep for docs, YAML and the Makefile, GitNexus for blast radius (HIGH or
  CRITICAL goes to the developer). GitNexus guidance lives in this file only: `CLAUDE.md` never
  carries a GitNexus block (`make check-bindings`). Limits per role:
  [`develop/agents.adoc#tools`](docs/modules/ROOT/pages/develop/agents.adoc).
- Edit in place (Edit or Serena), never `sed -i`. Temporary files go in `temp/`.
- Branch off `develop`, open the PR into it, never commit to it. Commit trace line
  `Refs: <change-id> <task> PD-24` or `Refs: #<issue>`.
- A new docs page adds its question to `questions.adoc`. Every page carries `:page-quadrant:` and,
  but for archive pages, `:page-checked:` (date last checked against the code; whoever changes its
  claims moves it, [`develop/agents.adoc#revised`](docs/modules/ROOT/pages/develop/agents.adoc)).
