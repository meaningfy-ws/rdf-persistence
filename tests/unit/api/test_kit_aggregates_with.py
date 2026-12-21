"""``ServiceKit.aggregates_with``: the public read of aggregates by slot value (catalogue-port D-15, DEC-7)."""

from contextlib import aclosing

import pytest

from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api import Authorised
from rdf_persistence.core.domain.exceptions import BadQuery, NotFound
from tests.fixtures.library.domain.generated.books import Book, Magazine, SpecialIssue
from tests.scene import Scene, ban_reading
from tests.toy_service import principal_of
from tests.unit.api.aggregates_with_scene import author_at, book_at, share_a_chapter
from tests.unit.api.subclass_issue import store

pytestmark = pytest.mark.spec("rp-catalogue", "Aggregates are read by slot value")


async def checked_for(scene: Scene, who: str = "ada") -> Authorised:
    tenant_id = scene.tenant_iri.rsplit("/", 1)[-1]
    return await scene.service.kit.require(
        scene.headers(who)["Authorization"], tenant_id, Action.READ
    )


async def read_books(scene: Scene, who: str = "ada", **equals: object) -> list[Book]:
    checked = await checked_for(scene, who)
    return [book async for book in scene.service.kit.aggregates_with(checked, Book, **equals)]


async def library(scene: Scene) -> tuple[str, list[str]]:
    """Books b1 and b2 by author A and b3 by author B: A's IRI and the books' IRIs."""
    toy, http, tenant = scene.service, scene.http, scene.tenant
    a = await author_at(http, toy, tenant, "A")
    b = await author_at(http, toy, tenant, "B")
    books = [await book_at(http, toy, tenant, f"b{n}", a if n < 3 else b) for n in (1, 2, 3)]
    return a, books


async def test_two_aggregates_sharing_a_subject_each_keep_it(scene) -> None:
    """RISK-11: a subject stored in two aggregates' graphs goes to each of them, not to one only."""
    a, books = await library(scene)
    chapter = await share_a_chapter(scene.service.kit, scene.tenant_iri, books[0], books[1])
    found = await read_books(scene, written_by=a)
    assert [book.id for book in found] == sorted(books[:2]), "both books of A, in IRI order"
    for book in found:
        assert chapter in {part.id for part in book.chapters or []}, (
            f"{book.label} keeps the chapter it shares"
        )


@pytest.mark.spec("rp-catalogue", "Aggregates are read by slot value", "the books of an author")
async def test_the_books_of_an_author_are_answered_as_generated_books_in_iri_order(scene) -> None:
    a, books = await library(scene)
    found = await read_books(scene, written_by=a)
    assert all(isinstance(book, Book) for book in found), "each is a Book"
    assert [book.id for book in found] == sorted(books[:2]), "b1 and b2, in IRI order; b3 is B's"


@pytest.mark.spec("rp-catalogue", "Aggregates are read by slot value", "a hidden book is left out")
async def test_a_book_a_prohibition_hides_is_left_out(scene) -> None:
    a, books = await library(scene)
    await ban_reading(scene, books[1])
    found = await read_books(scene, written_by=a)
    assert [book.id for book in found] == [books[0]], "b1 only: b2 is hidden from the caller"


@pytest.mark.spec("rp-catalogue", "Aggregates are read by slot value", "an outsider is refused")
async def test_a_caller_without_read_on_the_tenant_is_refused_and_given_no_book(scene) -> None:
    a, _ = await library(scene)
    outsider = (await checked_for(scene)).model_copy(update={"principal": principal_of("omar")})
    seen: list[Book] = []
    with pytest.raises(NotFound):
        async for book in scene.service.kit.aggregates_with(outsider, Book, written_by=a):
            seen.append(book)
    assert seen == [], "no book is given"


@pytest.mark.spec("rp-catalogue", "Aggregates are read by slot value", "an unknown slot")
async def test_a_name_that_is_not_a_listable_slot_is_refused_naming_slot_and_class(scene) -> None:
    await library(scene)
    with pytest.raises(BadQuery, match=r"Book.*colour|colour.*Book"):
        await read_books(scene, colour="red")


async def test_a_stored_subclass_of_the_family_is_decoded_as_its_own_class(scene) -> None:
    """D-33 S1-1: a special issue read through its parent keeps the slot only the subclass has."""
    await store(scene, "SpecialIssue", {"label": "Winter", "theme": "snow"})
    await store(scene, "Magazine", {"label": "Plain"})
    checked = await checked_for(scene)
    found = [m async for m in scene.service.kit.aggregates_with(checked, Magazine)]
    by_label = {m.label: m for m in found}
    assert isinstance(by_label["Winter"], SpecialIssue), "the subclass is decoded as itself"
    assert getattr(by_label["Winter"], "theme", None) == "snow", "its own slot survives"
    assert type(by_label["Plain"]) is Magazine, "a plain magazine stays a Magazine"


class SessionWatch:
    """Stands in for ``kit.checked_session`` (a public attribute the part reads at call time) and counts exits."""

    def __init__(self, opened) -> None:
        self.opened = opened
        self.exits = 0

    def __call__(self, caller, access):
        watch = self

        class Watched:
            async def __aenter__(self):
                self.inner = watch.opened(caller, access)
                return await self.inner.__aenter__()

            async def __aexit__(self, *exc):
                watch.exits += 1
                return await self.inner.__aexit__(*exc)

        return Watched()


async def test_stopping_early_closes_the_session_before_aclose_returns(scene) -> None:
    """DD-11: ``aclose()`` on the face closes the part's generator, so its checked session closes there."""
    a, _ = await library(scene)
    kit = scene.service.kit
    watch = SessionWatch(kit.checked_session)
    kit.checked_session = watch  # the part reads it at call time (D-2)
    reading = kit.aggregates_with(await checked_for(scene), Book, written_by=a)
    await anext(reading)
    assert watch.exits == 0, "the session is still open after the first item"
    await reading.aclose()
    assert watch.exits == 1, "the session closed before aclose() returned"


@pytest.mark.spec("rp-catalogue", "Aggregates are read by slot value", "a read stopped early")
async def test_aclosing_the_face_closes_the_session_before_the_with_exits(scene) -> None:
    """TC-5.7a (#888): the face is an ``AsyncGenerator``, so ``aclosing`` type-checks and closes it on a break."""
    a, _ = await library(scene)
    kit = scene.service.kit
    watch = SessionWatch(kit.checked_session)
    kit.checked_session = watch  # the part reads it at call time (D-2)
    async with aclosing(kit.aggregates_with(await checked_for(scene), Book, written_by=a)) as books:
        async for _book in books:
            break
        assert watch.exits == 0, "the session is still open inside the with"
    assert watch.exits == 1, "the session closed before the async with exited"
