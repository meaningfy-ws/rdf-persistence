# Design details: review-floor-sweep

Secondary input to [design.md](../design.md): the exact texts, names and signatures each D-n of
the design applies. The design holds the decision; this file holds the facts a builder copies.

## D-1

In `tests/unit/tooling/test_check_docs.py`: a new test
`test_fix_spec_links_rewrites_a_link_after_a_code_span`: spec text
`` `x` [a](../../../../docs/a.adoc "t")\n``, with `docs/a.adoc` present; after `fix_spec_links()`
the text is `` `x` [a](../../../docs/a.adoc "t")\n`` (the code span and the title untouched). The
directory link `("[a](../../../docs)", True)` leaves the parametrisation of
`test_a_too_deep_spec_link_is_reported` for `test_a_link_to_a_folder_is_reported` (a link naming
no file); its map row is `requirement` ("Relative links in the living specs resolve").

## D-2

`docs/tools/check_docs.py`. Section names are `[Unreleased]`, `[0.23.0] - 2026-12-01`, …
(`CHANGELOG.md:8,10`). A helper `_bracketed(name) -> str | None` returns the text inside the
leading brackets, or `None` for a heading with none;
`top = next((b for name, _, _ in sections if (b := _bracketed(name)) not in (None, UNRELEASED)), None)`.
The `[Unreleased]` literals of the foot-link regex and its message are built from `UNRELEASED`.
The repeated-heading loop becomes `_repeated_headings(sections) -> list[str]`.

## D-3

`tests/audit/refresh_map.py`: `checked(map_text, collected, names) -> tuple[dict, int]`;
`check` returns `checked(...)[0]`; `_check_main` calls `checked` and prints the count it returns.

## D-4

- `delete_cascade`: "A member removed by another writer before the cascade adds its removal to
  the request is skipped." `Conflict`: "…or a member changed, or was removed, or no longer meets
  the rule, after it was read".
- `_alike_nested_versions`: summary "The ``(iri, version)`` of each nested collection checked
  alike (PD-14)."; the rule in the body.
- `howto/reference-collections.adoc`: "Of the answers the route can reach, only 400 and 413 add a
  `detail`"; under the route list's `If-Match` step, "`If-Match: *` matches any version, so it
  reads the current one: a missing collection is 404 here"; the step-5 row says its 400 and 404
  are answered by the route first (steps 3 and 5 of the route list); `Conflict.iris` introduced
  at step 15 ("the IRIs the conflict names"); "no version explains the refusal" becomes "the
  refusal is not a stale version"; the `checked_target` sentence its own paragraph; the HTTP
  example gains `Authorization: Bearer <token>` and "the `ETag` of a `GET` of `s1`" for the
  `If-Match` value.

## D-5

- `served()` in `tests/unit/api/transition_scene.py` takes `iri_policy: IriPolicy | None = None`,
  passed to `ToyService`; a fixture `flat_reviewed` serves `REVIEW_FOR_REVIEWERS` under
  `IriPolicy(aggregate_template="{tenant}/{id}")`.
- "Another class": create a shelf, replace `/shelves/` by `/books/` in its location; assert first
  that the IRI the book route asks (tenant IRI plus id) is the shelf's `iri` (red under the
  default policy), then the 404 and, for the move, the shelf's graph unchanged (`assert_isomorphic`).
- "A deleted book": `moved_twice(reviewed)`, then the delete with the `ETag` after the moves,
  then the 404.
- "No edge role": the `reader` role holds the `in_review` edges, so a principal `nora` gets
  `Grant(assignee=principal_of("nora"), target=graph_of(book), action=Action.READ)` and, if the
  gate needs it, `read` on the tenant, no role; 200, two moves. Rita's comment becomes "a reader,
  who holds the review edges".

## D-6

- `_version_reader(kit, cls, tenant, principal, iri) -> Callable[[], Awaitable[str]]`, a module
  function in `router.py`, called by `DocumentApi._version_of` and `TenantApi._plan`.
- The `assert` becomes `if operation.id is None: raise InvalidBody("a POST names no id, a PUT and
  a DELETE name one")`.
