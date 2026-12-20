# Design: docs-generated-reference

> Derives from: EPIC `docs-generated-reference` (proposal.md), backlog B16. Cites DEC-1 to DEC-10.
> Paths of pages and partials are under `docs/modules/ROOT/`. The word-for-word detail of each
> decision is in the task that uses it ([tasks.md](tasks.md)).

## Context

`reference.py` (131 lines) writes three partials and `--check` fails on a stale one; `make check-docs`
runs it on every PR (inputs/recheck.md). B15 left seven hand-written tables marked for this EPIC.
The site is not published, so agents read the repository.

## Goals / Non-Goals

**Goals:** the tables of DEC-7 generated and stale-checked; the metamodel tables; the unused-partial
rule; `llms.txt` and `for-agents.adoc`. **Non-Goals:** the proposal's no-gos.

## Decisions

### D-1

**One renderer per table, one file per partial.** `reference.py` gains functions returning
AsciiDoc text. `render()`'s keys become paths relative to the repository root
(`docs/modules/ROOT/partials/reference/public-api.adoc`, `llms.txt`), so `llms_index()`'s output
lands at the root (D-7); `main()` and `--check` read and write those paths; `--check` covers all. Which partial, from which source, replacing which
hand-written table: [partials-map.md](partials-map.md). Code PRs run `check-docs` through `ci.yaml`
(`check-spec-docs`), docs-only PRs through `docs.yaml`.

### D-2

**Model fragments** (DEC-2): a `docs` key on the metamodel target; `rp-generate` writes one
`rp_<module>.adoc` per module, included by `reference/models.adoc`. Task 1.1 is a spike; if the
writer refuses the metamodel or an anchor collides, the fallback is a SchemaView table in
`reference.py` with the fragment's columns.

### D-3

**Values as text**, one rule for every model table (settings, IRI policy, keys): default, bounds and
escaping as task 1.4 states; rows in model field order.

### D-4

**The hand text goes to the source** (DEC-3). Where a hand row says more than the generated
description, the fact goes into the LinkML `description` or the argparse `help=`, in the task that
replaces the table. Facts about several rows stay as page prose above the table. The checker
compares old and new tables row by row (M2, `evidence/docs-owed.md`).

### D-5

**Routes** (DEC-4), read from `tests/fixtures/library/golden/openapi/openapi.json` (equal to the
served document by TC-07), no app started. The tenant segment and each root's `rp_path` and class are
generalised to `{tenant_segment}`, `{rp_path}`, `{Class}` (whole words, longest first); columns
Route, Method, Does, Needs. Rules: tasks 2.1 and 2.2.

**One source for the need.** Each route declares one `Need` value (scope: nothing, a token, the
tenant or the aggregate; and an `Action` for the last two). The same value builds the gate dependency
(`gate.need(need, rp_path)`, dispatching to today's `gate.tenant`, `gate.aggregate`,
`gate.tenant_creation`) and, through a required `need=` argument of `route_options`
(`openapi.py:336`), the description's first sentence `Needs: <need>.` No sentence is typed. A unit
test walks the toy app's routes and asserts each operation's `Needs:` text equals the sentence of the
`Need` its gate was built from. `Need` is a frozen dataclass beside `RouteDocs`, not a dict. A need decided at run time takes an
optional `extra` sentence, appended after the scope's: `rp-transactions` (`Needs: read on the
tenant, and each operation's own permission.`, checked per operation at `router.py:746`) and
transitions (`…; the transition's roles decide.`).

**Rows.** Operations equal after generalising merge. Same path and method, different Does text (a
`Served on …` sentence; e.g. `DELETE …/{aggregate_id}` with `?cascade=members` on `ReferenceCollection`
classes only) give one row per distinct text, the unconditioned first. Same path and method with a
different `Needs:` raise, naming both. An untagged operation (`/context.jsonld`, `router.py:1117`)
is not generalised; its registration gets `Needs: nothing.` from `Need` too.

