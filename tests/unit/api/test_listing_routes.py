"""Listings over the router and the fakes: the cases that write (PD-9, PD-15).

The read-only cases share one store in ``test_listing_routes_read.py`` (PD-3); the five here
change the store, so each gets a shelf of its own.
"""

import httpx
import pytest

from rdf_persistence import Page, UnitOfWork
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import toy_mapper
from tests.toy_service import DUNE_BODY, TENANT_BODY, ToyService, assert_problem, principal_of
from tests.unit.api.listing_shelf import Shelf

pytestmark = pytest.mark.spec("rp-access", "Access is decided per tenant and per aggregate")

PROBLEM_BAD_QUERY_SLUG = "bad-query"


@pytest.fixture
async def shelf(service: ToyService, client: httpx.AsyncClient) -> Shelf:
    return await Shelf.set_up(service, client)


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged", confidence="medium")
async def test_a_listing_never_shows_the_books_of_another_tenant(shelf, client, service) -> None:
    other = await client.post("/libraries", json=TENANT_BODY, headers=shelf.headers("bob"))
    await client.post(
        f"{other.headers['location']}/books", json=DUNE_BODY, headers=shelf.headers("bob")
    )
    assert len(await shelf.labels()) == 5, "the caller sees the five books of the own tenant"
    theirs = await client.get(f"{other.headers['location']}/books", headers=shelf.headers("bob"))
    assert theirs.json()["total"] == 1, "the other tenant's listing counts only its own book"


async def test_a_permission_on_one_book_alone_does_not_list_books(shelf) -> None:
    book = shelf.books["Dune"]
    await shelf.grant(
        Grant(assignee=principal_of("bea"), target=f"{book}/graph", action=Action.MODIFY)
    )
    own = await shelf.http.get(
        shelf.path + "/" + book.rsplit("/", 1)[1], headers=shelf.headers("bea")
    )
    listing = await shelf.page_of(who="bea")
    assert own.status_code == 200, "she can read the book she may modify"
    assert listing.status_code == 404, "but a listing needs read on the tenant"


async def test_a_book_the_caller_is_prohibited_from_reading_is_not_listed_or_counted(shelf) -> None:
    hidden = shelf.books["Emma"]
    await shelf.grant(
        prohibitions=[
            Prohibition(assignee=principal_of("rita"), target=f"{hidden}/graph", action=Action.READ)
        ]
    )
    page = Page.model_validate((await shelf.page_of("limit=2", who="rita")).json())
    assert "Emma" not in [i["label"] for i in page.items], (
        "the prohibited book is left out of the listing"
    )
    assert page.total == 4, "the total leaves it out as well"
    assert len(await shelf.labels(who="ada")) == 5, "the librarian is not prohibited"


async def written_by(shelf: Shelf, name: str, *books: str) -> str:
    """POST an author called ``name`` and a book per label in ``books`` written by them; the author's IRI."""
    made = await shelf.http.post(
        f"{shelf.tenant}/authors",
        json={"label": name, "description": f"{name}."},
        headers=shelf.headers(),
    )
    assert made.status_code == 201, made.text
    author = made.json()["id"]
    for label in books:
        body = {**DUNE_BODY, "label": label, "written_by": author}
        created = await shelf.http.post(shelf.path, json=body, headers=shelf.headers())
        assert created.status_code == 201, created.text
    return author


@pytest.mark.spec("rp-service-api", "A listing filters through references", "one reference")
async def test_a_filter_through_a_reference_lists_and_counts_the_books_of_that_author(
    shelf,
) -> None:
    await written_by(shelf, "Frank Herbert", "Arrakis", "Heretics")
    page = Page.model_validate((await shelf.page_of("written_by.label=Frank Herbert")).json())
    assert sorted(i["label"] for i in page.items) == ["Arrakis", "Heretics"], (
        "S1: the books by that author are listed"
    )
    assert page.total == 2, "and counted"


async def drafted(shelf: Shelf, label: str) -> None:
    """POST a book called ``label``; a created book starts in the state the API answers `review:draft`."""
    created = await shelf.http.post(
        shelf.path, json={**DUNE_BODY, "label": label}, headers=shelf.headers()
    )
    assert created.status_code == 201, created.text