- `_operation_marker(request) -> Callable[[int | None], None]`: sets
  `request.state.operation_index` for an int, deletes it (if set) for `None`; `transactions` uses
  it for the planning loop and passes it as `at`; the local `mark` goes.
- `DocumentApi.transitions(self, request, checked)` and its closure drop `caller`
  (`gate.aggregate` depends on `gate.caller`, `auth.py:96`).

## D-7

`api/services/aggregates.py`: `_new_iri(tenant, cls, rp_path) -> str`;
`_require_no_parts(cls, named)`; `_replacement(found, cls, named, iri, triples) -> list[Triple]`
(`_require_class`, `_require_own_parts`, then `[*triples, *internal_values(...)]`).

## D-8

Six cases over `aggregates.py:373,388,408`, each through `kit.aggregates.write_all` on the toy
scene, each asserting the error and that the tenant's graphs equal those before:

| Case | Expected by reading |
|---|---|
| `PUT` without `planned_version` | `Conflict` |
| `DELETE` without `planned_version` (`t.remove(iri, "")`, l.414) | `Conflict` |
| `PUT` without `planned_iri` | `NotFound` or `InvalidIri` |
| `DELETE` without `planned_iri` | `NotFound` or `InvalidIri` |
| `PUT` without `planned_body` | `InvalidBody` |
| `POST` without `planned_body` (l.388) | `InvalidBody` |

## D-9

`assert_problem(response, status, slug, model: type[Problem] = Problem)`. `InUseProblem` is a
`Problem` subtype (`rdf_persistence/api/entrypoints/generated/rp_api_entrypoints.py:222`). mypy
does not check `tests/` (`Makefile:205`, `mypy.ini:30-31`). Callers switched in the unit and
feature lanes only; `tests/integration/api/test_router.py` stays.

## D-10

- `howto/workflow.adoc` *Over HTTP* table: `403` also "the caller sees the aggregate but may not
  read it"; `406` "`Accept` names no form the aggregate has"; `413` "the body is larger than
  `max_body_bytes`".
- `user-manual/serve.adoc#transactions`: `max_roots` and `max_body_bytes` link
  `howto/settings.adoc`; *No operation can name the new IRI of another* gains "send the create
  first, read its `iri` from the result, then send the operations that name it"; a caller without
  `read` on the tenant gets 404 with no `Operation-Index`; *A refusal is the failing operation's
  own problem* (l.385-388) gains "A commit conflict between two operations of the batch (a key,
  or a reference) names the first of them in `Operation-Index`." (`aggregates.py:356-359`; 516-2).

## D-11

`tests/audit/scenario-map.csv`: the two "another class" rows keep `requirement`, evidence "an IRI
holding a shelf, flat IRI policy"; two new `scenario` rows for
`test_a_move_the_workflow_or_the_request_refuses_changes_nothing`, "a role not on the edge" and
"no If-Match" (several rows per test are allowed); the two cascade skip tests move to `scenario`
"a member removed before the cascade added its removal"; a row per new test.

## D-12

