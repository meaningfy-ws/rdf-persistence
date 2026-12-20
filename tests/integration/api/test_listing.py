"""Scenarios 'a page of books' (rp-service-api) and 'an injection attempt' (rp-aggregate-store), against Fuseki."""

import pytest
from rdflib import Dataset, URIRef

from rdf_persistence import Page
from tests.toy_service import DUNE_BODY, TENANT_BODY, ToyService, assert_problem

pytestmark = pytest.mark.spec("rp-service-api", "Listings filter by a case-insensitive substring")

LABELS = ["Dune", "Emma", "Ulysses", "Candide", "Beloved"]
INJECTIONS = [
    '"} ; DROP ALL ; #',
    "\\",
]


async def library_of(toy: ToyService, http, who: str, labels: list[str]) -> str:
    """A tenant of ``who`` with one book per label; the path of its books."""
    made = await http.post("/libraries", json=TENANT_BODY, headers=toy.bearer(who))
    path = f"{made.headers['location']}/books"
    for label in labels:
        created = await http.post(path, json={**DUNE_BODY, "label": label}, headers=toy.bearer(who))
        assert created.status_code == 201, created.text
    return path


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged", "a page of books")
async def test_a_page_holds_the_third_and_fourth_books_by_iri_and_the_total(toy, client) -> None:
    path = await library_of(toy, client, "ada", LABELS)
    everything = (await client.get(path, headers=toy.bearer("ada"))).json()["items"]
    page = Page.model_validate(
        (await client.get(f"{path}?limit=2&offset=2", headers=toy.bearer("ada"))).json()
    )
    ids = [book["id"] for book in everything]
    assert ids == sorted(ids), "no sort key: IRI order"
    assert [book["id"] for book in page.items] == ids[2:4], "the third and fourth books"
    assert (page.total, page.limit, page.offset) == (5, 2, 2), "and the count of the whole listing"


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged")
@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("sort=label", ["Beloved", "Candide", "Dune", "Emma", "Ulysses"]),
        ("sort=-label&limit=2&offset=1", ["Emma", "Dune"]),
        ("label=Emma", ["Emma"]),
        ("genre=fiction&label=Dune", ["Dune"]),
        ("genre=poetry", []),
        ("label~=DUNE", ["Dune"]),
        ("label~=u&sort=label", ["Dune", "Ulysses"]),
        ("label~=u&sort=label&limit=1&offset=1", ["Ulysses"]),
    ],
)
async def test_sort_filters_and_paging_work_against_fuseki(toy, client, query, expected) -> None:
    path = await library_of(toy, client, "ada", LABELS)
    page = (await client.get(f"{path}?{query}", headers=toy.bearer("ada"))).json()
    assert [book["label"] for book in page["items"]] == expected, (
        "the page holds the expected labels in order"
    )


async def test_the_total_of_a_contains_page_counts_every_match_not_the_page(toy, client) -> None:
    path = await library_of(toy, client, "ada", LABELS)
    page = (
        await client.get(f"{path}?label~=u&sort=label&limit=1&offset=1", headers=toy.bearer("ada"))
    ).json()
    assert [book["label"] for book in page["items"]] == ["Ulysses"], "the second match"
    assert page["total"] == 2, "the total counts both matches, not the one on the page"


@pytest.mark.spec(
    "rp-service-api",
    "Listings filter by a case-insensitive substring",
    "an item matching on several values is listed once",
)
async def test_a_book_with_two_matching_values_is_listed_once_so_the_page_after_the_matches_is_empty(
    toy, client
) -> None:
    made = await client.post("/libraries", json=TENANT_BODY, headers=toy.bearer("ada"))
    path = f"{made.headers['location']}/books"
    for label, authors in [
        ("Dune", ["Herbert"]),
        ("Emma", ["Austen"]),
        ("Ulysses", ["Joyce", "Herbert"]),
    ]:
        created = await client.post(
            path, json={**DUNE_BODY, "label": label, "authors": authors}, headers=toy.bearer("ada")
        )
        assert created.status_code == 201, created.text
    page = (await client.get(f"{path}?authors~=e&offset=3", headers=toy.bearer("ada"))).json()
    assert page["items"] == [], "three books match; a join would list the fourth row, Ulysses again"
    assert page["total"] == 3, "and the total counts each book once"


