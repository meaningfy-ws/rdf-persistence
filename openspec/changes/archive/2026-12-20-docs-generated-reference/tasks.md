> Derives from: EPIC `docs-generated-reference` (proposal.md), backlog B16 of `2026-12-04-toolkit-critical-review`. Decisions: DEC-1 to DEC-10 (proposal.md), D-1 to D-10 (design.md). Q-1 to Q-6 answered by the developer on 2026-12-05, each option (a) (inputs/qa.md). Clarity gate: evidence/clarity-gate.md.

Every task: the failing test first where the task changes tooling or code, in the tier named, seen
red for the reason the test names; narrow checks `uv run pytest <file>` (the edited test file only)
and `make lint`; task gate `make lint check-quality`, once, in the background (P-0049), which holds
`make check-docs`. A docs-only task runs `make check-docs` as its narrow check. Commit body
`Refs: docs-generated-reference <task> <D-n>`. Builders never commit, never run by hand
`make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv sync`
in a shared worktree. Every brief pastes the checklist of `develop/agents.adoc#brief`. Docs tasks
load `technical-writing`; British English, no em dash. Every new page carries `:page-quadrant:` and
`:page-checked:` (B15 D-11); every page edited gets B15 D-12's whole-page check (names, commands,
defaults, routes, xrefs against the code) before its `:page-checked:` moves, one row each in
`evidence/page-check.md` ([D-8](design.md#d-8), DEC-10). `make build-docs` runs in a `git clone` under `temp/` (linked worktrees cannot build).

**`rp-manifest.json` inputs and `make generate`.** Tasks 1.1, 1.3 and 1.4 edit generator inputs
(`pyproject.toml`'s `[[tool.rp-generate]]`, `rdf_persistence_generation/`): an edit there stops every
pytest session until `make generate` runs, so each runs in its own worktree and its builder runs
`make generate` there. Task 1.5 edits settings schemas: the lead runs `make generate` after it.

**Scenario map.** Each new test gets its row in `tests/audit/scenario-map.csv`, naming the scenario
it serves (lead, 1.7, 2.5).

## 0. Before stage 1

- [x] 0.1 Lead: owner's answers to Q-1 to Q-6 folded in (`inputs/qa.md`); clarity gate logged.
- [x] 0.2 Lead, at each stage start: B15 archived; re-read `inputs/recheck.md` rows and the line
  numbers of [partials-map.md](partials-map.md) against develop ([RISK-1](design.md#risks--trade-offs)); for stage 2, `split-the-api-kit` stage 3 merged or its state
  named in 2.1's brief (RISK-2); for stage 2, B5 `enforcement-in-the-core` merged, or `gate.need`
  named in B5's brief and 2.1 rebased onto it ([RISK-8](design.md#risks--trade-offs)); `make reindex` as a background command.

## 1. Stage 1: the reference from code (PR 1)

Wave A: 1.1. Wave B: 1.2 ∥ 1.3. Then 1.4 → 1.5 → 1.6 one after another: each edits
`docs/tools/reference.py` and its test file. Last: 1.7.

- [x] 1.1 Model fragments (config, docs; [D-2](design.md#d-2)). Spike first: `docs` key on the
  metamodel entry (`pyproject.toml:117-123`, `docs = "docs/modules/ROOT/partials/model"`),
  `make generate` (own worktree) writes one `rp_<module>.adoc` per module that defines a class or
  enum (`extensions/asciidoc.py:386`); then `reference/models.adoc` includes each fragment under its
  module's section with `leveloffset=+2`, after its diagram; a new `=== rp_prefixes` section includes
  `rp_prefixes.mmd` and its fragment; `rp_annotations` gets a section for its enums. Anchors
  `rp_<Name>`, unique in the page. Files: `pyproject.toml:117-123`,
  `partials/model/rp_*.adoc` (generated), `pages/reference/models.adoc`. Accept: `make check-generation`
  and `make check-docs` green; `make build-docs` (lead) no warning. Fallback per D-2 recorded as a
  Delivery decision if the spike fails.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1a | `make generate` with the key | one `rp_<module>.adoc` per metamodel module with a class or enum |
  | TC-1.1b | built `reference/models.adoc` | a table for `AggregateRoot`; the `rp_prefixes` diagram shown |

- [x] 1.2 The unused-partial rule and links through partials (tooling; [D-9](design.md#d-9)), after
  1.1. `check_partials_used()`: every file under `partials/` (any suffix) is named by an
  `include::partial$…` line of a page, or of a partial that is itself used, else it fails naming the
  file; reuses `INCLUDE` (l.458) and `check_includes`'s walk. `check_links` (l.205) reads each page
  with its `include::partial$…[]` lines replaced by the partial's text, recursively (the substitution
  `mermaid_markdown` does at l.232-235, extended to `leveloffset` and nested includes), before
  `page_ids` and `link_targets`. An include with `tag=` or `tags=` expands to the regions between
  `tag::<name>[]` and `end::<name>[]` only (the names `include_tags`, l.463, returns; wildcards and
  `!` exclusions expand the whole file, as the include check treats them); an `example$` include is
  not expanded (example files sit in listing blocks, where Asciidoctor resolves no xref and no
  anchor) and is counted by neither rule. Files: `docs/tools/check_docs.py`,
  `tests/unit/tooling/test_check_docs.py`. Test first: TC-1.2a and TC-1.2e red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2a | a planted `partials/x/unused.adoc` no page includes | fails naming `x/unused.adoc` |
  | TC-1.2b | a partial included only by a used partial | passes |
  | TC-1.2c | an unused `.mmd` | fails naming it |
  | TC-1.2d | today's tree after 1.1 | passes |
  | TC-1.2e | a page xref to `models.adoc#rp_X`, `rp_X` defined only in an included partial | passes |
  | TC-1.2f | a partial holding `xref:nowhere.adoc[]`, included by a page | fails naming the page and `nowhere.adoc` |

- [x] 1.3 Both CLIs' options (tooling, docs; [D-1](design.md#d-1), [D-4](design.md#d-4)). `cli_usage`
  becomes `options_table(parser)`, positionals included; `render()`'s keys become paths relative to
  the repository root and `main()` writes and checks them there ([D-1](design.md#d-1)); the hand meanings of
  `reference/rp-uml2linkml.adoc:9-30` move into `help=` of `uml/entrypoints/cli.py:54-87`; the
  table becomes `include::partial$reference/rp-uml2linkml-usage.adoc[]`; the include on
  `reference/index.adoc:35` goes. Own worktree (generator input). Files: `docs/tools/reference.py`,
  `rdf_persistence_generation/uml/entrypoints/cli.py`, the two pages,
  `tests/unit/tooling/test_docs_reference.py`. Test first: TC-1.3a.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3a | a parser with a positional `qea` and an option `--out` without metavar | rows `qea` and `--out OUT` |
  | TC-1.3b | `rp-uml2linkml` parser | every option of the old table present (checker, M2) |

- [x] 1.4 `[tool.rp-generate]` keys (tooling, schema, docs; [D-1](design.md#d-1), [D-3](design.md#d-3),
  [D-4](design.md#d-4)). `model_table(GenerationTarget)`: key (alias), CLI flag, default, meaning.
  Values as text (D-3, used again by 1.5): a default is `repr()` for numbers and booleans, code text
  for strings, a list joined by ", ", "required" for no default, the factory's result for
  `default_factory`; bounds from `FieldInfo.metadata` (`annotated_types` `Ge`, `Le`, `Gt`, `Lt`,
  `MinLen`), written `0.001 to 31536000`; `|` in any cell escaped; rows in model field order;
  hand meanings of the `howto/generate.adoc` keys table into `rp_generation.yaml` descriptions; that
  table becomes one sentence linking `reference/rp-generate.adoc#keys`. Own worktree (generator
  input). Files: `docs/tools/reference.py`, `rdf_persistence_generation/model/rp_generation.yaml`,
  generated `rp_generation.py`, `pages/howto/generate.adoc`, `pages/reference/rp-generate.adoc`, the
  test file. Test first: TC-1.4a.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4a | a model with field `schema_file` aliased `schema`, `cli_flag` `--schema` | row `schema`, `--schema` |
  | TC-1.4b | a description holding `|` | escaped `\|` |

- [x] 1.5 Settings and IRI policy fields (tooling, schema, docs; [D-1](design.md#d-1),
  [D-3](design.md#d-3), [D-4](design.md#d-4)). `settings_table()` and `model_table(IriPolicy)`;
  hand texts of `reference/settings.adoc:21-60,70-100` into the descriptions of
  `rdf_persistence/model/technical/{access,events,persistence,api}/rp_*_settings.yaml`,
  `technical/core/rp_core_services.yaml` (`HttpSettings`) and `technical/iris/rp_iris_services.yaml`
  (`IriPolicy`); both tables become includes; the range paragraph l.16-19 stays. Lead runs
  `make generate` after. Files: those, `docs/tools/reference.py`, the test file. Test first: TC-1.5a.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.5a | `EventSettings.retention_seconds` (default the int `604800`, `rp_events_settings.py:44`) | `604800`, `0.001 to 31536000`, its description |
  | TC-1.5b | `JwksSettings.allowed_algorithms` (list default) | the ten names joined by ", " |
  | TC-1.5c | a field with no default | "required" |

- [x] 1.6 The Python API page (tooling, docs; [D-6](design.md#d-6)), after 1.5 (same file). New
  `reference/python-api.adoc` (hand-written head, `:page-quadrant: reference`, `:page-checked:`)
  includes `public-api.adoc` and `python-api.adoc`. `api_table` gains a Theme column linking each
  name to its section. Theme from the import site, never from `__module__` (an alias's is
  `collections.abc` or `typing`): the module `rdf_persistence/__init__.py` imports the name from,
  read from `_LAZY_MODULES` (l.256) or its `from … import` lines (by `ast`), second segment
  (`rdf_persistence.persistence.services.session` → `persistence`); every `rdf_persistence.testkit`
  name in group `testkit`. Kinds: class, function, constant, plus type alias (a `typing` generic or
  `Annotated` alias: `AggregateValidator`, `DeleteValidator`, `GrantValidator`, `IdSource`, `Receive`,
  `RootValidator`, `WriteTransformer`, `LangString`; shown as `Name = <alias with names cut>`), cached
  function (`functools` `lru_cache` wrapper: `shared_key`; the wrapped function's signature) and pytest
  fixture (`no_network`; the wrapped function's signature, kind "pytest fixture"). No full module path
  in any output. `api_sections()`, per name sorted without
  case in its theme: `[#api-<name>]`, `==== <name>`, its kind, then: a function, its signature in a
  `[source,python]` block; a class, its constructor's signature, then each public method defined on
  the class itself (`vars(cls)`, no leading `_`) with signature and first sentence; a pydantic model,
  no constructor, but `xref:reference/models.adoc#rp_<Name>` for a metamodel class, else a field list
  from `model_fields` (name, type, default); a constant, its type and `repr` cut at 80 characters;
  then the full docstring in a literal block (`....`, longer when the text holds one). Signatures
  rebuilt: each dotted name in an annotation cut to its last segment; a default is its `repr` when
  `None`, a bool, a number, a string, or an empty tuple or frozenset, a function's `__name__`, else
  `<TypeName>`. `reference/index.adoc`
  rewritten as landing (`[#exports]` l.37-92 replaced, both includes gone, rows for the new pages);
  `nav.adoc` Reference first entry "Python API"; `questions.adoc` row. Files: `docs/tools/reference.py`,
  the pages, the test file. Test first: TC-1.6a.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.6a | a module with a function, a class with one public and one `_` method, a constant | three sections; the `_` method absent |
  | TC-1.6b | a function defined in `pkg.persistence.services.x` | under theme `persistence` |
  | TC-1.6f | `AggregateValidator`, `LangString`, `shared_key`, `no_network` | kinds type alias, type alias, cached function, pytest fixture; themes from their import sites; no `collections.abc` or `typing.` in output |
  | TC-1.6c | a default `utc_now` function and an object default | `= utc_now`, `= <Iris>`; no `0x` in output |
  | TC-1.6d | annotation `a.b.Store \| None` | `Store \| None` |
  | TC-1.6e | a docstring holding `....` | a longer delimiter; block closed once |

- [x] 1.7 Lead: the old-against-new comparison of the five replaced tables in
  `evidence/docs-owed.md` (M2); scenario-map rows; `CHANGELOG.md`; the stage's review set
  ([D-10](design.md#d-10)); `make build-docs`; `make check-all`; PR 1.

## 2. Stage 2: routes and docs for agents (PR 2)

Wave A: 2.1. Wave B: 2.2 ∥ 2.3. Wave C: 2.4. Wave D: 2.5.

- [x] 2.1 `Needs:` on every operation (code, entrypoints; [D-5](design.md#d-5)). The operation
  builders (named at 0.2: `openapi.py` or B6's `route_docs.py`, `tenant_openapi.py`,
  `aggregate_openapi.py`, `workflow_routes.py`, `transaction_routes.py`), `prefix_routes.py`,
  `catalogue_openapi.py`, `sse.py`, and the routes in `router.py` (l.874-1036, 1117). New frozen
  dataclass `Need` (scope `nothing` | `token` | `tenant` | `aggregate`, `action: Action | None`) beside
  `RouteDocs`, with `sentence()` (`Needs: nothing.`, `Needs: a token.`, `Needs: read on the tenant.`,
  `Needs: read on it.`), and an optional `extra: str | None` sentence appended for a need decided at
  run time (`rp-transactions`: `and each operation's own permission`, checked at `router.py:746`;
  transitions: `the transition's roles decide`); `route_options` (`openapi.py:336`) takes a required `need: Need` and opens
  the description with its sentence; the gate gains `need(need, rp_path)` dispatching to
  `tenant_creation`, `tenant`, `aggregate`; each route builds both from one `Need` constant. A route
  on some roots only adds ` Served on <condition>.` (`Served on the classes that mix in
  ReferenceCollection.`); `DELETE …/{aggregate_id}` on those classes adds `With ?cascade=members,
  removes its members too, all or nothing.` An existing description (listing filters; B6 task 3.5's
  sentences on the workflow and transaction operations) follows unchanged. Then
  `make refresh-served-golden` and, once B6 has added it, `make refresh-openapi-snapshot`
  (`tests/unit/api/data/openapi-toy.json`); review both diffs: only descriptions change. Files:
  those, `tests/unit/api/test_openapi.py`, the goldens. Test first: TC-2.1a and TC-2.1e red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1a | the toy's served document | every operation's description starts `Needs:` |
  | TC-2.1b | `GET …/shelves/{aggregate_id}/members` | `Needs: read on it. Served on the classes that mix in ReferenceCollection.` |
  | TC-2.1c | `GET …/books` | `Needs:` sentence, then the filter text as before |
  | TC-2.1d | golden and snapshot diffs | no path, schema or status changed |
  | TC-2.1e | every route of the toy app | its `Needs:` text equals the `sentence()` of the `Need` its gate dependency was built from |
  | TC-2.1f | `GET /context.jsonld` | `Needs: nothing.` |
  | TC-2.1g | `Need(tenant, READ, extra="each operation's own permission")`; `POST …/rp-transactions` | `Needs: read on the tenant, and each operation's own permission.`; the transaction operation's description opens with it |
  | TC-2.1h | `POST …/{aggregate_id}/transitions` | `Needs: read on it; the transition's roles decide.` |

- [x] 2.2 The routes table (tooling, docs; [D-5](design.md#d-5)), after 2.1. `routes_table()` reads
  the golden as JSON: the first path segment of the operations tagged `tenants` becomes
  `{tenant_segment}` (rows written with `{prefix}`); any other tag is a root's `rp_path`, its class
  the `$ref` of the `200` JSON schema of `GET …/{aggregate_id}` under that tag, replaced by
  `{rp_path}` and `{Class}` in path, summary and description, as whole words, longest first (so
  `study-shelves` before `shelves`, `BookCollection` before `Book`); an untagged operation
  (`/context.jsonld`) kept as it is. Columns Route, Method, Does (summary plus the description's
  `Served on` and `With ?…` sentences; the listing filter text is not shown), Needs. Rows equal after
  that merge; same path and method with different Does give one row per distinct text, the
  unconditioned first; different `Needs:` raise naming both; an operation without `Needs:` raises
  naming it. Order: document path order, `context.jsonld` last but one, `/openapi.json` a fixed last
  row (FastAPI serves it outside `paths`). `http-api.adoc` l.40-70 becomes the include; prose
  l.36-38 and l.72-80 stay. The old Does column's other facts go: `?with=label`, the
  `WriteBatchResult` answer, the prefix routes' 201, 422 and 409 into their parameter's or response's
  description in code (2.1's files; the checker finds each in the golden, M2); the how-to xrefs into
  one hand-written "Where each route is explained" list below the table (route family → how-to), as
  links are not code facts. Test first: TC-2.2a.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2a | two roots with the same `members` op | one row with `{rp_path}` and `{Class}` |
  | TC-2.2b | an op without `Needs:` | raises naming method and path |
  | TC-2.2c | two roots, same path and method, different `Needs:` | raises naming both |
  | TC-2.2e | `DELETE …/{aggregate_id}`, `cascade` sentence on some roots | two rows, the plain one first |
  | TC-2.2f | tags `shelves` and `study-shelves` | `study-shelves` paths become `{rp_path}` whole, never `study-{rp_path}` |
  | TC-2.2g | the untagged `/context.jsonld` | one row, path gets `{prefix}` only (no tenant segment), `Needs: nothing.` |
  | TC-2.2d | the golden | the tenant segment shown as `{tenant_segment}`; `/openapi.json` last row |

- [x] 2.3 `for-agents.adoc` (docs; [D-8](design.md#d-8)), top of the nav after "Common questions",
  `:page-quadrant: reference` and `:page-checked:`; `index.adoc` and `questions.adoc` get D-12's
  check before their dates move. Sections: who it is for (an adopter's coding agent; contributors read
  `develop/agents.adoc`); what to read first (2.4's Read first list, a reason each); the rules, one
  line and an xref each: change the LinkML model and run `rp-generate`, never edit a generated file
  (`howto/generate`); `rp-generate --check` before a commit (`reference/rp-generate#exit-codes`);
  import only names of `rdf_persistence.__all__` (`reference/python-api`); deployment values through
  the settings models (`howto/settings`); your service's `/openapi.json` is its exact HTTP contract
  (`reference/http-api`); test with the testkit's fakes (`howto/test`); read the docs at tag
  `v` + `rdf_persistence.__version__` (DEC-5; `reference/upgrade-notes` for what changed). Files: the page, `nav.adoc`,
  `questions.adoc`, `index.adoc` (a line under the adopter door). Accept: every rule has its xref; a
  cold reader (technical-writing) finds no stuck point.
- [x] 2.4 `llms.txt` (tooling; [D-7](design.md#d-7)), after 2.3. `llms_index()` writes:
  `# rdf-persistence`; a `>` line from `index.adoc`'s `:description:`; two plain lines (links are
  relative to the repository root at the release you read; `include::partial$X[]` is
  `docs/modules/ROOT/partials/X`, `example$X` is `docs/modules/ROOT/examples/X`); `## Read first`:
  `for-agents.adoc`, `index.adoc`, `tutorials/first-api.adoc`, `howto/index.adoc`,
  `reference/index.adoc`; `## Overview` for other nav entries above the first section
  (`questions.adoc`); then one `##` per nav section in nav order, titled as the nav ("Explanation" as
  `## Optional`), entries `- [<nav label>](docs/modules/ROOT/pages/<path>): <:description:>`, a nav
  anchor kept; "Contribute", "Archive" and pages already under Read first left out; a nav page
  without `:description:` raises naming it. Files: `reference.py`, root `llms.txt`, `README.md` one
  line. Test first: TC-2.4a.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.4a | a nav with sections Start here, Contribute, Archive | Start here listed; the other two absent |
  | TC-2.4b | a nav page without `:description:` | raises naming it |
  | TC-2.4c | nav entry `howto/index.adoc#build-an-application` | link keeps the anchor |
  | TC-2.4d | page in Read first and in a section | listed once, under Read first |

- [x] 2.5 Lead: M1 (a fresh agent, `features/docs_generated_reference_manual.feature`); scenario-map
  rows; `CHANGELOG.md`; an entry in `reference/upgrade-notes.adoc` (an OpenAPI golden or snapshot
  of your own service changes: every operation's description now opens with `Needs:`); review set;
  `make build-docs`; `make check-all`; PR 2 (#1110); archive the change (done in the close PR).

## Open issues (R-0012)

- [ ] Spans and attributes (`reference/telemetry.adoc`) and Make targets stay hand-written (DEC-7).
  Why: a later docs pass can generate them once their names are constants in one place.
- [ ] `rp-generate` and `rp-uml2linkml` exit codes stay prose. Why: they live in branches of
  `main`, not in data; generating them needs a code change outside this EPIC.
- [ ] Tell the planners of `graphql-read-api`, `mcp-surface`, `ldes-view`: a new route needs a
  `Needs:` sentence in code after stage 2 (RISK-3). Why: their PLANs predate it.
- [ ] An installable agent skill for adopters' repositories (DEC-6 rejected now). Why: decide after M1.
- [ ] Read the B16 todos of `docs-first-hour`'s page check (its archived
  `evidence/page-check.md`, "Todo" column: `reference/index.adoc`'s shape, the hand-written
  `reference/{rp-generate,rp-uml2linkml,settings,http-api}.adoc`, the keys table of
  `howto/generate.adoc`, a log-message map) when the tasks that replace those pages start. Why:
  B15 checked those pages' facts on 2026-12-05 and left their rewrite to this EPIC.

- [ ] `howto/iri-policy.adoc`'s variable list and refusal rules stay hand-written beside the
  generated IRI policy table (B15 page-check todo). Why: task 1.5 moved each template's variables
  into its description, so the how-to now repeats them; a later docs pass trims it to a pointer.
- [ ] State on a page that an adopter reads the docs at the tag `v` + `rdf_persistence.__version__`
  (DEC-5), e.g. `howto/install.adoc` or `reference/upgrade-notes.adoc`, then add it as a rule of
  `for-agents.adoc`. Why: task 2.3 found no page stating it, and D-8 forbids new substance in the
  agents page; today only `llms.txt` (2.4) says links are read at the release.
- [ ] `questions.adoc` and `develop/index.adoc#size` quote the size at 0.21.0 while `VERSION` is
  0.39.0. Why: found by 2.3's page check; outside this EPIC's pages.
- [ ] Under the floor from stage 1 (`design.md` DD-4). Why: each is minor, recorded for a later pass.
- [ ] Under the floor from stage 2 (`design.md` DD-9), and the M1 todos (`evidence/agent-read.md`):
  no `llms.txt` description names the token verifier's keys or the routes table, so M1's agent
  reached the settings page by a guess and never opened `reference/http-api.adoc`. Why: each is
  minor; the `llms.txt` descriptions come from the pages' `:description:`, a later docs pass.
- [ ] Cold read of `for-agents.adoc` (stage 2): rule 4's link text drops "toolkit's"; rule 1 does
  not say what a generated file looks like (`rp-manifest.json`); rule 2 does not say exit 1 also
  means a schema rule break, nor the `uv run` prefix; rule 3 does not name
  `rdf_persistence.testkit` as allowed; the reading order does not flag that the IRI policy is
  chosen early. Why: each is a sentence on a page that points elsewhere; D-8 keeps substance on
  the linked pages.
- [ ] N3 (`design.md` DD-12): `need.py:20-21` hard-codes `tenant_creator_roles` and
  `tenant_restorer_roles` in the Scope sentence. Why: no check ties them to the settings names.
- [ ] N4 (`design.md` DD-12): `llms_index.py:68` `if page in labels` silently drops a Read-first
  page missing from the nav. Why: it should raise, like `description()`.

## Roadmap

0.1 → 0.2 → 1.1 → 1.2 ∥ 1.3 → 1.4 → 1.5 → 1.6 → 1.7 → 0.2 → 2.1 → 2.2 ∥ 2.3 → 2.4 → 2.5

## Verification

TC tables green; `make check-docs`, `make check-generation`, `make build-docs` and `make check-all`
per stage; M1, M2 recorded; `openspec validate docs-generated-reference --strict`.
