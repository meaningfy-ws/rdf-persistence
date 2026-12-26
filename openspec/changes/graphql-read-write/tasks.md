> Derives from: [`proposal.md`](proposal.md) (EPIC `graphql-read-write`), DEC-1 to DEC-14.

Decisions D-1 to D-20, invariants INV-1 to INV-7, the error matrix and RISK-1 to RISK-8: `design.md`.
Appetite VERY LARGE: four stages, each its own PR from the branch `feature/graphql-read-write`, cut
anew from `develop` (a lane beside it: `feature/graphql-read-write-t3-1`; `check_fit.py` reads only
these two forms). After each stage `develop` can be released; the release itself is cut outside this
EPIC. Starts after `graphql-second-contract`, archived.

**Paths.** `E/` is `rdf_persistence/api/entrypoints/`, `S/` is `rdf_persistence/api/services/`,
`U/` is `tests/unit/api/`, `D/` is `docs/modules/ROOT/pages/`.

**Every builder task:** the failing test first, in the tier named, seen red for the reason the test
names; narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit. New tests carry
`@pytest.mark.spec("rp-graphql-surface", <requirement>, <scenario>)`. Guards, word for word from
`AGENTS.md`: never run by hand `make test-fast`, `make test`, `make test-changed`, `make check-all`,
`make test-seed` or `pytest --testmon`; wait for a long command through its completion notice, never
`tail --pid`, `tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate`
or `uv sync` in a shared worktree; stop a process by PID only, never `pkill -f` or any kill by
pattern. A task that edits a file listed under `inputs` of an `rp-manifest.json` (the generator
package and the library modules in `rdf_persistence_generation/library_interface.py` `READING`)
stops every pytest session until `make generate` runs: its brief says so, and its builder works in
its own worktree and runs `make generate` there. Here that is tasks 1.2 and 2.6, which also run
`make refresh-snapshot` and `make refresh-served-golden`. Commit body
`Refs: graphql-read-write <task> <D-n>`.

**Every new module** gets its row in `tests/unit/layout_table.py`, in the same task; it stays under
300 lines, and no module of `CEILINGS` grows. A GraphQL module imports `graphql` only when the
surface is on (`E/graphql_routes.py`). Nothing under `architecture/` is edited.

**Every stage close (lead):** `make reindex-graph` and `detect_changes` once the slot is granted,
`make check-all`, `make test-containers`, the scenario-map rows, one review pass (design, and
correctness with security), one fix pass, `:page-checked:` dates of the pages touched, `D/howto/graphql.adoc` true for
the release, the stage's entry under "Unreleased" of `CHANGELOG.md`, the PR.

**Tests moved or rewritten.** All stay in the lane they are in.

| Test | Task | What it still proves |
|---|---|---|
| `U/test_graphql_calls.py`, `U/test_graphql_adversarial.py`, `tests/feature/test_graphql_read.py`, `tests/integration/api/test_graphql_fuseki.py`: queries with `filter` | 1.8b | the same page through `where`; the injection case through `contains` |
| `U/test_graphql_calls.py`: the refusal of smuggled names | 1.8b | `cursor`, `held_by`, `deep` now answer as REST; `filter` is an unknown argument |
| `U/test_graphql_names.py`: a dash stops the start-up | 1.3 | a dash is mapped; what stays invalid stops it, with advice |
| `U/test_mcp_writes.py`, `test_mcp_write_attacks.py`, `test_mcp_deletes.py` | 2.1 | unchanged but for the place they patch; every assertion kept |
| markers naming "A read-only GraphQL endpoint serves the schema's aggregates" (7 files) | 2.13 | same tests under the renamed requirement |

## 1. Stage 1: complete reads. Releases typed reads, and removes `filter` (BREAKING)

- [x] 1.1 **Re-ground and measure (lead)** · DEC-5 · DEC-6 · RISK-4
  - Steps: index and `impact` on the symbols of design.md's Context; read its rows for stage 1 again;
    on the largest fixture model (`tests/fixtures/library`) and the store-free test client, measure
    `build_schema`'s time and the bytes of the standard introspection answer, three runs, with the
    load average.
  - Done when: each row holds, or its drift is back with the planner; `evidence/figures.md` has the
    before figures.
