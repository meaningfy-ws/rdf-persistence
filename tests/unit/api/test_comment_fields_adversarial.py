"""Hostile ``fields`` on the wire: ``POST …/comments`` of the toy service, whose schema declares ``ReviewComment`` (model-extension D-9).

Each row is a body a caller could send. The route answers a problem (422 ``invalid-body``) and stores
nothing, or answers 201 and the value reads back as a literal; it never answers a 500.
"""

import json
from collections.abc import AsyncIterator

import pytest

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ThreadPage
from rdf_persistence.core.domain.media import JSON
from tests.scene import Scene, commenting_rules, grant_role
from tests.toy_service import ToyService, assert_problem

pytestmark = pytest.mark.spec(
    "rp-discussion",
    "A declared extension of the comment adds the consumer's slots",
    "a toolkit field sent as an extension value",
)


@pytest.fixture
async def commenting() -> AsyncIterator[Scene]:
    toy = ToyService(rules=commenting_rules())
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await grant_role(scene, "pat", "reviewer")
        yield scene


async def send(scene: Scene, raw: str):
    return await scene.http.post(
        f"{scene.book}/comments",
        headers=scene.headers("pat", **{"Content-Type": JSON}),
        content=raw,
    )


async def total(scene: Scene) -> int:
    page = await scene.http.get(f"{scene.book}/comments", headers=scene.headers("pat"))
    return ThreadPage.model_validate(page.json()).total


def body(fields: str) -> str:
    return f'{{"body_value": "hi", "fields": {fields}}}'


@pytest.mark.parametrize(
    "fields",
    [
        pytest.param("[]", id="empty-list"),
        pytest.param('""', id="empty-string"),
        pytest.param("0", id="zero"),
        pytest.param("false", id="false"),
        pytest.param('["severity"]', id="list"),
        pytest.param('[{"severity": "major"}]', id="list-of-objects"),
        pytest.param('"severity"', id="string"),
        pytest.param("5", id="number"),
        pytest.param("true", id="true"),
        pytest.param("1.5e308", id="float"),
        pytest.param('{"body_value": "x"}', id="toolkit-key"),
        pytest.param('{"bodyValue": "x"}', id="camel-case-key"),
        pytest.param('{"@type": "x"}', id="json-ld-type"),
        pytest.param('{"id": "urn:x"}', id="id"),
        pytest.param('{"model_config": {}}', id="pydantic-config"),
        pytest.param('{"__class__": "x"}', id="dunder"),
        pytest.param('{"severity": "bogus"}', id="outside-the-enum"),
        pytest.param('{"severity": ["major"]}', id="list-for-scalar"),
        pytest.param('{"severity": {"a": {"b": [1, 2]}}}', id="nested"),
        pytest.param('{"severity": "' + "x" * 50_000 + '"}', id="huge"),
        pytest.param('{"severity": "major", "other": 1}', id="one-good-one-bad"),
        pytest.param('{"severity": "a", "severity": "major", "body_value": "y"}', id="duplicate"),
    ],
)
async def test_a_hostile_fields_is_answered_422_and_stores_nothing(
    commenting: Scene, fields: str
) -> None:
    answer = await send(commenting, body(fields))
    assert_problem(answer, 422, "invalid-body")
    assert await total(commenting) == 0, "nothing was stored"


@pytest.mark.parametrize("fields", ["null", "{}"])
async def test_a_null_or_empty_fields_is_a_plain_comment(commenting: Scene, fields: str) -> None:
    answer = await send(commenting, body(fields))
    assert answer.status_code == 201, answer.text
    assert "severity" not in answer.json(), "a plain comment of the extension's class"


@pytest.mark.parametrize("fields", ['{"severity": null}', '{"severity": "major"}'])
async def test_a_good_value_or_a_null_one_is_answered_and_listed(
    commenting: Scene, fields: str
) -> None:
    answer = await send(commenting, body(fields))
    assert answer.status_code == 201, answer.text
    listed = (
        await commenting.http.get(f"{commenting.book}/comments", headers=commenting.headers("pat"))
    ).json()
    assert listed["comments"][0].get("severity") == json.loads(fields)["severity"]


async def test_a_nonstandard_json_constant_in_fields_is_refused(commenting: Scene) -> None:
    answer = await send(commenting, body('{"severity": NaN}'))
    assert 400 <= answer.status_code < 500, answer.text
    assert await total(commenting) == 0, "nothing was stored"


async def test_a_deeply_nested_fields_is_refused_not_a_crash(commenting: Scene) -> None:
    deep = "[" * 5000 + "]" * 5000
    answer = await send(commenting, body('{"severity": ' + deep + "}"))
    assert 400 <= answer.status_code < 500, answer.status_code
    assert await total(commenting) == 0, "nothing was stored"


async def test_hostile_text_sent_with_a_value_reads_back_as_sent(commenting: Scene) -> None:
    text = 'x" . <urn:evil> <urn:p> "o\n\x00\u2028"""> ; DROP ALL'
    answer = await commenting.http.post(
        f"{commenting.book}/comments",
        json={"body_value": text, "fields": {"severity": "minor"}},
        headers=commenting.headers("pat", **{"Content-Type": JSON}),
    )
    assert answer.status_code == 201, answer.text
    listed = (
        await commenting.http.get(f"{commenting.book}/comments", headers=commenting.headers("pat"))
    ).json()
    assert [(c["body_value"], c["severity"]) for c in listed["comments"]] == [(text, "minor")]
