"""Steps of ``toy_service_without_workarounds.feature``: the generic move and history routes, and a signer from a key file, on the toy service with the fakes (rp-service-api, rp-testkit).

Ada is the librarian who makes the library. "Reviewer" is the toy's ``reader`` role: the review workflow the
scenario writes gives ``in_review`` to ``accepted`` and back to it, and the toy's roles file has no reviewer.
"""

import asyncio
from pathlib import Path

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import TransitionPage
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.testkit import TokenSigner
from rdf_persistence.testkit.tokens import file_key
from tests.toy_service import DUNE_BODY, TENANT_BODY, ToyService, assert_problem, principal_of
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS

pytestmark = pytest.mark.spec(
    "rp-testkit", "A test signer's key can be kept in a file", confidence="medium"
)
SPEC_SCENARIOS = {
    "a review story over the generic route": pytest.mark.spec(
        "rp-service-api",
        "The router moves an aggregate along its workflow",
        "a reviewer who may not edit accepts the book",
    ),
    "a move back needs its comment": pytest.mark.spec(
        "rp-service-api",
        "The router moves an aggregate along its workflow",
        "a required comment missing",
    ),
    "a stale ETag": pytest.mark.spec(
        "rp-service-api", "The router moves an aggregate along its workflow", "a stale version"
    ),
    "a client signs with the shared key file": pytest.mark.spec(
        "rp-testkit",
        "A test signer's key can be kept in a file",
        "a server and a client in two processes",
        confidence="medium",
    ),
}

scenarios("toy_service_without_workarounds.feature")

ADA, RITA = "ada", "rita"


