"""Steps of ``anchored_comments.feature``: a comment anchored to part of its target book (rp-discussion)."""

import asyncio

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    Anchor,
    Comment,
    TextPositionSelector,
    TextQuoteSelector,
)
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from tests.fixtures.library.domain.generated.books import Book
from tests.scene import commenting_rules
from tests.toy_service import ADA, DUNE_BODY, TENANT_BODY, ToyService, principal_of

THEME = "rp-discussion", "A comment may be anchored to part of its target"
SPEC_SCENARIOS = {
    "A quote in a description": pytest.mark.spec(*THEME, "a quote in a description"),
    "The text changes after the comment": pytest.mark.spec(
        *THEME, "the text changes after the comment"
    ),
    "An anchor the toolkit refuses": pytest.mark.spec(*THEME, "an anchor the toolkit refuses"),
}

scenarios("anchored_comments.feature")

DESCRIPTION = "http://purl.org/dc/terms/description"
NAME = r'"(?P<{}>[^"]+)"'
REASONS = {  # the reason of the feature -> the words the refusal must hold
    "the source": "anchor source",
    "the anchored property": "needs the anchored property",
    "start after end": "start after end",
    "the quoted text": "the quoted text is blank",
    "the reply": "a reply is anchored by the comment it answers",
}


class Run:
    """One service with two books of Ada's library, and what the scenario has seen."""

    def __init__(self) -> None:
        self.toy = ToyService(rules=commenting_rules())
        asyncio.run(self.toy.kit.tenancy.ensure_system_database())
        self.ada = self.toy.bearer(ADA)
        self.tenant_path = ""
        self.tenant_iri = ""
        self.tenant_id = ""
        self.paths: dict[str, str] = {}
        self.iris: dict[str, str] = {}
        self.posted: str | None = None
        self.sent: Anchor | None = None
        self.refusal: InvalidBody | None = None

    def anchors(self, phrase: str, book: str) -> tuple[Anchor, bool]:
        """The anchor a phrase of the feature stands for, and whether it goes on a reply."""
        source = self.iris[book]
        selector = TextQuoteSelector(exact_text="a third")
        return {
            "a source that is another book": (Anchor(has_source=self.iris["b2"]), False),
            "a selector without an anchored property": (
                Anchor(has_source=source, has_selector=selector),
                False,
            ),
            "a position from 5 to 2": (
                Anchor(
                    has_source=source,
                    anchored_property=DESCRIPTION,
                    has_selector=TextPositionSelector(start_position=5, end_position=2),
                ),
                False,
            ),
            "a quote of spaces only": (
                Anchor(
                    has_source=source,
                    anchored_property=DESCRIPTION,
                    has_selector=TextQuoteSelector(exact_text="   "),
                ),
                False,
            ),
            "an anchor on a reply": (Anchor(has_source=source), True),
        }[phrase]


@pytest.fixture
def run() -> Run:
    return Run()


async def _comment(run: Run, book: str, anchor: Anchor | None, reply_to: str | None = None) -> str:
    authorised = await run.toy.kit.require(run.ada["Authorization"], run.tenant_id, Action.ANNOTATE)
    async with run.toy.kit.collaboration(authorised) as collaboration:
        return await collaboration.comment(
            run.iris[book], "see this", anchor=anchor, reply_to=reply_to
        )


async def _thread(run: Run, book: str) -> list[Comment]:
    authorised = await run.toy.kit.require(run.ada["Authorization"], run.tenant_id, Action.READ)
    async with run.toy.kit.collaboration(authorised) as collaboration:
        return await collaboration.thread(run.iris[book])


async def _describe(run: Run, book: str, text: str) -> None:
    async with run.toy.kit.caller_session(_caller(run), run.tenant_id, Action.MODIFY) as session:
        unit = UnitOfWork(session, run.toy.kit.mapper)
        unit.add((await unit.get(Book, run.iris[book])).model_copy(update={"description": text}))
        await unit.commit()


def _caller(run: Run) -> VerifiedCaller:
    return VerifiedCaller(principal=principal_of(ADA), global_roles=None)


def _quote(run: Run, book: str, text: str) -> Anchor:
    return Anchor(
        has_source=run.iris[book],
        anchored_property=DESCRIPTION,
        has_selector=TextQuoteSelector(exact_text=text),
    )


