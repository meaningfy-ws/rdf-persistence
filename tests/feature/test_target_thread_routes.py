"""Steps of ``target_thread_routes.feature``: a thread read and posted by its target's IRI (collaboration-for-clients D-5, D-7)."""

import asyncio

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    Grant,
    Prohibition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.core.domain.media import JSON
from tests.toy import ROLES, graph_of
from tests.toy_service import DUNE_BODY, TENANT_BODY, ToyService, principal_of

BY_IRI = "The router serves a thread by its target's IRI"
READ_AND_POSTED = "A thread is read and posted by its target's IRI"
LIMIT = 4000  # max_body_bytes of the service: room for a tenant and a book, not for a long comment
SPEC_SCENARIOS = {
    "The same thread by IRI": pytest.mark.spec(
        "rp-discussion", READ_AND_POSTED, "the same thread by IRI"
    ),
    "A post by IRI is in the thread of the path": pytest.mark.spec(
        "rp-service-api", BY_IRI, "post by IRI, read on the path"
    ),
    "A post is refused before its body is read": pytest.mark.spec(
        "rp-service-api", BY_IRI, "no annotate, no body read"
    ),
    "Four causes of not found answer alike": [
        pytest.mark.spec(
            "rp-discussion", READ_AND_POSTED, "an unknown IRI and a hidden one answer alike"
        ),
        pytest.mark.spec("rp-service-api", BY_IRI, "a target outside the tenant"),
    ],
    "A target that is missing or repeated is a bad query": pytest.mark.spec(
        "rp-service-api", BY_IRI
    ),
    "A caller who may not read the target is refused as on its own path": pytest.mark.spec(
        "rp-service-api", BY_IRI
    ),
    "The body errors are those of the member route": pytest.mark.spec("rp-service-api", BY_IRI),
    "Declining the comments family declines both routes": pytest.mark.spec(
        "rp-service-api", BY_IRI
    ),
    "A consumer route on the new path stops start-up": pytest.mark.spec("rp-service-api", BY_IRI),
}

scenarios("target_thread_routes.feature")

ADA = "ada"
ROUTE = "rp-comments"


REVIEWER = RoleDefinition(
    role="reviewer", level=RoleLevel.TENANT, actions=[Action.READ, Action.ANNOTATE]
)


def rules() -> AccessRules:
    return AccessRules([*load_role_definitions(ROLES), REVIEWER])


class Run:
    """One service, a tenant of Ada's with books, and the answers last seen."""

    def __init__(self) -> None:
        self.toy = ToyService(rules=rules(), max_body_bytes=LIMIT)
        self.tenant_path = ""
        self.tenant_iri = ""
        self.book = ""  # the path of b1
        self.target = ""  # its IRI
        self.answer: httpx.Response | None = None
        self.answers: list[httpx.Response] = []

    def headers(self, who: str) -> dict[str, str]:
        return self.toy.bearer(who.lower())

    def declining(self) -> None:
        self.toy = ToyService(rules=rules(), max_body_bytes=LIMIT, declined_routes=["comments"])

    @property
    def route(self) -> str:
        return f"{self.tenant_path}/{ROUTE}"


@pytest.fixture
def run() -> Run:
    return Run()


@given("a service that declines comments")
def _declined(run: Run) -> None:
    run.declining()


async def _make(run: Run) -> None:
    await run.toy.kit.tenancy.ensure_system_database()
    async with run.toy.client() as http:
        tenant = await http.post("/libraries", json=TENANT_BODY, headers=run.headers(ADA))
        assert tenant.status_code == 201, tenant.text
        run.tenant_path, run.tenant_iri = tenant.headers["location"], tenant.json()["id"]
        book = await http.post(f"{run.tenant_path}/books", json=DUNE_BODY, headers=run.headers(ADA))
        assert book.status_code == 201, book.text
        run.book, run.target = book.headers["location"], book.json()["id"]


@given("Ada's library holds the book b1")
def _library(run: Run) -> None:
    asyncio.run(_make(run))


async def _set_grants(run: Run, add: list[Grant], bans: list[Prohibition]) -> None:
    async with run.toy.client() as http:
        held = await http.get(f"{run.tenant_path}/grants", headers=run.headers(ADA))
        body = GrantSet.model_validate(held.json())
        new = GrantSet(
            grants=[*(body.grants or []), *add], prohibitions=[*(body.prohibitions or []), *bans]
        )
        put = await http.put(
            f"{run.tenant_path}/grants",
            content=new.model_dump_json(exclude_none=True),
            headers={**run.headers(ADA), "If-Match": held.headers["etag"], "Content-Type": JSON},
        )
        assert put.status_code == 200, put.text


@given(parsers.parse("{person} is granted {role}"))
def _granted(run: Run, person: str, role: str) -> None:
    grant = Grant(assignee=principal_of(person.lower()), target=run.tenant_iri, role=role)
    asyncio.run(_set_grants(run, [grant], []))


@given("read of b1 is prohibited to Rita")
def _prohibited(run: Run) -> None:
    ban = Prohibition(
        assignee=principal_of("rita"), target=graph_of(run.target), action=Action.READ
    )
    asyncio.run(_set_grants(run, [], [ban]))


async def _send(run: Run, method: str, url: str, who: str, **kwargs: object) -> httpx.Response:
    extra = kwargs.pop("headers", {})
    async with run.toy.client() as http:
        return await http.request(method, url, headers={**run.headers(who), **extra}, **kwargs)


def _by_iri(run: Run) -> dict[str, str]:
    return {"target": run.target}


@given(parsers.parse('{person} posts "{text}" to the comments of b1'))
def _posted(run: Run, person: str, text: str) -> None:
    answer = asyncio.run(
        _send(run, "POST", f"{run.book}/comments", person, json={"body_value": text})
    )
    assert answer.status_code == 201, answer.text


