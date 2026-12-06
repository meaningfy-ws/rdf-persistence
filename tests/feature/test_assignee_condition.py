"""Steps of ``assignee_condition.feature``: a role that holds for assignees only, through REST and a caller's session (rp-access)."""

import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import AccessRules, GrantSet, load_role_definitions
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.core.domain.exceptions import Forbidden
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import ASSIGNED_REVIEWER, REVIEW_WORKFLOW, ROLES
from tests.toy_service import ADA, DUNE_BODY, TENANT_BODY, ToyService, principal_of

THEME = "rp-access", "A role may hold only for the aggregate's assignees"
SPEC_SCENARIOS = {
    "only the assignee approves through the REST route": pytest.mark.spec(
        *THEME, "only the assignee approves"
    ),
    "only the assignee approves through a caller's session": pytest.mark.spec(
        *THEME, "only the assignee approves"
    ),
    "roles held name the condition": pytest.mark.spec(*THEME, "roles held name the condition"),
}

scenarios("assignee_condition.feature")

NAME = r'"(?P<{}>[^"]+)"'


class Run:
    """One service whose review edge names the assignee-only role, and what the scenario has seen."""

    def __init__(self, folder: Path) -> None:
        edited = yaml.safe_load(REVIEW_WORKFLOW.read_text(encoding="utf-8"))
        edited["assignable"] = True
        edited["workflow_transitions"][0]["transition_roles"] = ["reviewer"]
        path = folder / "assignee.workflow.yaml"
        path.write_text(yaml.safe_dump(edited), encoding="utf-8")
        rules = AccessRules([*load_role_definitions(ROLES), ASSIGNED_REVIEWER])
        self.toy = ToyService(workflows=[path], rules=rules)
        asyncio.run(self.toy.kit.tenancy.ensure_system_database())
        self.ada = self.toy.bearer(ADA)
        self.tenant_path = ""
        self.tenant_iri = ""
        self.book_path = ""
        self.book_iri = ""
        self.answers: list[int] = []
        self.refused: list[bool] = []
        self.read: dict[str, dict[str, str]] = {}  # person -> the Held-Roles and Allowed-Actions

    @property
    def tenant_id(self) -> str:
        return self.tenant_path.rsplit("/", 1)[1]

    def caller(self, name: str) -> VerifiedCaller:
        return VerifiedCaller(principal=principal_of(name.lower()), global_roles=None)


@pytest.fixture
def run(tmp_path: Path) -> Iterator[Run]:
    yield Run(tmp_path)


@given(
    parsers.re(
        rf"a library whose workflow edge to {NAME.format('state')} names the assignee-only role "
        rf"{NAME.format('role')}$"
    )
)
def _library(run: Run, state: str, role: str) -> None:
    async def create() -> None:
        async with run.toy.client() as http:
            tenant = await http.post("/libraries", json=TENANT_BODY, headers=run.ada)
            assert tenant.status_code == 201, tenant.text
            run.tenant_path, run.tenant_iri = tenant.headers["location"], tenant.json()["id"]
            book = await http.post(f"{run.tenant_path}/books", json=DUNE_BODY, headers=run.ada)
            assert book.status_code == 201, book.text
            run.book_path, run.book_iri = book.headers["location"], book.json()["id"]

    asyncio.run(create())


@given("Pia and Pol are readers and reviewers of the library")
def _grants(run: Run) -> None:
    async def grant() -> None:
        async with run.toy.client() as http:
            held = await http.get(f"{run.tenant_path}/grants", headers=run.ada)
            body = GrantSet.model_validate(held.json())
            added = [
                Grant(assignee=principal_of(who), target=run.tenant_iri, role=role)
                for who in ("pia", "pol")
                for role in ("reader", "reviewer")
            ]
            put = await http.put(
                f"{run.tenant_path}/grants",
                content=GrantSet(grants=[*(body.grants or []), *added]).model_dump_json(
                    exclude_none=True
                ),
                headers={**run.ada, "If-Match": held.headers["etag"], "Content-Type": JSON},
            )
            assert put.status_code == 200, put.text

    asyncio.run(grant())