- [x] 1.2 **State a GraphQL name in the model** · D-1 · DEC-11 · small 25 · own worktree
  - Files: `rdf_persistence/model/rp_core.yaml` (`RpAnnotation`),
    `rdf_persistence_generation/checks/hard/annotations.py` (`PATTERNED_ANNOTATIONS`),
    `rdf_persistence/schema/services/schema_annotations.py` (`graphql_name(element)`).
  - Steps: test in the generator's annotation tests: `rp_graphql_name: my-name` is refused with the
    pattern `(?!__)[_A-Za-z][_0-9A-Za-z]*`, `myName` passes on a class and on a slot. Then the enum
    value, the pattern, the reader.
  - Reuses: `pattern_of`; `json_name` as the form of the reader.
  - Keep: every generated file but those that list the annotations.
  - Done when: a model with the annotation generates, and one with a bad value does not.
- [x] 1.3 **Serve mapped names** · D-1 · DEC-11 · small 90
  - Files: `E/graphql_names.py` (new), `E/graphql_schema.py`, `E/graphql_calls.py`.
  - Steps: unit tests in `U/test_graphql_names.py`: slot `page-count` is `page_count` and answers its
    value; an annotated name wins; `a-b` beside `a_b` stops the start-up naming both and
    `rp_graphql_name`; a class called `BookPage` beside `Book` does too. Then one name table that
    claims type names and maps field names; the JSON name goes in `extensions["json"]`, and
    `_resolve` reads it.
  - Reuses: `_checked`, `_Types.claim`, moved; new, because three modules will share them.
  - Done when: the four cases pass, and `query_fields` uses the mapped class name.
- [x] 1.4 **Render by the concrete class** · D-3 · INV-1 · small 20
  - Files: `E/surface_reads.py`, `E/graphql_calls.py`.
  - Steps: unit test in `U/test_surface_reads.py` with a `SpecialIssue` (no path of its own):
    `read_many_in` answers its `theme` and class name `SpecialIssue`; `read_in` (MCP) answers as
    before. Then `rendered_class` in `read_many_in`, and in `_kept` for the class it caches.
  - Reuses: `documents.rendered_class` (`E/responses.py:127`).
  - Done when: both cases pass and `U/test_mcp_calls.py` is untouched and green.
