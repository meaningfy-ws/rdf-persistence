"""Two creates of one prefix in flight, against Fuseki (tenant-prefix-registry D-5; test T7, error E3)."""

import asyncio

import pytest

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import PrefixProblem
from tests.scene import Scene
from tests.toy_service import ADA, assert_problem

pytestmark = pytest.mark.spec("rp-prefix-registry", "A declaration is checked on write")

EPO = "http://data.europa.eu/a4g/ontology#"


async def test_two_creates_of_one_prefix_in_flight_leave_one_declaration(toy, client) -> None:
    scene = await Scene.set_up(toy, client)
    path = f"{scene.tenant}/rp-prefixes"
    body = {"prefix_name": "epo", "namespace_iri": EPO}

    answers = await asyncio.gather(
        *(client.post(path, json=body, headers=scene.headers(ADA)) for _ in range(2))
    )

    assert sorted(a.status_code for a in answers) == [201, 409], "one wins, the other is refused"
    (lost,) = (a for a in answers if a.status_code == 409)
    problem = assert_problem(lost, 409, "prefix-taken", PrefixProblem)
    assert problem.field == "prefix_name", "the taken prefix is named"
    listed = await client.get(path, headers=scene.headers(ADA))
    names = [e["prefix_name"] for e in listed.json()["entries"]]
    assert names == ["epo"], "the tenant holds exactly one declaration of the prefix"
