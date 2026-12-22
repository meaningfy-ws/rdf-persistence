"""Steps of ``kit_api_gaps.feature``: a kit without identity, ``kit.authorise``, a ``Workflows`` given to the kit
(kit-api-gaps DEC-1, DEC-2, DEC-4; tasks 1.3, 2.2, 3.3 per D-3).

Every scenario runs the toy service on the fakes; a scenario that needs a tenant makes it through the HTTP routes.
"""

import asyncio
from collections.abc import Awaitable
from contextlib import AsyncExitStack
from typing import Any

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import (
    AccessRules,
    Action,
    Forbidden,
    IdentityNotWired,
    InvalidBody,
    InvalidWorkflow,
    NotFound,
    UnitOfWork,
    Workflows,
    aggregate_rules,
    load_role_definitions,
    service_view,
)
from rdf_persistence.api import Authorised, ServiceKit
from rdf_persistence.collaboration.services.rule_types import AggregateReader
from rdf_persistence.collaboration.services.workflow_states import state_iri
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.domain import generated
from tests.fixtures.library.domain.generated.books import Book
from tests.scene import Scene, ada_and_mia_are_members, ban_reading, use_roles
from tests.toy import REVIEW_WORKFLOW, ROLES, TOY_MIGRATIONS, TOY_SCHEMA, dune, toy_mapper
from tests.toy_service import ADA, DUNE_BODY, TENANT_BODY, ToyService, principal_of

pytestmark = [
    pytest.mark.spec("rp-service-api", "A consumer authorises a further aggregate by IRI"),
    # ``authorise`` is deprecated for ``authorise_related`` (#1010); the scenarios keep covering it.
    pytest.mark.filterwarnings("ignore:.*authorise_related:DeprecationWarning"),
]
SPEC_SCENARIOS = {
    "a rule and the kit share one set of workflows": pytest.mark.spec(
        "rp-workflow",
        "A service takes workflows already loaded",
        "a rule and the kit share one Workflows",
    ),
    "a worker kit commits as a member": pytest.mark.spec(
        "rp-identity", "A kit may be built without an identity", "a worker kit commits as a member"
    ),
    "an aggregate of another tenant is not found": pytest.mark.spec(
        "rp-service-api",
        "A consumer authorises a further aggregate by IRI",
        "an aggregate of another tenant",
    ),
    "an identity operation on a kit without one": pytest.mark.spec(
        "rp-identity",
        "A kit may be built without an identity",
        "an identity operation on a kit without one",
    ),
    "workflows loaded for another schema stop the service": pytest.mark.spec(
        "rp-workflow", "A service takes workflows already loaded", "a Workflows over another schema"
    ),
}

scenarios("kit_api_gaps.feature")

REFUSED = "a book in review is not edited"
PARTIAL_SCHEMA = TOY_SCHEMA.parent / "partial.yaml"


class Run:
    """One toy service, its scene, and what the scenario has done so far."""

    def __init__(self) -> None:
        self.runner = asyncio.Runner()
        self.stack = AsyncExitStack()
        self.toy = ToyService()
        self.scene: Scene
        self.kit: ServiceKit
        self.checked: Authorised
        self.first = ""
        self.other_book = ""
        self.book = ""
        self.stored: list[str] = []
        self.refused: BaseException | None = None
        self.answer: Authorised | BaseException
        self.flows: Workflows
        self.rule: Any
        self.edit: httpx.Response

    def go[T](self, work: Awaitable[T]) -> T:
        return self.runner.run(work)  # type: ignore[arg-type]

    async def start(self) -> None:
        await self.stack.enter_async_context(self.toy.app.router.lifespan_context(self.toy.app))
        http = await self.stack.enter_async_context(self.toy.client())
        self.scene = await Scene.set_up(self.toy, http)

    def worker_kit(self) -> ServiceKit:
        """A kit over the toy's ports that is given no ``identity=``."""
        return ServiceKit(
            schema=TOY_SCHEMA,
            generated=generated,
            store=self.toy.store,
            files=self.toy.files,
            verifier=self.toy.kit.verifier,
            rules=self.toy.kit.policy.rules,
            settings=self.toy.settings,
            workflows=[REVIEW_WORKFLOW],
            migrations=TOY_MIGRATIONS,
        )

    def authorisation(self, who: str = ADA) -> str:
        return self.scene.headers(who)["Authorization"]

    def tenant_id(self) -> str:
        return self.scene.tenant_iri.rsplit("/", 1)[-1]

    async def take(self) -> Authorised:
        """The member's authorisation on what ``first`` names, as a route holds it."""
        kit, scene = self.toy.kit, self.scene
        if self.first == "a batch of books":
            book_id = scene.book_iri.rsplit("/", 1)[-1]
            return await kit.require_aggregate(
                self.authorisation(), self.tenant_id(), "books", book_id, Action.READ
            )
        return await kit.require(self.authorisation(), self.tenant_id(), Action.READ)

    async def post_book(self, tenant: str) -> str:
        made = await self.scene.http.post(
            f"{tenant}/books", json=DUNE_BODY, headers=self.scene.headers(ADA)
        )
        assert made.status_code == 201, made.text
        return made.json()["id"]

    async def book_of_another_tenant(self) -> str:
        other = await self.scene.http.post(
            "/libraries", json=TENANT_BODY, headers=self.scene.headers(ADA)
        )
        assert other.status_code == 201, other.text
        return await self.post_book(other.headers["location"])

    def close(self) -> None:
        self.go(self.stack.aclose())
        self.runner.close()