@pytest.mark.spec(
    "rp-service-api",
    "A listing filter reads a compact IRI as a body does",
    "the status a read answered",
)
@pytest.mark.spec(
    "rp-service-api",
    "A listing filter reads a compact IRI as a body does",
    "the full IRI still matches",
)
@pytest.mark.parametrize(
    "status",
    ["review:draft", "https://example.org/ns/library/workflows/review/draft"],
    ids=["compact", "full-iri"],
)
async def test_a_status_filter_lists_and_counts_the_draft_book(shelf, status: str) -> None:
    """TC-3: the compact status a read answers, sent back as a filter, lists the book (DEC-1)."""
    await drafted(shelf, "Draft")
    page = Page.model_validate((await shelf.page_of(f"workflow_status={status}")).json())
    assert "Draft" in [i["label"] for i in page.items], f"{status} lists the draft book"
    assert page.total == 6, "and counts it with the five preset books, all of them drafts"


@pytest.mark.spec(
    "rp-service-api",
    "A listing filter reads a compact IRI as a body does",
    "a string slot is not expanded",
)
async def test_a_string_slot_filter_is_read_as_written_not_expanded(shelf) -> None:
    """S1: a book labelled `review:draft` is listed by `label=review:draft` (DEC-2)."""
    await drafted(shelf, "review:draft")
    page = Page.model_validate((await shelf.page_of("label=review:draft")).json())
    assert [i["label"] for i in page.items] == ["review:draft"], "the book is listed by its label"
    assert page.total == 1, "and counted"


@pytest.mark.spec(
    "rp-service-api",
    "A listing filter reads a compact IRI as a body does",
    "values matched as written",
)
@pytest.mark.parametrize("value", ["foo:bar", "urn:isbn:0441013597", "http://example.org/x"])
async def test_a_status_value_that_is_no_known_status_is_matched_as_written(
    shelf, value: str
) -> None:
    """TC-3: an undeclared prefix, a URN and a full IRI match as written: 200, nothing (DEC-5)."""
    await drafted(shelf, "Draft")
    response = await shelf.page_of(f"workflow_status={value}")
    assert response.status_code == 200, f"{value} is answered, never a bad query"
    page = Page.model_validate(response.json())
    assert page.items == [], f"{value} matches no book"
    assert page.total == 0, "and counts none"


@pytest.mark.spec(
    "rp-service-api", "A listing filter reads a compact IRI as a body does", "not an IRI"
)
async def test_a_status_value_that_is_not_an_iri_is_a_bad_query(shelf) -> None:
    """TC-3: a bare word is no IRI, so the filter is refused."""
    assert_problem(await shelf.page_of("workflow_status=draft"), 400, PROBLEM_BAD_QUERY_SLUG)


@pytest.mark.spec(
    "rp-service-api",
    "A listing filter reads a compact IRI as a body does",
    "an undeclared prefix round-trips",
)
async def test_a_reference_filter_matches_an_undeclared_prefix_as_written(shelf) -> None:
    """TC-3b: `foo:bar` stored as an IRI is listed and counted by the same text (DEC-5).

    A body may no longer name it (#884: a reference names an aggregate of the tenant), so it is
    stored through a session, as data written before that rule holds it.
    """
    kit = shelf.service.kit
    iri = str(kit.iris.mint_aggregate(shelf.tenant_iri, "book", "books"))
    book = Book.model_validate(
        {"id": iri, "label": "Sequel", "description": "d", "sequel_of": "foo:bar"}
    )
    async with kit.session(shelf.tenant_iri, principal_of("ada")) as session:
        work = UnitOfWork(session, toy_mapper())
        work.add(book)
        await work.commit()
    page = Page.model_validate((await shelf.page_of("sequel_of=foo:bar")).json())
    assert [i["label"] for i in page.items] == ["Sequel"], (
        "the book is listed by the text as written"
    )
    assert page.total == 1, "and counted"


@pytest.mark.spec(
    "rp-service-api", "A listing filter reads a compact IRI as a body does", "at the end of a path"
)
async def test_a_status_filter_through_a_reference_lists_the_book_of_a_draft(shelf) -> None:
    """TC-4: the compact status expands at the end of a path (DEC-3)."""
    await drafted(shelf, "Draft")
    first = (await shelf.page_of("label=Draft")).json()["items"][0]["id"]
    body = {**DUNE_BODY, "label": "Follow-up", "sequel_of": first}
    created = await shelf.http.post(shelf.path, json=body, headers=shelf.headers())
    assert created.status_code == 201, created.text
    page = Page.model_validate(
        (await shelf.page_of("sequel_of.workflow_status=review:draft")).json()
    )
    assert [i["label"] for i in page.items] == ["Follow-up"], "the book whose sequel is a draft"
    assert page.total == 1, "and counted"


