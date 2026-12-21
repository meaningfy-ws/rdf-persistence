"""The generic delete takes the marked dependents along (spec: rp-service-api, delete-with-referenced D-4).

An auditor X is the root; a result R1 of audit A1 names X through the marked ``checked_by``, and an
audit A2 names X through the unmarked ``led_by``. ``ada`` is the tenant's creator; ``dan`` holds the
right to delete what a test grants him and nothing else.
"""

import shutil
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import InUseProblem
from rdf_persistence.iris.domain.layout import graph_iri
from tests.events_follow import reshape_grants
from tests.scene import Scene
from tests.toy import TOY_SCHEMA
from tests.toy_service import ToyService, assert_problem, principal_of

pytestmark = pytest.mark.spec(
    "rp-service-api", "The generic delete takes the marked dependents along"
)

BODY = {"label": "Item", "description": "An item."}
MARK = "          rp_delete_with_referenced: true\n"


class Audits:
    """A tenant of ``ada`` holding the auditor X, audit A1 and A1's result R1 naming X."""

    def __init__(self, scene: Scene) -> None:
        self.scene, self.http = scene, scene.http
        self.x = self.a1 = self.r1 = ""

    async def set_up(self) -> "Audits":
        self.x = await self.created("auditors")
        self.a1 = await self.created("audits")
        self.r1 = await self.created("audit-results", of_audit=self.a1, checked_by=[self.x])
        return self

    def url(self, iri: str, collection: str) -> str:
        return f"{self.scene.tenant}/{collection}/{iri.rsplit('/', 1)[1]}"

    async def created(self, collection: str, **slots: object) -> str:
        made = await self.http.post(
            f"{self.scene.tenant}/{collection}",
            json={**BODY, **slots},
            headers=self.scene.headers("ada"),
        )
        assert made.status_code == 201, made.text
        return made.json()["id"]

    async def delete(self, who: str, iri: str, collection: str) -> httpx.Response:
        url = self.url(iri, collection)
        etag = (await self.http.get(url, headers=self.scene.headers("ada"))).headers["etag"]
        return await self.http.delete(url, headers=self.scene.headers(who, **{"If-Match": etag}))

    async def exists(self, iri: str, collection: str) -> bool:
        url = self.url(iri, collection)
        return (await self.http.get(url, headers=self.scene.headers("ada"))).status_code == 200

    async def grant_delete(self, who: str, *iris: str) -> None:
        def edit(held: GrantSet) -> GrantSet:
            grants = [
                Grant(assignee=principal_of(who), target=str(graph_iri(i)), action=Action.DELETE)
                for i in iris
            ]
            return GrantSet(grants=[*held.grants, *grants])

        await reshape_grants(self.scene, edit)


@pytest.fixture
async def audits(scene: Scene) -> Audits:
    return await Audits(scene).set_up()


# --- the scenarios of the requirement -----------------------------------------------------------
@pytest.mark.spec(
    "rp-service-api",
    "The generic delete takes the marked dependents along",
    "the route deletes an auditor with its results",
)
@pytest.mark.spec(
    "rp-reverse-references",
    "A marked dependent goes with the root it references",
    "the records go with B",
)
async def test_the_route_deletes_an_auditor_with_its_results(audits: Audits) -> None:
    await audits.grant_delete("dan", audits.x, audits.r1)

    answer = await audits.delete("dan", audits.x, "auditors")

    assert answer.status_code == 204, answer.text
    assert not await audits.exists(audits.x, "auditors"), "the auditor is gone"
    assert not await audits.exists(audits.r1, "audit-results"), "the result is gone"
    assert await audits.exists(audits.a1, "audits"), "the audit remains"


@pytest.mark.spec(
    "rp-service-api",
    "The generic delete takes the marked dependents along",
    "the route refuses without the right on a result",
)
async def test_the_route_refuses_without_the_right_on_a_result(audits: Audits) -> None:
    await audits.grant_delete("dan", audits.x)

    answer = await audits.delete("dan", audits.x, "auditors")

    assert_problem(answer, 403, "forbidden")
    assert audits.r1 not in answer.text, "the result is not named"
    assert await audits.exists(audits.x, "auditors"), "the auditor remains"
    assert await audits.exists(audits.r1, "audit-results"), "the result remains"


@pytest.mark.spec(
    "rp-service-api",
    "The generic delete takes the marked dependents along",
    "the route refuses for an unmarked referrer",
)
async def test_the_route_refuses_for_an_unmarked_referrer(audits: Audits) -> None:
    a2 = await audits.created("audits", led_by=audits.x)

    answer = await audits.delete("ada", audits.x, "auditors")

    body = assert_problem(answer, 409, "in-use", model=InUseProblem)
    assert isinstance(body, InUseProblem), "the body is an in-use problem"
    assert [r.referrer for r in body.referrers or []] == [a2], "only the unmarked referrer is named"
    assert await audits.exists(audits.x, "auditors"), "the auditor remains"
    assert await audits.exists(audits.r1, "audit-results"), "the result remains"


# --- the mark is what makes the difference ------------------------------------------------------
def schema_without_the_mark(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The toy library with the mark taken off ``checked_by`` (the generated classes are the same)."""
    project = tmp_path_factory.mktemp("unmarked") / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    audits = (project / "audits.yaml").read_text()
    assert MARK in audits, "the fixture still marks checked_by"
    (project / "audits.yaml").write_text(audits.replace(MARK, ""))
    return project / "library.yaml"


@asynccontextmanager
async def served(schema: Path) -> AsyncIterator[Audits]:
    toy = ToyService(schema=schema)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Audits(await Scene.set_up(toy, http)).set_up()


async def test_without_the_mark_the_result_refuses_the_delete(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    async with served(schema_without_the_mark(tmp_path_factory)) as audits:
        answer = await audits.delete("ada", audits.x, "auditors")

        assert_problem(answer, 409, "in-use", model=InUseProblem)
        assert await audits.exists(audits.r1, "audit-results"), "the result remains"
