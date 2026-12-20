"""Session.find: the IRIs of the tenant's aggregates of a class whose slots equal given values (PD-6, #60)."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from linkml_runtime.linkml_model.annotations import Annotation
from pydantic import ValidationError

from rdf_persistence import Action, Contains
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.find_filters import filters
from rdf_persistence.persistence.services.generated.rp_persistence_services import Filter
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_TENANT
from tests.fixtures.library.domain.generated.books import Book, Genre
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.fixtures.library.domain.generated.scans import Scan
from tests.toy import ADA, ROLES, TOY_SCHEMA, ban, caller, graph_of, held, role, toy_mapper

pytestmark = pytest.mark.spec("rp-aggregate-store", "A session finds aggregates by slot values")

OTHER_TENANT = "https://example.org/libraries/other"


@pytest.fixture(scope="module")
def listings() -> Listings:
    return Listings(load_schema(TOY_SCHEMA))


def scan_iri(n: int, tenant: str = FAKE_TENANT) -> str:
    return str(DEFAULT_IRIS.aggregate(tenant, "scan", "scans", str(UUID(int=n))))


def book_iri(n: int) -> str:
    return str(DEFAULT_IRIS.aggregate(FAKE_TENANT, "book", "books", str(UUID(int=n))))


async def put_scan(
    session, n: int, file_name: str, tenant: str = FAKE_TENANT, label: str | None = None, **more
) -> str:
    iri = scan_iri(n, tenant)
    model = Scan(id=iri, label=label or f"scan {n}", file_name=file_name, **more)
    await session.add_graph(iri, toy_mapper().to_triples(model))
    return iri


async def put_book(session, n: int, authors: list[str], label: str = "A book") -> str:
    iri = book_iri(n)
    model = Book(id=iri, label=label, description="d", genre=Genre.FICTION, authors=authors)
    await session.add_graph(iri, toy_mapper().to_triples(model))
    return iri


async def test_find_without_listings_says_how_to_get_them():  # T-21
    async with fake_session() as session:
        with pytest.raises(RuntimeError, match="find needs a session opened with listings"):
            await session.find(Scan, file_name="a")


@pytest.mark.spec("rp-aggregate-store", "A session finds aggregates by slot values", "one match")
async def test_find_returns_exactly_the_aggregate_with_the_value(listings):  # T-16
    async with fake_session(listings=listings) as session:
        first = await put_scan(session, 1, "a")
        await put_scan(session, 2, "b")
        assert await session.find(Scan, file_name="a") == [first], (
            "find returns exactly the aggregate with the value"
        )


@pytest.mark.spec(
    "rp-aggregate-store",
    "A session finds aggregates by slot values",
    "other tenants and classes stay out",
)
async def test_find_leaves_out_other_tenants_and_other_classes(listings):  # T-17
    store = FakeStore()
    async with fake_session(store, tenant_iri=OTHER_TENANT, listings=listings) as elsewhere:
        await put_scan(elsewhere, 3, "a", OTHER_TENANT)
    async with fake_session(store, listings=listings) as session:
        await put_book(session, 4, ["X"], label="a")
        mine = await put_scan(session, 1, "x", label="a")
        assert await session.find(Scan, label="a") == [mine], (
            "find leaves out the other tenant and the other class"
        )


@pytest.mark.spec(
    "rp-aggregate-store", "A session finds aggregates by slot values", "an unknown slot"
)
async def test_find_by_an_unknown_slot_is_a_bad_query_naming_slot_and_class(listings):  # T-18
    async with fake_session(listings=listings) as session:
        with pytest.raises(BadQuery, match=r"Scan has no slot 'colour'"):
            await session.find(Scan, colour="red")


@pytest.mark.spec("rp-aggregate-store", "A session finds aggregates by slot values")
@pytest.mark.spec(
    "rp-service-api",
    "A listing filter takes any of several values of one slot",
    "find still needs every value",
)
async def test_find_by_several_values_of_a_slot_needs_them_all(listings):  # T-19
    async with fake_session(listings=listings) as session:
        both = await put_book(session, 1, ["X", "Y"])
        await put_book(session, 2, ["X"])
        await put_book(session, 3, ["Y", "Z"])
        assert await session.find(Book, authors=["X", "Y"]) == [both], (
            "find by several values needs them all"
        )


@pytest.mark.slow
async def test_find_pages_until_every_match_is_collected(listings):  # T-20
    async with fake_session(listings=listings) as session:
        expected = [await put_scan(session, n, "same") for n in range(1, 202)]
        found = await session.find(Scan, file_name="same")
        assert found == sorted(expected), "find pages until every match is collected"


@pytest.mark.spec(
    "rp-aggregate-store", "A session finds aggregates without a value for a slot", "absence"
)
@pytest.mark.spec(
    "rp-aggregate-store",
    "A session finds aggregates without a value for a slot",
    "absence with another filter",
)
async def test_find_by_none_matches_the_aggregates_with_no_value_for_the_slot(listings):  # E9
    async with fake_session(listings=listings) as session:
        bare = await put_scan(session, 1, "a")
        await put_scan(session, 2, "b", media_type="text/plain")
        again = await put_scan(session, 3, "c")
        assert await session.find(Scan, media_type=None) == [bare, again], (
            "None asks for the scans with no media type"
        )
        assert await session.find(Scan, media_type=None, file_name="c") == [again], (
            "None combines with an equality filter"
        )
        assert await session.find(Scan, media_type=None, file_name="b") == [], (
            "an aggregate with a value for the slot is not absent"
        )


@pytest.mark.spec("rp-aggregate-store", "A session finds aggregates without a value for a slot")
async def test_find_by_none_on_a_multivalued_slot_matches_those_with_no_value_at_all(listings):
    async with fake_session(listings=listings) as session:
        await put_book(session, 1, ["X"])
        bare = await put_book(session, 2, [])
        assert await session.find(Book, authors=None) == [bare], "no author at all"


@pytest.mark.spec(
    "rp-aggregate-store",
    "A session finds aggregates without a value for a slot",
    "absence and a value together",
)
@pytest.mark.parametrize("value", [[None, "x"], ["x", None], [None]])
async def test_find_refuses_none_inside_a_list(listings, value):  # E10
    async with fake_session(listings=listings) as session:
        with pytest.raises(ValueError, match="None cannot be combined with values for file_name"):
            await session.find(Scan, file_name=value)


@pytest.mark.spec("rp-aggregate-store", "A session finds aggregates without a value for a slot")
def test_a_none_filter_is_an_absence_filter_with_an_empty_value():
    assert filters({"media_type": None}) == [Filter(slot="media_type", value="", absent=True)], (
        "None is an absent filter, not the text 'None'"
    )


async def test_find_refuses_a_class_that_is_not_an_aggregate_root(listings):
    from tests.fixtures.library.domain.generated.books import Chapter

    async with fake_session(listings=listings) as session:
        with pytest.raises(ValueError, match="Chapter is not an aggregate root with a path"):
            await session.find(Chapter, number=1)


async def test_find_by_a_datetime_uses_the_rdf_lexical_form():  # R2-1
    when = datetime(2026, 11, 9, 8, 30, tzinfo=UTC)
    async with fake_session(listings=Listings(load_schema(TOY_SCHEMA))) as session:
        first = await put_scan(session, 1, "a", uploaded=when)
        await put_scan(session, 2, "a")
        assert await session.find(Scan, uploaded=when) == [first], (
            "find by a datetime matches its lexical form"
        )


@pytest.mark.parametrize(
    ("value", "text"),
    # Class: a boolean (True stands for False)
    [(True, "true"), (Genre.FICTION, Genre.FICTION.value), (3, "3")],
)
def test_a_filter_value_is_its_rdf_lexical_form(value, text):  # R2-1
    assert [f.value for f in filters({"slot": value})] == [text], (
        "the filter value is the lexical form"
    )


async def test_find_refuses_an_empty_list_instead_of_dropping_the_filter(listings):  # R2-7
    async with fake_session(listings=listings) as session:
        await put_book(session, 1, ["X"])
        with pytest.raises(ValueError, match="authors"):
            await session.find(Book, authors=[])


async def test_find_refuses_a_root_kept_in_the_system_database():  # R2-2
    view = load_schema(TOY_SCHEMA)
    access = view.get_class("LibraryAccess")
    for tag, value in {"rp_path": "accesses", "database": "system"}.items():
        access.annotations[tag] = Annotation(tag, value)  # a path, yet in the system database
    async with fake_session(listings=Listings(view)) as session:
        with pytest.raises(ValueError, match="LibraryAccess is not an aggregate root with a path"):
            await session.find(LibraryAccess)


async def test_find_refuses_a_class_that_is_not_in_the_schema(listings):  # R2-2
    class Stranger(Scan):
        pass

    async with fake_session(listings=listings) as session:
        with pytest.raises(ValueError, match="Stranger is not an aggregate root with a path"):
            await session.find(Stranger)


async def test_find_returns_an_aggregate_the_principal_may_not_read(listings):  # PD-6
    async with fake_session(listings=listings) as session:
        iri = await put_scan(session, 1, "a")
        rules = AccessRules(load_role_definitions(ROLES))
        banned = held(role("reader"), bans=[ban(Action.READ, graph_of(iri))])
        assert rules.hidden_graphs(caller(principal=ADA), banned) == [graph_of(iri)], (
            "the aggregate the principal may not read is found, and hidden by the rules"
        )
        assert await session.find(Scan, file_name="a") == [iri], "the session ignores prohibitions"


@pytest.mark.spec(
    "rp-aggregate-store", "A session finds aggregates by slot values", "a substring in any case"
)
async def test_find_by_a_contains_matches_a_substring_in_any_case(listings):  # TC-07 a
    async with fake_session(listings=listings) as session:
        dune = await put_book(session, 1, ["Herbert"], label="Dune")
        await put_book(session, 2, ["Austen"], label="Emma")
        assert await session.find(Book, label=Contains(text="DUNE")) == [dune], (
            "find by a Contains returns the aggregate whose text holds it, in any case"
        )


async def test_find_by_contains_and_a_plain_value_in_a_list_needs_both(listings):  # TC-07 b
    async with fake_session(listings=listings) as session:
        await put_book(session, 1, ["Herbert"], label="Dune")
        await put_book(session, 2, ["Joyce"], label="Ulysses")
        both = await put_book(session, 3, ["Joyce", "Herbert"], label="Mix")
        assert await session.find(Book, authors=[Contains(text="her"), "Joyce"]) == [both], (
            "a list may mix a Contains and a plain value; the aggregate needs both"
        )


def test_a_contains_refuses_a_text_that_is_not_a_string():  # TC-07 c
    with pytest.raises(ValidationError):
        Contains(text=19)


@pytest.mark.spec(
    "rp-aggregate-store",
    "A session finds aggregates by slot values",
    "a substring of a slot that holds no text",
)
async def test_find_by_a_contains_on_a_slot_that_is_not_text_is_a_bad_query(listings):  # TC-07 d
    async with fake_session(listings=listings) as session:
        await put_book(session, 1, ["X"])
        with pytest.raises(BadQuery):
            await session.find(Book, published=Contains(text="19"))


async def test_find_by_an_empty_contains_is_a_bad_query(listings):  # TC-07 e
    async with fake_session(listings=listings) as session:
        await put_book(session, 1, ["X"])
        with pytest.raises(BadQuery):
            await session.find(Book, label=Contains(text=""))


async def test_find_by_a_value_of_an_unknown_type_is_a_bad_query(listings):
    async with fake_session(listings=listings) as session:
        with pytest.raises(BadQuery):
            await session.find(Scan, byte_size="many")
