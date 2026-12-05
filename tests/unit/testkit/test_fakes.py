"""A consumer's domain service tested with the fakes and no network (rp-testkit: a unit test of a domain service)."""

import contextvars
import socket
from collections.abc import AsyncIterator

import pytest

from rdf_persistence import Conflict, Principal, Session, UnitOfWork
from rdf_persistence.core.domain.exceptions import BadQuery, DatabaseGone, InvalidIri, NotFound
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.served_structure import iri_types
from rdf_persistence.testkit import FakeStore, fake_session, no_network  # noqa: F401  (fixture)
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import ADA, SETTINGS, TENANT, TOY_SCHEMA, book_iri, dune, toy_mapper
from tests.toy_service import EXAMPLE_POLICY

pytestmark = pytest.mark.spec("rp-testkit", "Consumers test without servers")

BEN = "https://example.org/people/ben"


async def rename(session: Session, iri: str, label: str) -> None:
    """A consumer's domain service: change a book's label, through the unit of work."""
    work = UnitOfWork(session, toy_mapper())
    book = await work.get(Book, iri)
    book.label = label
    work.add(book)
    await work.commit()


async def read(session: Session, iri: str) -> Book:
    return await UnitOfWork(session, toy_mapper()).get(Book, iri)


@pytest.mark.spec("rp-testkit", "Consumers test without servers", "a unit test of a domain service")
async def test_a_domain_service_runs_over_the_fake_session_with_no_network(no_network):  # noqa: F811
    async with fake_session(tenant_iri=TENANT) as session:
        work = UnitOfWork(session, toy_mapper())
        work.add(dune(book_iri(1)))
        await work.commit()
        await rename(session, book_iri(1), "Dune Messiah")
        assert (await read(session, book_iri(1))).label == "Dune Messiah", (
            "the service reads the book through the fake session"
        )
    with pytest.raises(RuntimeError, match="network"):
        socket.create_connection(("127.0.0.1", 9))


async def test_the_fake_session_commits_as_the_given_principal_and_keeps_the_guard(no_network):  # noqa: F811
    async with fake_session(tenant_iri=TENANT, principal=Principal(id=BEN)) as session:
        work = UnitOfWork(session, toy_mapper())
        work.add(dune(book_iri(1)))
        await work.commit()
        _, _, stale = await session.get_graph(book_iri(1))
        await rename(session, book_iri(1), "Dune Messiah")
        assert (await read(session, book_iri(1))).creator == BEN, "tracked as the principal"
        with pytest.raises(Conflict):
            await session.replace_graph(book_iri(1), [], stale)


async def test_two_fake_sessions_over_one_store_see_the_same_data(no_network):  # noqa: F811
    store = FakeStore()
    async with fake_session(store, tenant_iri=TENANT, principal=Principal(id=ADA)) as ada:
        work = UnitOfWork(ada, toy_mapper())
        work.add(dune(book_iri(1)))
        await work.commit()
    async with fake_session(store, tenant_iri=TENANT, principal=Principal(id=BEN)) as ben:
        assert (await read(ben, book_iri(1))).creator == ADA, (
            "two sessions over one store see the same data"
        )


async def test_the_fake_session_writes_into_the_database_it_is_given(no_network):  # noqa: F811
    store = FakeStore()
    async with fake_session(store, tenant_iri=TENANT, database="other") as writer:
        work = UnitOfWork(writer, toy_mapper())
        work.add(dune(book_iri(1)))
        await work.commit()
    async with fake_session(store, tenant_iri=TENANT, database="other") as same:
        assert (await read(same, book_iri(1))).id == book_iri(1), (
            "a second session on the same named database reads what the first wrote"
        )
    async with fake_session(store, tenant_iri=TENANT) as default:
        with pytest.raises(NotFound):  # the fake's own database does not hold the named one's
            await read(default, book_iri(1))


# --- fake_session under a consumer's IRI policy (iri-policy) -------------------------------


def _consumer_iris() -> Iris:
    settings = SETTINGS.model_copy(update={"iri_policy": EXAMPLE_POLICY})
    return Iris(settings, *iri_types(load_schema(TOY_SCHEMA)))