- [x] 1.5 **Interfaces for parent classes** · D-2 · small 130 · after 1.3, 1.4
  - Files: `E/graphql_types.py` (new: `_Types` moves here), `E/graphql_schema.py`, `E/graphql_calls.py`.
  - Steps: unit tests in `U/test_graphql_schema.py`: `Magazine` is an object that implements
    `MagazineInterface`, as does `SpecialIssue`; `magazinePage.items` is the interface; `Format`
    (abstract part) is an interface of its two kinds; `Loan.lends` (abstract, not served) is a string;
    a slot that a member retypes incompatibly is not on the interface; `validate_schema` finds nothing
    on the library model. In `U/test_graphql_calls.py`: a mixed page answers `__typename` and
    `... on SpecialIssue { theme }`, a book's formats answer `... on PrintFormat { pages }`, and a
    reference is followed when its class is served as an interface (a book's shelf) and when its class
    has an `rp_graphql_name`.
  - Reuses: `concrete_members`, `held_members`, `family_kinds` (`schema_families.py`), not extended.
  - Keep: a query without fragments answers what it answers today.
  - Done when: those pass and the existing schema tests stay green.
- [x] 1.6 **One page call with REST's whole request** · D-5 · DEC-6 · small 40
  - Files: `E/surface_reads.py`, `E/mcp_calls.py`, `E/graphql_calls.py`.
  - Steps: unit tests in `U/test_surface_reads.py`: `page_in` with `held=True`, `held_by` and
    `deep` gives the REST page, and without `held` the page MCP gives today; with `cursor` the second
    page; it returns `next_cursor`. Then `held` and the cursor go in, `Page` comes out, MCP builds `AggregatePage`; `_page` sends `offset` only when given.
  - Reuses: `held_plan`, `DocumentApi.json_page`.
  - Keep: MCP's answers and refusals (`U/test_mcp_calls.py` untouched).
  - Done when: those pass.
- [x] 1.7 **Input types for conditions and order** · D-4 · DEC-5 · small 130 · after 1.5
  - Files: `E/graphql_where.py` (new), `E/graphql_schema.py`.
  - Steps: unit tests in `U/test_graphql_where.py` (new) on the built types only: a text slot has
    `in`, `contains`, `absent`; an integer slot has no `contains`; a language string has `absent` only; a
    reference has `ID` and a nested `where` with the target's own slots; a slot called `q` or `sort`
    has none; `BookOrder` has two values per name of `sort_keys`, named by D-1.
  - Reuses: `family_listable_slots`, `listable_slots`, `sort_keys`, `holds_text`.
  - Done when: those pass; the types are built but no field uses them yet.
- [x] 1.8 **Page by `where`** · D-4 · D-5 · DEC-5 · DEC-6 · small 90 · after 1.6, 1.7
  - Files: `E/graphql_where.py` (`pairs_of(cls, arguments)`), `E/graphql_schema.py`, `E/graphql_calls.py`.
  - Steps: unit test, table-driven, in `U/test_graphql_where.py`: arguments to pairs, one row per
    row of D-4's table, with `null`, `false`, an empty list, `absent` on a language string and a three-hop path. In
    `U/test_graphql_calls.py`: example 1; a cursor walk of five books, two at a time, with a book
    already read deleted between two pages; `cursor` with `offset` refused with REST's problem. Then the wiring and the page type's `next_cursor`.
  - Reuses: `http_list_request` for every refusal but the empty list and `absent: false`.
  - Keep: `filter` still answers; it goes in 1.8b.
  - Done when: the table and the three cases pass.
- [x] 1.8b **Remove `filter`** · D-4 · DEC-14 · small 0 · after 1.8, before the stage's PR
  - Files: `E/graphql_schema.py`, `E/graphql_calls.py`.
  - Steps: unit test in `U/test_graphql_calls.py`: `filter` is an unknown argument. Then `Filter`,
    `_NOT_IN_FILTER` and the parameter go, and the tests of the "moved" table are rewritten.
  - Done when: that passes, and `filter` is in no GraphQL module or test but this one.
- [x] 1.9 **A page survives a vanished item** · D-6 · INV-3 · small 10
  - Files: `E/graphql_calls.py` (`_kept`).
  - Steps: unit test in `U/test_graphql_calls.py`: a session whose `heads` leaves out one of three
    gives two items and `total` 3. Seen red as a `KeyError`.
  - Reuses: the one `heads` read already there; no second read.
  - Done when: it passes.
- [x] 1.9b **Admit a caller whose right is on one aggregate** · D-20 · INV-1 · small 25 · after 1.6
  - Files: `E/auth.py` (`Gate.entry`, new), `E/surface_reads.py` (`page_in`), `E/graphql_calls.py`
    (`execute`).
  - Impact: `Gate` HIGH, 17 direct, 57 in all, so one method is added and none changed; `page_in`
    LOW, 2 direct; `execute` LOW, 1 direct.
  - Steps: unit tests in `U/test_graphql_route.py`: a caller whose only grant is on one book, once of
    `read` and once of `modify`, reads that book; another book and a page are each `null` with the
    problem REST answers. A caller with no grant, one whose only grant is of a role that permits
    nothing by itself, and one with a grant on a book and a Prohibition of `read` on the tenant get
    the tenant's refusal, alike for a query, a broken document and introspection. In
    `U/test_surface_reads.py`: `page_in` refuses the caller of one book. Then the method, the check in
    `page_in`, the call in `execute`.
  - Reuses: `load_caller_access`, `AccessPolicy.may` and `decide`, `root_of_graph`; no new query.
  - Keep: `Gate`'s other methods; "a hidden tenant" and `U/test_mcp_calls.py`, untouched and green.
  - Done when: those pass, and no GraphQL module reads a grant or a role.
- [x] 1.10 **The missing error-matrix tests** · D-4 · small 0
  - Files: `U/test_graphql_route.py`.
  - Steps: tests of what holds already (S-4), so green at once and no red is asked: unknown field,
    unknown order value and a wrong scalar answer errors and no data; an inactive tenant answers what
    REST's listing answers. Each is shown able to fail by turning its expected answer round once.
    One that is red as written is a fault: it goes to the lead.
  - Done when: each "document" and tenant row of stage 1 has a test.
- [x] 1.11 **Attack the reads; parity rows (tester)** · INV-1 · INV-7 · D-18 · after 1.8b, 1.9, 1.9b
  - Files, all new: `tests/parity_world.py`, `tests/feature/graphql_parity.feature`,
    `tests/feature/test_graphql_parity.py`, `tests/integration/api/test_graphql_parity_fuseki.py` (the
    same rows). A test task: the file limit is for production files.
  - Steps: rows: read one; read a sub-class; list with each condition of D-4, each alone and two
    together; each sort; a cursor walk; a refusal of each kind; for a caller whose only right is on one
    book (D-20), that book, another book and the page. Attacks: a protected slot in `where`,
    `orderBy`, a nested `where`, a fragment on a sub-class and an interface field; an id of another
    tenant in `book(id:)`, `ids`, `held_by`; a condition value that tries an injection.
  - Reuses: `tests.scene`, `tests.toy_service`, `tests.sparql_world`.
  - Done when: every row passes in memory and on the container; a counterexample is a fix task.
- [x] 1.12 **Pages of stage 1; measure again** · D-19 · DEC-14 · RISK-4
  - Files: `D/howto/graphql.adoc`, `D/reference/upgrade-notes.adoc`, `D/howto/model.adoc`.
  - Steps: the page: conditions, order, cursor, fragments, names; the upgrade note: `filter` to
    `where`, one worked pair for equality, contains, absent and a path, and that parent-class fields
    now return an interface, and that a caller whose only right is on one aggregate, refused until now,
    reads it (D-20). `D/reference/uml-conventions.adoc` and `rules-and-checks` only if
    `make check-docs` asks for the annotation. The lead repeats 1.1's figures.
  - Done when: every query on the page runs in `U/test_graphql_route.py`; `make check-docs` passes;
    the after figures are under RISK-4's limits, or are with the owner.
- [x] 1.13 **Close stage 1 (lead)** · DEC-14 · the stage close above; the PR title is `feat!: …` and names `filter`.

## 2. Stage 2: writes. Releases mutations, off by default

- [x] 2.1 **Move the write calls to a shared module** · D-7 · DEC-3 · small 30
  - Files: `E/surface_writes.py` (new), `E/mcp_writes.py`.
  - Steps: no new behaviour, so MCP's tests are the net: green before, green after. Each call has
    D-7's signature, `expected` aside (2.2); a move reads its `Stored` in the caller's session.
    `mcp_writes.py` maps its models on it and renders by the served class, as today.
  - Reuses: the four bodies, moved whole.
  - Keep: the early check of each call, in its order; `U/test_mcp_reach.py`'s list, extended.
  - Done when: MCP's test files pass with no assertion changed; the module imports no `mcp`.
- [x] 2.2 **An expected class on the shared calls** · D-7 · small 15 · after 2.1
  - Files: `E/surface_writes.py`.
  - Steps: unit tests in `U/test_surface_writes.py` (new): delete, move and replace of a shelf with
    expected class `Book` are `NotFound` and change nothing; `Magazine` takes a `SpecialIssue`;
    `SpecialIssue`, which has no path, takes a `SpecialIssue` and refuses a `Magazine`; none given is
    as before.
  - Reuses: `documents.rendered_class` on the stored types.
  - Done when: those pass.
- [x] 2.3 **Merge a partial body** · D-8 · DEC-2 · small 60
  - Files: `S/body_merge.py` (new), `S/plain_bodies.py` (a public name for typing a partial body),
    `S/documents.py` (that name on `Documents`, since `_plain` is private).
  - Steps: unit tests in `U/test_body_merge.py` (new): `merged(visible, patch, kind)` sets a named key,
    drops a `null` one, leaves the others byte for byte, replaces a list whole, takes a part with and
    without `id`; an unknown key and an internal slot are refused with REST's messages; a language
    string and a decimal in an unnamed slot keep tag and datatype.
  - Reuses: `Documents.render(…, JSON_LD)`, `_plain_document`.
  - Done when: those pass.
- [x] 2.4 **`Aggregates.update`** · D-8 · DEC-2 · INV-2 · INV-4 · small 60 · after 2.3 · the riskiest task
  - Files: `S/aggregates.py`, `S/written_triples.py`.
  - Steps: unit tests in `U/test_aggregates_update.py` (new): example 2 for a caller who sees all;
    `null` on a required slot is REST's shape refusal; an empty body makes a new version; a stale
    version is `Conflict` with no activity; read at v1, stored v2, sent v2 is `Conflict` too; a body
    fault on a stale version is told first, as `replace` does; a transformer runs and its derived slot
    is stored; an update through the parent class keeps `theme`; an author not named and not
    readable, or deleted, does not refuse, one that is named does; with no guard it works. Then the
    tail of `replace` becomes one private method both call, with the references already there as its
    argument.
  - Reuses: `replace_class`, `transformed`, `replace_triples`, `replacement`, `require_references`.
  - Keep: `replace`, `write_all`; `U/test_aggregates_completed.py` untouched and green; under 300 lines.
  - Done when: those pass.
- [x] 2.5 **Attack the update (tester)** · D-8 · INV-4 · INV-5 · RISK-2 · right after 2.4
  - Files: `U/test_aggregates_update_attacks.py` (new).
  - Steps: a property over generated library bodies: an update that names nothing leaves the
    statements as they were, but for version and bookkeeping; one that names a subset equals a
    REST PUT of the read with that subset changed. The same for a class with a transformer
    (`U/write_transformer_scene.py`) and a language string slot, where only what RISK-2 accepts may
    differ. For a caller with a protected slot: named with a
    value, with `null`, stored and not stored, all `Forbidden` with one message; not named, the value
    stays; a list replaced that drops a part with a hidden statement; a part `id` not visible.
  - Done when: the property holds for every slot kind of the fixture; a counterexample is a fix task
    before 2.7 starts.
- [x] 2.5b **The shared update call** · D-7 · D-8 · DEC-3 · small 30 · after 2.2, 2.5
  - Files: `E/surface_writes.py` (`update_aggregate`).
  - Steps: unit tests in `U/test_surface_writes.py`: it takes the early check of `replace_aggregate`
    (`gate.check` for `modify`), refuses a service-written class and another class, and answers the
    written document; MCP's catalogue lists no new tool.
  - Reuses: `Aggregates.update`; `replace_aggregate`'s form.
  - Done when: those pass.
- [x] 2.6 **Two settings** · D-9 · DEC-13 · small 14 · own worktree
  - Files: `rdf_persistence/model/technical/api/rp_api_settings.yaml`.
  - Steps: unit test in `U/test_settings_model.py`: `graphql.allow_writes` and
    `graphql.allow_deletes` are false by default and read from the environment. Then the slots, and
    D-11's new description of `graphql_max_query_bytes`.
  - Reuses: `mcp_allow_writes`, `mcp_allow_deletes` as the form.
  - Done when: it passes, and the generated diff holds only the two fields and that text.
- [x] 2.7 **Input types for documents** · D-10 · DEC-12 · small 120 · after 2.5
  - Files: `E/graphql_inputs.py` (new), `E/graphql_types.py`.
  - Steps: unit tests in `U/test_graphql_inputs.py` (new): the fields of `BookInput` are the properties
    of `BookWrite` in the served OpenAPI document that are not `readOnly`, less `type`; a required one
    is non-null, a derived one not; `BookPatch` has all nullable; a reference is `ID`;
    chapters take an optional `id`; `formats` is a list of a `@oneOf` with two members, and
    `body_of(input)` writes the member's `type`; two members at once are refused; a mapped name
    comes out as the JSON name.
  - Reuses: `is_client_written`, `derived_slots`, `held_members`, the names of 1.3.
  - Done when: those pass, and `body_of` of a full input equals the REST body of the same book.
- [x] 2.8 **Create and update** · D-9 · DEC-2 · DEC-4 · DEC-13 · small 130 · after 2.5b, 2.6, 2.7
  - Files: `E/graphql_mutations.py` (new), `E/graphql_schema.py`, `E/graphql_calls.py`.
  - Steps: unit tests in `U/test_graphql_mutations.py` (new): with the setting off there is no
    `Mutation` type; create answers the stored book with a followed author; example 3; the store is
    asked nothing for an over-limit request; of two updates in one request, the second's result reads,
    through a reference, the state the first wrote; a
    failed nested read leaves the write; a `SpecialIssue` is created through its parent's path, and it
    and one changed by `updateMagazine` answer `__typename` and `theme`; a compact IRI updates; a
    service-written class has no field.
  - Reuses: `create_aggregate`, `update_aggregate`, `_answered` for every refusal.
  - Done when: those pass, and no GraphQL module names a shape, role or version rule.
- [x] 2.9 **Move and delete** · D-9 · DEC-12 · DEC-13 · small 50 · after 2.8
  - Files: `E/graphql_mutations.py`.
  - Steps: unit tests in `U/test_graphql_mutations.py`: each setting alone gives its fields only; a
    move with a comment; no such edge; a class in `declined_moves` or without a workflow has no
    `move`; a delete answers the id; in-use names the readable referrers as REST does.
  - Reuses: `move_aggregate`, `delete_aggregate`.
  - Done when: those pass.
- [x] 2.10 **A body as large as REST's** · D-11 · small 12 · after 2.6
  - Files: `E/graphql_routes.py`, `E/graphql_bounds.py`.
  - Steps: unit tests in `U/test_graphql_route.py`: with writes on, variables of 100 KB pass and a
    query text over `max_query_bytes` is refused as too large; with writes off, as today.
  - Reuses: `read_model`, `kit.max_body_bytes`; `PayloadTooLarge` for both refusals.
  - Done when: those pass.
- [x] 2.11 **Attack the mutations (tester)** · D-9 · D-20 · INV-1 · INV-7 · after 2.9, 2.10
  - Files: `U/test_graphql_mutation_attacks.py` (new).
  - Steps: another tenant's id in update, move, delete; a create is stored in the tenant of the path
    and nowhere else; a caller whose only right is `modify` on one book gets REST's refusal
    for another book, a create and a delete (D-20); an agent under a ceiling; a reader; a result
    that selects a slot or reference the caller may not read; the same id twice in one request; ten
    aliased mutations and an eleventh; a write through `GET` or an introspection-only client; a store
    failure in the second of two mutations.
  - Done when: each answers as its matrix row; a counterexample is a fix task.
- [x] 2.12 **Parity rows for writes (tester)** · INV-2 · INV-4 · D-18 · after 2.9
  - Files: `tests/feature/graphql_parity.feature`, `tests/feature/test_graphql_parity.py`,
    `tests/parity_world.py`; the container file gains the rows by itself.
  - Steps: create; replace against an update that names every slot; move; delete; each refused for a
    broken shape, a stale version, no right and, for delete, in use. D-20's rows: a caller whose only
    right is `modify` on one book, which refers to nothing, replaces it, and is refused another book
    and a create.
  - Done when: every row passes in memory and on the container.
- [x] 2.13 **Pages of stage 2; rename the requirement's markers; measure again** · D-19 · RISK-3 · RISK-4
  - Files: `D/howto/graphql.adoc`, `D/architecture/access-control.adoc`, `D/architecture/api.adoc`,
    `D/questions.adoc`.
  - Steps: turning writes on, the four mutations, a refusal, `null` against left out, sending again,
    parts and `@oneOf`, language strings as variables, what a right on one aggregate allows (D-20), RISK-2 and RISK-3 in one
    sentence each; "read-only"
    goes from `questions.adoc`, `D/architecture/api.adoc` and the access page. The lead renames the
    markers of the "moved" table.
  - Done when: every request on the page runs in a test; `make check-docs` passes.
- [x] 2.14 **Close stage 2 (lead)** · DEC-13 · the stage close above.

## 3. Stage 3: subscriptions. Releases the change feed over SSE

- [ ] 3.1 **One wiring of the event stream** · D-15 · small 40
  - Files: `E/activity_feed.py` (new), `E/sse.py`.
  - Steps: no new behaviour: `U/test_events_route.py`, `U/test_open_event_stream.py` and
    `tests/feature/test_event_stream_access.py` green before and after, untouched. Then
    `activity_feed(kit, caller, access, last_event_id, sse, clock)` returns the stream.
  - Reuses: the closure of `add_events_route`, moved whole.
  - Done when: those files pass.
- [ ] 3.2 **Subscription types** · D-12 · DEC-7 · small 80
  - Files: `E/graphql_subscription.py` (new), `E/graphql_schema.py`, `E/graphql_types.py`.
  - Steps: unit tests in `U/test_graphql_subscription.py` (new): the schema has the types of
    D-12 as printed there; each aggregate object implements `RpAggregate`; an `Add`, a `Replace`, a
    `Transition` and a `Remove` map to kind, who, time and changes; a replace, which has a generation
    and an invalidation of one entity, is one change with the new version; a removal has no version; an
    unknown or missing `entity_class` gives `class_name: null`; two aggregates give two changes.
  - Reuses: `Activity` as `decode_activity` gives it; the interfaces of 1.5.
  - Done when: those pass and `validate_schema` finds nothing.
- [ ] 3.3 **One message per activity** · D-13 · INV-6 · small 60 · after 3.1, 3.2
  - Files: `E/graphql_subscription.py`, `E/graphql_calls.py`.
  - Steps: unit tests in `U/test_graphql_subscription.py`: a created book arrives with its title and
    its author; a removed one with `aggregate: null` and no error; `max_aggregates` counts again for
    each message; each message opens and closes its own session, reads access again and filters the
    activity by it; `Forbidden` from that read leaves the generator as lost access, not as a message;
    a change of the tenant root has `aggregate: null` and no error; an error in one message's
    selection leaves the next.
  - Reuses: `_RequestScope`, `run_document` with the event as root value.
  - Done when: those pass.
- [ ] 3.4 **Answer over SSE** · D-14 · DEC-7 · small 80 · after 3.3
  - Files: `E/graphql_sse.py` (new), `E/graphql_routes.py`.
  - Steps: unit tests in `U/test_graphql_sse.py` (new): a query with the `Accept` is one `next` and
    one `complete`; a subscription without it is 406; a refused document is `next` with errors and
    `complete`; a caller whose only right is on one book gets the HTTP answer of `rp-events` (D-20);
    keep-alive is a comment; the headers are those of `rp-events`; JSON answers are
    unchanged.
  - Reuses: `ServerSentEvent`, `EventSourceResponse`, as `E/sse.py`.
  - Done when: those pass.
- [ ] 3.5 **How a stream ends and resumes** · D-14 · small 40 · after 3.4
  - Files: `E/graphql_sse.py`, `E/graphql_routes.py`.
  - Steps: unit tests in `U/test_graphql_sse.py`, with the clock given
    (`add_graphql_route` gains `clock=utc_now`, as `add_events_route` has; the limits are
    `kit.toolkit.sse`): at the lifetime it closes with
    no `complete`, and so it does when the hub drops a full queue; when the grant goes, the problem
    and `complete`, once, whether the stream or a message's own read finds it; `Last-Event-ID` gives
    what was missed, once; an unknown one gives `reset`; an unexpected error never shows its text.
  - Reuses: `event_stream`'s ends and `RESET`, through 3.1; `gate.tenant_access`.
  - Done when: those pass.
- [ ] 3.6 **Parity row "follow changes" (tester)** · D-18 · after 3.5
  - Files: the three of 2.12.
  - Steps: the same writes followed on `rp-events` and on the subscription, by an editor and by a
    reader with a Prohibition: same activities, order and visible changes.
  - Done when: the row passes in memory and on the container.
- [ ] 3.7 **Attack the subscription (tester)** · D-13 · D-14 · INV-1 · INV-6 · INV-7 · after 3.5
  - Files: `U/test_graphql_subscription_attacks.py` (new).
  - Steps: one case per activity kind on a book the caller may not read; a Prohibition added between
    the activity and its message; a protected slot in the selection; a change in another tenant; a
    client that leaves while a message is made (no session stays open); aliased `activities` twice; a
    slow client.
  - Done when: each answers as its matrix row; a counterexample is a fix task.
- [ ] 3.8 **Pages of stage 3** · D-19 · RISK-5 · RISK-6
  - Files: `D/howto/graphql.adoc`, `D/architecture/api.adoc`, `D/reference/http-api.adoc`.
  - Steps: follow changes with `curl -N`, the message, the end of a stream, resume and `reset`, the
    six connections, the cost per message.
  - Done when: the page's request runs in a test; `make check-docs` passes.
- [ ] 3.9 **Close stage 3 (lead)** · DEC-7 · the stage close above.

## 4. Stage 4: a published contract. Releases `rp-graphql-schema` and the client how-to

- [ ] 4.1 **`rp-graphql-schema`** · D-16 · DEC-8 · small 60
  - Files: `E/graphql_dump.py` (new), `pyproject.toml` (`[project.scripts]`).
  - Steps: unit tests in `U/test_graphql_dump.py` (new), in the form of `U/test_openapi_dump.py`: the
    printed file builds with `build_schema` of graphql-core and equals the served schema's print; with
    writes off it has no `Mutation`; two runs give the same bytes; each failure exits 1 with one line,
    and a bad target exits 2.
  - Reuses: `_target` and the shape of `E/openapi_dump.py`.
  - Done when: those pass.
- [ ] 4.2 **Generate a typed client, the how-to** · D-17 · DEC-8
  - Files: `D/howto/graphql-client.adoc` (new), `docs/modules/ROOT/nav.adoc`, `D/questions.adoc`;
    `docs/pages-owed.toml` if `make check-docs` asks for it.
  - Steps: print the schema of the tutorial's service (`examples/toy-library/app.py`, page
    `D/tutorial/toy-service.adoc`), the generator's configuration with stated
    versions and a scalar map for `BigInt` and `LangString`, three operations, `tsc --noEmit`.
    Unit test: each operation of the page is valid against the printed schema. A cold reader runs it.
  - Done when: the page works as written, by the reader's transcript in `evidence/`.
