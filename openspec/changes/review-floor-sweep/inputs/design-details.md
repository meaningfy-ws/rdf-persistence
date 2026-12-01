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
