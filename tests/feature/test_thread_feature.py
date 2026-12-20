"""Steps of ``thread_routes.feature``: the comments on a book, posted and read through the service (rp-service-api)."""

import asyncio

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import AccountSummary
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.access.services.identity import NoIdentity
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ThreadPage
from rdf_persistence.collaboration.domain.generated.rp_discussion import Comment
from rdf_persistence.core.domain.exceptions import IdentityUnavailable
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.testkit import FakeIdentity
from tests.scene import commenting_rules
from tests.toy_service import DUNE_BODY, TENANT_BODY, ToyService, principal_of

THREAD = "The router serves an aggregate's thread"
PAGE = "A thread page carries what a screen needs to render it and its composer"
PAGE_OVER_HTTP = "The thread page names its authors and roles over HTTP"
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
    # D-3, with the error matrix rows E14 and E15
    "A page names its authors, the roles a comment may address and the caller's roles": [
        pytest.mark.spec("rp-discussion", PAGE, "names and roles beside the comments"),
        pytest.mark.spec("rp-service-api", PAGE_OVER_HTTP, "the page over HTTP"),
    ],
    "A page names only the authors of its own comments": pytest.mark.spec(
        "rp-discussion", PAGE, "one call per page"
    ),
    "A caller with no role has no caller roles": pytest.mark.spec("rp-discussion"),
    "A page is served without names when the identity cannot give them": pytest.mark.spec(
        "rp-discussion", PAGE, "the identity provider is down"
    ),
}

scenarios("thread_routes.feature")

ADA = "ada"
NAMES = {"ada": "Ada Lovelace", "pat": "Pat Porter", "rita": "Rita Reader"}


class Run:
    """One service whose roles include a ``reviewer`` who annotates, and what the scenario has seen of it."""

    def __init__(self) -> None:
        self.toy = ToyService(rules=commenting_rules())
        asyncio.run(self.toy.kit.tenancy.ensure_system_database())
        self.tenant_path = ""
        self.tenant_iri = ""
        self.book = ""
        self.answer: httpx.Response | None = None
        self.identity = FakeIdentity([_account(sub) for sub in NAMES])
        self.toy.kit.identity = self.identity

    def headers(self, who: str) -> dict[str, str]:
        return self.toy.bearer(who.lower())


def _account(sub: str) -> AccountSummary:
    return AccountSummary(account_id=sub, user_name=sub, active=True)


@pytest.fixture
def run() -> Run:
    return Run()


@given(parsers.parse("the identity names {who}"))
def _identity_names(run: Run, who: str) -> None:
    named = [] if who == "nobody" else [w.lower() for w in who.split(" and ")]
    run.identity = FakeIdentity(
        [_account(sub) for sub in NAMES], names={sub: NAMES[sub] for sub in named}
    )
    run.toy.kit.identity = run.identity


@given("the identity is down")
def _identity_down(run: Run) -> None:
    run.identity.on("display_names", IdentityUnavailable("down"), times=9)


@given("the identity is not wired")
def _identity_not_wired(run: Run) -> None:
    run.toy.kit.identity = NoIdentity()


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


@given(parsers.parse("{person} may read directly"))
def _read_directly(run: Run, person: str) -> None:
    async def grant() -> None:
        async with run.toy.client() as http:
            held = await http.get(f"{run.tenant_path}/grants", headers=run.headers(ADA))
            body = GrantSet.model_validate(held.json())
            added = Grant(
                assignee=principal_of(person.lower()), target=run.tenant_iri, action=Action.READ
            )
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


@given(parsers.parse('{person} posts "{text}" to the comments of b1'))
@when(parsers.parse('{person} posts "{text}" to the comments of b1'))
def _posts(run: Run, person: str, text: str) -> None:
    run.answer = asyncio.run(_post(run, person, {"body_value": text}))


@when(parsers.parse("{person} reads the comments of b1"))
def _reads(run: Run, person: str) -> None:
    async def read() -> httpx.Response:
        async with run.toy.client() as http:
            return await http.get(f"{run.book}/comments", headers=run.headers(person))

    run.answer = asyncio.run(read())


@when(parsers.parse("{person} reads the comments of b1 with limit {limit:d} and offset {offset:d}"))
def _reads_page(run: Run, person: str, limit: int, offset: int) -> None:
    async def read() -> httpx.Response:
        async with run.toy.client() as http:
            return await http.get(
                f"{run.book}/comments",
                params={"limit": limit, "offset": offset},
                headers=run.headers(person),
            )

    run.answer = asyncio.run(read())


def _page(run: Run) -> ThreadPage:
    assert run.answer is not None, "the thread was read"
    assert run.answer.status_code == 200, run.answer.text
    return ThreadPage.model_validate(run.answer.json())


@then(parsers.parse("the page lists the authors {who}"))
def _authors(run: Run, who: str) -> None:
    wanted = [] if who == "none" else [(principal_of(who.lower()), NAMES[who.lower()])]
    assert [(a.principal, a.display_name) for a in _page(run).authors or []] == wanted


@then(parsers.parse("the page offers the roles {roles}"))
def _offers(run: Run, roles: str) -> None:
    assert _page(run).audience_roles == roles.split(", ")


@then(parsers.parse("the caller holds {roles}"))
def _holds_roles(run: Run, roles: str) -> None:
    wanted = [] if roles == "none" else roles.split(", ")
    assert _page(run).caller_roles == wanted


@then("the identity was asked once")
def _asked_once(run: Run) -> None:
    assert len(run.identity.sent("display_names")) == 1, "one port call for the page"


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