class Run:
    """One service whose signer keeps its key in a file, and what the scenario has seen of it so far."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.workflow = folder / "review.workflow.yaml"
        self.workflow.write_text(REVIEW_FOR_REVIEWERS, encoding="utf-8")
        self.key_file = folder / "signing-key.pem"
        self.toy: ToyService
        self.signer: TokenSigner  # the client's signer, in the scenarios of a second signer
        self.tenant_path = ""
        self.tenant_iri = ""
        self.book_path = ""
        self.etag = ""  # the book's current ETag
        self.rita_etag = ""  # the ETag Rita read
        self.answer: httpx.Response | None = None

    def serve(self) -> None:
        """Serve the toy with a signer built from the key file."""
        self.toy = ToyService(workflows=[self.workflow], signing_key=file_key(self.key_file))
        asyncio.run(self.toy.kit.tenancy.ensure_system_database())

    def call(self, method: str, url: str, who: str, **kwargs) -> httpx.Response:
        """One request as ``who`` over HTTP."""
        headers = {**self.toy.bearer(who), **kwargs.pop("headers", {})}

        async def send() -> httpx.Response:
            async with self.toy.client() as http:
                return await http.request(method, url, headers=headers, **kwargs)

        return asyncio.run(send())

    def create_book(self) -> None:
        tenant = self.call("POST", "/libraries", ADA, json=TENANT_BODY)
        assert tenant.status_code == 201, tenant.text
        self.tenant_path, self.tenant_iri = tenant.headers["location"], tenant.json()["id"]
        book = self.call("POST", f"{self.tenant_path}/books", ADA, json=DUNE_BODY)
        assert book.status_code == 201, book.text
        self.book_path, self.etag = book.headers["location"], book.headers["etag"]

    def grant_reviewer(self) -> None:
        held = self.call("GET", f"{self.tenant_path}/grants", ADA)
        body = GrantSet.model_validate(held.json())
        rita = Grant(assignee=principal_of(RITA), target=self.tenant_iri, role="reader")
        put = self.call(
            "PUT",
            f"{self.tenant_path}/grants",
            ADA,
            content=GrantSet(grants=[*(body.grants or []), rita]).model_dump_json(
                exclude_none=True
            ),
            headers={"If-Match": held.headers["etag"], "Content-Type": JSON},
        )
        assert put.status_code == 200, put.text

    def move(self, who: str, state: str, etag: str, comment: str | None = None) -> httpx.Response:
        """Post a move to ``state`` as ``who`` with ``etag``; keep the new ETag when it is made."""
        body = {"target_state": state, **({"comment": comment} if comment else {})}
        self.answer = self.call(
            "POST", f"{self.book_path}/transitions", who, json=body, headers={"If-Match": etag}
        )
        if self.answer.status_code == 200:
            self.etag = self.answer.headers["etag"]
        return self.answer

    def read(self, who: str) -> httpx.Response:
        return self.call("GET", self.book_path, who)

    def state(self) -> str:
        """The workflow state the book is read in, as Ada sees it."""
        status = self.read(ADA).json()["workflow_status"]
        return status.split(":", 1)[1]


@pytest.fixture
def run(tmp_path: Path) -> Run:
    return Run(tmp_path)


@given("the toy library served over the testkit's fakes with the review workflow")
def _workflow_written(run: Run) -> None:
    assert run.workflow.exists(), "the review workflow is written for the scenario"


@given("its token signer built from a key file in a fresh folder")
def _served(run: Run) -> None:
    run.serve()  # the signer of the toy is built with the service, so it is served here


# -- a review story over the generic route --


@given(parsers.parse('Ada created a library and added the book "{name}"'))
def _library_and_book(run: Run, name: str) -> None:
    run.create_book()


@when(parsers.parse('Ada moves the book to "{state}" with the book\'s ETag'))
def _ada_moves(run: Run, state: str) -> None:
    moved = run.move(ADA, state, run.etag)
    assert moved.status_code == 200, moved.text


@when("Ada grants Rita the reviewer role on the library")
def _grant(run: Run) -> None:
    run.grant_reviewer()


@then(parsers.parse('Rita reads the book in "{state}" and her edit of it answers 403'))
def _rita_reads_and_cannot_edit(run: Run, state: str) -> None:
    read = run.read(RITA)
    assert read.status_code == 200, read.text
    assert read.json()["workflow_status"] == f"review:{state}", "Rita reads the book in its state"
    put = run.call(
        "PUT", run.book_path, RITA, json=DUNE_BODY, headers={"If-Match": read.headers["etag"]}
    )
    assert_problem(put, 403, "forbidden")


@then(parsers.parse('{who}\'s move of the book to "{state}" answers {status:d}'))
def _move_answers(run: Run, who: str, state: str, status: int) -> None:
    answer = run.move(who.lower(), state, run.etag)
    assert answer.status_code == status, answer.text


@then(parsers.parse('the book reads as "{state}"'))
def _reads_as(run: Run, state: str) -> None:
    assert run.state() == state, "the book is read in the state it was moved to"


@then(
    parsers.parse(
        'the book\'s history lists the moves to "{first}" by {first_by} and to "{second}" by '
        "{second_by}, in that order"
    )
)
def _history(run: Run, first: str, first_by: str, second: str, second_by: str) -> None:
    listed = run.call("GET", f"{run.book_path}/transitions", ADA)
    assert listed.status_code == 200, listed.text
    moves = TransitionPage.model_validate(listed.json()).transitions
    assert [m.to_state_iri.rsplit("/", 1)[1] for m in moves] == [first, second], (
        "the moves are listed oldest first"
    )
    assert [m.was_associated_with for m in moves] == [
        [principal_of(first_by.lower())],
        [principal_of(second_by.lower())],
    ], "each move names who made it"


# -- a move back needs its comment --


@given(parsers.parse('a book in "{state}" and Rita a reviewer of the library'))
def _book_in_review(run: Run, state: str) -> None:
    run.create_book()
    run.grant_reviewer()
    moved = run.move(ADA, state, run.etag)
    assert moved.status_code == 200, moved.text


@when(parsers.parse('Rita moves it to "{state}" without a comment'))
def _rita_moves_without_comment(run: Run, state: str) -> None:
    run.move(RITA, state, run.etag)


@when(parsers.parse('Rita moves it to "{state}" with the comment "{comment}"'))
def _rita_moves_with_comment(run: Run, state: str, comment: str) -> None:
    run.move(RITA, state, run.etag, comment)


@then(parsers.parse('the answer is {status:d} and the book stays in "{state}"'))
def _answer_and_stays(run: Run, status: int, state: str) -> None:
    assert run.answer is not None, "a move was asked for"
    assert run.answer.status_code == status, run.answer.text
    assert run.state() == state, "nothing was moved"
    assert run.read(ADA).headers["etag"] == run.etag, "nothing was stored"


@then(parsers.parse("the answer is {status:d} and the book's thread holds the comment"))
def _thread(run: Run, status: int) -> None:
    assert run.answer is not None, "a move was asked for"
    assert run.answer.status_code == status, run.answer.text
    book_iri = run.read(ADA).json()["id"]

    async def thread() -> list[str]:
        authorised = await run.toy.kit.require(
            run.toy.bearer(ADA)["Authorization"], run.tenant_path.rsplit("/", 1)[1], Action.READ
        )
        async with run.toy.kit.collaboration(authorised) as collaboration:
            return [c.body_value for c in await collaboration.thread(book_iri)]

    assert asyncio.run(thread()) == ["chapter 3 is missing"], "the comment is in the thread"


# -- a stale ETag --


@given(parsers.parse('a book Ada moved to "{state}" after Rita read it'))
def _moved_after_read(run: Run, state: str) -> None:
    run.create_book()
    run.grant_reviewer()
    read = run.read(RITA)
    assert read.status_code == 200, read.text
    run.rita_etag = read.headers["etag"]
    moved = run.move(ADA, state, run.etag)
    assert moved.status_code == 200, moved.text


@when(parsers.parse('Rita moves it to "{state}" with the ETag she read'))
def _rita_moves_stale(run: Run, state: str) -> None:
    run.move(RITA, state, run.rita_etag)


# -- a client signs with the key file --


@given("a second signer built from the same key file")
def _same_file(run: Run) -> None:
    run.signer = TokenSigner(key=file_key(run.key_file))


@given("a signer built from another key file")
def _other_file(run: Run) -> None:
    run.signer = TokenSigner(key=file_key(run.folder / "another-key.pem"))


@when("it issues a token for Ada")
def _issues(run: Run) -> None:
    token = run.signer.issue(sub=ADA, roles=[])

    async def send() -> httpx.Response:
        async with run.toy.client() as http:
            return await http.get("/libraries", headers={"Authorization": f"Bearer {token}"})

    run.answer = asyncio.run(send())


@then("the service accepts the token and lists Ada's libraries")
def _accepted(run: Run) -> None:
    assert run.answer is not None, "the libraries were listed"
    assert run.answer.status_code == 200, run.answer.text
    assert isinstance(run.answer.json()["items"], list), "the answer is a listing"


@then("the service answers 401")
def _refused(run: Run) -> None:
    assert run.answer is not None, "the libraries were listed"
    assert run.answer.status_code == 401, run.answer.text
