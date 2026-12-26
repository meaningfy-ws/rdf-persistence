"""Attacks on what one GraphQL mutation request does (graphql-read-write 2.11; D-9, D-20, the matrix).

Attacks 5 to 11: the same id twice, eleven mutations, ``GET`` and introspection, a failing store,
write transformers, classes the toy does not have, hostile texts.
"""

from typing import Any

import pytest
from graphql import execute, parse, validate_schema

from rdf_persistence.api.entrypoints.graphql_calls import _resolve
from rdf_persistence.api.entrypoints.graphql_names import CLASS_KEY, VERSION_KEY
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.core.domain.exceptions import StoreUnavailable
from tests.scene import ban_reading
from tests.toy_service import ADA, DUNE_BODY, always_held
from tests.unit.api.graphql_attacks import (
    ACTS,
    ALIASED,
    CREATES,
    HERBERT,
    HOSTILE,
    NEW,
    REFUSALS,
    REFUSED,
    SPELLINGS,
    WRITES,
    current,
    kit_of,
    over_rest,
    refused_as_rest,
    stored_text,
)
from tests.unit.api.graphql_writes import (
    library,
    made,
    post,
    problems,
    rest,
    same_problem,
    version_of,
)

pytestmark = pytest.mark.spec("rp-graphql-surface", WRITES)


# -- 5: the same id twice --------------------------------------------------------------------------


@REFUSED
@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("update", "update"),
        ("update", "delete"),
        ("delete", "delete"),
        ("delete", "update"),
        ("delete", "move"),
    ],
)
async def test_the_second_write_of_one_version_is_refused_as_rest_does(
    first: str, second: str
) -> None:
    async with library() as scene:
        version = scene.book_etag.strip('"')
        answer = await post(
            scene,
            f"mutation($id: ID!, $v: String!) {{ a: {ALIASED[first]} b: {ALIASED[second]} }}",
            id=scene.book_iri,
            v=version,
        )
        assert answer["data"]["a"], "the first ran"
        assert answer["data"]["b"] is None, answer
        refused = await over_rest(scene, second, scene.book_iri, version)
        assert refused.status_code >= 400, refused.text
        same_problem(answer, refused)


# -- 6: eleven root fields -------------------------------------------------------------------------


@pytest.mark.parametrize("spelling", SPELLINGS)
@pytest.mark.parametrize("count", [10, 11])
async def test_an_eleventh_mutation_refuses_the_document_and_runs_none(
    count: int, spelling: str
) -> None:
    async with library() as scene:
        before = await stored_text(scene)
        answer = await post(scene, SPELLINGS[spelling].format(" ".join(CREATES[:count])))
        if count == 10:
            assert "errors" not in answer, answer
            assert len(answer["data"]) == 10, "all ran"
        else:
            assert answer.get("data") is None, answer
            assert "root fields" in answer["errors"][0]["message"], answer
            assert await stored_text(scene) == before, "none ran"


# -- 7: GET and introspection ----------------------------------------------------------------------


async def test_a_write_through_get_is_not_allowed() -> None:
    async with library() as scene:
        before = await stored_text(scene)
        answer = await scene.http.get(
            f"{scene.tenant}/rp-graphql",
            params={"query": 'mutation { createAuthor(input: {label: "x"}) { id } }'},
            headers=scene.headers(ADA),
        )
        assert answer.status_code == 405, answer.text
        assert await stored_text(scene) == before, "nothing written"


@pytest.mark.parametrize("on", [False, True])
async def test_introspection_shows_mutations_only_when_on_and_runs_none(on: bool) -> None:
    async with library(writes=on, deletes=on) as scene:
        before = await stored_text(scene)
        asked = "query Q { __schema { mutationType { name } } }"
        beside_it = ' mutation M { createAuthor(input: {label: "x"}) { id } }' if on else ""
        answer = await scene.http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": asked + beside_it, "operationName": "Q"},
            headers=scene.headers(ADA),
        )
        expected = {"name": "Mutation"} if on else None
        assert answer.json() == {"data": {"__schema": {"mutationType": expected}}}, answer.text
        inside = await post(
            scene,
            'mutation { __schema { types { name } } a: createAuthor(input: {label: "x"}) { id } }',
        )
        assert inside.get("data") is None, inside
        assert inside["errors"], "no ``__schema`` on Mutation"
        assert await stored_text(scene) == before, "introspecting writes nothing"


# -- 8: a store failure in the second mutation -----------------------------------------------------


