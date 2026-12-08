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
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.toolkit_writes import mint_iri
from rdf_persistence.core.domain.exceptions import Forbidden, InvalidBody, NotFound
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from tests.fixtures.library.domain.generated.books import Book
from tests.scene import commenting_rules
from tests.toy_service import ADA, DUNE_BODY, RITA, TENANT_BODY, ToyService, principal_of

THEME = "rp-discussion", "A comment may be anchored to part of its target"
JOINED = "rp-discussion", "A comment may be committed with the aggregate it comments on"
SPEC_SCENARIOS = {
    "A quote in a description": pytest.mark.spec(*THEME, "a quote in a description"),
    "The text changes after the comment": pytest.mark.spec(
        *THEME, "the text changes after the comment"
    ),
    "An anchor the toolkit refuses": pytest.mark.spec(*THEME, "an anchor the toolkit refuses"),
    "A new book and its comment in one commit": pytest.mark.spec(
        *JOINED, "a new aggregate and its comment in one commit"
    ),
    "The commit fails": pytest.mark.spec(*JOINED, "the commit fails"),
    "A caller who may not create": pytest.mark.spec(*JOINED, "a caller who may not create"),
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
        self.commit_refusal: Exception | None = None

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


async def _commit_with_comment(
    run: Run, who: str, new_book: str | None, target: str, *, refuse: bool
) -> None:
    """One unit of work for ``who``: the new book, if any, and, in its ``also`` step, a comment on ``target``."""
    kit = run.toy.kit
    authorised = await kit.require(
        run.toy.bearer(who)["Authorization"], run.tenant_id, Action.ANNOTATE
    )
    caller, access = kit.caller_of(authorised), authorised.caller_access
    async with kit.checked_session(caller, access) as session:
        collaboration = Collaboration(
            session,
            view=kit.view,
            policy=kit.policy,
            iris=kit.iris,
            mapper=kit.mapper,
            models=kit.models,
            listings=kit.listings,
            caller=caller,
            access=access,
        )
        unit = UnitOfWork(session, kit.mapper)
        if new_book is not None:
            iri = run.iris[new_book] = mint_iri(
                kit.view.get_class("Book"), kit.iris, run.tenant_iri
            )
            unit.add(Book(id=iri, label="Dune", description="A new tale."))

        async def also(transaction: Transaction) -> None:
            run.posted = await collaboration.comment(
                run.iris[target], "see this", transaction=transaction
            )
            if refuse:
                raise RuntimeError("the commit is refused")

        await unit.commit(also=also)


def _commit(run: Run, who: str, new_book: str | None, target: str, *, refuse: bool = False) -> None:
    try:
        asyncio.run(_commit_with_comment(run, who, new_book, target, refuse=refuse))
    except (Forbidden, RuntimeError) as refused:
        run.commit_refusal = refused


@given(parsers.re(r"Rita may annotate and read the library but not change it$"))
def _rita(run: Run) -> None:
    async def grant() -> None:
        async with run.toy.client() as http:
            held = await http.get(f"{run.tenant_path}/grants", headers=run.ada)
            body = GrantSet.model_validate(held.json())
            added = Grant(assignee=principal_of(RITA), target=run.tenant_iri, role="reviewer")
            put = await http.put(
                f"{run.tenant_path}/grants",
                content=GrantSet(grants=[*(body.grants or []), added]).model_dump_json(
                    exclude_none=True
                ),
                headers={**run.ada, "If-Match": held.headers["etag"], "Content-Type": JSON},
            )
            assert put.status_code == 200, put.text

    asyncio.run(grant())


@when(
    parsers.re(rf"Ada adds the book {NAME.format('book')} and, in the same commit, comments on it$")
)
def _adds_and_comments(run: Run, book: str) -> None:
    _commit(run, ADA, book, book)


@when(
    parsers.re(
        rf"Ada adds the book {NAME.format('book')} and comments on it in a commit that is refused$"
    )
)
def _adds_and_is_refused(run: Run, book: str) -> None:
    _commit(run, ADA, book, book, refuse=True)


@when(parsers.re(rf"Rita comments on {NAME.format('book')} within her own commit$"))
def _rita_comments(run: Run, book: str) -> None:
    _commit(run, RITA, None, book)


@then(parsers.re(rf"the book {NAME.format('book')} is stored$"))
def _book_stored(run: Run, book: str) -> None:
    assert run.commit_refusal is None, f"the commit went through: {run.commit_refusal}"
    assert asyncio.run(_is_stored(run, book)), "the book is stored"


@then(parsers.re(rf"the book {NAME.format('book')} is not stored$"))
def _book_not_stored(run: Run, book: str) -> None:
    assert isinstance(run.commit_refusal, RuntimeError), "the commit was refused"
    assert not asyncio.run(_is_stored(run, book)), "the book is not stored"


async def _is_stored(run: Run, book: str) -> bool:
    async with run.toy.kit.caller_session(_caller(run), run.tenant_id, Action.READ) as session:
        try:
            await session.get_graph(run.iris[book])
        except NotFound:
            return False
        return True


@then(parsers.re(rf"the thread of {NAME.format('book')} shows the comment$"))
def _shows_posted(run: Run, book: str) -> None:
    assert [c.id for c in asyncio.run(_thread(run, book))] == [run.posted], "the comment is there"


@then(parsers.re(rf"the thread of {NAME.format('book')} is empty$"))
def _thread_empty(run: Run, book: str) -> None:
    assert asyncio.run(_thread(run, book)) == [], "no comment is stored"


@then("the commit is refused as forbidden")
def _forbidden(run: Run) -> None:
    assert isinstance(run.commit_refusal, Forbidden), f"refused as forbidden: {run.commit_refusal}"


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