@pytest.mark.spec(
    "rp-service-api", "A listing filters through references", "a hidden referenced aggregate"
)
async def test_a_book_whose_author_the_caller_is_prohibited_from_reading_is_not_listed_or_counted(
    shelf,
) -> None:  # S4
    author = await written_by(shelf, "Frank Herbert", "Arrakis", "Heretics")
    await shelf.grant(
        prohibitions=[
            Prohibition(assignee=principal_of("rita"), target=f"{author}/graph", action=Action.READ)
        ]
    )
    hidden = Page.model_validate(
        (await shelf.page_of("written_by.label=Frank Herbert", who="rita")).json()
    )
    assert hidden.items == [], "the books are not listed through the author the caller may not read"
    assert hidden.total == 0, "and not counted"
    visible = Page.model_validate((await shelf.page_of("written_by.label=Frank Herbert")).json())
    assert visible.total == 2, "the librarian is not prohibited"
    assert len(await shelf.labels(who="rita")) == 7, "rita still reads the books themselves"


async def test_a_prohibition_of_modify_leaves_the_book_in_the_listing(shelf) -> None:
    book = shelf.books["Emma"]
    await shelf.grant(
        prohibitions=[
            Prohibition(assignee=principal_of("rita"), target=f"{book}/graph", action=Action.MODIFY)
        ]
    )
    assert len(await shelf.labels(who="rita")) == 5, (
        "a modify prohibition leaves all five books listed"
    )


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged")
async def test_the_tenant_listing_is_paged_by_iri_like_any_other(shelf, client) -> None:
    for name in ("Two", "Three"):
        await client.post(
            "/libraries", json={**TENANT_BODY, "label": name}, headers=shelf.headers()
        )
    everyone = (await client.get("/libraries", headers=shelf.headers())).json()
    ids = [t["id"] for t in everyone["items"]]
    page = Page.model_validate(
        (await client.get("/libraries?limit=2&offset=1", headers=shelf.headers())).json()
    )
    assert ids == sorted(ids), "ordered by IRI"
    assert page.total == 3, "the total counts every library"
    assert page.limit == 2, "the page keeps the requested limit"
    assert page.offset == 1, "the page keeps the requested offset"
    assert [t["id"] for t in page.items] == ids[1:3], (
        "the page holds the libraries at the requested offset, in IRI order"
    )


@pytest.fixture
async def dunes(service: ToyService, client: httpx.AsyncClient) -> Shelf:
    """A tenant of ``ada`` with three books: Dune, Children of Dune (nonfiction) and Emma."""
    shelf = Shelf(service, client)
    made = await client.post("/libraries", json=TENANT_BODY, headers=shelf.headers())
    shelf.tenant, shelf.tenant_iri = made.headers["location"], made.json()["id"]
    for label, genre in [
        ("Dune", "fiction"),
        ("Children of Dune", "nonfiction"),
        ("Emma", "fiction"),
    ]:
        body = {**DUNE_BODY, "label": label, "genre": genre}
        created = await client.post(shelf.path, json=body, headers=shelf.headers())
        assert created.status_code == 201, created.text
    return shelf


# TC-09a, TC-09c
@pytest.mark.spec(
    "rp-service-api", "Listings filter by a case-insensitive substring", "a substring in any case"
)
@pytest.mark.spec(
    "rp-service-api", "Listings filter by a case-insensitive substring", "combined filters"
)
async def test_a_contains_filter_lists_the_books_whose_text_holds_it(dunes: Shelf) -> None:
    page = Page.model_validate((await dunes.page_of("label~=DUNE")).json())
    assert sorted(i["label"] for i in page.items) == ["Children of Dune", "Dune"], (
        "a substring in any case lists both books"
    )
    assert page.total == 2, "and the total counts both"
    combined = Page.model_validate((await dunes.page_of("label~=dune&genre=fiction")).json())
    assert [i["label"] for i in combined.items] == ["Dune"], "a contains and an equality both hold"
    assert combined.total == 1, "and the total agrees"