@when(parsers.parse("{person} reads the thread of b1 by its IRI"))
def _reads(run: Run, person: str) -> None:
    run.answer = asyncio.run(_send(run, "GET", run.route, person, params=_by_iri(run)))


@when(
    parsers.parse(
        "{person} reads the thread of b1 by its IRI with limit {limit:d} and offset {offset:d}"
    )
)
def _reads_page(run: Run, person: str, limit: int, offset: int) -> None:
    params = {**_by_iri(run), "limit": limit, "offset": offset}
    run.answer = asyncio.run(_send(run, "GET", run.route, person, params=params))


@then(parsers.parse("the answer equals the thread of b1 on its own path for {person}"))
def _equals(run: Run, person: str) -> None:
    own = asyncio.run(_send(run, "GET", f"{run.book}/comments", person))
    assert run.answer is not None
    assert run.answer.status_code == own.status_code, run.answer.text
    assert run.answer.json() == own.json(), "the answer of the member route"
    if own.status_code == 200:
        assert own.json()["total"] == 2, "both comments are listed"


@then(
    parsers.parse(
        "the answer equals the thread of b1 on its own path for {person} with limit {limit:d} and offset {offset:d}"
    )
)
def _equals_page(run: Run, person: str, limit: int, offset: int) -> None:
    own = asyncio.run(
        _send(
            run,
            "GET",
            f"{run.book}/comments",
            person,
            params={"limit": limit, "offset": offset},
        )
    )
    assert run.answer is not None
    assert run.answer.status_code == 200, run.answer.text
    assert run.answer.json() == own.json(), "the page of the member route"
    assert len(own.json()["comments"]) == 1, "the paging was applied"


@when(parsers.parse('{person} posts "{text}" to the thread of b1 by its IRI'))
def _posts(run: Run, person: str, text: str) -> None:
    run.answer = asyncio.run(
        _send(run, "POST", run.route, person, params=_by_iri(run), json={"body_value": text})
    )


@when(parsers.parse("{person} posts a body over the limit to the thread of b1 by its IRI"))
def _posts_big(run: Run, person: str) -> None:
    run.answer = asyncio.run(
        _send(
            run,
            "POST",
            run.route,
            person,
            params=_by_iri(run),
            json={"body_value": "x" * (2 * LIMIT)},
        )
    )


@when(parsers.parse("{person} posts a body that is not JSON to the thread of b1 by its IRI"))
def _posts_text(run: Run, person: str) -> None:
    run.answer = asyncio.run(
        _send(
            run,
            "POST",
            run.route,
            person,
            params=_by_iri(run),
            content=b"hello",
            headers={"Content-Type": "text/plain"},
        )
    )


@when(parsers.parse("{person} posts the body {{}} to the thread of b1 by its IRI"))
def _posts_empty(run: Run, person: str) -> None:
    run.answer = asyncio.run(_send(run, "POST", run.route, person, params=_by_iri(run), json={}))


@when(parsers.parse("the thread is read by each of: {causes}"))
def _reads_each(run: Run, causes: str) -> None:
    targets = {
        "an IRI of another tenant": "https://example.org/libraries/22222222-2222-4222-8222-222222222222/books/1",
        "the tenant itself": run.tenant_iri,
        "a book that is not stored": run.target[:-12] + "0" * 12,
        "the book b1": run.target,
    }
    probes = [cause.split(" with ", 1) for cause in causes.split(", ")]
    assert len(probes) == 4, "the four causes of the matrix"

    async def read_all() -> list[httpx.Response]:
        return [
            await _send(
                run,
                "GET",
                run.route,
                who.split()[0].lower(),
                params={"target": targets[what]},
            )
            for who, what in probes
        ]

    run.answers = asyncio.run(read_all())


@when(parsers.parse("Ada reads the thread by the query {query}"))
def _reads_query(run: Run, query: str) -> None:
    params = [] if query == "none" else [("target", run.target)] * 2
    run.answer = asyncio.run(_send(run, "GET", run.route, ADA, params=params))


@then(parsers.parse("the answer is 201 with the location of the comments of b1"))
def _created_at(run: Run) -> None:
    assert run.answer is not None
    assert run.answer.status_code == 201, run.answer.text
    assert run.answer.headers["location"] == f"{run.book}/comments"


@then(parsers.parse('the thread of b1 on its own path holds "{text}"'))
def _holds(run: Run, text: str) -> None:
    own = asyncio.run(_send(run, "GET", f"{run.book}/comments", ADA))
    assert [c["body_value"] for c in own.json()["comments"]] == [text]


@then(parsers.parse("the answer is {status:d}"))
def _status(run: Run, status: int) -> None:
    assert run.answer is not None
    assert run.answer.status_code == status, run.answer.text


@then("every answer is 404 with one body")
def _all_alike(run: Run) -> None:
    assert [a.status_code for a in run.answers] == [404] * 4
    assert len({a.content for a in run.answers}) == 1, "one body for every cause"


@given("a service that adds its own route on rp-comments")
def _own_route(run: Run) -> None:
    async def own() -> dict:
        return {"mine": True}

    run.toy.app.add_api_route(f"/libraries/{{t}}/{ROUTE}", own, methods=["GET"])


@then("start-up refuses it with the hint to decline comments")
def _refused(run: Run) -> None:
    async def start() -> None:
        async with run.toy.app.router.lifespan_context(run.toy.app):
            pass

    with pytest.raises(ValueError, match="declined_routes") as refused:
        asyncio.run(start())
    assert f"/libraries/{{t}}/{ROUTE}" in str(refused.value)