async def test_the_fake_session_takes_the_iris_a_consumer_policy_mints(no_network):  # noqa: F811
    iris = _consumer_iris()
    tenant = str(iris.tenant("p4x8k2m"))
    flat_book = str(iris.aggregate(tenant, "book", "books", "abcdefghijklm"))
    async with fake_session(tenant_iri=tenant, iris=iris) as session:
        work = UnitOfWork(session, toy_mapper())
        work.add(dune(flat_book))
        await work.commit()
        assert (await read(session, flat_book)).label == "Dune", (
            "the fake session takes the IRIs the example policy mints"
        )


async def test_the_fake_session_without_iris_refuses_what_only_a_consumer_policy_mints(
    no_network,  # noqa: F811
):
    iris = _consumer_iris()
    tenant = str(iris.tenant("p4x8k2m"))
    flat_book = str(iris.aggregate(tenant, "book", "books", "abcdefghijklm"))
    async with fake_session(tenant_iri=tenant) as session:
        with pytest.raises(InvalidIri):
            await session.add_graph(flat_book, [])


# --- the fake store applies one update request as one transaction (atomic-commit PD-13, TC-14) ------

NAME = "atomic"
INSERT_THEN_CREATE_EXISTING = (
    "INSERT DATA { GRAPH <urn:g:one> { <urn:s> <urn:p> <urn:o> } } ; CREATE GRAPH <urn:g:two>"
)
# rdflib refuses CREATE of a graph that holds nothing ("not implemented"), so the existing one has a triple
EXISTING = "INSERT DATA { GRAPH <urn:g:two> { <urn:s> <urn:p> <urn:x> } }"
TWO_INSERTS = (
    "INSERT DATA { GRAPH <urn:g:one> { <urn:s> <urn:p> <urn:o> } } ;"
    " INSERT DATA { GRAPH <urn:g:three> { <urn:s> <urn:p> <urn:o> } }"
)
SEEN = "ASK { GRAPH <urn:g:one> { <urn:s> <urn:p> <urn:o> } }"


async def test_tc14_a_request_whose_second_operation_fails_leaves_the_first_unapplied():
    store = FakeStore()
    await store.create_dataset(NAME)
    await store.update(NAME, EXISTING)
    with pytest.raises(BadQuery):
        await store.update(NAME, INSERT_THEN_CREATE_EXISTING)
    assert not (await store.query(NAME, SEEN)).askAnswer, "the insert must not be visible"


async def test_a_request_that_succeeds_is_applied_whole():
    store = FakeStore()
    await store.create_dataset(NAME)
    await store.update(NAME, TWO_INSERTS)
    assert (await store.query(NAME, SEEN)).askAnswer, (
        "an applied request is visible to a later query"
    )


async def test_the_after_update_hook_runs_after_a_successful_update_and_before_the_return():
    store = FakeStore()
    await store.create_dataset(NAME)
    seen = []

    async def hook() -> None:
        seen.append((await store.query(NAME, SEEN)).askAnswer)

    store.after_update = hook
    await store.update(NAME, TWO_INSERTS)
    assert seen == [True], "the hook saw the update applied"


async def test_the_after_update_hook_does_not_run_when_the_update_fails():
    store = FakeStore()
    await store.create_dataset(NAME)
    await store.update(NAME, EXISTING)
    ran = []

    async def hook() -> None:
        ran.append(True)

    store.after_update = hook
    with pytest.raises(BadQuery):
        await store.update(NAME, INSERT_THEN_CREATE_EXISTING)
    assert ran == [], "the hook does not run when the update fails"


# --- the fake store splits a request at its top-level semicolons (atomic-commit PD-17a) -------------


DOUBLE_STRING = '"x;y"'
SINGLE_STRING = "'x;y'"
LONG_STRING = r'"""x;\"y"""'  # a long string holding a semicolon and an escaped quote


def insert(subject: str, obj: str = "<urn:o>") -> str:
    return f"INSERT DATA {{ GRAPH <urn:g:split> {{ <{subject}> <urn:p> {obj} }} }}"