@given(
    parsers.re(
        rf"Ada's library holds the books {NAME.format('first')} and {NAME.format('second')}$"
    )
)
def _library(run: Run, first: str, second: str) -> None:
    async def create() -> None:
        async with run.toy.client() as http:
            tenant = await http.post("/libraries", json=TENANT_BODY, headers=run.ada)
            assert tenant.status_code == 201, tenant.text
            run.tenant_path, run.tenant_iri = tenant.headers["location"], tenant.json()["id"]
            run.tenant_id = run.tenant_path.rsplit("/", 1)[1]
            for name in (first, second):
                book = await http.post(f"{run.tenant_path}/books", json=DUNE_BODY, headers=run.ada)
                assert book.status_code == 201, book.text
                run.paths[name], run.iris[name] = book.headers["location"], book.json()["id"]

    asyncio.run(create())


@given("Ada is also a reviewer of the library")
def _reviewer(run: Run) -> None:
    async def grant() -> None:
        async with run.toy.client() as http:
            held = await http.get(f"{run.tenant_path}/grants", headers=run.ada)
            body = GrantSet.model_validate(held.json())
            added = Grant(assignee=principal_of(ADA), target=run.tenant_iri, role="reviewer")
            put = await http.put(
                f"{run.tenant_path}/grants",
                content=GrantSet(grants=[*(body.grants or []), added]).model_dump_json(
                    exclude_none=True
                ),
                headers={**run.ada, "If-Match": held.headers["etag"], "Content-Type": JSON},
            )
            assert put.status_code == 200, put.text

    asyncio.run(grant())


@given(parsers.re(rf"the description of {NAME.format('book')} reads {NAME.format('text')}$"))
def _description(run: Run, book: str, text: str) -> None:
    asyncio.run(_describe(run, book, text))


@given(
    parsers.re(
        rf"Ada commented on {NAME.format('book')}, anchored to its description with the quote "
        rf"{NAME.format('quote')}$"
    )
)
@when(
    parsers.re(
        rf"Ada comments on {NAME.format('book')}, anchored to its description with the quote "
        rf"{NAME.format('quote')}$"
    )
)
def _comments_with_quote(run: Run, book: str, quote: str) -> None:
    run.sent = _quote(run, book, quote)
    run.posted = asyncio.run(_comment(run, book, run.sent))


@when(
    parsers.re(rf"the description of {NAME.format('book')} is replaced by {NAME.format('text')}$")
)
def _replaced(run: Run, book: str, text: str) -> None:
    asyncio.run(_describe(run, book, text))


@when(parsers.re(rf"Ada comments on {NAME.format('book')} with (?P<phrase>.+)$"))
def _comments_with(run: Run, book: str, phrase: str) -> None:
    anchor, reply = run.anchors(phrase, book)

    async def post() -> None:
        parent = await _comment(run, book, None) if reply else None
        try:
            await _comment(run, book, anchor, parent)
        except InvalidBody as refused:
            run.refusal = refused

    asyncio.run(post())


@then("the comment is stored")
def _stored(run: Run) -> None:
    assert run.posted is not None, "the comment has an IRI"


@then(parsers.re(rf"the thread of {NAME.format('book')} shows the comment with its anchor$"))
def _shows(run: Run, book: str) -> None:
    [seen] = asyncio.run(_thread(run, book))
    assert seen.anchor == run.sent, "the anchor and its quote are as posted"
    assert seen.id == run.posted, "the comment is the one posted"


@then(parsers.re(rf"the target of the comment is {NAME.format('book')}$"))
def _target(run: Run, book: str) -> None:
    [seen] = asyncio.run(_thread(run, book))
    assert seen.has_target == run.iris[book], "the comment is on the book"


@then(parsers.re(r"the comment is refused as an invalid body naming (?P<reason>.+)$"))
def _refused(run: Run, reason: str) -> None:
    assert run.refusal is not None, "the comment was refused"
    assert REASONS[reason] in str(run.refusal), f"the refusal names {reason}: {run.refusal}"


@then(parsers.re(rf"no anchored comment is stored on {NAME.format('book')}$"))
def _none_anchored(run: Run, book: str) -> None:
    anchored = [c for c in asyncio.run(_thread(run, book)) if c.anchor is not None]
    assert anchored == [], "the refusal stored nothing"