- [ ] 4.3 **The table whole (tester)** · D-18 · after 4.1
  - Files: `tests/feature/graphql_parity.feature`.
  - Steps: compare its rows with the success measure of `proposal.md`: read one; each condition, sort
    and cursor; create; replace; delete; move; follow changes. Add what is missing.
  - Done when: each is there, passes in memory and on the container, none `xfail`.
- [ ] 4.4 **Acceptance and close (lead)** · D-16 to D-18 · RISK-8
  - Steps: the demo of `proposal.md` by its steps, the manual scenario of
    `features/graphql_contract_manual.feature`, both in `evidence/acceptance.md`; the full review;
    `make check-map CHANGE=graphql-read-write`; the stage close; name to the owner the new `api`
    modules that the architecture page does not list, and MCP's ignored `held_by` (D-5).
  - Done when: the owner's verdict is recorded. The archive then runs
    `make records-flip CHANGE=graphql-read-write`.

## Roadmap

| Stage | Tasks | Releases | Waits for |
|---|---|---|---|
| 1 | 15 | typed `where`, `orderBy`, cursor, interfaces, mapped names; `filter` gone | the archive of `graphql-second-contract` |
| 2 | 15 | create, update, move, delete, behind two settings | stage 1 (names, types) |
| 3 | 9 | `activities` over server-sent events | stage 1 (types); not stage 2 |
| 4 | 4 | the schema command, the client how-to | stages 2 and 3, for the whole table |