@pytest.fixture
def run():
    current = Run()
    yield current
    current.close()


# --- a kit without an identity (DEC-1) ---


@given("a kit built without an identity")
def _worker_kit(run: Run) -> None:
    run.kit = run.worker_kit()


@given("a member of a tenant")
def _member(run: Run) -> None:
    run.go(run.start())
    run.go(ada_and_mia_are_members(run.scene))


@when("a unit of work commits a new book in the tenant as that member")
def _commit_as_member(run: Run) -> None:
    async def commit() -> str:
        iri = str(run.kit.iris.mint_aggregate(run.scene.tenant_iri, "Book", "books"))
        async with run.kit.session(run.scene.tenant_iri, principal_of("mia")) as session:
            work = UnitOfWork(session, toy_mapper())
            work.add(dune(iri, chapters=0))
            await work.commit()
        return iri

    run.book = run.go(commit())


@then("the book is stored")
def _book_stored(run: Run) -> None:
    async def listed() -> list[str]:
        page = await run.scene.http.get(f"{run.scene.tenant}/books", headers=run.scene.headers(ADA))
        assert page.status_code == 200, page.text
        return [item["id"] for item in page.json()["items"]]

    assert run.book in run.go(listed()), "the worker's book is in the tenant's listing"


@when("the consumer lists the accounts through the kit")
def _list_accounts(run: Run) -> None:
    try:
        run.go(run.kit.identity.list_accounts())
    except IdentityNotWired as refusal:
        run.refused = refusal


@then("the kit refuses, naming the missing identity and the operation")
def _names_identity(run: Run) -> None:
    assert isinstance(run.refused, IdentityNotWired), "the kit refused with IdentityNotWired"
    message = str(run.refused)
    assert "identity" in message, f"the message names the missing identity: {message}"
    assert "list_accounts" in message, f"the message names the operation: {message}"


# --- authorise a further aggregate (DEC-2) ---


@given(
    parsers.re(r"a member holding an authorisation on (?P<first>the tenant|a batch of books)"),
)
def _holding(run: Run, first: str) -> None:
    run.go(run.start())
    run.first = first
    run.checked = run.go(run.take())


@given("a member holding an authorisation on one tenant")
def _holding_one_tenant(run: Run) -> None:
    _holding(run, "the tenant")


@given(parsers.parse("another book of the tenant on which the member {rule}"))
def _another_book(run: Run, rule: str) -> None:
    run.other_book = run.go(run.post_book(run.scene.tenant))
    match rule:
        case "may read":
            pass
        case "is prohibited from reading":
            run.go(ban_reading(run.scene, run.other_book))
            run.checked = run.go(run.take())  # taken afresh: the snapshot sees the prohibition
        case "has no grant and no role":
            use_roles(run.scene, [])  # the authorisation was taken before the roles went
        case _:
            raise AssertionError(f"no rule is written for: {rule}")


@when("the consumer authorises reading that book under the same authorisation")
def _authorise_other(run: Run) -> None:
    _authorise(run, run.other_book)