Worked example. The golden has `GET /libraries/{t}/shelves/{aggregate_id}/members` (tag `shelves`,
class `Shelf`, summary "List the members of a Shelf", description "Needs: read on it. Served on the
classes that mix in ReferenceCollection."), and the same for `study-shelves`, `book-collections`.
All three generalise to `{prefix}/{tenant_segment}/{t}/{rp_path}/{aggregate_id}/members`, "List the
members of a {Class}", and merge into one row.

### D-6

**The Python API page** `reference/python-api.adoc`: the name table with a Theme column, then one
section per public name, grouped by theme, with its signature and its docstring in a literal block.
Signatures are rebuilt, never `str(inspect.signature(...))`, which prints memory addresses
(`clock = <function utc_now at 0x77ce…>`, read on `9e2de5aa6`) and full module paths. Rules per kind
of name: task 1.6.

Worked example. `open_session` gives:

```
[#api-open_session]
==== open_session

function

[source,python]
----
open_session(store: Store, *, database: str, tenant_iri: str, principal: Principal,
    clock: Callable[[], datetime] = utc_now, iris: Iris = <Iris>, ...) -> AsyncIterator[Session]
----

....
<docstring as written>
....
```

### D-7

**`llms.txt`** (DEC-5), llmstxt.org form, built from `nav.adoc` and page headers by text processing
only (no import): a "Read first" list opening with `for-agents.adoc`, then the product nav sections;
"Contribute" and "Archive" left out. Layout: task 2.4.

### D-8

**Tags** (DEC-10). Every new page carries `:page-quadrant: reference` and `:page-checked:` (B15
D-11); every edited page gets B15 D-12's whole-page check before its date moves, one row each in
`evidence/page-check.md`.

**`for-agents.adoc`** (DEC-6): reading order and rules for an adopter's agent, each rule citing the
page that states it; reading the docs at the installed release's tag rests on DEC-5. A rule no page
states becomes a todo, not new substance. Content: task 2.3.

### D-9

**Partials** (DEC-8). `check_docs.py` fails on a partial no page or used partial includes, and
reads each page with its partial includes expanded, so anchors defined in a partial resolve and links
written in one are checked (today `check_links`, l.205, sees neither). Detail: task 1.2.

### D-10

**Review set** (MEDIUM, `develop/agents.adoc#challenge`): per stage the checker against the briefs
and `evidence/docs-owed.md`, and the two grouped review runs; a cold reader for `for-agents.adoc`
and M1 in stage 2.

## Algorithm / approach

Order: model fragments first (a spike, D-2), then the partial rule (it must see the new partials),
then each table with its hand text moved to its source, then the API page; stage 2 the descriptions
in code, the routes table, the agents page, `llms.txt` last (it reads every page header). Generation
is deterministic and idempotent: `reference.py` rewrites whole files; re-running changes nothing.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Edit a generated partial or `llms.txt` by hand | Change the code, schema or page header; `make docs-reference` | `--check` fails on the next PR |
| Write a better sentence into the page beside the table | Put it in the schema description or `help=` | The page would copy the code again (DEC-3) |
| Render docstrings as AsciiDoc | A literal block | 218 docstrings in Markdown-ish style break markup |
| Keep a hand "Needs" map | The `Needs:` sentence in the operation's description | One source; clients see it in `/docs` too |
| Publish the toy's whole OpenAPI document | Point to the adopter's own `/openapi.json` | The toy's types are not theirs |
| Add a rule to `for-agents.adoc` no page states | A todo for the page that should state it | No new substance in an index page |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A generated partial or `llms.txt` is stale | `reference.py --check` in `make check-docs` (CI every PR) | Fails naming the file and `make docs-reference` |
| A model fragment is stale | `make check-generation` | Fails naming the file; `make generate` |
| A partial no page includes | `check_partials_used` | Fails naming the file; include it or delete its writer |
| An xref to an anchor defined in a partial, or a broken link inside a partial | `check_links` with includes expanded (D-9) | Passes for the first; fails naming the page for the second |
| The `docs` writer refuses the metamodel, or an anchor collides | spike 1.1 | Fallback of D-2; recorded as a Delivery decision |
| An operation without `Needs:` | `routes_table()` raises | Fails naming method and path; the route's builder gets the sentence |
| Two roots generalise to different Does text | `routes_table()` | One row per distinct text (D-5) |
| Two roots generalise to different `Needs:` | `routes_table()` raises | Fails naming both; the route's `Need` is fixed |
| An operation's `Needs:` and its gate disagree | unit test TC-2.1e | Impossible by construction; the test guards a route registered without `Need` |
| A nav page without `:description:` | `llms_index()` raises | Fails naming the page |
| A public name cannot be imported (missing extra) | `reference.py` raises at import | CI's setup installs every extra; the error names the name |
| A default or annotation prints an address or a full path | unit test TC-1.6c | Task 1.6's rules; an unknown object is `<TypeName>` |
| Signature text differs on another Python | `--check` fails locally only | RISK-4: run under the project's 3.12 venv |
| A docstring holds `....` | literal block ends early, `make build-docs` warns | The renderer uses a longer delimiter when the text holds one |
| A replaced table loses a fact | checker's row comparison (M2) | The fact goes to its source (D-4) before the stage PR |

## Risks / Trade-offs

| Id | Risk | Likelihood | Impact | Response |
|---|---|---|---|---|
| RISK-1 | B15 stage 4 changes the tags, the nav or a reference page after this PLAN | high | low | Task 0.2 re-reads B15's archive and re-points the line numbers of partials-map.md before stage 1 |
| RISK-2 | `split-the-api-kit` (B6) stage 3 moves the operation builders and its task 3.5 adds descriptions to the workflow and transaction operations, while stage 2 edits them | medium | medium | Stage 2 starts after B6 stage 3 merges, or rebases onto it; task 2.1 names the modules at its start; B6 3.5's sentences follow the `Needs:` sentence |
| RISK-8 | B5 (`enforcement-in-the-core`) edits `auth.py` (the gate), `sse.py`, `catalogue_routes.py`, `kit.py`, while task 2.1 adds `gate.need` and rewires every route | high | medium | Stage 2 starts after B5 merges, or `gate.need` is named in B5's brief; task 0.2 checks which |
| RISK-3 | In-flight changes adding routes (`graphql-read-api`, `mcp-surface`, `ldes-view`) write table rows by hand | medium | low | Their route needs a `Needs:` sentence; `routes_table()` fails their CI until it has one; the lead tells their planners |
| RISK-4 | `inspect` writes a signature differently on Python 3.13 | low | low | Accepted: CI and setup pin 3.12; the error names the file |
| RISK-5 | An adopter's agent reads `develop` pages for an older install | medium | medium | `for-agents.adoc` and `llms.txt`: read at tag `v<installed version>`; M1 checks an agent does |
| RISK-6 | Generated descriptions read terser than the hand text | medium | low | D-4; M2 |
| RISK-7 | The site is published later and wants `llms.txt` at its root | low | low | Accepted: copy it as an Antora attachment then; links are relative |

Trade-off: the toy's routes stand for every application's; a route the toy does not serve (a file
route of an application's own) is not listed: the page's prose already says so (`http-api.adoc:76-80`).

## Open Questions

None. Q-1 to Q-6 answered by the developer on 2026-12-05, each option (a) ([inputs/qa.md](inputs/qa.md)).

## Delivery decisions

**DD-1 (owner, 2026-12-05): stage 1 starts before `module-size-and-layers` stage 3 merges; 1.6
waits for it.** Task 0.2's precondition "stage 3 merged" moves from the stage start to the start of
1.6, the only task that reads the module paths stage 3 moves. `make reindex` waits for that merge
too (the coordinating session asks for one re-index at a time, and an index taken before it goes
stale), so tasks 1.1 to 1.5 run without the GitNexus impact gate: they touch the docs tooling, the
`rp-uml2linkml` parser's `help=` texts, schema descriptions and one config key, none of which other
code calls in a new way. At the merge: rebase, `make check-architecture`, `make generate` if a
manifest input changed, `make reindex`, impact for 1.6. Still one PR.

**DD-2: the RISK-1 re-check, on develop `8a72ebe5a`.** B15 is archived
(`archive/2026-12-05-docs-first-hour`). The findings of `inputs/recheck.md` still hold, but one:
`reference/models.adoc` already has `=== rp_prefixes` including `rp_prefixes.mmd` (l.95-99), so
F-DOC-016's unused diagram is closed and task 1.1 adds only that module's fragment. Line numbers
that moved (task text → today): `reference/rp-uml2linkml.adoc` options l.9-30 → l.10-32;
`reference/index.adoc` the `rp-generate` include l.35 → l.38, `[#exports]` l.37-92 → l.40-96, the
`public-api` include l.99 → l.102; `reference/settings.adoc` the range paragraph l.16-19 → l.18-22,
the groups table l.21-60 → l.24-62, the IRI policy table l.70-100 → l.73-105;
`howto/generate.adoc` the keys table l.43 → l.45-60; `reference/http-api.adoc` the routes table
l.40-70 → l.43-72 (stage 2 re-checks); `check_docs.py` `check_links` l.205 → l.207,
`mermaid_markdown` l.232 → l.231, `INCLUDE` l.458 → l.460, `include_tags` l.463 → l.465,
`check_includes` l.473 → l.475. `pyproject.toml:117-123` and `reference.py` (131 lines) unchanged.

**DD-3: 1.1, 1.2 and 1.3 run in parallel**, each in its own worktree. They edit disjoint files, and
every partial on develop is already included, so 1.2's TC-1.2d holds before and after 1.1; the
lead re-runs it once 1.1 is in. Builders report their `evidence/page-check.md` rows and
`scenario-map.csv` rows; the lead writes both files (no merge conflicts across worktrees).
Builders do not use Serena: its project is the main checkout (`develop/agents.adoc#serena-worktree`);
they read and edit with absolute worktree paths.

**DD-4: under the floor in stage 1** (seen by the lead in the diffs; not fixed in this stage).
- 1.2 wrote its code before its tests; red shown afterwards by a probe (10 of 11 cases failed), removed.
- 1.2: an unsigned `leveloffset=2` is read as relative (Asciidoctor reads it as absolute); no
  partial uses one. The level shift also touches `=` lines inside listing blocks of a shifted partial.
- 1.4: booleans in the keys table read `False`/`True` (D-3's `repr`), where TOML writes
  `false`/`true`; an absent default reads `none`; the `Gt`/`Lt` bounds have no case of their own.
- 1.5: `IriPolicy.tenant_id` and `object_id` show the default `none` where the old table said
  "a UUID" (the description says "absent, a UUIDv4"); a description ending in a sentence is
  followed by its bounds in brackets.

**DD-5: two choices the 1.6 builder made, kept by the lead.** The old import map's "Outside the
themes" table (modules reached by a deep import) has no generated source, so it stays as a
hand-written section of `reference/python-api.adoc` rather than losing its facts. Any public class
with a `rp_<Name>` anchor on the models page links to it, enums such as `Action` included, not only
the pydantic metamodel classes the task names.

**DD-6: the stage 1 review** (L1+L2, L3+L4+L5, checker pass with no finding, cold reader).
Critical, fixed in the one fix pass:
- **C-1** (cold reader 3, DD-4's boolean item raised): the model tables (D-3: keys, settings, IRI
  policy) print a boolean default `true`/`false`, as TOML and environment variables write it; the
  `repr` rule of D-3 is narrowed to numbers. Python signatures on the API page keep `True`/`False`.

Under the floor (not fixed in this stage; minor or not caused by it):
- L1-1: an enum default prints its `repr` (`<Action.READ: 'read'>`), not D-6's `<TypeName>`.
- L1-2: `options_table` ignores a positional's `metavar` and `choices`; neither parser has one.
- L1-3: a `@dataclass` without a docstring shows its generated `__doc__`.
- L1-4: `cached_property` and other descriptors are not listed among methods.
- L2-1: the `leveloffset` row of the link test passes with the offset code removed.
- L2-2: TC-1.1a and TC-1.1b have no unit test; `make check-generation` and `make build-docs` stand.
- L2-3: no test for an enum default, a constant cut at 80, a `classmethod` or property row.
- L3-1, L3-2: `|` escaped in three places, not through `cell()`; constants in two blocks, mixed `_` naming.
- L3-3, L3-4: `reference.py` (509 lines) has three concerns, split when a fourth comes;
  `expand_partials` keeps a second tag parser beside `check_includes`.
- L4-1, L4-2: `themes()` raises a bare `KeyError` for a name `__init__` defines; `main` shows a
  traceback, not a `FAIL` line, when `render()` fails.
- L4-3: a `set` constant or default would print in hash order (none today).
- L4-4, L4-5, L4-6: the `eval_str` fallback is silent; an unknown object is a constant; an include
  cycle reads as an unused partial.
- L5-1: `--prefixes` help points to "step 1 of the how-to", which a terminal reader cannot follow.
- L5-2: `CHANGELOG.md` cites decision ids, as earlier entries do.
- Cold reader 1, 6, 7, 9, 10, 11, 13, 14: the generated API page shows what the docstrings and
  signatures hold (an `AsyncIterator` with no "use `async with`", empty docstrings on aliases,
  `<Iris>`, unlabelled field lists, decision ids and RST backticks in docstrings, no async marker on
  methods). Each is a docstring or renderer improvement for a later pass.
- Cold reader 2, 5: the settings table does not name the environment variable or how to write a
  list in one (the settings how-to covers `settings_from_env`).
- Cold reader 4: `[tool.rp-generate]` names the entries, written `[[tool.rp-generate]]`.
- Cold reader 8, 15, 16, 17, 18: the themes, "metamodel", `make docs-reference`, the `generate`
  extra are not explained on these pages; `SCHEMA_FILE` metavar.

**DD-7: the stage 2 re-check (task 0.2), on develop `b552fd2cf`** (2026-12-07). B15 archived; B6
and B5 delivered. What changed against tasks 2.1 and 2.2 as written:
- **Where the routes are.** `router.py` is 110 lines and registers no route. `RouteDocs` and
  `route_options` are in `route_docs.py` (l.65, l.219). The operation builders are
  `tenant_openapi.py`, `aggregate_openapi.py`, `file_openapi.py`, `prefix_routes.py`,
  `assignee_routes.py`, `thread_routes.py`; the gate dependencies are built in `aggregate_routes.py`,
  `tenant_routes.py`, `tenant_dump_routes.py`, `file_routes.py`, `prefix_routes.py`, `sse.py`,
  `catalogue_routes.py`, `transaction_routes.py`, `workflow_routes.py`, `thread_routes.py`,
  `assignee_routes.py`. The untagged public routes are three, in `route_assembly.py`:
  `/context.jsonld`, `/shapes.ttl`, `/workflows.json` (B11 stage 1); each gets `Needs: nothing.`
  through `description=`. `gate.need` does not exist: 2.1 adds it to `auth.py`.
- **Two more scopes.** The gate has `tenant_restore()` beside `tenant_creation()` (B15's dump
  routes). `Need`'s scopes are `nothing`, `token`, `tenant_creation`, `tenant_restore`, `tenant`,
  `aggregate`; `gate.need` dispatches to no dependency, `caller`, `tenant_creation`,
  `tenant_restore`, `tenant`, `aggregate`. Sentences of the two new scopes: `Needs: a global role of
  the service's tenant_creator_roles.` and `… tenant_restorer_roles.`
- **`extra` carries its own separator**: `sentence()` is `"Needs: " + <scope words> + (extra or "")
  + "."`, so TC-2.1g's `extra` is `", and each operation's own permission"` and TC-2.1h's is
  `"; the transition's roles decide"`.
- **Routes whose gate is the token and whose code checks more** take `token` with an `extra` saying
  what the code checks: `GET /{tenant_segment}` (lists the tenants the caller may read) and
  `GET …/rp-lookup` (`ServiceKit.lookup` checks read on the tenant). `PUT …/assignees` is gated by
  read on the aggregate and `Collaboration.assign` decides who may change the set: its `extra` says
  so. The builder words each `extra` from the code's docstring and reports it.
- **Descriptions that already state the need** lose that clause, the rest following unchanged:
  `READ_THEN_CHECKED_DESCRIPTION` on the transaction and transition operations (replaced by their
  `extra`; on transitions it was wrong: the edge's roles decide, `workflow_routes.py:115`), the
  dump's "Needs the `administer` action.", the restore's "Needs a global role of the service's
  `tenant_restorer_roles`" (", checked before the body is read" becomes the restore's `extra`).
- **No OpenAPI snapshot** (`tests/unit/api/data/openapi-toy.json` does not exist): only
  `make refresh-served-golden`. The golden has 162 operations.
- **Task 2.2**: the three untagged operations keep document order and go after the tagged rows,
  before the fixed `/openapi.json` row. `http-api.adoc`'s routes table is l.44-85 (prose l.36-43
  and l.86-99 stay).
- **Queue.** B8 stage 1, B13 stage 2, B12 stage 1 and listing-queries stage 2 merge ahead and add
  operations: at the rebase, each new route gets its `Need`, then `make refresh-served-golden` and
  `make docs-reference`.
- **Impact** (GitNexus, after `make reindex-graph`): `route_options` CRITICAL, 32 direct callers,
  all operation builders in `api/entrypoints` that 2.1 rewires (in the plan, P-0064); `Gate` and
  `RouteDocs` MEDIUM.

**DD-8: the routes table and `llms.txt` get their own modules** (lead, 2026-12-07). DD-6 (L3-3)
split `reference.py` (536 lines, three concerns) "when a fourth comes"; 2.2 and 2.4 are the fourth
and fifth. `llms_index()` goes in `docs/tools/llms_index.py`, `routes_table()` in
`docs/tools/routes_table.py`, each with its own test file; `reference.py` gains one import and one
`render()` entry each. Besides keeping the modules apart, it lets 2.4 run beside 2.1 in its own
worktree (it needs 2.3 only) and 2.2 follow without editing the lines 2.4 edited. Order: 2.3, then
2.4 ∥ 2.1, then 2.2.

**DD-9: the stage 2 review** (L1+L2, L3+L4+L5; M1 in `evidence/agent-read.md`). No reviewer rated
a finding Critical; the lead raises three, which touch the stage's recorded risk (a document that
says less than the code, a fact of the old table lost), and fixes them in the one fix pass:
- **C-1** (L1 W1, L3 W2): the page says a route a class has only in some cases says so in its Does
  column, but only `Served on` and `With ?` sentences reach it. The file routes lost "on a class
  with `StoredFile`" altogether; the `declined_routes` and `rp_prefixes` conditions are hidden.
  Each mount condition becomes a sentence the table shows, and the page names `PUT …/assignees`,
  which the toy schema has no class for.
- **C-2** (L1+L2 W2): nothing proves that `render()` writes `http-routes.adoc` and `llms.txt`, so
  the scenarios "a route added" and "a page added to the nav" are mapped to tests that would pass
  without it.
- **C-3** (L1+L2 W3): no test proves that `Gate.need` calls, for each scope, the check its sentence
  names.
- With them: `for-agents.adoc` rule 6 ("not with a running store") overstates `howto/test.adoc`,
  which also tests against containers (L3+L4+L5 S5).

Under the floor (not fixed in this stage):
- L3+L4+L5 W1: the agent ceiling (an agent acting for the caller needs the action in its ceiling)
  is in no `Needs:` sentence; it holds for every need alike, and `howto/tenants.adoc` and the
  access pages state it.
- L3+L4+L5 W3, S2, S3, S4, S6: two import spellings of `route_doc_constants`; the
  `Need(X.scope, X.action, extra=…)` shape written three times; `PUBLIC_FILES` keyed by literals
  beside the file-name constants; single-use texts in the shared constants module;
  `sys.path.insert` in `reference.py`.
- L3+L4+L5 S1, L1+L2 4: `Gate.need(NOTHING)` returns `None` (`Depends(None)` would misread) and no
  route reaches it; the public routes use `NOTHING.sentence()` directly.
- L1+L2 5: `llms_index` skips a nav line it does not parse and a Read-first page missing from the
  nav; a continued `:description:` is cut at one line.
- L1+L2 6: the table does not show `["*"]` or the empty default of the role settings (the
  descriptions and `howto/tenants.adoc` do).
- L1+L2 7: no guard pins that only descriptions changed in the golden (checked by hand, twice).
- L1+L2 8: `generalise` would rewrite a summary word equal to a root's class name.
- L1+L2 9: no test renders the real nav and asserts `for-agents.adoc` first (`make check-docs`
  catches a stale `llms.txt`).
- The three public routes read "Context", "Shapes", "Workflows" in Does (FastAPI-derived
  summaries); `route_assembly.py` is at 300 lines.
- M1: no `llms.txt` description names the token verifier's keys; the reverse-references entry
  names only `Collaboration.referrers`; rule 3 of `for-agents.adoc` does not name the exceptions
  outside the package.

**DD-10: M1 is fixed and re-run** (owner, 2026-12-07). The checker rated M1 partly met: its agent
answered question 2 from `howto/reverse-references.adoc`, never opening `reference/http-api.adoc`,
and found the settings page for question 1 by a guess; M1 also ran before the fix pass. The owner
chose, of three options (fix and re-run; accept as met; re-run only), to fix and re-run: the
`:description:` of `reference/settings.adoc` names the token verifier's keys and that of
`reference/http-api.adoc` says the routes table gives each route's need; `llms.txt` is regenerated,
and a fresh agent re-runs M1 at the stage head after the rebase (`evidence/agent-read.md`).

**DD-11: the rebase onto develop at the stage 2 merge** (lead, 2026-12-20). The scenario-map
markers are fixed (requirement, then scenario), and `Scope` and `Need` join the model guard's
`HAND_WRITTEN` allow list: they are the gate's vocabulary (D-5), not domain data. Undo: declare
them in LinkML and drop them from the list.

**DD-12: the review of `origin/develop...882bb1be7`**, 0 Critical. W1 (`http-api.adoc` still said
the table cannot show `PUT …/assignees`) and W2 (`DELETE …?cascade=members` did not say it needs
delete on each member, as `collection_cascade.py` checks) are accepted and fixed in the one fix
pass: the paragraph is deleted, `CASCADE_DESCRIPTION` says it, the golden and table are
regenerated (only descriptions changed). Undo: restore the paragraph and the old sentence.
Under the floor, not fixed: N3 `need.py:20-21` hard-codes `tenant_creator_roles` and
`tenant_restorer_roles` in the Scope sentence (no check ties them to the settings); N4
`llms_index.py:68` `if page in labels` silently drops a Read-first page missing from the nav
(it should raise, as `description()` does); N5 none (a path note).