Four stages in a row; 3 may run beside 2 if two lanes are free, and then the second to merge takes
the first's `graphql_schema.py`.

## Scenarios

Each scenario of `specs/rp-graphql-surface/spec.md` and the task whose test carries its marker.

| Scenario | Task |
|---|---|
| a nested read in one query; adding a class adds its type | tests there today, re-marked in 2.13 |
| a page with filters; a cursor walk while the data changes; an empty list of values | 1.8 |
| a condition the listing refuses | 1.11 |
| an item deleted under its page | 1.9 |
| a page of mixed classes; owned parts of two classes | 1.5 |
| a name with a hyphen; a clash stops the start-up | 1.3 |
| a mutation is refused; a class the service writes itself; one refused mutation beside one that succeeds | 2.8 |
| only the title changes; a version newer than the one merged | 2.4 |
| a hidden value is kept; naming a hidden slot | 2.5 |
| a caller with a right on one book only | 2.12 |
| a write is the HTTP API's write; a refusal is the HTTP API's refusal | 2.12 |
| a change arrives with its aggregate | 3.3 |
| a subscription without server-sent events | 3.4 |
| access lost while subscribed; a client comes back | 3.5 |
| the same changes as the event stream | 3.6 |
| the printed schema is the served one; a service that does not import | 4.1 |

## Verification

| Question | Proof |
|---|---|
| Does GraphQL do what REST does? | the parity table, in memory and on the container (1.11, 2.12, 3.6, 4.3) |
| Do the invariants hold? | the tests named in design.md's table, by a tester (1.11, 2.5, 2.11, 3.7) |
| Is the error matrix whole? | each row's task; the stage's review reads the rows against the tests |
| Is REST or MCP changed? | their tests untouched, `openapi.json` golden without a diff, at each close |
| Does the printed schema give a client? | 4.1 by test, 4.2 by a cold reader, the demo in 4.4 |