async def count_split(store: FakeStore) -> int:
    rows = await store.query(
        NAME, "SELECT (COUNT(*) AS ?n) WHERE { GRAPH <urn:g:split> { ?s ?p ?o } }"
    )
    return int(next(iter(rows))[0])


@pytest.mark.parametrize(
    "request_text",
    [
        pytest.param(f"{insert('urn:a;b')} ; {insert('urn:c')}", id="in-an-iri"),
        pytest.param(f"{insert('urn:a', DOUBLE_STRING)} ; {insert('urn:c')}", id="in-a-string"),
        pytest.param(
            f"{insert('urn:a', SINGLE_STRING)} ; {insert('urn:c')}", id="in-a-single-quoted-string"
        ),
        pytest.param(f"{insert('urn:a', LONG_STRING)} ; {insert('urn:c')}", id="in-a-long-string"),
        pytest.param(f"{insert('urn:a')} # one ; two\n ; {insert('urn:c')}", id="in-a-comment"),
        pytest.param(f"{insert('urn:a')} ; ; {insert('urn:c')} ;", id="empty-operations"),
    ],
)
async def test_a_semicolon_that_is_not_an_operation_separator_does_not_split_the_request(
    request_text,
):
    store = FakeStore()
    await store.create_dataset(NAME)
    await store.update(NAME, request_text)
    assert await count_split(store) == 2, "a semicolon inside a literal does not split the request"


MANY = 120  # rdflib's update parser recurses once per operation and fails from about 50 to 100


async def test_a_request_of_many_operations_succeeds():
    store = FakeStore()
    await store.create_dataset(NAME)
    await store.update(NAME, " ;\n".join(insert(f"urn:s{n}") for n in range(MANY)))
    assert await count_split(store) == MANY, "every operation was applied"


async def test_a_failure_in_the_last_of_many_operations_leaves_nothing_applied():
    store = FakeStore()
    await store.create_dataset(NAME)
    await store.update(NAME, EXISTING)
    many = " ;\n".join(insert(f"urn:s{n}") for n in range(MANY))
    with pytest.raises(BadQuery):
        await store.update(NAME, f"{many} ; CREATE GRAPH <urn:g:two>")
    assert await count_split(store) == 0, "none of the earlier operations is visible"


@pytest.mark.parametrize("quote", ['"""', "'''"], ids=["double", "single"])
async def test_an_unterminated_long_string_is_refused_without_backtracking_forever(quote):
    store = FakeStore()
    await store.create_dataset(NAME)
    with pytest.raises(BadQuery):
        await store.update(NAME, f"INSERT DATA {{ <urn:s> <urn:p> {quote}" + "\\a" * 40)


async def test_a_failure_that_is_not_the_stores_own_propagates_unchanged(monkeypatch):
    """A bug in the fake itself must not be reported as the caller's bad query."""
    store = FakeStore()
    await store.create_dataset(NAME)

    def too_deep(_text):
        raise RecursionError("deep")

    monkeypatch.setattr("rdf_persistence.testkit.fake_store.prepare_update", too_deep)  # X3
    with pytest.raises(RecursionError):
        await store.update(NAME, TWO_INSERTS)


async def test_a_prologue_applies_to_every_operation():
    store = FakeStore()
    await store.create_dataset(NAME)
    await store.update(
        NAME,
        "PREFIX ex: <urn:> INSERT DATA { GRAPH ex:g:split { ex:a ex:p ex:o } } ;"
        " INSERT DATA { GRAPH ex:g:split { ex:c ex:p ex:o } }",
    )
    assert await count_split(store) == 2, "a prologue applies to every operation"


async def test_a_semicolon_joining_a_predicate_list_inside_braces_does_not_split_the_request():
    store = FakeStore()
    await store.create_dataset(NAME)
    await store.update(
        NAME,
        "INSERT DATA { GRAPH <urn:g:split> { <urn:a> <urn:p> <urn:o> ; <urn:q> <urn:o> } } ;"
        f" {insert('urn:c')}",
    )
    assert await count_split(store) == 3, (
        "a semicolon in a predicate list does not split the request"
    )