@when("the consumer authorises reading a book of another tenant")
def _authorise_foreign(run: Run) -> None:
    _authorise(run, run.go(run.book_of_another_tenant()))


def _authorise(run: Run, iri: str) -> None:
    run.book = iri
    try:
        run.answer = run.toy.kit.authorise(run.checked, iri, Action.READ)
    except (Forbidden, NotFound) as refusal:
        run.answer = refusal


@then(parsers.parse("the answer is {answer}"))
def _answer(run: Run, answer: str) -> None:
    got = run.answer
    match answer:
        case "an authorisation whose target is the book":
            assert isinstance(got, Authorised), f"an authorisation, not {got!r}"
            assert got.checked_target == run.book, "the target is the book authorised"
        case "forbidden":
            assert isinstance(got, Forbidden), f"forbidden, not {got!r}"
        case "not found":
            assert isinstance(got, NotFound), f"not found, not {got!r}"
        case _:
            raise AssertionError(f"no answer is written for: {answer}")


# --- one set of workflows for a rule and the kit (DEC-4) ---


@given("the workflows loaded once from the service's files")
def _flows(run: Run) -> None:
    rules = AccessRules(load_role_definitions(ROLES))
    run.flows = Workflows.from_files([REVIEW_WORKFLOW], service_view(TOY_SCHEMA), rules)


@given(
    parsers.parse(
        'a rule that refuses the edit of a book in state "{state}", holding the review workflow'
    )
)
def _rule(run: Run, state: str) -> None:
    flows = run.flows
    workflow = flows.for_class("Book")
    assert workflow is not None, "the books follow the review workflow"
    held = state_iri(workflow, state)

    def refuse_in_state(old: Any, new: Any, who: Any, reader: AggregateReader) -> None:
        if old is not None and old.workflow_status == held:
            raise InvalidBody(REFUSED)

    run.rule = refuse_in_state


@when("the service is built with those workflows")
def _service_with_flows(run: Run) -> None:
    run.toy = ToyService(
        aggregate_validators=dict([aggregate_rules(Book, run.rule)]),
        workflows=run.flows,
    )
    assert run.toy.kit.workflows is run.flows, "the kit keeps the very object the rule holds"
    run.go(run.start())


@when(parsers.parse('a librarian moves a book from "{start}" to "{end}"'))
def _move(run: Run, start: str, end: str) -> None:
    async def move() -> None:
        kit, scene = run.toy.kit, run.scene
        checked = await kit.require(run.authorisation(), run.tenant_id(), Action.READ)
        async with kit.session(scene.tenant_iri, principal_of(ADA)) as session:
            version = (await session.get_graph(scene.book_iri))[2]
        async with kit.collaboration(checked) as collaboration:
            await collaboration.transition(scene.book_iri, end, if_version=version)

    run.go(move())


@when("the writer edits the book")
def _edit(run: Run) -> None:
    async def edit() -> httpx.Response:
        scene = run.scene
        stored = await scene.http.get(scene.book, headers=scene.headers(ADA))
        assert stored.status_code == 200, stored.text
        return await scene.http.put(
            scene.book,
            json={**DUNE_BODY, "label": "Dune, revised"},
            headers=scene.headers(ADA, **{"If-Match": stored.headers["etag"]}),
        )

    run.edit = run.go(edit())


@then("the edit is refused by the rule")
def _edit_refused(run: Run) -> None:
    assert run.edit.status_code == 422, run.edit.text
    assert REFUSED in run.edit.text, "the rule's message is the answer's"


# --- workflows of another schema stop the service ---


@given("workflows loaded over a schema in which books follow no workflow")
def _flows_of_another_schema(run: Run) -> None:
    rules = AccessRules(load_role_definitions(ROLES))
    run.flows = Workflows.from_files([REVIEW_WORKFLOW], load_schema(PARTIAL_SCHEMA), rules)


@when("the service is built with them")
def _build_with_them(run: Run) -> None:
    try:
        ToyService(workflows=run.flows)
    except InvalidWorkflow as failure:
        run.refused = failure


@then("building it fails, naming the book class")
def _build_fails(run: Run) -> None:
    assert isinstance(run.refused, InvalidWorkflow), "building stopped with InvalidWorkflow"
    assert "Book" in str(run.refused), f"the message names the book class: {run.refused}"