@pytest.mark.spec("rp-service-api", "A listing filters on an absent slot", "a multivalued slot")
async def test_an_absent_filter_against_fuseki_lists_the_books_with_no_value_and_counts_them(
    toy, client
) -> None:
    made = await client.post("/libraries", json=TENANT_BODY, headers=toy.bearer("ada"))
    path = f"{made.headers['location']}/books"
    for label, authors, published in [
        ("Dune", ["Herbert"], None),
        ("Emma", [], None),
        ("Ulysses", ["Joyce", "Herbert"], "1922-02-02"),
        ("Candide", [], "1759-01-01"),
    ]:
        body = {**DUNE_BODY, "label": label, "authors": authors}
        if published:
            body["published"] = published
        created = await client.post(path, json=body, headers=toy.bearer("ada"))
        assert created.status_code == 201, created.text

    async def listed(query: str) -> tuple[list[str], int]:
        page = (await client.get(f"{path}?{query}&sort=label", headers=toy.bearer("ada"))).json()
        return [book["label"] for book in page["items"]], page["total"]

    assert await listed("absent=authors") == (["Candide", "Emma"], 2), "no author at all"
    assert await listed("absent=published") == (["Dune", "Emma"], 2), "no publication date"
    assert await listed("absent=authors&absent=published") == (["Emma"], 1), "both, repeated"
    assert await listed("absent=authors&label~=c") == (["Candide"], 1), "with a contains filter"
    assert await listed("absent=authors&authors=Herbert") == ([], 0), "E12: nothing is both"
    one = (
        await client.get(f"{path}?absent=authors&limit=1&sort=label", headers=toy.bearer("ada"))
    ).json()
    assert (len(one["items"]), one["total"]) == (1, 2), "the total counts the whole listing"


@pytest.mark.spec("rp-service-api", "A listing filters through references", "two references")
async def test_a_filter_through_references_lists_and_counts_against_fuseki(toy, client) -> None:
    made = await client.post("/libraries", json=TENANT_BODY, headers=toy.bearer("ada"))
    tenant, headers = made.headers["location"], toy.bearer("ada")
    author = (
        await client.post(
            f"{tenant}/authors",
            json={"label": "Frank Herbert", "description": "d"},
            headers=headers,
        )
    ).json()["id"]
    previous = None
    for label in ("Dune", "Messiah", "Children"):  # each follows the one before
        body = {**DUNE_BODY, "label": label, "written_by": author}
        if previous:
            body["sequel_of"] = previous
        created = await client.post(f"{tenant}/books", json=body, headers=headers)
        assert created.status_code == 201, created.text
        previous = created.json()["id"]
    other = await client.post(
        f"{tenant}/books", json={**DUNE_BODY, "label": "Emma"}, headers=headers
    )
    assert other.status_code == 201, other.text

    async def listed(query: str) -> tuple[list[str], int]:
        page = (await client.get(f"{tenant}/books?{query}&sort=label", headers=headers)).json()
        return [book["label"] for book in page["items"]], page["total"]

    assert await listed("written_by.label=Frank Herbert") == (  # S1
        ["Children", "Dune", "Messiah"],
        3,
    ), "the books by the author, and the total agrees"
    assert await listed("written_by.label=Frank Herbert&limit=1") == (["Children"], 3), (
        "the total counts the whole listing"
    )
    assert await listed("sequel_of.written_by.label=Frank Herbert") == (  # S3b: two hops
        ["Children", "Messiah"],
        2,
    ), "the sequels of the author's books"
    assert await listed("sequel_of.sequel_of.written_by.label=Frank Herbert") == (  # S3b: three
        ["Children"],
        1,
    ), "three hops, the cap"
    assert await listed("written_by.label~=HERB") == (["Children", "Dune", "Messiah"], 3), (
        "a contains on the last hop"
    )


@pytest.mark.spec("rp-service-api", "A listing filters on an absent slot", "an unknown slot")
@pytest.mark.parametrize("query", ["absent=nosuch", "absent="])  # E11, E13
async def test_an_absent_filter_on_no_slot_is_a_bad_query_against_fuseki(
    toy, client, query
) -> None:
    path = await library_of(toy, client, "ada", ["Dune"])
    assert_problem(await client.get(f"{path}?{query}", headers=toy.bearer("ada")), 400, "bad-query")


