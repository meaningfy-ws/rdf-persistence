"""Steps of ``comment_extension.feature``: a comment with the toy's severity, through the thread route (rp-discussion)."""

import asyncio

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Grant
from rdf_persistence.core.domain.media import JSON
from tests.scene import commenting_rules
from tests.toy_service import DUNE_BODY, TENANT_BODY, ToyService, assert_problem, principal_of

EXTENSION = "A declared extension of the comment adds the consumer's slots"
SPEC_SCENARIOS = {
    "A severity on a comment": pytest.mark.spec(
        "rp-discussion", EXTENSION, "a severity on a comment"
    ),
    "A toolkit field sent as an extension value": pytest.mark.spec(
        "rp-discussion", EXTENSION, "a toolkit field sent as an extension value"
    ),
}

scenarios("comment_extension.feature")

ADA = "ada"
PAT = "pat"


class Run:
    """One service, and what the scenario has seen of it."""

    def __init__(self) -> None:
        self.toy = ToyService(rules=commenting_rules())
        asyncio.run(self.toy.kit.tenancy.ensure_system_database())
        self.tenant_path = ""
        self.tenant_iri = ""
        self.book = ""
        self.answer: httpx.Response | None = None

    def post(self, body: dict) -> httpx.Response:
        async def send() -> httpx.Response:
            async with self.toy.client() as http:
                return await http.post(
                    f"{self.book}/comments",
                    json=body,
                    headers={**self.toy.bearer(PAT), "Content-Type": JSON},
                )

        return asyncio.run(send())

    def thread(self) -> list[dict]:
        async def read() -> httpx.Response:
            async with self.toy.client() as http:
                return await http.get(f"{self.book}/comments", headers=self.toy.bearer(PAT))

        return asyncio.run(read()).json()["comments"]


@pytest.fixture
def run() -> Run:
    return Run()


@given(parsers.parse('Ada\'s library holds the book "b1"'))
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


@given("Pat is a reviewer of the library")
def _reviewer(run: Run) -> None:
    async def grant() -> None:
        async with run.toy.client() as http:
            headers = run.toy.bearer(ADA)
            held = await http.get(f"{run.tenant_path}/grants", headers=headers)
            body = GrantSet.model_validate(held.json())
            added = Grant(assignee=principal_of(PAT), target=run.tenant_iri, role="reviewer")
            put = await http.put(
                f"{run.tenant_path}/grants",
                content=GrantSet(grants=[*(body.grants or []), added]).model_dump_json(
                    exclude_none=True
                ),
                headers={**headers, "If-Match": held.headers["etag"], "Content-Type": JSON},
            )
            assert put.status_code == 200, put.text

    asyncio.run(grant())


@given('Pat commented on "b1" without a severity')
def _plain_comment(run: Run) -> None:
    assert run.post({"body_value": "Plain"}).status_code == 201, "the first comment is stored"


@when('Pat comments on "b1" with the severity "major"')
def _major(run: Run) -> None:
    run.answer = run.post({"body_value": "Cite this", "fields": {"severity": "major"}})


@when('Pat comments on "b1" with an extension value for the comment\'s text')
def _toolkit_key(run: Run) -> None:
    run.answer = run.post({"body_value": "hi", "fields": {"body_value": "other"}})


@then('the comment is stored with the severity "major"')
def _stored(run: Run) -> None:
    assert run.answer is not None, "nothing was posted"
    assert run.answer.status_code == 201, run.answer.text
    assert run.answer.json()["severity"] == "major", "the answer carries the severity"


@then('the thread of "b1" shows the severity "major" on that comment')
def _shows(run: Run) -> None:
    assert [c.get("severity") for c in run.thread()][-1] == "major", "the new comment's severity"


@then('the thread of "b1" shows no severity on the other comment')
def _shows_none(run: Run) -> None:
    assert "severity" not in run.thread()[0], "the first comment has no severity key"


@then(parsers.parse('the comment is refused as an invalid body naming "{key}"'))
def _refused(run: Run, key: str) -> None:
    assert run.answer is not None, "nothing was posted"
    assert_problem(run.answer, 422, "invalid-body")
    assert key in run.answer.text, "the refusal names the key"


@then('the thread of "b1" is empty')
def _empty(run: Run) -> None:
    assert run.thread() == [], "nothing was stored"
