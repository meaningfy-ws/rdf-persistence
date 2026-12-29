> Derives from: [`proposal.md`](proposal.md) (EPIC `graphql-rest-coverage`), DEC-1 to DEC-12.

Decisions D-1 to D-18, premises A-1 and A-2, invariants INV-1 to INV-8, the error matrix and
RISK-1 to RISK-14: `design.md`. 57 tasks: 16, 17, 11, 7 and 6. A task changes at most three
production files; its tests and a new module's layout row are beside that. Appetite LARGE: five stages, each its own PR from the branch
`feature/graphql-rest-coverage`, cut anew from `develop`. After each stage `develop` can be
released; the release is cut outside this EPIC. Starts after `graphql-contract-scope`, archived.

**Started (D-17).** The owner lifted the hold on 2026-12-28: "go ahead start the implementation".
No client is named, and no stage waits for one or for a further word of the owner. The line
`group: deferred-epics` is gone from `openspec/roadmap.yaml`, in a PR of its own: step 1 of task
1.1 is done by it, and the lead of stage 1 starts at step 2.

**Paths.** `E/` is `rdf_persistence/api/entrypoints/`, `U/` is `tests/unit/api/`, `D/` is
`docs/modules/ROOT/pages/`.

**Every builder task:** the failing test first, in the tier named, seen red for the reason the test
names; narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit. New tests carry
`@pytest.mark.spec("rp-graphql-surface", <requirement>, <scenario>)`. No test asserts a duration:
a cost is asserted as a count of reads. Guards, word for word from `AGENTS.md`: never run by hand
`make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or
`uv sync` in a shared worktree; stop a process by PID only, never `pkill -f` or any kill by
pattern. A task that edits a file listed under `inputs` of an `rp-manifest.json` (the generator
package and the library modules in `rdf_persistence_generation/library_interface.py` `READING`)
stops every pytest session until `make generate` runs: its brief says so, and its builder works in
its own worktree and runs `make generate` there. No task of this PLAN is planned to edit such a
file; a task that finds it must edit one returns to the lead. Commit body
`Refs: graphql-rest-coverage <task> <D-n>`.

**Every new module** gets its row in `tests/unit/layout_table.py`, in the same task; a new
`E/graphql_*.py` or `E/surface_*.py` module also joins the source list of the contract
`query-surfaces-reach` in `.importlinter`, and one that imports `graphql` gets its
`ignore_imports` line in the contract above it, as `graphql_answers` has both, or `make check-quality` fails; that file does not count
among a task's three. A new module stays under
300 lines, and no module of `CEILINGS` (`tests/unit/tooling/test_module_size.py`) grows:
`E/kit.py` (515) is not edited, and `E/route_assembly.py` (304) changes one line in place.
`E/graphql_calls.py` (300, at the ceiling of every module) is not touched before task 1.3 empties
it of the scope; after that it grows by the three lines of task 2.5 only. A GraphQL module imports `graphql` only when the
surface is on (`E/graphql_routes.py`). Nothing under `architecture/` is edited. A model the fixture
lacks is a patched copy made with `library_with` (`U/test_transition_route.py:223`): the fixture
and its generated files do not change.

**Every task that makes a REST handler call a shared function (D-9):** the route's existing tests
are untouched and green; the handler keeps its route dependency and passes the shared function
the access that dependency gave and the class of its route. The shared function names its need in
a constant, checks it itself when given no access, and requires the class by `stored_for`. Each
such task tests, over GraphQL, the `id` of an aggregate of a class REST mounts no such route for:
REST's not-found.

**Impact.** The code index was 1144 commits behind when the PLAN was written, so it gave no
`impact` line. The callers below were found by text search. Task n.1 of each stage runs `impact`
on the symbols its stage changes; HIGH or CRITICAL goes to the developer before the task starts.

| Symbol | Callers found |
|---|---|
| `_RequestScope` | `E/graphql_calls.py`, `E/graphql_messages.py` |
| `mutation_type`, `_written_classes` | `E/graphql_schema.py`, `E/graphql_calls.py` |
| `move_aggregate`, `delete_aggregate` | `E/graphql_mutations.py`, `E/mcp_writes.py`, `E/mcp_catalogue.py` |
| `read_many_in` | `E/graphql_calls.py` |
| `activity_value`, `subscription_type` | `E/graphql_messages.py`, `E/graphql_schema.py` |
| `build_schema` | `E/graphql_routes.py`, `E/graphql_dump.py` |
| `ThreadApi` | `E/route_assembly.py` (index: LOW, 1 direct, 14 in all) |
| `CallerGuard.held` | `E/document_api.py` |
| `kit.assignable` | `E/assignable_routes.py` |
| `kit.lookup`, `kit.search` | `E/catalogue_routes.py`, `E/search_routes.py`, `E/mcp_calls.py` |
| `_require_stored` | `E/history_routes.py`, `E/thread_routes.py`, `E/reach_api.py`, `E/workflow_routes.py`, `E/assignee_routes.py` |
| `add_graphql_route` | `E/route_assembly.py` |
| `_AGGREGATE_FIELDS` | `E/graphql_names.py` (`slot_fields`) |

**Every stage close (lead):** `make reindex-graph` and `detect_changes` once the slot is granted,
`make check-all`, `make test-containers`, the scenario-map rows, the count of capabilities with a
row in both lanes (D-16), the size of the introspection answer on the fixture model (RISK-5), one
review pass (design, and correctness with security), one fix pass, `:page-checked:` dates of the
pages touched, the stage's entry under "Unreleased" of `CHANGELOG.md`, the PR.

**Tests moved or rewritten.** All stay in the lane they are in.

| Test | Task | What it still proves |
|---|---|---|
| `tests/parity_world.py`: data, acts and runner move to three modules | 1.2 | the same 9 scenarios and 137 rows, in memory (`tests/feature/test_graphql_parity.py`, `make test-feature`) and on the container (`tests/integration/api/test_graphql_parity_fuseki.py`, `make test-containers`); no assertion changes |
| tests that patch or import `graphql_calls._RequestScope` | 1.3 | unchanged but for the module they name |
| the scenario "a class the service writes itself" (`U/test_graphql_mutation_fields.py:40`) | 1.7 | such a class has no create, update or delete; under a workflow it now has its move |
| tests of `RpActivity` in `U/test_graphql_subscription.py` | 2.8 | the same fields, and four more that may be null |

**Parallel order (for the lead of each stage).** The owner, 2026-12-28: "do it in parallel workers
if possible". A *wave* is a set of tasks built at the same time, each by its own builder in its own
worktree, on a task branch with its PR into the EPIC's branch (`epic-delivery`, the stage loop).
Two tasks share a wave only when neither is after the other and they write no common file; the
test files a task names count, and so do `tests/unit/layout_table.py` and `.importlinter`, which
every task with a new module writes. A wave starts when the wave before it is integrated on the
EPIC's branch, so a builder sees the lines a shared module has left under its ceiling. The lead's
task n.1 comes before wave 1 and the close after the last wave.

- At most three workers at the same time, the tester counted: the machine is shared, and timing
  tests have failed under load.
- Unchanged: every task is built test-first, with its narrow checks and its task gate; the tester,
  the review pass, the fix pass and the verifier run as planned. The full gate of the stage close
  runs once per stage, on the integrated head, and never while another full gate runs.
- No task's content, number, `after` or done-line changes. Where the waves below and a task's
  `after` seem to differ, the task wins and the lead puts the task one wave later.
- Tasks that follow one another as waves of one task may go to one builder as a bundle, where the
  stage loop allows a bundle.

| Stage | Wave | Tasks | Why it is no wider |
|---|---|---|---|
| 1 | 1 | 1.3, 1.4, 1.5 | 1.2, 1.8 and 1.10 depend on nothing either, but three is the limit, and 1.8 writes `E/graphql_mutations.py` as 1.4 does |
| 1 | 2 | 1.6, 1.7, 1.10 | 1.9 waits: it writes `E/graphql_scope.py` as 1.6 does and `E/graphql_types.py` as 1.10 does |
| 1 | 3 | 1.9, 1.11, 1.12 | 1.8 waits: `E/graphql_mutations.py` is with 1.12 |
| 1 | 4 | 1.2, 1.8, 1.13 | 1.8 comes this late because it shares `E/graphql_mutations.py` with 1.4, 1.7 and 1.12, and `E/surface_writes.py` (249 lines of 300) with 1.6; 1.2 only has to come before 1.14 |
| 1 | 5 | 1.14, 1.15 | both need every field of the stage |
| 2 | 1 | 2.3, 2.4, 2.8 | 2.2 writes `E/graphql_scope.py` as 2.4 does |
| 2 | 2 | 2.2, 2.5 | 2.5 is after 2.4, and writes `tests/unit/layout_table.py` and `.importlinter` as 2.3 does |
| 2 | 3 | 2.6 | after 2.3 and 2.5; every later builder task is after it |
| 2 | 4 to 9 | 2.7, 2.9, 2.10, 2.11, 2.12, 2.13: one task each, in this order | each writes `E/surface_around.py`, `E/graphql_around.py` and `U/test_graphql_around.py` |
| 2 | 10 | 2.14, 2.15 | both need every field of the stage |
| 3 | 1 | 3.2 | 3.3 is after it |
| 3 | 2 | 3.3 | 3.4 and 3.6 are after it |
| 3 | 3 | 3.4, 3.6 | 3.5 is after 3.4 and writes its two modules |
| 3 | 4 | 3.5 | |
| 3 | 5 | 3.7, 3.8 | both need every field of the stage |
| 4 | 1 | 4.2 | 4.3 is after it and writes its two modules |
| 4 | 2 | 4.3 | |
| 4 | 3 | 4.4, 4.5 | both need both fields |
| 5 | 1 | 5.2 | 5.3 is after it |
| 5 | 2 | 5.3 | 5.4 is after it |
| 5 | 3 | 5.4, and the page of 5.5 | the manual run of 5.5 comes after 5.4 |

What the plan allows, plainly: stage 1 builds its 14 tasks in five waves and stage 3 its seven in
five; stages 4 and 5 gain only the tester beside the pages. Stage 2 allows little: seven of its tasks
write the same two modules and the same test file, so they are built one after another, and its
14 tasks take ten waves.

**Stages do not overlap.** Stages 3, 4 and 5 are not built at the same time, also once stage 2 is
merged. Because: the EPIC has one branch, one claim and one lead session, and the roadmap lead
gives it one stage at a time; stages 3 and 4 both write `E/graphql_around.py` (3.6, 4.2, 4.3);
every stage writes `tests/feature/graphql_parity.feature`,
`STEP_MODULES` of `tests/parity_world.py`, `D/howto/graphql.adoc` and `CHANGELOG.md`; the count of
capabilities at each close (D-16) builds on the stage before; and two stages at once would need
two full gates. The gain would be small: stages 4 and 5 have two builder tasks each. It also
keeps the stages not yet built open to a client named later (OQ-3).

## 1. Stage 1: aggregates complete. Releases everything REST allows on one document, bytes aside

- [x] 1.1 **Re-ground and measure (lead)** · A-1 · A-2 · RISK-5 · RISK-11
  - Steps: 1. Remove the hold on the owner's word (D-17). 2. Index, and run `impact` on the symbols
    of the table above. 3. Read design.md's Context rows again. 4. Confirm that
    `written` and `Mutated.cut` of `E/graphql_answers.py` still answer an applied mutation whose
    field is `null` as A-1 says (`U/test_graphql_applied.py`). 5. Measure the bytes of the
    introspection answer on the fixture model.
  - Done when: each row holds or its drift is with the planner; `evidence/figures.md` has the
    figure and the state of A-1 and A-2.
- [x] 1.2 **Split the parity world (tester)** · D-16 · DEC-10 · RISK-3
  - Files: `tests/parity_world.py`, and new `tests/parity_data.py`, `tests/parity_acts.py`,
    `tests/parity_runner.py`; the two runners. A test task: the file limit is for production files.
  - Steps: 1. Record the collected ids of both runners (`--collect-only -q`). 2. Move the data, the
    acts and the runner as D-16 cuts them. 3. Give `parity_world` `STEP_MODULES` and one function
    that hands a runner the steps and `acts`; both runners call it. 4. Give `parity_of` the
    library to run on, the fixture by default. 5. Compare the collected ids.
  - Reuses: `tests/parity_writes.py` and `tests/parity_follow.py` as the form of a part module.
  - Keep: every step text, every assertion, both lanes; `make check-integrity` passes.
  - Done when: the collected ids are the same, `uv run pytest tests/feature/test_graphql_parity.py`
    passes, and each of the four modules is under 400 lines.
- [x] 1.3 **Give the request scope its own module** · D-1 · small 0
  - Files: `E/graphql_scope.py` (new), `E/graphql_calls.py`, `E/graphql_messages.py`.
  - Steps: 1. Move `_RequestScope` and `_Found` as `RequestScope`, unchanged. 2. Point the two
    importers and the tests at it. No new test: nothing changes.
  - Reuses: the class as it is.
  - Keep: every method's body; `U/test_graphql_calls.py` green with only its imports changed.
  - Done when: `E/graphql_calls.py` holds `_resolve`, `Operation` and `execute` only, and the
    GraphQL unit files pass.
- [x] 1.4 **Write a class through the served class a read names** · D-2 · DEC-10 · small 15
  - Files: `E/graphql_mutations.py` (`_written_classes`).
  - Steps: unit test in `U/test_graphql_mutations.py`, on a patched model with a class below two
    unrelated served classes: its `create` and its `update` go through the same served class, the
    one `Documents.served_class` names (the most specific; of two unrelated ones the first by
    schema name). Seen red on the create. Then the fix.
  - Reuses: `Documents.served_class`.
  - Done when: it passes and the mutation names of the fixture model are unchanged.
- [x] 1.5 **Leave out a part with nothing to send** · D-2 · DEC-10 · small 15
  - Files: `E/graphql_inputs.py`.
  - Steps: unit test in `U/test_graphql_inputs.py`, on a patched model whose part class has only
    service-written slots: `validate_schema` finds nothing, and the owner's `Input` and `Patch`
    lack the slot. Seen red as graphql-core's error on an empty input type. Then the guard.
  - Reuses: `_client_slots`, `has_fields`.
  - Done when: it passes.
- [x] 1.6 **Answer a stored move as applied** · D-2 · DEC-10 · A-1 · small 40 · after 1.3
  - Files: `E/surface_writes.py` (`move_aggregate`, `AppliedUnread`), `E/graphql_scope.py`
    (`write`), `E/mcp_calls.py` (`is_toolkit_error`, `tool_error`).
  - Steps: unit tests in `U/test_graphql_applied.py` and `U/test_mcp_writes.py`: a session
    whose read after the move fails; over GraphQL the field is the object with its `id`, the
    version `transition` returned and the `__typename` of the served class, its error says
    applied and `extensions.applied` carries that id and version; over MCP the
    tool error carries the problem of the read's error, its detail opens with "the move is
    stored" and its member `applied` holds the id and that version; a REST read shows the new
    state. Seen red as a refusal. Then `move_aggregate` keeps the returned version and raises
    `AppliedUnread(iri, version, cls)` from the read's error; `scope.write` catches it, records
    the id, the version and the class under the field's key in `applied`, and raises as it does
    when a render fails; `is_toolkit_error` admits it and `tool_error`
    answers it from its cause.
  - Reuses: A-1's code unchanged: `written` and `Mutated.cut` (`E/graphql_answers.py:46,74`);
    the fixtures of `U/test_graphql_applied.py`;
    `problem_of`, as `tool_error` calls it.
  - Keep: every other test of `U/test_mcp_writes.py` untouched and green; `E/mcp_writes.py`
    untouched, its own read after the move included (RISK-15).
  - Done when: those pass, and `E/graphql_answers.py` is unchanged: the applied answer goes
    through A-1's code, not a second form.
- [x] 1.7 **Move a class the service writes** · D-3 · DEC-9 · small 25 · after 1.4
  - Files: `E/graphql_mutations.py`.
  - Steps: unit tests in `U/test_graphql_mutation_fields.py` (the scenario at line 40, changed)
    and `U/test_graphql_mutations.py`, on the fixture patched so that `Book` is written by the
    service: the schema has `moveBook` and no `createBook`, `updateBook`,
    `deleteBook`; `moveBook` moves it and REST reads the new state; a file class has no move. Then
    the flag in `_written_classes` and the branch in `mutation_type`.
  - Reuses: `move_aggregate`, unchanged; `is_service_written`.
  - Keep: the mutations of every class a client writes.
  - Done when: those pass.
- [x] 1.8 **Delete a collection with its members** · D-4 · INV-3 · small 35
  - Files: `E/surface_writes.py` (`delete_aggregate`), `E/graphql_mutations.py`.
  - Steps: unit tests in `U/test_graphql_mutations.py`: `deleteShelf(cascade: true)` removes the
    shelf and its books; without the right to delete one book nothing is removed and the problem
    is REST's; `deleteBook` has no `cascade` argument; without `cascade` a shelf is deleted as
    today. Then the parameter and the argument.
  - Reuses: `Collaboration.delete_cascade`; the collection predicate of `DocumentApi.remove`;
    `U/cascade_shelves.py` for the data.
  - Keep: MCP's delete (`U/test_mcp_deletes.py` untouched and green).
  - Done when: those pass.
- [x] 1.9 **Answer what the caller may do** · D-5 · INV-5 · RISK-13 · small 50 · after 1.3
  - Files: `E/graphql_types.py`, `E/graphql_scope.py` (`held`, `write`), `E/graphql_names.py`
    (`_AGGREGATE_FIELDS`).
  - Steps: unit tests in `U/test_graphql_calls.py`: a book answers the `allowed_actions` and
    `held_roles` of REST's two headers, for a reader and for an assignee; two aggregates that
    select them count 4 in the budget, and 2 when they select neither; with a budget of 5, three
    books with `allowed_actions` answer two and the third's field carries the budget's refusal;
    `held` is called once per aggregate; in one request, a move and then a second mutation on the same book that selects
    `allowed_actions`: the second answers the rights after the move; a model slot named
    `held_roles`, and one named `content_url`, stops the start-up with the advice. Then the three
    reserved names, the two fields on `RpAggregate` and on every aggregate object, `held`, and
    `write` forgetting it. Record the count of store reads of a page of 50 in
    `evidence/figures.md` (RISK-7).
  - Reuses: `CallerGuard.held` (`rdf_persistence/access/services/guard.py:105`); the name check a
    slot named `version` meets (`slot_fields`).
  - Done when: those pass, and the changelog entry of the stage carries the upgrade note for the
    three short names, as the owner chose (OQ-4): which slot names stop the start-up with GraphQL
    on, and that `rp_graphql_name` renames the field.
- [x] 1.10 **Hand the schema what the consumer declined** · D-1 · small 15
  - Files: `E/graphql_schema.py` (`build_schema`), `E/graphql_types.py` (`Types.declined`).
  - Steps: unit tests in `U/test_graphql_schema.py`: `build_schema(kit, declined=…)` leaves the
    pair on the `Types` it builds, where `mutation_type(kit, types)` reads it, and with none
    given the pair is two empty sets and the schema of the fixture model is what it is today (the
    printed schema, compared). Then the keyword and the attribute. No field reads the pair yet:
    1.12, 2.7, 2.13 and stage 3 do, through `types.declined`.
  - Reuses: `Types`, which every builder of a field already receives.
  - Keep: `E/kit.py` untouched; the signature of `mutation_type`.
  - Done when: those pass.
- [x] 1.11 **Hand the pair over from the router and from the dump** · D-1 · small 30 · after 1.10
  - Files: `E/graphql_routes.py` (`add_graphql_route`), `E/route_assembly.py` (the one line that
    calls it, and its docstring's line 3), `E/graphql_dump.py`.
  - Steps: unit tests in `U/test_graphql_schema.py`: a router built with `comments` declined
    builds its schema with that pair (seen through a patched `build_schema`); and in
    `U/test_graphql_dump.py`: `rp-graphql-schema` with `--declined-route comments` hands
    `build_schema` that family; with `--declined-file-class Scan` that class; a name that is no
    family, or no served file class, ends with the message `build_router` gives, on one line,
    and status 1; with neither option the output is today's. Then the keyword on
    `add_graphql_route`, the pair in `build_router`'s call, and the two options. The docstring of
    `E/route_assembly.py` says only `service.py` and `service_startup.py` import it: the dump
    now does too, so that line names it, changed in place.
  - Reuses: the sets `build_router` has checked (`E/route_assembly.py:189`,
    `E/service.py:232`); `checked_families` (`E/route_assembly.py:65`), `checked_file_classes`
    (`E/route_checks.py:54`); `target_parser` and `_fail` of the dump.
  - Keep: `E/route_assembly.py` at 304 lines; `build_router`'s parameters; no import cycle
    (`make lint` runs the import contracts).
  - Done when: those pass.
- [x] 1.12 **Change and delete a file's document** · D-6 · INV-4 · RISK-12 · small 70 · after 1.7, 1.10
  - Files: `E/surface_files.py` (new), `E/graphql_mutations.py`.
  - Steps: unit tests in `U/test_graphql_files.py` (new): `updateScan` changes the title and keeps
    the bytes and the six values the service set; `set` with a `null` removes a slot; the patch
    type has none of the six service slots; an old version is REST's conflict; a scan with a slot
    hidden from the caller, changed by that caller over REST's `PUT` in one tenant and over
    `updateScan` in another, leaves the same graph (RISK-12); `deleteScan` removes the document
    and the bytes, and a scan in use is refused naming the referrers the caller may read, as
    REST; there is no `createScan`; with `allow_writes` off no `updateScan`, with `allow_deletes`
    off no `deleteScan`; a declined file class, and the family `files` declined, has none. Then
    the two calls and the two fields.
  - Reuses: `kit.change_document`, `kit.remove_with_files` (`E/kit_files.py:119,172`) with the
    `guard` and `readable` of `FileApi.remove` (`E/file_routes.py:187-211`); `SERVICE_SLOTS`
    (`rdf_persistence/api/services/multipart_upload.py:19`); `documents.render` as JSON;
    `_served_class`.
  - Done when: those pass.
- [x] 1.13 **Give the address of a file's content** · D-6 · INV-6 · small 30 · after 1.9, 1.12
  - Files: `E/graphql_types.py`, `E/graphql_scope.py`, `E/graphql_messages.py` (the tenant
    handed to a message's scope).
  - Steps: unit tests in `U/test_graphql_files.py`: `content_url` of a scan is the address REST
    serves its content at, in a service mounted under a prefix and in one under none; fetched
    without a token it answers 401, and 403 or 404 for a caller without the right, as REST; a
    message of the subscription answers the same address; a class that is no file, and a declined
    file class, has no such field. Then the field.
  - Reuses: `kit.context_url` without `CONTEXT_FILE`, which is the base and the prefix joined
    (`E/kit_parts.py:90-93`); the path REST's file routes are mounted at (`add_file_routes`);
    `RequestScope`'s `tenant` argument, which a request already passes.
  - Done when: those pass.
- [x] 1.14 **Attack stage 1; parity rows (tester)** · D-16 · INV-3 · INV-5 · after 1.4 to 1.13
  - Files: `tests/feature/graphql_parity.feature`, `tests/parity_aggregates.py` (new),
    `tests/parity_world.py` (`STEP_MODULES`).
  - Steps: rows, each over both surfaces: a move of a service-written class, on a patched library
    handed to `parity_of` in both lanes (row 9); a delete with members, and its refusal for a
    member the caller may not delete (8); the two fields beside the headers for four callers
    (X8); a file's document changed and deleted, with the conflict (24, 25); the content address
    (22). Attacks: `allowed_actions` of an aggregate of another tenant, and of one the caller may
    not read; `cascade` by a caller who may delete the collection only; a file's `set` that names
    `sha256`.
  - Reuses: `Parity.both`, `tests/parity_writes.py`.
  - Done when: every row passes in memory; the lead runs them on the container at the close; a
    counterexample is a fix task.
- [x] 1.15 **Pages of stage 1** · D-1 · D-3 to D-6 · small 0
  - Files: `D/howto/graphql.adoc`, `D/architecture/api.adoc`, `D/howto/graphql-client.adoc`.
  - Steps: the page says what a file class, a collection and a service-written class get, the two
    fields and their cost, that a declined family has no field, and that bytes stay on REST. The
    client page (line 54, the command) says that a consumer that declines passes
    `--declined-route` and `--declined-file-class` to print the schema it serves.
  - Reuses: the pages as they are; `U/test_graphql_page.py:76,136`, which runs every query of
    the how-to page.
  - Done when: every query on the page runs in `U/test_graphql_page.py`; `make check-docs` passes.
- [x] 1.16 **Close stage 1 (lead)** · D-16 · RISK-5
  - Steps: the stage close above; the changelog entry carries the upgrade note of D-5.
  - Done when: every line of the stage close is done, 11 capabilities have a row in both lanes,
    and X8, and the PR is merged.

## 2. Stage 2: reads around an aggregate. Releases the context of a document

- [x] 2.1 **Re-ground (lead)** · D-7 to D-12 · RISK-11
  - Steps: index and `impact` on `read_many_in`, `activity_value`, `ThreadApi` and the handlers of
    `E/reach_api.py`, `E/history_routes.py`, `E/workflow_routes.py`, `E/assignee_routes.py`; read
    the Context rows of stage 2; confirm that no comment class is a served class.
  - Done when: each row holds, or its drift is with the planner. A served comment class goes to
    the owner before 2.13 starts.
- [x] 2.2 **Render a stored aggregate in one place** · D-7 · DEC-10 · small 10
  - Files: `E/surface_reads.py`, `E/graphql_scope.py`, `E/mcp_writes.py`.
  - Steps: unit test in `U/test_surface_reads.py`: the new function answers the document, the
    version and the name of the class its caller hands it, for a sub-class without a path. Then
    the three callers use it: GraphQL hands the stored class, MCP the served one, as today.
  - Reuses: `documents.rendered_class`, `documents.render`.
  - Keep: MCP's answers (`U/test_mcp_writes.py` untouched and green).
  - Done when: it passes and the three copies are gone.
- [x] 2.3 **Type what REST answers from its models** · D-10 · RISK-9 · small 80
  - Files: `E/graphql_rest_types.py` (new).
  - Steps: unit tests in `U/test_graphql_rest_types.py` (new), on the built types only: one case
    per row of D-10's table; `RpReferrerPage` has every key of `ReferrerPage`, and so for each
    model of D-8 and D-13; a required key is non-null; a consumer class named `RpComment` stops the
    start-up; a comment of the fixture's extension class answers its own slot under `fields`, and
    a plain comment answers `fields: null`. Then `RpJson`, `object_of`, `input_of`.
  - Reuses: the name table (`Names.claim`); new, because no type is built from a model today.
  - Done when: those pass; no field uses the types yet.
- [x] 2.4 **Count a toolkit read in the scope** · D-1 · INV-7 · RISK-14 · small 30
  - Files: `E/graphql_scope.py` (`run`, `aggregate_at`).
  - Steps: unit tests in `U/test_graphql_scope.py` (new), on the scope alone with a fake call:
    `run` answers the call's value and counts 1; past the budget it raises the budget's refusal
    and does not call; two runs go one after the other; `aggregate_at` answers a served aggregate
    and counts it, for a class name and for a class IRI; it answers `None` with nothing read for a
    class not served and for a name the model does not have (no exception from
    `class_ancestors`). Then the two methods.
  - Reuses: `RequestScope._aggregate`, `changed`.
  - Done when: those pass.
- [x] 2.5 **Dispatch a toolkit root field by the one resolver** · D-8 · small 40 · after 2.4
  - Files: `E/graphql_around.py` (new), `E/graphql_schema.py`, `E/graphql_calls.py` (`_resolve`).
  - Steps: unit tests in `U/test_graphql_around.py` (new), with one field over a fake shared call
    in the field table: it answers the call's page and counts 1; past the budget its field
    carries the refusal; a served class whose root field is named as a toolkit field stops the
    start-up, naming both; a query with a `contains` text, inline and as a variable, beside the
    field and below it, is counted by `limits.max_contains` and the fake call is not called by
    the counting run. Then the extension `AROUND`, the field table handed to `build_schema`, and
    the three lines of `_resolve`.
  - Reuses: `WRITE` as the form of the extension (`E/graphql_calls.py:235`).
  - Done when: those pass; `Query` has no new field on the fixture model yet; `E/graphql_calls.py`
    is under its ceiling.
- [x] 2.6 **Read the moves made** · D-8 · D-9 · small 45 · after 2.3, 2.5
  - Files: `E/surface_around.py` (new), `E/workflow_routes.py`, `E/graphql_around.py`.
  - Steps: unit tests in `U/test_graphql_around.py`: `rpTransitions` of a moved book answers REST's
    page, key by key, for two pages; a book the caller may not read is REST's problem; the `id`
    of an aggregate of a class under no workflow, and of a comment, is REST's not-found; a model
    with no workflow has no such field; REST's route loads the caller's access once, as before.
    Then `stored_for` (the two lines of `_require_stored`, with `mounted`), the page moves from
    the handler to `surface_around.transitions_of`, and the handler calls it and no longer calls
    `_require_stored`, which stays in `E/document_api.py`, untouched.
  - Reuses: `Collaboration.transitions`, `page_request`, `TransitionPage`; `_require_stored`
    (`E/document_api.py:187-195`), `documents.serves`.
  - Done when: those pass.
- [x] 2.7 **Read the assignments made** · D-8 · D-9 · small 25 · after 2.6
  - Files: `E/surface_around.py`, `E/assignee_routes.py`, `E/graphql_around.py`.
  - Steps: as 2.6 for `rpAssignments`, on a book assigned twice; with the family `assignees`
    declined there is no such field.
  - Reuses: `Collaboration.assignments`, `AssignmentPage`, `stored_for`.
  - Done when: those pass.
- [x] 2.8 **Give `RpActivity` what history needs** · D-12 · small 25
  - Files: `E/graphql_subscription.py`.
  - Steps: unit tests in `U/test_graphql_subscription.py`: an activity answers `started_at` and
    `service_agent`; a replaced entity's change answers `at` and `ended_version`; a removal's
    change answers `ended_version` and no `version`; a message of the subscription is as before
    for a client that selects none of the four. Then the four fields in the type and in
    `activity_value`.
  - Reuses: `activity_value`.
  - Done when: those pass.
- [x] 2.9 **Read the history** · D-8 · D-12 · small 35 · after 2.6, 2.8
  - Files: `E/surface_around.py`, `E/history_routes.py`, `E/graphql_around.py`.
  - Steps: unit tests in `U/test_graphql_around.py`: `rpHistory` of a book created, replaced and
    moved answers REST's activities in REST's order, with `next_offset` and no total; each carries
    what REST's item carries (id, kind, who, both times, the agent, each entity with its versions);
    with `max_depth` 5, `changed.aggregate` is the book and counts, and with the default 4 that
    query is refused as too deep; the `id` of a comment is REST's not-found. Then `history_of`,
    which returns the service's `History`; REST's handler dumps it into `HistoryPage` as today,
    and the field hands its items to `activity_value`.
  - Reuses: `Collaboration.history`, `HistoryPage`, `activity_value`, `stored_for`.
  - Done when: those pass.
- [x] 2.10 **Read what refers to an aggregate** · D-8 · D-11 · INV-2 · small 35 · after 2.6
  - Files: `E/surface_around.py`, `E/reach_api.py`, `E/graphql_around.py`.
  - Steps: unit tests in `U/test_graphql_around.py`: design.md's example 1; `with_label: true`
    answers REST's `referrer_label` and without it there is none, as with and without
    `with=label`; the field takes no class and no slot; a referrer the caller may not read is in
    `hidden_count` and not listed; `aggregate` of a referrer of a class not served is `null`; the
    cost is 1 and 1 per aggregate read. Then `referrers_of` and the field.
  - Reuses: `Collaboration.referrer_page`, `ReferrerPage`, `stored_for`.
  - Done when: those pass.
- [x] 2.11 **Read the collections that hold an aggregate** · D-8 · D-11 · small 25 · after 2.10
  - Files: `E/surface_around.py`, `E/reach_api.py`, `E/graphql_around.py`.
  - Steps: as 2.10 for `rpCollections`: a book on a shelf by name and on one by rule (`by_rule`).
  - Reuses: `Collaboration.collections_of`, `CollectionRef`.
  - Done when: those pass.
- [x] 2.12 **Read the members of a collection, of any class** · D-8 · D-9 · D-11 · INV-2 · INV-7 · small 45 · after 2.10
  - Files: `E/surface_around.py`, `E/reach_api.py`, `E/graphql_around.py`.
  - Steps: unit tests in `U/test_graphql_around.py`: `rpMembers` of a shelf with books and a
    magazine answers REST's members in REST's order, typed by `... on Book`; `deep` adds the nested
    shelves' members; `total` and `hidden_count` are REST's; a protected slot of a member is
    hidden; with `max_aggregates` 3 a page of four members answers two and the rest carry the
    budget's refusal (1 for the list, 1 for each member); no document is rendered before the
    budget is asked (the session's reads are counted); `rpMembers` of a book is REST's not-found.
    Then `members_of`, which returns the heads, the total and the hidden count; REST's handler
    renders them as today, and the field reads each through `aggregate_at`.
  - Reuses: `Collaboration.members`; the rendering of `E/reach_api.py:75-100`, which stays in the
    handler; `U/collection_members_library.py` for the data.
  - Done when: those pass.
- [x] 2.13 **Read the comments** · D-8 · D-9 · D-10 · INV-1 · small 35 · after 2.6
  - Files: `E/surface_collaboration.py` (new, D-63), `E/thread_routes.py`, `E/graphql_around.py`.
  - Steps: unit tests in `U/test_graphql_around.py`: `rpComments` of a book answers REST's thread
    page, key by key, with `authors`, `audience_roles` and `caller_roles`; a comment of the
    extension class answers its slot under `fields`, with the value REST's JSON holds; a comment
    for reviewers is absent for an author and `total` counts what the caller sees; a model
    without the discussion, and a service with `comments` declined, has no such field; the `id`
    of a class with no thread is REST's not-found. Then `thread_of` calls what `ThreadApi.thread`
    calls, with the class check `Gate.target` makes, and the field.
  - Reuses: `ThreadApi.thread`, `ThreadPage`, `served_class_of` (`E/thread_routes.py:234-268`).
  - Done when: those pass.
- [x] 2.17 **Offer a move only where REST offers it** · D-55 · small 5
  - Files: `E/graphql_mutations.py`, `U/test_graphql_mutation_fields.py`.
  - Steps: unit test, on a patched model: a class with a workflow of its own, under a served class
    with none, has no move over GraphQL, as REST mounts none; a sub-class of a served class with a
    workflow keeps the move it has today. Then the mutation asks the served class for its workflow,
    as `E/workflow_routes.py` does.
  - Done when: those pass, and the printed schema of the fixture model is unchanged.
- [x] 2.14 **Attack stage 2; parity rows (tester)** · INV-1 · INV-2 · INV-7 · D-16 · after 2.6 to 2.13, 2.17
  - Files: `tests/feature/graphql_parity.feature`, `tests/parity_around.py` (new),
    `tests/parity_world.py` (`STEP_MODULES`).
  - Steps: rows for 10 to 15 and 19, each for a reader and for a caller refused; the missing row for
    `in` on a double slot (#1285, D-57). Attacks: every
    `aggregate` field and `changed.aggregate` asked for a comment hidden from the caller, for a
    prohibited aggregate and for a protected slot; each `rp…` field asked with the IRI of a
    comment, and with the IRI of an aggregate of a class its REST route is not mounted for; an id
    of another tenant in each `rp…` field; ten root fields with typed items, and ten `rpMembers`
    of 200, against `max_aggregates` 20, asserted as a count of the session's reads; `limit` 201;
    a reviewer whose role is taken away between two requests gets the reviewers' comment in the
    first `rpComments` and not in the second, as over REST.
  - Reuses: `Parity.both`; the callers of `tests/parity_data.py`.
  - Done when: every row passes in memory; the lead runs them on the container at the close; a
    counterexample is a fix task.
- [x] 2.15 **Pages of stage 2** · D-8 · D-11 · D-12 · small 0
  - Files: `D/howto/graphql.adoc`, `D/howto/graphql-client.adoc`, `D/architecture/api.adoc`.
  - Steps: the points of the cold read in #1324, first the sample `send` of the client page, which
    drops `data` and `extensions` so that a stored create may be sent twice, and the printing
    without the declined options (D-57); the two cold reads of `howto/graphql.adoc` in #1285, stage 1
    findings 4 to 11 and stage 2 the status of a move or delete sent again (D-60); the seven fields, what an `aggregate` field and a page of members cost, the four new
    fields of an activity, and that the aggregate of a change in a history needs `max_depth` 5;
    the sentence that sends a client to REST for history and for reading comments goes.
  - Reuses: the pages as they are; `U/test_graphql_page.py:76,136`, which runs every query of
    the how-to page.
  - Done when: every query on the page runs in `U/test_graphql_page.py`; `make check-docs` passes.
- [x] 2.16 **Close stage 2 (lead)** · D-16 · RISK-5
  - Steps: the stage close above.
  - Done when: every line of the stage close is done, 18 capabilities have a row in both lanes,
    and the PR is merged.

## 3. Stage 3: collaboration writes. Releases discussing and handing over work

- [x] 3.1 **Re-ground (lead)** · D-9 · D-13 · A-1 · RISK-11
  - Steps: index and `impact` on `ThreadApi.comment`, `kit.assignable` and the handlers of
    `E/assignee_routes.py`; read the Context rows of stage 3; confirm A-1 holds on `develop`.
  - Done when: each row holds, or its drift is with the planner.
- [x] 3.2 **State a comment's need in the shared call** · D-9 · D-13 · DEC-6 · small 40
  - Files: `E/surface_collaboration.py` (new), `E/thread_routes.py`.
  - Steps: unit tests in `U/test_surface_collaboration.py` (new): `comment_on` by a caller without
    `annotate` is refused before the service is called; with it, it stores the comment and answers
    it; an audience that leaves the author out answers the comment as REST does; a target of a
    class with no thread is REST's not-found; REST's route loads the caller's access once, as
    before. Then the body of `ThreadApi.comment` moves, with `gate.check(…, ANNOTATE)` in front
    when no access is handed in, and the handler calls it.
  - Reuses: `Collaboration.comment`, `Collaboration.thread`; the pattern of `move_aggregate`.
  - Done when: those pass.
- [x] 3.3 **Comment and reply over GraphQL** · D-13 · D-10 · INV-4 · RISK-14 · small 55 · after 3.2
  - Files: `E/graphql_collaboration.py` (new), `E/graphql_mutations.py`, `E/graphql_scope.py` (`write`).
  - Steps: unit tests in `U/test_graphql_collaboration.py` (new): design.md's example 2; a reply
    names `replies_to`; a comment sent with `fields: {severity: …}` stores the extension's slot
    and answers it under `fields`, as REST's body and answer do; an applied comment records its
    id; with `allow_writes` off, in a model without the discussion, and with `comments` declined,
    the schema has no `rpComment`; the printed schema of a deployment with both switches off has
    no `Mutation`. Then the field, and the third answer of a `Write`.
  - Reuses: `comment_on`; `input_of(CommentRequest)`, `object_of(Comment)`.
  - Keep: `E/graphql_collaboration.py` imports nothing from `E/graphql_mutations.py`; the mutation
    module takes its fields from it (no import cycle).
  - Done when: those pass.
- [x] 3.4 **Assign over GraphQL** · D-13 · INV-3 · small 40 · after 3.3
  - Files: `E/surface_collaboration.py`, `E/graphql_collaboration.py`.
  - Steps: unit tests in `U/test_graphql_collaboration.py`: `rpAssign` sets the assignees and
    answers the book with its new version; an old version is REST's conflict and stores nothing; a
    caller the workflow does not let assign gets REST's problem; an assignment stored whose read
    after it fails answers applied, with the id and the version `assign` returned; with
    `allow_writes` off, and with `assignees` declined, there is no such field. Then `assign_to`
    and the field.
  - Reuses: `Collaboration.assign`; `AppliedUnread` of the fixed `move_aggregate` (1.6);
    `stored_for`.
  - Done when: those pass.
- [x] 3.5 **Take and drop over GraphQL** · D-13 · INV-3 · small 30 · after 3.4
  - Files: `E/surface_collaboration.py`, `E/graphql_collaboration.py`.
  - Steps: unit tests in `U/test_graphql_collaboration.py`: `rpTake` adds the caller and `rpDrop`
    removes it, each with the assignment record REST leaves; neither takes a version; an aggregate
    of a class whose workflow is not assignable is REST's not-found, and nothing is stored; a take
    stored whose read after it fails answers applied, with the version `take` returned; with
    `allow_writes` off, and with `assignees` declined, the schema has neither field. Then `take`,
    `drop` and the fields.
  - Reuses: `Collaboration.take`, `Collaboration.drop`; `AppliedUnread` (1.6); `stored_for`.
  - Done when: those pass.
- [x] 3.10 **Say who asks, and whether the names were read** · D-56 · #1273 · #1274 · small 40 · after 3.2
  - Files: `E/assignable_routes.py`, `E/thread_routes.py`, the two page models, the service's
    `named_principals` (`rdf_persistence/access/services/identity.py`), and the spec delta of the
    REST pages (`rp-service-api`).
  - Steps: unit tests of the REST pages: `caller` is the principal of who asks, on every page, and
    for a caller who is not in `principals`; `names_read` is `false` when the identity adapter
    raises `IdentityUnavailable` and when none is wired, and the answer is 200; it is `true` when
    the adapter does not name one of the principals, and when no id on the page needs a name. Then
    the fields. The lead runs `make generate`; no field is changed or removed.
  - Done when: those pass, on `rp-assignable` and on a thread, and `rpComments` answers `names_read`.
- [x] 3.11 **Count the roles an assignee holds when comments are shown** · D-77 · INV-1 · small 5
  - Files: `rdf_persistence/discussion/services/discussion.py`, and the spec delta of the
    capability that states who sees a comment.
  - Steps: unit tests of the service: a caller who holds a role only as an assignee sees a comment
    addressed to that role, on the aggregate assigned to them and on no other; a caller without the
    role still does not; the referrers and their hidden count follow the same rule; no read of the
    assignees when no grant names a relation role. Then `Discussion.thread` asks the roles with the
    relations the caller holds, as `Collaboration.roles_held` does.
  - Reuses: `Discussion._relations`, `Collaboration.roles_held`.
  - Done when: those pass, and the tests of threads and referrers are untouched and green.
- [x] 3.6 **List who can be assigned** · D-8 · D-9 · small 30 · after 3.3, 3.10
  - Files: `E/surface_around.py`, `E/assignable_routes.py`, `E/graphql_around.py`.
  - Steps: unit tests in `U/test_graphql_around.py`: `rpAssignable` answers REST's page, key by
    key; a caller without `read` on the tenant gets REST's problem, from the shared call and not
    from the route; with `assignees` declined there is no such field. Then `assignable_in` states
    `READ_TENANT`, and the handler calls it.
  - Reuses: `kit.assignable`, `AssignablePage`.
  - Done when: those pass.
- [x] 3.7 **Attack stage 3; parity rows (tester)** · INV-1 · INV-3 · INV-4 · D-16 · after 3.3 to 3.6
  - Files: `tests/feature/graphql_parity.feature`, `tests/parity_collaboration.py` (new),
    `tests/parity_world.py` (`STEP_MODULES`).
  - Steps: rows for 16, 17, 18 and 20, compared by stored graph and kinds of activity, each with
    its refusal. Attacks: a comment with an audience written over GraphQL and read by a caller
    outside it through every field of stage 2; `rpAssign` to a principal of another tenant;
    `rpComment` on an aggregate of another tenant; `rpAssignable` by the caller of one book; the
    comment a move leaves, for an audience, asked by a caller outside it.
  - Reuses: `Parity.both`, `tests/parity_writes.py`.
  - Done when: every row passes in memory; the lead runs them on the container at the close; a
    counterexample is a fix task.
- [x] 3.8 **Pages of stage 3** · D-13 · small 0
  - Files: `D/howto/graphql.adoc`, `D/architecture/api.adoc`.
  - Steps: the four mutations, the switch they come with, the form of an applied answer.
  - Reuses: the pages as they are; `U/test_graphql_page.py:76,136`, which runs every query of
    the how-to page.
  - Done when: every query on the page runs in `U/test_graphql_page.py`; `make check-docs` passes.
- [x] 3.9 **Close stage 3 (lead)** · D-16 · RISK-5
  - Steps: the stage close above.
  - Done when: every line of the stage close is done, 22 capabilities have a row in both lanes,
    and the PR is merged.

## 4. Stage 4: lookup and search. Releases a search box across classes

- [x] 4.1 **Re-ground (lead)** · D-14 · A-2 · RISK-11
  - Steps: index and `impact` on `kit.lookup`, `kit.search` and their two routes; list each bound
    REST sets on them and where it is checked (the route's parameters, or the service).
  - Done when: the list is in `evidence/decisions-log.md`, or a drift is with the planner.
- [x] 4.2 **Look up by label** · D-8 · D-11 · D-14 · small 40
  - Files: `E/graphql_search.py` (new, with its own rows), `E/graphql_schema.py` (joins them),
    `E/graphql_around.py` (`added_fields`, a line for `LookupItem`), `U/test_graphql_schema.py`
    (line 77, which counts the toolkit's own fields; D-98).
  - Steps: unit tests in `U/test_graphql_search.py` (new): `rpLookup` answers REST's hits in REST's
    order with REST's `label`; `aggregate { ... on Book { title } }` answers the book and counts;
    a hit not selected as `aggregate` costs nothing more; each bound of 4.1's list refuses with
    REST's problem. Then the field. No REST route is edited: the kit call refuses each bound; a
    bound 4.1 finds in a route's parameters only goes back to the planner.
  - Reuses: `kit.lookup` (`E/kit_lookup.py:40`), `LookupPage`, `scope.aggregate_at`.
  - Done when: those pass.
- [x] 4.3 **Search the text** · D-8 · D-11 · D-14 · small 35 · after 4.2
  - Files: `E/graphql_search.py`.
  - Steps: as 4.2 for `rpSearch`, with `lang`, `offset` and `next_offset`.
  - Reuses: `kit.search`, `SearchPage`.
  - Done when: those pass.
- [x] 4.4 **Attack stage 4; parity rows (tester)** · INV-2 · INV-7 · D-16 · after 4.2, 4.3
  - Files: `tests/feature/graphql_parity.feature`, `tests/parity_search.py` (new),
    `tests/parity_world.py` (`STEP_MODULES`).
  - Steps: rows for 38 and 39, for a reader, a reader without the right to a slot and the editor
    with a Prohibition. Attacks: a text that tries an injection; a hit's `aggregate` for a
    prohibited book; ten `rpSearch` fields of different hits with `aggregate`, against
    `max_aggregates`, asserted as a count (an aggregate read twice counts once, D-98); a `types`
    entry that is no class.
  - Reuses: `_by_rest`, `_by_graphql` and `Asked` of `tests/parity_around.py`, as a pattern (D-98).
  - Done when: every row passes in memory; the lead runs them on the container at the close; a
    counterexample is a fix task.
- [x] 4.5 **Pages of stage 4** · D-14 · small 0
  - Files: `D/howto/graphql.adoc`, `D/architecture/api.adoc`.
  - Steps: the two fields, what a typed hit costs, and that the bounds are REST's.
  - Reuses: the pages as they are; `U/test_graphql_page.py:76,136`, which runs every query of
    the how-to page.
  - Done when: every query on the page runs in `U/test_graphql_page.py`; `make check-docs` passes.
- [x] 4.7 **Take away the four fields that are always null** · D-91 · small 5 · not with 4.2
  - Files: `E/graphql_names.py` (`slot_fields`, line 104), `U/test_graphql_schema.py` (the row at
    line 174 that expects them), the `rp-graphql-surface` delta, `D/howto/graphql.adoc` where it
    names them, `D/reference/upgrade-notes.adoc` and `CHANGELOG.md` ("Changed", as breaking).
  - Steps: a test first that the type of an aggregate has no `created`, `modified`, `creator` or
    `contributor` from the bookkeeping slots, in output and in the list arguments alike, and that a
    model's own slot of such a name stays. Then leave out every slot for which
    `is_bookkeeping(slot)` holds, not `version` only. The upgrade note says that a query which names
    them is refused, that they never had a value, and that `rpHistory` answers who and when.
  - Reuses: `is_bookkeeping`; REST's document, which never has them.
  - Done when: those pass, and `make check-docs`.
- [x] 4.6 **Close stage 4 (lead)** · D-16 · RISK-5 · after 4.7
  - Steps: the stage close above.
  - Done when: every line of the stage close is done, 24 capabilities have a row in both lanes,
    and the PR is merged.

## 5. Stage 5: a JSON-LD context for the field names. Releases an aggregate of an answer as RDF

- [x] 5.1 **Re-ground (lead)** · D-15 · RISK-11
  - Steps: index and `impact` on `add_graphql_route`; read `E/graphql_names.py` and the context
    generator for a served slot whose term differs from its JSON name, and for how REST's context
    defines a term two classes use differently.
  - Done when: D-15's table holds, or its drift is with the planner.
- [ ] 5.2 **Derive the context from the names** · D-15 · DEC-12 · INV-8 · small 70
  - Files: `E/graphql_context.py` (new), with `graphql_context(kit, schema)`; `E/graphql_types.py`,
    whose object types carry their class in `extensions`, and `E/graphql_names.py`, with the name of
    that key beside `JSON_KEY` (D-106). `_AGGREGATE_FIELDS` stays private.
  - Steps: unit tests in `U/test_graphql_context.py` (new), one case per row of D-15's table, on
    the fixture model and on a patched model with an `rp_graphql_name`; on a generated model
    (`generate_measures`, `tests/measures.py`) where two classes have a field of one name and two
    predicates, a hand-made object of each, read with its `__typename`, gives its own predicate; a
    nested object without `__typename`, and a root one, gives no triple of its fields. Then the
    function, which walks the types of the schema, with the fields' terms scoped by type.
  - Reuses: `kit.documents.context`, whose definitions it changes as D-15 says;
    `kit.documents.slot_predicates`; `JSON_KEY` of each field.
  - Done when: those pass.
- [ ] 5.3 **Serve the context** · D-15 · small 20 · after 5.2
  - Files: `E/graphql_routes.py`.
  - Steps: unit tests in `U/test_graphql_route.py`: `GET …/graphql-context.jsonld` answers the
    document without a token, as JSON-LD; with GraphQL off it is not found; the OpenAPI document is
    unchanged. Then the route.
  - Reuses: `build_schema`'s result, in `add_graphql_route`; a plain response with the JSON-LD media
    type. Not the helpers of `/context.jsonld`: importing them from `E/route_assembly.py` is a
    cycle, and they put a route in the OpenAPI document (D-106).
  - Done when: those pass.
- [ ] 5.4 **Prove the promise (tester)** · INV-8 · D-16 · after 5.3
  - Files: `tests/feature/graphql_parity.feature`, `tests/parity_context.py` (new),
    `tests/parity_world.py` (`STEP_MODULES`).
  - Steps: one row: a book read over GraphQL with `id`, `__typename`, a mapped name, a language
    string, a followed author with its `id`, `__typename` and name, and an owned part with its
    `__typename`; read with the context by `pyld`, its triples with the book as subject are all
    in REST's JSON-LD read of the book, those with the author as subject in REST's read of the
    author, and its part's triples match a part of REST's by predicate and value. A second row:
    without `__typename` selected, the object gives no triple of its fields, as the page says.
  - Reuses: `pyld`, `rdflib`.
  - Done when: both rows pass in memory; the lead runs them on the container at the close.
- [ ] 5.5 **Pages, and the acceptance (lead)** · D-15 · small 0
  - Files: `D/howto/graphql.adoc`, `D/reference/http-api.adoc`, `evidence/acceptance.md`.
  - Steps: 1. The page: the address, the promise and what is not promised. 2. Run
    `features/graphql_coverage_manual.feature` by hand and record it.
  - Reuses: the pages as they are; `U/test_graphql_page.py`, which runs the how-to page's queries.
  - Done when: `make check-docs` passes and the owner has the acceptance report.
- [ ] 5.6 **Close stage 5 and the EPIC (lead)** · D-16 · D-15
  - Steps: the stage close above; then the archive, by `spec-stewardship`, which makes the
    planned rows of ADR-021 present (`make records-flip`).
  - Done when: every line of the stage close is done; the parity table shows 22 capabilities
    covered and 3 partly (D-16), X8 and the row of I-14; the change is archived.