@pytest.mark.spec(
    "rp-aggregate-store", "SPARQL is never built by concatenating input", "an injection attempt"
)
@pytest.mark.parametrize("slot", ["label", "label~", "q"])
@pytest.mark.parametrize("value", INJECTIONS, ids=range(len(INJECTIONS)))
async def test_an_injection_through_a_filter_matches_nothing_and_changes_nothing(
    toy, client, store, prefix, slot, value
) -> None:
    mine = await library_of(toy, client, "ada", LABELS)
    theirs = await library_of(toy, client, "bob", ["Secret"])
    datasets = sorted(name for name in await store.list_datasets() if name.startswith(prefix))
    params = {"q": value, "q_in": "label,description"} if slot == "q" else {slot: value}
    response = await client.get(mine, params=params, headers=toy.bearer("ada"))
    assert response.status_code == 200, response.text
    assert response.json()["items"] == [], "no book matches, and no foreign data comes back"
    assert response.json()["total"] == 0, "an injected filter matches nothing"
    after = await client.get(mine, headers=toy.bearer("ada"))
    other = await client.get(theirs, headers=toy.bearer("bob"))
    assert after.json()["total"] == 5, "every book is still there"
    assert other.json()["total"] == 1, "so is every book of the other tenant"
    assert sorted(n for n in await store.list_datasets() if n.startswith(prefix)) == datasets, (
        "and every database"
    )


async def tenant_quads(store, prefix: str) -> tuple[str, Dataset]:
    """The tenant database of the test (the one holding books) and its quads."""
    for name in sorted(n for n in await store.list_datasets() if n.startswith(prefix)):
        quads = Dataset().parse(data=await store.export_quads(name), format="nquads")
        if any(str(o) == "Dune" for _, _, o, _ in quads.quads()):
            return name, quads
    raise AssertionError("no database of the test holds a book")


@pytest.mark.parametrize("other", ["a sibling book's graph", "a fresh graph"])
async def test_a_value_in_another_graph_does_not_make_an_aggregate_match(
    toy, client, store, prefix, other
) -> None:
    path = await library_of(toy, client, "ada", LABELS)
    database, quads = await tenant_quads(store, prefix)
    dune, label, dune_graph = next((s, p, g) for s, p, o, g in quads.quads() if str(o) == "Dune")
    elsewhere = (
        next(g for _, _, o, g in quads.quads() if str(o) == "Emma")
        if other == "a sibling book's graph"
        else URIRef("https://example.org/graphs/elsewhere")
    )
    assert elsewhere != dune_graph, "the stray triple goes to a graph that is not Dune's"
    await store.update(
        database,
        f'INSERT DATA {{ GRAPH <{elsewhere}> {{ <{dune}> <{label}> "Zebra" }} }}',
    )
    stray = (await client.get(path, params={"label~": "zebra"}, headers=toy.bearer("ada"))).json()
    assert stray["items"] == [], "Fuseki looks for the text in the aggregate's own graph only"
    assert stray["total"] == 0, "and counts no aggregate for the stray triple"
    real = (await client.get(path, params={"label~": "dun"}, headers=toy.bearer("ada"))).json()
    assert [book["label"] for book in real["items"]] == ["Dune"], "the real label still matches"


@pytest.mark.spec(
    "rp-service-api", "A route serves its class's subclasses as themselves", "the parent's listing"
)
async def test_the_magazines_listing_holds_a_special_issue_against_fuseki(
    toy, client, store, prefix
) -> None:
    """D-3: a root typed only with a subclass without a path is listed, and counted, under its parent's route."""
    made = await client.post("/libraries", json=TENANT_BODY, headers=toy.bearer("ada"))
    path = f"{made.headers['location']}/magazines"
    for label in ("Wired", "Spring issue"):
        created = await client.post(path, json={"label": label}, headers=toy.bearer("ada"))
        assert created.status_code == 201, created.text
    database = next(n for n in await store.list_datasets() if n.startswith(prefix))
    library = "https://example.org/ns/library#"
    await store.update(
        database,
        f"DELETE {{ GRAPH ?g {{ ?m a <{library}Magazine> }} }} "
        f"INSERT {{ GRAPH ?g {{ ?m a <{library}SpecialIssue> }} }} "
        f"WHERE {{ GRAPH ?g {{ ?m a <{library}Magazine> ; "
        f'<http://www.w3.org/2004/02/skos/core#prefLabel> "Spring issue" }} }}',
    )
    page = (await client.get(path, headers=toy.bearer("ada"))).json()
    assert sorted(item["label"] for item in page["items"]) == ["Spring issue", "Wired"], (
        "the magazine typed only SpecialIssue is listed beside the plain one"
    )
    assert page["total"] == 2, "and the total counts it"