@given(parsers.re(rf"the book {NAME.format('book')} is assigned to Pia$"))
def _assign(run: Run, book: str) -> None:
    async def assign() -> None:
        async with run.toy.client() as http:
            current = await http.get(run.book_path, headers=run.ada)
        authorised = await run.toy.kit.require(
            run.ada["Authorization"], run.tenant_id, Action.MODIFY
        )
        async with run.toy.kit.collaboration(authorised) as collaboration:
            await collaboration.assign(
                run.book_iri,
                [principal_of("pia")],
                if_version=current.headers["etag"].strip('"'),
            )

    asyncio.run(assign())


@when(
    parsers.re(
        rf"Pol, then Pia, move the book {NAME.format('book')} to {NAME.format('state')} "
        r"through the REST route$"
    )
)
def _rest_moves(run: Run, book: str, state: str) -> None:
    async def move() -> None:
        async with run.toy.client() as http:
            for who in (
                "pol",
                "pia",
            ):  # a refused move leaves the state, so Pia's still has its edge
                headers = run.toy.bearer(who)
                current = await http.get(run.book_path, headers=headers)
                sent = await http.post(
                    f"{run.book_path}/transitions",
                    json={"target_state": state},
                    headers={**headers, "If-Match": current.headers["etag"]},
                )
                run.answers.append(sent.status_code)

    asyncio.run(move())


@when(
    parsers.re(
        rf"a session opened for Pia, then one for Pol, changes the book {NAME.format('book')}$"
    )
)
def _session_changes(run: Run, book: str) -> None:
    async def change(who: str) -> None:
        async with run.toy.kit.caller_session(run.caller(who), run.tenant_id) as session:
            unit = UnitOfWork(session, run.toy.kit.mapper)
            changed = (await unit.get(Book, run.book_iri)).model_copy(update={"label": who})
            unit.add(changed)
            await unit.commit()

    async def both() -> None:
        for who in ("pia", "pol"):
            try:
                await change(who)
                run.refused.append(False)
            except Forbidden:
                run.refused.append(True)

    asyncio.run(both())


@when(parsers.re(rf"Pia and Pol read the book {NAME.format('book')} through the REST route$"))
def _rest_reads(run: Run, book: str) -> None:
    async def read() -> None:
        async with run.toy.client() as http:
            for who in ("pia", "pol"):
                got = await http.get(run.book_path, headers=run.toy.bearer(who))
                assert got.status_code == 200, got.text
                run.read[who] = {
                    "roles": got.headers["held-roles"],
                    "actions": got.headers["allowed-actions"],
                }

    asyncio.run(read())


@then("the answers are 403 and 200")
def _answers(run: Run) -> None:
    assert run.answers == [403, 200], "the other reviewer is refused; the assignee moves the book"


@then("the change by Pia is stored and the change by Pol is refused as forbidden")
def _changes(run: Run) -> None:
    assert run.refused == [False, True], "Pia's change commits; Pol's is refused"

    async def label() -> str:
        async with run.toy.kit.session(run.tenant_iri, principal_of(ADA)) as session:
            return (await UnitOfWork(session, run.toy.kit.mapper).get(Book, run.book_iri)).label

    assert asyncio.run(label()) == "pia", "only Pia's change is stored"


@then(parsers.re(rf"Pia's Held-Roles name {NAME.format('role')} and Pol's do not$"))
def _held_roles(run: Run, role: str) -> None:
    assert role in run.read["pia"]["roles"].split(","), "the assignee holds the role"
    assert role not in run.read["pol"]["roles"].split(","), "the other reviewer does not"


@then(parsers.re(rf"Pia's Allowed-Actions name {NAME.format('action')} and Pol's do not$"))
def _allowed_actions(run: Run, action: str) -> None:
    assert action in run.read["pia"]["actions"].replace(" ", "").split(","), "the assignee may"
    assert action not in run.read["pol"]["actions"].replace(" ", "").split(","), "the other may not"
