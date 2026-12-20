"""Steps of ``aggregate_history.feature``: the history of a book, asked through the service (rp-service-api)."""

import asyncio

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Grant
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import HistoryPage
from rdf_persistence.core.domain.media import JSON
from tests.toy_service import DUNE_BODY, TENANT_BODY, ToyService, principal_of

HISTORY = "An aggregate's history is served in PROV-O"
SPEC_SCENARIOS = {
    "Who changed a book": pytest.mark.spec("rp-service-api", HISTORY, "who changed a book"),
    "A history request refused": pytest.mark.spec(
        "rp-service-api", HISTORY, "a history request refused"
    ),
}

scenarios("aggregate_history.feature")

ADA = "ada"


class Run:
    """One service, and what the scenario has seen of it."""

    def __init__(self) -> None:
        self.toy = ToyService()
        asyncio.run(self.toy.kit.tenancy.ensure_system_database())
        self.tenant_path = ""
        self.tenant_iri = ""
        self.book = ""
        self.answer: httpx.Response | None = None


@pytest.fixture
def run() -> Run:
    return Run()


@given("Ada's library holds the book b1")
def _library_with_book(run: Run) -> None:
    async def create() -> None:
        async with run.toy.client() as http:
            tenant = await http.post("/libraries", json=TENANT_BODY, headers=run.toy.bearer(ADA))
            assert tenant.status_code == 201, tenant.text
            run.tenant_path, run.tenant_iri = tenant.headers["location"], tenant.json()["id"]
            book = await http.post(
                f"{run.tenant_path}/books", json=DUNE_BODY, headers=run.toy.bearer(ADA)
            )
            assert book.status_code == 201, book.text
            run.book = book.headers["location"]

    asyncio.run(create())


@given(parsers.parse("{person} is granted {role}"))
def _granted(run: Run, person: str, role: str) -> None:
    async def grant() -> None:
        async with run.toy.client() as http:
            headers = run.toy.bearer(ADA)
            held = await http.get(f"{run.tenant_path}/grants", headers=headers)
            body = GrantSet.model_validate(held.json())
            added = Grant(assignee=principal_of(person.lower()), target=run.tenant_iri, role=role)
            put = await http.put(
                f"{run.tenant_path}/grants",
                content=GrantSet(grants=[*(body.grants or []), added]).model_dump_json(
                    exclude_none=True
                ),
                headers={**headers, "If-Match": held.headers["etag"], "Content-Type": JSON},
            )
            assert put.status_code == 200, put.text

    asyncio.run(grant())


@when(parsers.re(r"(?P<person>\w+) asks for the history of b1(?: with (?P<query>\S+))?"))
def _asks(run: Run, person: str, query: str | None) -> None:
    async def ask() -> httpx.Response:
        async with run.toy.client() as http:
            return await http.get(
                f"{run.book}/history?{query or ''}", headers=run.toy.bearer(person.lower())
            )

    run.answer = asyncio.run(ask())


@then(parsers.parse("the answer is {status:d}"))
def _status(run: Run, status: int) -> None:
    assert run.answer is not None, "nothing was asked"
    assert run.answer.status_code == status, run.answer.text


@then(
    parsers.parse(
        "the answer is 200 and holds {count:d} activity, with limit {limit:d} and offset {offset:d}"
    )
)
def _page(run: Run, count: int, limit: int, offset: int) -> None:
    assert run.answer is not None, "nothing was asked"
    assert run.answer.status_code == 200, run.answer.text
    page = HistoryPage.model_validate(run.answer.json())
    assert (len(page.items), page.limit, page.offset) == (count, limit, offset), page