(Amendment, #645.) `rdf_persistence/testkit/fakes.py`, `fake_session` gains a keyword-only
`database: str = FAKE_DATABASE`, after `store`; it creates `database` on the store when absent (as
today for `"fake"`) and opens the session on it. Docstring: "``database`` is the store database the
session reads and writes (default: the fake's own); pass a served tenant's (``await
kit.bucket_of(tenant)``) to write into what a route reads." `user-manual/test.adoc:24`: the
signature row gains `database`. Test, `tests/unit/testkit/test_fakes.py`:
`test_the_fake_session_writes_into_the_database_it_is_given`: write an aggregate through
`fake_session(store, database="other")`; it is read back through a second
`fake_session(store, database="other")` and is absent through `fake_session(store)` (red: an
unexpected keyword argument). Then, in `tests/unit/api/test_collections_route.py`,
`test_a_bad_rule_collection_stored_past_the_guard_is_an_internal_error` uses
`fake_session(store, database=await kit.bucket_of(tenant), tenant_iri=…, iris=kit.iris,
guards=None)` instead of `open_session(…)`; the `open_session` import goes if unused. `CHANGELOG.md`
*Added*: "`testkit.fake_session` takes `database`, to write into a served tenant's database."

## D-13

(Amendment, #644 and Q-13 b; DEC-7, DEC-8, DEC-9; re-planned on the owner's answers of
2026-12-01.) **One rule, one home, three users.** `Documents._most_specific`
(`api/services/documents.py:222-232`) is today the only implementation of "the most specific
class"; the collections route (#644), `collection_class` and `located` (Q-13 b) must use the same
one. `collection_class` and `located` live in `collaboration/services`, which must not import
`api` (layers: `api/services` and `collaboration/services` are siblings; neither may import the
other's entrypoints, and `collaboration` importing `api.services` would invert today's direction,
`api → collaboration`). So the rule moves **down**, to a module both already reach:

- **New module** `rdf_persistence/schema/services/specificity.py` (a new file, not an
  `rp-manifest.json` input: the generator does not import it, and `schema_structure.py` must not
  import it either; checked in task 3.2's acceptance). Both `api/services/documents.py` and
  `collaboration/services/*` already import `schema/services` (`documents.py` imports `family`,
  `reference_collections.py` imports `family` and `is_service_written`).

```python
def most_specific(view: SchemaView, names: Iterable[str]) -> str | None:
    """Of ``names``, one whose family holds none of the others; of several, the first by name; or None.

    "Descends from" is ``family`` (``is_a`` and mixins), as the routes read a stored aggregate.
    """

def served_root(view: SchemaView, name: str, roots: Sequence[ClassDefinition] | None = None) -> ClassDefinition | None:
    """The most specific served root (``served_roots(view)``, or ``roots``) whose family holds ``name``;
    of several unrelated, the first by name; or None."""
```

- **IRIs, not names** (gate run 4, B). `most_specific` takes class names but decides "descends
  from" by class IRI, as `Documents` does (`documents.py:224-231`, `self._iri_of(other) in
  self._family[cls.name]`): `n` is no leaf when another candidate's `class_uri` is in the IRIs of
  `family(view, n)`. Two classes may share a `class_uri` (`rdf_persistence_generation/lock.py:113-118`);
  then neither is a leaf and the answer is None, exactly as `Documents` answers today. T17 pins it:
  an inline schema where `B is_a A` and both have `class_uri: ex:Same` → `most_specific(view,
  {"A", "B"})` is None, and so is `Documents._most_specific` before and after 3.2.
- **Two unrelated types** (gate run 4, C). The route and `located` take the most specific
  collection class first, then `served_root` of that one class; they do not call
  `Documents.served_class` over all the head's types. With a head typed `SpecialShelf` and an
  unrelated served collection class that sorts after it, the route names `SpecialShelf` and
  addresses it at `shelves`, while `served_class(types)` might pick the other root; both addresses
  read the holder (each root's family holds it). The route's answer is the named class's own root,
  by design.
- **`Documents`** keeps its methods and their signatures; `_most_specific(found)` returns
  `view.get_class(most_specific(view, [c.name for c in found]))` (or None), and `served_class`
  keeps its own body (it already takes the most specific of the served roots whose family meets
  the types, `documents.py:178-185`, through `_most_specific`). Proof of no change: the existing
  `Documents` tests, `tests/unit/api/test_documents.py` (`stored_class`/`served_class` cases,
  "class-and-descendant", "descendant-first", "descendant-only"), unchanged and green.
- **Tests (T17).** `tests/unit/schema/test_specificity.py` (new), over the extended toy view:
  `most_specific` of `{Shelf, SpecialShelf}` → `SpecialShelf`, of `{Shelf, StudyShelf}` →
  `StudyShelf`, of `{Shelf, BookCollection}` → `BookCollection`, of `{}` → None, a mixin descendant
  counted (a class taking a served class as a mixin, as `family`'s docstring says: an inline
  two-class schema, precedent `tests/unit/collaboration/test_aggregate_validators.py:75-99`);
  `served_root` of `SpecialShelf` → `Shelf`, of `StudyShelf` → `StudyShelf`, of `Shelf` → `Shelf`,
  of a part class → None; two classes sharing a `class_uri` (`B is_a A`) → None, the same answer
  `Documents` gives. Red: the module does not exist.
- **Cost.** `most_specific` calls `family` for the candidate names only (one to three per head);
  `served_root` reads `served_roots(view)` as `located` already does on every call today
  (`referrer_naming.py:30-37`), unless `roots` is passed (`Documents` passes `aggregates.values()`).

**The collections route (#644).** `collection_items(view, iris, listed, heads)` keeps its
signature: `chosen = most_specific(view, {classes[URIRef(t)] for t in head.head_types if URIRef(t)
in classes})`; none → no item (as today); `collection_class=chosen`; the address is
`located(view, iris, chosen, head.head_iri)`, `located` now resolving the path through
`served_root` (D-17). Docstring: "the most specific of the collection classes among the head's
types; the address is that of the most specific served root that holds it".

Worked examples, on the toy library extended by D-15 (`SpecialShelf` is_a `Shelf`, no path;
`StudyShelf` is_a `Shelf`, `study-shelves`):

| Row | Head types | Today | After | Proven |
|---|---|---|---|---|
| 1 | `Shelf` | `Shelf`, `shelves` | same | feature (pin) |
| 2 | `SpecialShelf` | `SpecialShelf`, no address | `SpecialShelf`, `shelves` | feature, red today |
| 3 | `StudyShelf` | `StudyShelf`, `study-shelves` | same | feature (pin) |
| 4 | `Shelf`, `StudyShelf` | `Shelf`, `shelves` | `StudyShelf`, `study-shelves` | unit, red today |
| 5 | `Shelf`, `SpecialShelf` | `Shelf`, `shelves` | `SpecialShelf`, `shelves` | unit, red today |
| 6 | `Shelf`, `BookCollection` (unrelated) | `BookCollection`, `book-collections` | same (first by name) | unit (pin) |

Rows 1 to 3 are the outline of `features/collection_holder_class.feature`, over HTTP (T13a); a
holder with two types cannot be written through the API (the mapper writes one `rdf:type`,
`persistence/services/mapper.py:249`), so rows 4 to 6 are the unit test T13b over the toy kit, as
T6 builds heads by hand (`tests/unit/api/test_collections_route.py:282-321`), in a new file
`tests/unit/api/test_collection_holder_class.py` (`test_collections_route.py` is 321 lines; 3.6
trims it only after). `CHANGELOG.md` *Fixed*: "`…/collections`, the referrers' address and the
nesting check name a collection by its most specific class, and address a subclass where the router
reads it."

## D-15

(Amendment, Q-12 as changed by the owner.) **The toy gains two subclass collections**, in
`tests/fixtures/library/books.yaml`, between `Shelf` and `BookCollection`, on the `SpecialIssue`
precedent (l.96-103). Between, not after `BookCollection`: `schema_without_collection_classes`
(`tests/unit/api/test_collections_route.py:253-264`) cuts the text from `  BookCollection:` to
`  Display:` and drops `, ReferenceCollection]`, so the subclasses must sit outside that cut and
lose the mixin with `Shelf` (they derive it through `is_a`):

```yaml
  SpecialShelf:
    title: Special shelf
    description: A shelf kept apart; a subclass collection with no path of its own, so the shelves' route serves it.
    class_uri: lib:SpecialShelf
    is_a: Shelf
    annotations:
      database: tenant
  StudyShelf:
    title: Study shelf
    description: A shelf of the study room; a subclass collection served at a path of its own.
    class_uri: lib:StudyShelf
    is_a: Shelf
    annotations:
      rp_path: study-shelves
      database: tenant
```

Names: both sort after `Shelf`, so today's name-order rule picks the parent (rows 4 and 5 red).
`rp_path` is read from the class's own annotations (`schema_structure.py:75-83`), so
`SpecialShelf` is not a served root and `StudyShelf` is.

**Lead only, own worktree.** `books.yaml` is an input of the toy's `rp-manifest.json`
(`tests/fixtures/library/domain/generated/rp-manifest.json`, `inputs`; also
`services/generated/` and `domain/generated/values/`): every pytest session stops until
`make generate` runs. The lead makes this edit in its own worktree, then runs `make generate` (it
runs `rp-generate --project tests/fixtures/library/pyproject.toml`), `make refresh-served-golden`
(the served OpenAPI and TypeScript goldens), `make refresh-snapshot`, and reads each diff: only the
two classes and what derives from them. The change is additive for the schema lock
(`tests/fixtures/library/migrations/schema.lock.json`): an added class is `SAFE`
(`rdf_persistence_generation/lock.py:265-266`, "class added"), so no new schema version and no
migration; the lock gains the two classes.

**What the two classes change, found by reading** (the lead edits each in the same commit, then
`make check-all`; a red not listed here is a missed enumeration, fixed in the same task):

| What | Where | Change |
|---|---|---|
| Generated toy code | `tests/fixtures/library/domain/generated/` (`books.py`, `library.py`, `SpecialShelf.frame.jsonld`, `StudyShelf.frame.jsonld`, context, shapes, manifests), `services/generated/`, `web/src/**/generated/*.ts` | regenerated by `make generate` |
| Served goldens | `tests/fixtures/library/golden/openapi/openapi.json`, `golden/served_typescript/books.ts` (a `ShelfFamily` type, as `MagazineFamily`) | `make refresh-served-golden`; read: new `study-shelves` paths (CRUD, `members`, `collections`, `referrers`, listing), the `shelves` bodies as a family `anyOf` |
| Other toy goldens | `golden/pydantic_validators`, `golden/shacl_constraints` | whatever `make generate` writes; read the diff |
| Schema lock | `tests/fixtures/library/migrations/schema.lock.json` | two classes added |
| The served paths list | `tests/unit/api/test_documents.py:~125-146` (`aggregates` paths) | add `"study-shelves"` |
| The OpenAPI route table | `tests/unit/api/test_openapi.py:~90-110` (`ROUTES`) | `*aggregate_routes("study-shelves", collects=True)` and its `members` route |
| `ALLOWED_ACTIONS` operations | `tests/unit/api/test_allowed_actions_adversarial.py:360-375` | add `/libraries/{t}/study-shelves/{aggregate_id}` |
| Body builders per path | `tests/read_bodies.py:58-72` (`BUILDERS`; `tests/feature/test_read_body_round_trip.py:68` fails a path without one) | `"study-shelves": lambda made: _plain(SHELF_BODY)` |
| Frames per class | `tests/generator/unit/test_ext_jsonld_context.py:~70-100` | add `SpecialShelf.frame.jsonld`, `StudyShelf.frame.jsonld` |
| The `MagazineFamily` check's neighbours | `tests/generator/unit/test_ext_typescript.py:238` | none expected; read the TS diff for `ShelfFamily` |
| Collections registration | `tests/unit/api/test_openapi.py` (`test_the_contract_shows_the_collections_route_of_every_aggregate_class`, every served root), DD-4's count of collections operations | one more served root: read, expected |
| Toy copies | `tests/unit/api/test_collections_route.py:253-264` (`schema_without_collection_classes`), `tests/unit/api/collection_members_library.py` | unaffected by reading (the subclasses lose the mixin with `Shelf`); confirm green |
| Scenario map | `tests/audit/scenario-map.csv` | no existing row changes (rows are keyed by test id); new tests get rows (3.7) |

The consumer is unaffected (the toy is a test fixture).

## D-16

(Amendment, Q-13 b.) **`collection_class`** (`collaboration/services/reference_collections.py:69-78`)
takes `view` and returns `most_specific(view, {classes[t] for t in graph.objects(URIRef(iri),
RDF.type) if isinstance(t, URIRef) and t in classes})`; its callers pass the view they hold
(`write_guards.py:135, 310`: `mapper.view`; `reference_collections.py:520, 548`: `self._view`). Today
it takes the first type in graph order, which rdflib does not fix: with two types the class of a
collection, and so its decoding model (`decode_collection`), the nesting check's "exactly the same
class" (`write_guards.py:310`, `accepted_members`) and the cascade's checks, may differ between
reads. The four call sites keep their logic, but for a collection stored with two types the class
now decides, each time the same way (gate run 4, A): which holders the C-1 check sees
(`_holders`, `write_guards.py:285-295`: the nesting collections of the saved collection's class),
which collections the cycle walk follows (`_decoded_if_nesting`, `write_guards.py:317-320`, and
`_members_if_alike`, l.420-431), the decoding model, and the cascade's checks of nested
collections (`reference_collections.py:520`). Single-type collections, which the write path makes,
see no change.

Tests (T15): `tests/unit/collaboration/test_collection_class.py` (new): a graph holding a
collection with the types `Shelf` and `StudyShelf`, in both insertion orders → `"StudyShelf"`;
`Shelf` and `BookCollection` → `"BookCollection"`; no collection type → None. Red today for
whichever order rdflib yields the parent first: the builder reports which; if both orders are green
today by chance, the test is a characterisation and says so. Over HTTP (T15a,
`features/subclass_holders.feature`, nesting outline): a nesting special shelf accepts a special
shelf and refuses a shelf and a study shelf (pins: single-type data is right today). Unit (T15b):
a nesting `StudyShelf` holding a collection stored as `Shelf` and `StudyShelf` (written past the
API with `fake_session(…, database=…, guards=None)`, D-12, for the stored member; the holder saved
through the guard) is accepted, and `collections.members(holder)` decodes it as a `StudyShelf`;
and a cascade delete of that nesting study shelf deletes the two-type collection as a nested
member (its member class checked as a `StudyShelf`'s), as the spec scenario says.

## D-17

(Amendment, Q-13 b.) **`located`** (`collaboration/services/referrer_naming.py:23-39`) keeps its
signature; its path is `annotation_text(root, RP_PATH)` of `served_root(view, class_name)`
instead of the served root named `class_name` exactly. A served root itself resolves to itself
(its family holds it, and no served root more specific holds it unless a served subclass exists,
which is then a different class name): no existing address changes. A class with no path of its
own now gets its nearest served ancestor's path. Its users: the referrers listing and the `in-use`
problem (`collaboration.py:145`, `service.py:217`), and the collections route (D-13).

Tests (T16): over HTTP, `features/subclass_holders.feature` (referrer outline): a special shelf and
a study shelf naming a book are listed as referrers of the book with `shelves` and
`study-shelves`, and `GET` there returns each (the special shelf: red today, no address);
unit, `tests/unit/collaboration/test_referrer_location.py`: `located` for `SpecialShelf` gives
`("shelves", id)`, for `Shelf` and `StudyShelf` their own paths, for a class that is no served
root and descends from none (a part class of the toy) None.

**Not in scope (Q-20):** `named` (`referrer_naming.py:56-70`) lists a referrer once per known
type (`ReferrerRow.referrer_class` is one `rdf:type` per row, `persistence/services/referrers.py:137`),
so a referrer stored with two types appears twice. Only data written past the API carries two
types; recorded as a follow-up issue.

## D-14

(Amendment, #643; task 3.6, after 3.3 to 3.5.) Dropped from `tests/unit/api/test_collections_route.py`:
`test_the_collections_of_a_book_by_name_and_by_rule`, `test_pages_and_hidden_holders_keep_their_counts`
(3 cases), `test_refused_queries` (3), `test_no_aggregate_of_the_route_s_class_is_not_found` (2),
and their `scenario-map.csv` rows (the rows whose `test` column is one of these four ids).
What still proves each, in the feature lane (`make test-feature`, and `make check-all`): the six
tests of `tests/feature/test_collections_of_route.py` (the rows whose `test` column starts
`tests/feature/test_collections_of_route.py::`), the same spec scenarios. Claims the unit tests made that no feature asserts:
the default `limit` 50 and `offset` 0 on a page (proven for every listing by `page_request`'s own
tests) and Ada's `limit=1&offset=1` (the feature's outline pages Bob with three windows). Kept:
the two model tests, the 403, the caller who sees nothing, the 500, T3, T4, T6, the `held`
fixture (they use it). The module docstring names what stays and why (P-0048).