# TC-09b, TC-09d
@pytest.mark.spec(
    "rp-service-api", "Listings filter by a case-insensitive substring", "a non-string slot"
)
@pytest.mark.spec(
    "rp-service-api", "Listings filter by a case-insensitive substring", "an empty text"
)
@pytest.mark.parametrize("query", ["published~=19", "label~=", "label~"])
async def test_a_contains_filter_that_cannot_hold_is_a_bad_query(dunes: Shelf, query: str) -> None:
    assert_problem(await dunes.page_of(query), 400, PROBLEM_BAD_QUERY_SLUG)


@pytest.mark.spec(
    "rp-service-api", "A listing filters on an absent slot", "one absent, one present"
)
async def test_an_absent_filter_lists_the_books_with_no_value_and_counts_them(dunes: Shelf) -> None:
    withdrawn = await dunes.http.post(
        dunes.path,
        json={**DUNE_BODY, "label": "Dated", "published": "1965-08-01"},
        headers=dunes.headers(),
    )
    assert withdrawn.status_code == 201, withdrawn.text
    page = Page.model_validate((await dunes.page_of("absent=published&sort=label")).json())
    assert [i["label"] for i in page.items] == ["Children of Dune", "Dune", "Emma"], (
        "the three books with no publication date, not the dated one"
    )
    assert page.total == 3, "and the total counts them"
    both = Page.model_validate((await dunes.page_of("absent=published&genre=fiction")).json())
    assert sorted(i["label"] for i in both.items) == ["Dune", "Emma"], "absence and equality hold"
    assert both.total == 2, "and the total agrees"


# E11, E13, E16
@pytest.mark.spec("rp-service-api", "A listing filters on an absent slot", "an unknown slot")
@pytest.mark.parametrize("query", ["absent=nosuch", "absent=", "absent~=label", "absent=id"])
async def test_an_absent_filter_that_names_no_listable_slot_is_a_bad_query(
    dunes: Shelf, query: str
) -> None:
    assert_problem(await dunes.page_of(query), 400, PROBLEM_BAD_QUERY_SLUG)


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged", "an offset beyond the bound")
async def test_an_offset_beyond_the_largest_whole_number_a_page_can_start_at_is_a_bad_query(
    dunes: Shelf,
) -> None:
    assert_problem(await dunes.page_of("offset=9223372036854775758"), 400, PROBLEM_BAD_QUERY_SLUG)


@pytest.mark.spec(
    "rp-service-api", "A listing sorts by an aggregate's creation and modification times"
)
@pytest.mark.parametrize("kind", ["", "fields=&"], ids=["full", "summary"])
async def test_a_changed_book_is_last_changed_first_and_a_never_changed_one_sorts_by_its_creation(
    shelf: Shelf, kind: str
) -> None:  # TC-6: last changed first
    dune = shelf.books["Dune"]
    path = dune.replace(shelf.tenant_iri, shelf.tenant)
    etag = (await shelf.http.get(path, headers=shelf.headers())).headers["etag"]
    body = {**DUNE_BODY, "label": "Dune", "genre": "nonfiction"}
    replaced = await shelf.http.put(path, json=body, headers={**shelf.headers(), "If-Match": etag})
    assert replaced.status_code == 200, replaced.text
    assert await shelf.labels(f"{kind}sort=-modified") == [
        "Dune",
        "Beloved",
        "Candide",
        "Ulysses",
        "Emma",
    ], "the changed book first, then the others by their creation, newest first"
    shown = (await shelf.page_of("fields=created,modified&sort=modified")).json()["items"]
    assert [i["label"] for i in shown][-1] == "Dune", "last changed sorts last, ascending"
    assert "modified" in shown[-1], "the changed book shows when"
    assert not any("modified" in i for i in shown[:-1]), "the others were never changed"


# TC-09e
@pytest.mark.spec("rp-service-api", "Listings filter by a case-insensitive substring")
@pytest.mark.spec(
    "rp-service-api", "A caller lists the tenants it may read", "a filter or a sort is refused"
)
async def test_the_tenant_listing_still_refuses_a_contains_filter(
    dunes: Shelf, client: httpx.AsyncClient
) -> None:
    response = await client.get("/libraries?label~=x", headers=dunes.headers())
    assert response.status_code == 400, "the tenant listing refuses every filter"


SEARCH = "A listing matches a text in any of several string slots"