@pytest.mark.spec(
    "rp-aggregate-store", "SPARQL is never built by concatenating input", "an injection attempt"
)
async def test_an_injection_through_a_reference_filter_is_a_bad_query(toy, client) -> None:
    mine = await library_of(toy, client, "ada", ["Dune"])
    response = await client.get(
        f"{mine.removesuffix('books')}scans",
        params={"scan_of": "https://example.org/b> } ; DROP ALL ; #"},
        headers=toy.bearer("ada"),
    )
    assert_problem(response, 400, "bad-query")
    assert (await client.get(mine, headers=toy.bearer("ada"))).json()["total"] == 1, (
        "the injected reference filter changed nothing"
    )


SEARCH = "A listing matches a text in any of several string slots"


async def searchable_path(toy: ToyService, http) -> str:
    """The books path of a tenant with book A (label "x", description "f1") and B ("f-y", "f2")."""
    made = await http.post("/libraries", json=TENANT_BODY, headers=toy.bearer("ada"))
    path = f"{made.headers['location']}/books"
    for label, description in [("x", "f1"), ("f-y", "f2")]:
        body = {**DUNE_BODY, "label": label, "description": description}
        created = await http.post(path, json=body, headers=toy.bearer("ada"))
        assert created.status_code == 201, created.text
    return path


@pytest.mark.spec("rp-service-api", SEARCH, "one box over a name and a file name")
@pytest.mark.parametrize(
    ("query", "expected", "total"),
    [
        ("q=F&q_in=label,description", ["f-y", "x"], 2),
        ("q=f&q_in=label", ["f-y"], 1),
        ("q=f&q_in=label&q_in=description", ["f-y", "x"], 2),
        ("q=f&q_in=label,description&label~=y", ["f-y"], 1),
        ("q=f&q_in=label,description&limit=1", ["f-y"], 2),
        ("q=f&q_in=label,description&limit=1&offset=1", ["x"], 2),
    ],
)
async def test_a_text_match_lists_sorts_and_counts_against_fuseki(
    toy, client, query, expected, total
) -> None:
    path = await searchable_path(toy, client)
    page = (await client.get(f"{path}?{query}&sort=label", headers=toy.bearer("ada"))).json()
    assert [book["label"] for book in page["items"]] == expected, "the page holds the matches"
    assert page["total"] == total, "and the total counts the whole match"


@pytest.mark.spec("rp-service-api", SEARCH, "a match in both slots counts once")
async def test_a_book_matching_in_both_slots_is_listed_and_counted_once_against_fuseki(
    toy, client
) -> None:
    path = await searchable_path(toy, client)
    body = {**DUNE_BODY, "label": "f-both", "description": "f3"}
    created = await client.post(path, json=body, headers=toy.bearer("ada"))
    assert created.status_code == 201, created.text
    query = f"{path}?q=f&q_in=label,description&sort=label"
    page = (await client.get(query, headers=toy.bearer("ada"))).json()
    assert [book["label"] for book in page["items"]] == ["f-both", "f-y", "x"], "listed once"
    assert page["total"] == 3, "counted once"


@pytest.mark.spec("rp-service-api", SEARCH, "a q or q_in that cannot be read")
@pytest.mark.parametrize(
    "query",
    ["q=f&q_in=label,nosuch", "q=f&q_in=label,published", "q=&q_in=label", "q=f", "q_in=label"],
)
async def test_a_text_match_that_cannot_be_read_is_a_bad_query_against_fuseki(
    toy, client, query
) -> None:
    path = await searchable_path(toy, client)
    assert_problem(await client.get(f"{path}?{query}", headers=toy.bearer("ada")), 400, "bad-query")