@pytest.mark.spec("rp-graphql-surface", REFUSALS, "one refused mutation beside one that succeeds")
@pytest.mark.parametrize("failure", [StoreUnavailable("secret"), RuntimeError("secret")])
async def test_a_store_failure_in_one_mutation_leaves_the_others(
    failure: Exception, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with library() as scene:
        author = await made(scene, "authors", {**HERBERT, "label": "Old"})
        book = await made(scene, "books", {**DUNE_BODY, "written_by": author})
        store = scene.service.store
        update, commits = store.update, []

        async def second_fails(dataset: str, sparql: str) -> Any:
            if "CommitMarker" in sparql:  # a commit, not the relay's own update
                commits.append(sparql)
                if len(commits) == 2:
                    raise failure
            return await update(dataset, sparql)

        av, bv = await version_of(scene, "authors", author), await current(scene, book)
        monkeypatch.setattr(store, "update", second_fails)
        answer = await post(
            scene,
            "mutation($a: ID!, $av: String!, $b: ID!, $bv: String!) {"
            ' first: updateAuthor(id: $a, version: $av, set: {label: "New"}) { id }'
            ' second: createAuthor(input: {label: "lost"}) { id }'
            ' third: updateBook(id: $b, version: $bv, set: {label: "c"})'
            " { written_by { label } } }",
            a=author,
            b=book,
            av=av,
            bv=bv,
        )
        commits[:] = [""]  # the next commit fails: REST's problem for the same failure
        refused = await scene.http.post(
            f"{scene.tenant}/authors", json={"label": "lost"}, headers=scene.headers(ADA)
        )
        assert answer["data"]["second"] is None, answer
        assert answer["data"]["third"] == {"written_by": {"label": "New"}}, "the first is read"
        assert "secret" not in str(answer), "never the cause's text"
        same_problem(answer, refused)
        assert (await rest(scene, "authors", author)).json()["label"] == "New", "the first stands"


# -- 9: a write transformer that fails or changes what may be read ---------------------------------


def _fails(*_: object) -> None:
    raise RuntimeError("secret")


@REFUSED
@pytest.mark.parametrize("rule", [always_held, _fails], ids=["a refusal", "a crash"])
@pytest.mark.parametrize("act", ["create", "update"])
async def test_a_transformer_that_fails_answers_as_over_rest(act: str, rule: Any) -> None:
    active: list[bool] = []

    def when_active(*args: object) -> None:
        if active:
            rule(*args)

    async with library(toy_args={"write_transformers": {"Book": [when_active]}}) as scene:
        active.append(True)
        await refused_as_rest(scene, act, scene.book_iri, scene.book_etag.strip('"'))


async def test_a_ban_lifted_by_a_transformer_shows_nothing_more_in_that_request() -> None:
    lift: list[Any] = []

    async def lifting(*_: object) -> None:
        if lift:
            scene_, held = lift.pop()
            put = await scene_.http.put(
                f"{scene_.tenant}/grants",
                json=held,
                headers=scene_.headers(ADA, **{"If-Match": scene_.access_etag}),
            )
            assert put.status_code == 200, put.text

    async with library(toy_args={"write_transformers": {"Book": [lifting]}}) as scene:
        author = await made(scene, "authors", HERBERT)
        book = await made(scene, "books", {**DUNE_BODY, "written_by": author})
        held = (await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers(ADA))).json()
        await ban_reading(scene, author)
        version = await current(scene, book)
        lift.append((scene, held))
        answer = await post(
            scene,
            "mutation($id: ID!, $v: String!) {"
            ' updateBook(id: $id, version: $v, set: {label: "l"}) { written_by { label } } }',
            id=book,
            v=version,
        )
        assert not lift, "the transformer ran"
        assert answer["data"] == {"updateBook": {"written_by": None}}, answer


# -- 10: classes the toy does not have -------------------------------------------------------------


async def test_an_update_of_a_class_without_a_path_names_the_stored_sub_class() -> None:
    """Expected ``S``, as a read answers (D-3): P served, K below it with no path, S below K."""
    kit = kit_of(
        """
classes:
  P: {attributes: {id: {identifier: true}, label: {}}}
  K: {is_a: P}
  S: {is_a: K, attributes: {theme: {}}}
""",
        "P",
    )

    class Stored:
        async def write(self, *_: object) -> dict[str, str]:
            return {"id": "urn:s", VERSION_KEY: "v", CLASS_KEY: "S"}

    result: Any = execute(
        build_schema(kit),
        parse('mutation { updateK(id: "urn:s", version: "v", set: {}) { __typename } }'),
        context_value=Stored(),
        field_resolver=_resolve,
    )

    assert (await result).data == {"updateK": {"__typename": "S"}}, "the stored class"


@pytest.mark.parametrize("writes", [False, True])
def test_a_written_class_with_no_slot_to_write_leaves_a_usable_schema(writes: bool) -> None:
    """Expected: the schema builds with writes on as with off, for a class with only its identifier.

    With writes on, ``PInput`` and ``PPatch`` have no field and the service does not start.
    """
    kit = kit_of("classes:\n  P: {attributes: {id: {identifier: true}}}\n", "P", writes=writes)
    assert validate_schema(build_schema(kit)) == [], "an invalid schema answers no request"


# -- 11: texts that look like SPARQL or are no IRI -------------------------------------------------


@pytest.mark.parametrize("text", HOSTILE)
@pytest.mark.parametrize("argument", ["id", "v"])
@pytest.mark.parametrize("act", ["update", "move", "delete"])
async def test_a_hostile_id_or_version_is_refused_and_runs_nothing(
    act: str, argument: str, text: str
) -> None:
    async with library() as scene:
        given = {"id": scene.book_iri, "v": scene.book_etag.strip('"'), argument: text}
        before = await stored_text(scene)
        answer = await post(scene, ACTS[act], **given)
        ((_, slug),) = problems(answer)
        assert slug in {"not-found", "bad-query", "conflict", "invalid-body"}, answer
        assert await stored_text(scene) == before, "nothing run"


@pytest.mark.parametrize("text", [*HOSTILE[:2], "a\nb", '"""'])
async def test_a_hostile_text_in_an_input_is_stored_as_text(text: str) -> None:
    async with library() as scene:
        answer = await post(scene, ACTS["create"], i={**NEW, "label": text})
        iri = answer["data"]["createBook"]["id"]
        assert (await rest(scene, "books", iri)).json()["label"] == text, "as sent"
        assert (await rest(scene, "books", scene.book_iri)).json()["label"] == "Dune", "untouched"