@pytest.fixture
async def searchable(service: ToyService, client: httpx.AsyncClient) -> Shelf:
    """A tenant with book A (label "x", description "f1") and book B (label "f-y", description "f2")."""
    shelf = Shelf(service, client)
    made = await client.post("/libraries", json=TENANT_BODY, headers=shelf.headers())
    shelf.tenant, shelf.tenant_iri = made.headers["location"], made.json()["id"]
    await add_book(shelf, "x", "f1")
    await add_book(shelf, "f-y", "f2")
    return shelf


async def add_book(shelf: Shelf, label: str, description: str) -> None:
    body = {**DUNE_BODY, "label": label, "description": description}
    created = await shelf.http.post(shelf.path, json=body, headers=shelf.headers())
    assert created.status_code == 201, created.text


@pytest.mark.spec("rp-service-api", SEARCH, "one box over a name and a file name")
async def test_q_lists_the_books_matching_in_any_of_the_slots_and_counts_them(
    searchable: Shelf,
) -> None:
    page = Page.model_validate((await searchable.page_of("q=F&q_in=label,description")).json())
    assert sorted(i["label"] for i in page.items) == ["f-y", "x"], (
        "the label of one, the description of the other"
    )
    assert page.total == 2, "both are counted"


@pytest.mark.spec("rp-service-api", SEARCH, "one slot only")
async def test_q_in_one_slot_leaves_out_the_book_that_matches_in_the_other(
    searchable: Shelf,
) -> None:
    page = Page.model_validate((await searchable.page_of("q=f&q_in=label")).json())
    assert [i["label"] for i in page.items] == ["f-y"], "only the label match is listed"
    assert page.total == 1, "and counted"
    repeated = Page.model_validate(
        (await searchable.page_of("q=f&q_in=label&q_in=description")).json()
    )
    assert repeated.total == 2, "a repeated q_in reads as a comma-separated one"


@pytest.mark.spec("rp-service-api", SEARCH, "a match in both slots counts once")
async def test_a_book_matching_in_both_slots_is_listed_and_counted_once(
    searchable: Shelf,
) -> None:
    await add_book(searchable, "f-both", "f3")
    page = Page.model_validate((await searchable.page_of("q=f&q_in=label,description")).json())
    assert sorted(i["label"] for i in page.items) == ["f-both", "f-y", "x"], "listed once"
    assert page.total == 3, "counted once"


@pytest.mark.spec("rp-service-api", SEARCH, "sorted and paged")
async def test_the_page_of_a_text_match_is_sorted_and_the_total_stays(searchable: Shelf) -> None:
    page = Page.model_validate(
        (await searchable.page_of("q=f&q_in=label,description&sort=label&limit=1")).json()
    )
    assert [i["label"] for i in page.items] == ["f-y"], "f-y sorts before x"
    assert page.total == 2, "the total counts the whole match"


@pytest.mark.spec("rp-service-api", SEARCH, "one box over a name and a file name")
async def test_a_text_match_and_a_contains_filter_both_hold(searchable: Shelf) -> None:
    page = Page.model_validate(
        (await searchable.page_of("q=f&q_in=label,description&label~=y")).json()
    )
    assert [i["label"] for i in page.items] == ["f-y"], "the match and the filter combine by AND"
    assert page.total == 1, "and the total agrees"


@pytest.mark.spec("rp-service-api", SEARCH, "a slot that cannot be searched")
@pytest.mark.parametrize("slot", ["nosuch", "published", "written_by.label"])
async def test_q_in_naming_a_slot_that_cannot_be_searched_is_a_bad_query_naming_it(
    searchable: Shelf, slot: str
) -> None:
    problem = assert_problem(
        await searchable.page_of(f"q=f&q_in=label,{slot}"), 400, PROBLEM_BAD_QUERY_SLUG
    )
    assert slot in str(problem.detail), "the detail names the slot"


@pytest.mark.spec("rp-service-api", SEARCH, "a q or q_in that cannot be read")
@pytest.mark.parametrize(
    "query", ["q=&q_in=label", "q=f&q=g&q_in=label", "q=f", "q_in=label", "q=f&q_in=label,"]
)
async def test_a_q_or_q_in_that_cannot_be_read_is_a_bad_query(
    searchable: Shelf, query: str
) -> None:
    assert_problem(await searchable.page_of(query), 400, PROBLEM_BAD_QUERY_SLUG)
