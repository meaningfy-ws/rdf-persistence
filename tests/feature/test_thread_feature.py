"""Steps of ``thread_routes.feature``: the comments on a book, posted and read through the service (rp-service-api)."""

import asyncio

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Grant
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ThreadPage
from rdf_persistence.collaboration.domain.generated.rp_discussion import Comment
from rdf_persistence.core.domain.media import JSON
from tests.scene import commenting_rules
from tests.toy_service import DUNE_BODY, TENANT_BODY, ToyService, principal_of

THREAD = "The router serves an aggregate's thread"
SPEC_SCENARIOS = {
    "A reviewer comments on a book": pytest.mark.spec(
        "rp-service-api", THREAD, "a reviewer comments on a book"
    ),
    "A reader may not comment": pytest.mark.spec(
        "rp-service-api", THREAD, "a reader may not comment"
    ),
    "An audience hides a comment from the thread": pytest.mark.spec(
        "rp-service-api", THREAD, "an audience hides a comment from the thread"
    ),
}

scenarios("thread_routes.feature")

ADA = "ada"


class Run:
    """One service whose roles include a ``reviewer`` who annotates, and what the scenario has seen of it."""

    def __init__(self) -> None:
        self.toy = ToyService(rules=commenting_rules())
        asyncio.run(self.toy.kit.tenancy.ensure_system_database())
        self.tenant_path = ""
        self.tenant_iri = ""
        self.book = ""
        self.answer: httpx.Response | None = None

    def headers(self, who: str) -> dict[str, str]:
        return self.toy.bearer(who.lower())


@pytest.fixture
def run() -> Run:
    return Run()


@given("Ada's library holds the book b1")
def _library_with_book(run: Run) -> None:
    async def create() -> None:
        async with run.toy.client() as http:
            tenant = await http.post("/libraries", json=TENANT_BODY, headers=run.headers(ADA))
            assert tenant.status_code == 201, tenant.text
            run.tenant_path, run.tenant_iri = tenant.headers["location"], tenant.json()["id"]
            book = await http.post(
                f"{run.tenant_path}/books", json=DUNE_BODY, headers=run.headers(ADA)
            )
            assert book.status_code == 201, book.text
            run.book = book.headers["location"]

    asyncio.run(create())


@given(parsers.parse("{person} is granted {role}"))
def _granted(run: Run, person: str, role: str) -> None:
    async def grant() -> None:
        async with run.toy.client() as http:
            held = await http.get(f"{run.tenant_path}/grants", headers=run.headers(ADA))
            body = GrantSet.model_validate(held.json())
            added = Grant(assignee=principal_of(person.lower()), target=run.tenant_iri, role=role)
            put = await http.put(
                f"{run.tenant_path}/grants",
                content=GrantSet(grants=[*(body.grants or []), added]).model_dump_json(
                    exclude_none=True
                ),
                headers={
                    **run.headers(ADA),
                    "If-Match": held.headers["etag"],
                    "Content-Type": JSON,
                },
            )
            assert put.status_code == 200, put.text

    asyncio.run(grant())


async def _post(run: Run, person: str, body: dict) -> httpx.Response:
    async with run.toy.client() as http:
        return await http.post(f"{run.book}/comments", json=body, headers=run.headers(person))


@given(parsers.parse('{person} posts "{text}" to the comments of b1 with audience {audience}'))
def _posted_for(run: Run, person: str, text: str, audience: str) -> None:
    body = {"body_value": text, "comment_audience": [audience]}
    answer = asyncio.run(_post(run, person, body))
    assert answer.status_code == 201, answer.text


@when(parsers.parse('{person} posts "{text}" to the comments of b1'))
def _posts(run: Run, person: str, text: str) -> None:
    run.answer = asyncio.run(_post(run, person, {"body_value": text}))


@when(parsers.parse("{person} reads the comments of b1"))
def _reads(run: Run, person: str) -> None:
    async def read() -> httpx.Response:
        async with run.toy.client() as http:
            return await http.get(f"{run.book}/comments", headers=run.headers(person))

    run.answer = asyncio.run(read())


@then(parsers.parse('the answer is 201 and holds the comment "{text}"'))
def _created(run: Run, text: str) -> None:
    assert run.answer is not None, "the comment was posted"
    assert run.answer.status_code == 201, run.answer.text
    assert Comment.model_validate(run.answer.json()).body_value == text, "the stored comment"
    assert run.answer.headers["location"] == f"{run.book}/comments", "its Location is the thread"


@then(parsers.parse("the answer is {status:d}"))
def _refused(run: Run, status: int) -> None:
    assert run.answer is not None, "the comment was posted"
    assert run.answer.status_code == status, run.answer.text


@then(parsers.parse("the page holds {seen}"))
def _holds(run: Run, seen: str) -> None:
    assert run.answer is not None, "the thread was read"
    assert run.answer.status_code == 200, run.answer.text
    page = ThreadPage.model_validate(run.answer.json())
    wanted = [] if seen == "none" else [seen.strip('"')]
    assert [c.body_value for c in page.comments] == wanted, "the comments the caller sees"