# --- the fake store plants a change after a read (testkit-store-hook PD-1 to PD-3) ----------------

BOOK = book_iri(1)


@pytest.fixture
def hooked() -> FakeStore:
    return FakeStore()


@pytest.fixture
async def ada(hooked: FakeStore) -> AsyncIterator[Session]:
    """Ada's session over ``hooked``, with one book at its first version."""
    async with fake_session(hooked, tenant_iri=TENANT, principal=Principal(id=ADA)) as session:
        work = UnitOfWork(session, toy_mapper())
        work.add(dune(BOOK))
        await work.commit()
        yield session


def ben_renames(store: FakeStore):
    """A callback: Ben moves the book on, through the kit."""

    async def plant() -> None:
        async with fake_session(store, tenant_iri=TENANT, principal=Principal(id=BEN)) as ben:
            await rename(ben, BOOK, "Planted")

    return plant


def recorder(ran: list, name: str = "ran"):
    async def callback() -> None:
        ran.append(name)

    return callback


@pytest.mark.spec(
    "rp-testkit",
    "A test can plant a change between a read and a write",
    "a change planted after a read",
)
async def test_a_change_planted_after_a_read_makes_the_move_at_the_read_version_conflict(
    hooked, ada
):
    before = (await ada.get_graph(BOOK))[2]
    hooked.after_read(BOOK, ben_renames(hooked))
    _, _, read_version = await ada.get_graph(BOOK)
    assert read_version == before, "the caller gets the version from before the callback"
    assert (await ada.get_graph(BOOK))[2] != before, "the callback moved the book on"
    with pytest.raises(Conflict):
        await ada.replace_graph(BOOK, [], read_version)


@pytest.mark.spec(
    "rp-testkit",
    "A test can plant a change between a read and a write",
    "a change planted after a read",
    confidence="medium",
    part=True,
)
async def test_the_graph_returned_holds_the_state_from_before_the_callback(hooked, ada):
    hooked.after_read(BOOK, ben_renames(hooked))
    graph, _, _ = await ada.get_graph(BOOK)
    assert "Planted" not in {str(o) for o in graph.objects()}, "the read result is the old state"


@pytest.mark.spec("rp-testkit", "A test can plant a change between a read and a write")
async def test_a_real_session_read_fires_the_hook_pinning_the_text_it_matches(hooked, ada):
    ran: list = []
    hooked.after_read(BOOK, recorder(ran))
    await ada.get_graph(BOOK)
    assert ran == ["ran"], "Session.get_graph sends the text after_read matches (PD-2)"


@pytest.mark.spec("rp-testkit", "A test can plant a change between a read and a write")
async def test_a_hook_on_one_aggregate_ignores_the_read_of_another(hooked, ada):
    other = UnitOfWork(ada, toy_mapper())
    other.add(dune(book_iri(2)))
    await other.commit()
    ran: list = []
    hooked.after_read(BOOK, recorder(ran))
    await ada.get_graph(book_iri(2))
    assert ran == [], "another aggregate's read does not fire the hook"


@pytest.mark.spec(
    "rp-testkit", "A test can plant a change between a read and a write", "the nth read"
)
async def test_the_nth_read_fires_the_callback_once_before_that_read_returns(hooked, ada):
    events: list = []
    hooked.after_read(BOOK, recorder(events, "callback"), nth=2)
    for n in (1, 2, 3):
        await ada.get_graph(BOOK)
        events.append(f"read {n}")
    assert events == ["read 1", "callback", "read 2", "read 3"], "once, inside the second read"


@pytest.mark.spec(
    "rp-testkit",
    "A test can plant a change between a read and a write",
    "a callback does not trigger itself",
)
async def test_a_callback_does_not_trigger_itself_and_its_calls_are_recorded(hooked, ada):
    runs: list = []

    async def callback() -> None:
        runs.append(True)
        await ada.get_graph(BOOK)
        await rename(ada, BOOK, "Planted")

    hooked.after_read(BOOK, callback)
    hooked.after_read(BOOK, recorder(runs, "second"), nth=2)  # fires if the callback's read counts
    reads_before = len(hooked.sent("query"))
    await ada.get_graph(BOOK)
    assert runs == [True], "the callback runs once and its own reads fire nothing"
    assert len(hooked.sent("query")) > reads_before + 1, "its calls are listed in sent('query')"


@pytest.mark.spec(
    "rp-testkit",
    "A test can plant a change between a read and a write",
    "a failed read fires nothing",
)
async def test_a_failed_read_neither_counts_nor_fires(hooked, ada):
    ran: list = []
    hooked.after_read(BOOK, recorder(ran))
    hooked.on("query", DatabaseGone("gone"))
    with pytest.raises(DatabaseGone):
        await ada.get_graph(BOOK)
    assert ran == [], "the failed read fires nothing"
    await ada.get_graph(BOOK)
    assert ran == ["ran"], "the callback runs after the second read"


@pytest.mark.spec(
    "rp-testkit", "A test can plant a change between a read and a write", confidence="medium"
)
async def test_two_hooks_on_one_read_fire_in_registration_order(hooked, ada):
    order: list = []
    hooked.after_read(BOOK, recorder(order, "first"))
    hooked.after_read(BOOK, recorder(order, "second"))
    await ada.get_graph(BOOK)
    assert order == ["first", "second"], "registration order"


@pytest.mark.spec(
    "rp-testkit", "A test can plant a change between a read and a write", confidence="medium"
)
async def test_a_callback_exception_leaves_the_read_and_stops_the_later_hooks(hooked, ada):
    later: list = []

    async def boom() -> None:
        raise RuntimeError("boom")

    hooked.after_read(BOOK, boom)
    hooked.after_read(BOOK, recorder(later))
    with pytest.raises(RuntimeError, match="boom"):
        await ada.get_graph(BOOK)
    await ada.get_graph(BOOK)
    assert later == [], "the hook after the failing one does not run, and is not re-armed"


@pytest.mark.spec(
    "rp-testkit", "A test can plant a change between a read and a write", confidence="medium"
)
async def test_a_context_variable_the_caller_set_is_at_its_default_inside_the_callback(hooked, ada):
    variable: contextvars.ContextVar[str] = contextvars.ContextVar("v", default="default")
    seen: list = []

    async def callback() -> None:
        seen.append(variable.get())

    hooked.after_read(BOOK, callback)
    variable.set("caller")
    await ada.get_graph(BOOK)
    assert seen == ["default"], "the callback runs in a fresh context"
    assert variable.get() == "caller", "the caller's context is untouched"


@pytest.mark.spec(
    "rp-testkit", "A test can plant a change between a read and a write", "a mistaken hook"
)
@pytest.mark.parametrize(
    ("iri", "nth", "valid"),
    [
        pytest.param(BOOK, 1, True, id="first"),
        pytest.param(BOOK, 3, True, id="third"),
        pytest.param(BOOK, 0, False, id="nth-zero"),
        pytest.param(BOOK, -1, False, id="nth-negative"),
        pytest.param(BOOK, True, False, id="nth-a-bool"),
        pytest.param(BOOK, 1.0, False, id="nth-a-float"),
        pytest.param(BOOK, "2", False, id="nth-a-string"),
        pytest.param("", 1, False, id="empty-iri"),
        pytest.param(None, 1, False, id="iri-not-a-string"),
        pytest.param("https://example.org/a b", 1, False, id="iri-term-refuses-a-space"),
        pytest.param("https://example.org/a>b", 1, False, id="iri-term-refuses-a-bracket"),
    ],
)
async def test_after_read_refuses_a_mistaken_hook_and_arms_nothing(hooked, ada, iri, nth, valid):
    ran: list = []
    if valid:
        hooked.after_read(iri, recorder(ran), nth=nth)
        for _ in range(nth):
            await ada.get_graph(BOOK)
        assert ran == ["ran"], "a valid hook is armed and fires on its nth read"
        return
    with pytest.raises(ValueError):
        hooked.after_read(iri, recorder(ran), nth=nth)
    await ada.get_graph(BOOK)
    assert ran == [], "a refused hook arms nothing"
