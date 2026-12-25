"""The listing query over an in-memory store: the page, the total, the order, the filters, what is hidden (PD-15)."""

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, RDFS, BNode, Graph, Literal, URIRef
from rdflib.plugins.sparql import prepareQuery

from rdf_persistence import new_part
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.generated.rp_iris_services import (
    IdKind,
    IdSpec,
    IriPolicy,
    ServiceSettings,
)
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.catalogue_queries import summary_query
from rdf_persistence.persistence.services.cursor import next_cursor, position_after
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    ListPlan,
    MemberJoin,
    MemberSource,
)
from rdf_persistence.persistence.services.list_request import list_request
from rdf_persistence.persistence.services.listing import Listings, condition_patterns
from rdf_persistence.persistence.services.listing_query import (
    items_of,
    listing_query,
    plan_terms,
    total_of,
)
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.served_structure import iri_types
from rdf_persistence.testkit.fake_store import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE, FAKE_PRINCIPAL, FAKE_TENANT
from tests.fixtures.library.domain.generated.books import (
    Author,
    Book,
    Chapter,
    Display,
    Genre,
    SpecialIssue,
)
from tests.fixtures.library.domain.generated.scans import Scan
from tests.toy import TOY_SCHEMA, dune, toy_mapper

pytestmark = pytest.mark.spec("rp-service-api", "A listing filters through references")

CHAPTER = URIRef("https://example.org/ns/library#chapter")
HOSTILE = '"} ; DROP ALL ; #'


@dataclass(frozen=True)
class Policy:
    """An IRI policy and the shape of the ids minted under it: UUIDs (default) or 13 digits (flat, PD-7)."""

    name: str
    tenant: str
    iris: Iris
    object_id: Callable[[int], str]
    number_of_id: Callable[[str], int]

    def aggregate_iri(self, cls_type: str, rp_path: str, n: int) -> str:
        return str(self.iris.aggregate(self.tenant, cls_type, rp_path, self.object_id(n)))

    def book_iri(self, n: int) -> str:
        return self.aggregate_iri("book", "books", n)

    def number(self, iri: str) -> int:
        return self.number_of_id(iri.rsplit("/", 1)[1])

    def chapter(self, root: str) -> Chapter:
        return new_part(Chapter, root, iris=self.iris, tenant=self.tenant, number=1)


def _flat() -> Policy:
    layout = "{base}{tenant_id}/{type}/{id}"
    settings = ServiceSettings(
        base="https://example.org/",
        prefix="lib",
        tenant_segment="projects",
        creator_role="owner",
        roles_claim="roles",
        iri_policy=IriPolicy(
            tenant_template="{base}library/{tenant_id}",
            aggregate_template=layout,
            part_template=layout,
            loaded_graph_template=layout,
            tenant_id=IdSpec(kind=IdKind.RANDOM, length=7),
            object_id=IdSpec(kind=IdKind.RANDOM, length=13),
        ),
    )
    iris = Iris(settings, *iri_types(load_schema(TOY_SCHEMA)))
    return Policy("flat", str(iris.tenant("p4x8k2m")), iris, lambda n: f"{n:013d}", int)


POLICIES = [
    Policy("default", FAKE_TENANT, DEFAULT_IRIS, lambda n: str(UUID(int=n)), lambda i: UUID(i).int),
    _flat(),
]


@pytest.fixture(params=POLICIES, ids=lambda policy: policy.name)
def policy(request) -> Policy:
    return request.param


def book(
    policy: Policy,
    n: int,
    label: str,
    *,
    genre: Genre = Genre.FICTION,
    issued: date | None = None,
    authors: tuple[str, ...] = (),
) -> tuple[str, Iterable[Triple]]:
    """A book as the mapper writes it: its IRI and its triples."""
    iri = policy.book_iri(n)
    model = Book(
        id=iri,
        label=label,
        description=f"{label}, a book.",
        genre=genre,
        published=issued,
        authors=list(authors) or None,
    )
    return iri, toy_mapper().to_triples(model)


@pytest.fixture(scope="module")
def view() -> SchemaView:
    return load_schema(TOY_SCHEMA)


async def session_of(policy: Policy, **options) -> Session:
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    return Session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=policy.tenant,
        principal=FAKE_PRINCIPAL,
        clock=lambda: datetime(2026, 11, 8, tzinfo=UTC),
        iris=policy.iris,
        **options,
    )


@pytest.fixture
async def shelf(policy) -> Session:
    """Five books; the sort keys differ from the IRI order."""
    session = await session_of(policy)
    for n, label, kwargs in [
        (1, "Dune", {"authors": ("Herbert",), "issued": date(1965, 8, 1)}),
        (
            2,
            "Emma",
            {"genre": Genre.NONFICTION, "authors": ("Austen",), "issued": date(1815, 12, 23)},
        ),
        (3, "Ulysses", {"authors": ("Joyce", "Herbert"), "issued": date(1922, 2, 2)}),
        (4, "Candide", {"genre": Genre.NONFICTION}),
        (5, "Beloved", {"authors": ("Morrison",), "issued": date(1987, 9, 2)}),
    ]:
        iri, triples = book(policy, n, label, **kwargs)
        await session.add_graph(iri, triples)
    return session


async def listed(
    session: Session, view: SchemaView, policy: Policy, *params: tuple[str, str]
) -> tuple[list[int], int]:
    plan = Listings(view).plan(view.get_class("Book"), list_request(list(params)))
    answer = await session.page(plan)
    numbers = [policy.number(root) for root, _ in items_of(answer, plan)]
    return numbers, total_of(answer, plan)


@pytest.mark.spec(
    "rp-service-api",
    "Listings filter by a case-insensitive substring",
    "an item matching on several values is listed once",
)
@pytest.mark.spec("rp-service-api", "Listings are filtered and paged")
@pytest.mark.parametrize(
    ("params", "numbers", "total"),
    [
        ([], [1, 2, 3, 4, 5], 5),
        ([("limit", "2"), ("offset", "2")], [3, 4], 5),
        ([("limit", "2"), ("offset", "4")], [5], 5),
        ([("limit", "2"), ("offset", "9")], [], 5),
        ([("sort", "-id")], [5, 4, 3, 2, 1], 5),
        ([("sort", "label")], [5, 4, 1, 2, 3], 5),
        ([("sort", "-label")], [3, 2, 1, 4, 5], 5),
        ([("sort", "published")], [4, 2, 3, 1, 5], 5),
        ([("sort", "-published"), ("limit", "2")], [5, 1], 5),
        ([("sort", "authors")], [4, 2, 1, 3, 5], 5),
        ([("genre", "nonfiction")], [2, 4], 2),
        ([("genre", "fiction"), ("authors", "Herbert")], [1, 3], 2),
        ([("authors", "Herbert"), ("authors", "Joyce")], [3], 1),
        ([("published", "1922-02-02")], [3], 1),
        ([("label", "Dune"), ("genre", "nonfiction")], [], 0),
        ([("genre", "fiction"), ("limit", "1"), ("offset", "1"), ("sort", "-label")], [1], 3),
        # TC-05: a contains filter; an aggregate with two matching values is listed once
        ([("label~", "DUNE")], [1], 1),
        ([("label~", "u")], [1, 3], 2),
        ([("authors~", "HER")], [1, 3], 2),
        ([("authors~", "E"), ("limit", "2")], [1, 2], 3),
        # book 3 holds two matching authors: a join would list it twice, and offset 3 would reach it
        ([("authors~", "e"), ("offset", "3")], [], 3),
        ([("label~", "u"), ("genre", "fiction")], [1, 3], 2),
        ([("label~", "u"), ("genre", "nonfiction")], [], 0),
        ([("authors~", "e"), ("authors~", "j")], [3], 1),
        # every label holds an "e" (Dune too), so the total is 5; by -label: 3, 2, 1, 4, 5
        ([("label~", "e"), ("sort", "-label"), ("limit", "2"), ("offset", "1")], [2, 1], 5),
        # DEC-4: absence; only Candide (4) holds no published date and no author
        ([("absent", "published")], [4], 1),
        ([("absent", "authors")], [4], 1),
        ([("absent", "published"), ("absent", "authors")], [4], 1),
        ([("absent", "published"), ("genre", "nonfiction")], [4], 1),
        ([("absent", "published"), ("genre", "fiction")], [], 0),
        ([("absent", "published"), ("label~", "can")], [4], 1),
        ([("absent", "authors"), ("authors", "Herbert")], [], 0),  # E12: nothing is both
        ([("absent", "description")], [], 0),
        ([("absent", "published"), ("sort", "-label"), ("limit", "1")], [4], 1),
    ],
    ids=lambda v: (
        str(v)
        if not isinstance(v, list) or not v or not isinstance(v[0], tuple)
        else "&".join(f"{a}={b}" for a, b in v)
    ),
)
async def test_a_page_holds_the_aggregates_in_order_and_the_total_counts_the_whole_listing(
    shelf, view, policy, params, numbers, total
):
    assert await listed(shelf, view, policy, *params) == (numbers, total), (
        "the page holds the aggregates in order and the total counts the whole listing"
    )


@pytest.mark.spec(
    "rp-aggregate-store", "SPARQL is never built by concatenating input", "an injection attempt"
)
@pytest.mark.parametrize("policy", [POLICIES[0]], indirect=True, ids=["default"])
async def test_a_hostile_filter_value_matches_nothing_and_leaves_the_store_unchanged(
    shelf, view, policy
):
    before = await listed(shelf, view, policy)
    assert await listed(shelf, view, policy, ("label", HOSTILE)) == ([], 0), (
        "it is a value, nothing else"
    )
    assert await listed(shelf, view, policy) == before, "and the store still holds every book"


# TC-06: the texts that would break out of a literal, as the contains filter's text
@pytest.mark.spec(
    "rp-aggregate-store", "SPARQL is never built by concatenating input", "an injection attempt"
)
@pytest.mark.parametrize("policy", [POLICIES[0]], indirect=True, ids=["default"])
@pytest.mark.parametrize(
    "text",
    [HOSTILE, '"', "\\", "}", "a\nb", "\\u0022"],
    ids=["break-out", "quote", "backslash", "brace", "newline", "unicode-escape"],
)
async def test_a_hostile_contains_text_matches_nothing_and_leaves_the_store_unchanged(
    shelf, view, policy, text
):
    before = await listed(shelf, view, policy)
    assert await listed(shelf, view, policy, ("label~", text)) == ([], 0), (
        "it is a text, nothing else"
    )
    assert await listed(shelf, view, policy) == before, "and the store still holds every book"


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged", confidence="medium")
async def test_a_hidden_graph_is_left_out_of_the_page_and_of_the_total(shelf, view, policy):
    plan = Listings(view).plan(
        view.get_class("Book"),
        list_request([("limit", "2")]),
        [str(graph_iri(policy.book_iri(1)))],
    )
    answer = await shelf.page(plan)
    assert [root for root, _ in items_of(answer, plan)] == [
        URIRef(policy.book_iri(2)),
        URIRef(policy.book_iri(3)),
    ], "the hidden graph is left out of the page"
    assert total_of(answer, plan) == 4, "the books the caller may not read are not counted either"


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged")
async def test_another_type_in_the_same_tenant_is_not_listed(shelf, view, policy):
    scan = policy.aggregate_iri("scan", "scans", 9)
    stored = Scan(id=scan, label="Dune, scanned", description="A scanned copy.")
    await shelf.add_graph(scan, toy_mapper().to_triples(stored))
    assert (await listed(shelf, view, policy))[1] == 5, "the total counts only the listed type"


@pytest.mark.spec(
    "rp-service-api", "A route serves its class's subclasses as themselves", "the parent's listing"
)
@pytest.mark.parametrize(
    ("listed_class", "listed"),
    [("Magazine", True), ("SpecialIssue", True), ("Pamphlet", False)],
    ids=["parent-lists-its-subclass", "subclass-lists-itself", "sibling-does-not"],
)
async def test_a_listing_holds_the_aggregates_of_the_class_and_of_its_subclasses(
    listed_class, listed, view, policy
):
    """D-3: a root typed only with a subclass is listed under the class and its ancestors, not beside it."""
    session = await session_of(policy)
    iri = policy.aggregate_iri("magazine", "magazines", 1)
    await session.add_graph(
        iri, toy_mapper().to_triples(SpecialIssue(id=iri, label="Dune weekly", theme="sand"))
    )
    plan = Listings(view).plan(view.get_class(listed_class), list_request([]))
    answer = await session.page(plan)
    assert (URIRef(iri) in {root for root, _ in items_of(answer, plan)}) is listed, (
        f"the special issue is listed under {listed_class}: {listed}"
    )
    assert total_of(answer, plan) == int(listed), "the total counts the same aggregates"


@pytest.mark.spec("rp-service-api", "A route serves its class's subclasses as themselves")
async def test_a_root_typed_as_two_classes_of_the_family_takes_one_slot_of_a_page(view, policy):
    """D-19: a root typed as the class and its subclass is one aggregate, so a page holds N and none is lost."""
    session = await session_of(policy)
    magazine = view.get_uri(view.get_class("Magazine"), expand=True)
    iris = [policy.aggregate_iri("magazine", "magazines", n) for n in (1, 2, 3)]
    for iri in iris:
        triples = list(
            toy_mapper().to_triples(SpecialIssue(id=iri, label="Dune weekly", theme="sand"))
        )
        # The first root is typed with both classes of the listed family.
        extra = [(URIRef(iri), RDF.type, URIRef(magazine))] if iri == iris[0] else []
        await session.add_graph(iri, [*triples, *extra])
    seen: list[URIRef] = []
    for offset, expected in (("0", 2), ("2", 1)):
        plan = Listings(view).plan(
            view.get_class("Magazine"), list_request([("limit", "2"), ("offset", offset)])
        )
        answer = await session.page(plan)
        page = [root for root, _ in items_of(answer, plan)]
        assert len(page) == expected, f"the page at offset {offset} holds {expected} aggregates"
        assert total_of(answer, plan) == 3, "the total counts the three aggregates"
        seen += page
    assert sorted(seen) == sorted(URIRef(iri) for iri in iris), "no aggregate is lost between pages"


@pytest.mark.spec("rp-service-api", "A route serves its class's subclasses as themselves")
def test_the_plan_names_the_family_of_the_class_sorted_and_a_leaf_class_only_itself(view):
    listings = Listings(view)
    family = listings.plan(view.get_class("Magazine"), list_request([])).targets
    iris = [str(view.get_uri(view.get_class(c), expand=True)) for c in ("Magazine", "SpecialIssue")]
    assert family == sorted(iris), "the class and its subclass, sorted"
    leaf = listings.plan(view.get_class("Book"), list_request([])).targets
    assert leaf == ["http://purl.org/ontology/bibo/Book"], (
        "a class with no subclass is its own family"
    )


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged")
async def test_the_triples_of_a_page_are_split_by_aggregate_with_their_parts(shelf, view, policy):
    iri = policy.book_iri(7)
    zorro = dune(iri, chapters=1).model_copy(update={"label": "Zorro"})
    triples = list(toy_mapper().to_triples(zorro))
    await shelf.add_graph(iri, triples)
    plan = Listings(view).plan(view.get_class("Book"), list_request([("label", "Zorro")]))
    items = items_of(await shelf.page(plan), plan)
    assert [root for root, _ in items] == [URIRef(iri)], "the page is split by aggregate"
    chapter = next(o for s, p, o in triples if s == URIRef(iri) and p == CHAPTER)
    assert any(s == chapter for s, _, _ in items[0][1]), "the part travels with its book"


@pytest.mark.spec(
    "rp-iri-policy",
    "Ownership does not depend on IRI nesting",
    "a listing of aggregates with flat parts",
)
async def test_a_listing_of_aggregates_with_flat_parts_gives_each_item_its_own_parts_only(
    shelf, view, policy
):
    """Parts beside their roots (flat) or under them (default): the graph that holds a subject owns it."""
    owned = {}
    for n in (7, 8):
        iri = policy.book_iri(n)
        model = Book(
            id=iri,
            label="Zorro",
            description="d",
            genre=Genre.FICTION,
            chapters=[policy.chapter(iri)],
        )
        owned[iri] = {o for _, p, o in toy_mapper().to_triples(model) if p == CHAPTER}
        await shelf.add_graph(iri, toy_mapper().to_triples(model))
    plan = Listings(view).plan(view.get_class("Book"), list_request([("label", "Zorro")]))
    items = items_of(await shelf.page(plan), plan)
    assert {str(root) for root, _ in items} == set(owned), "both books are listed"
    for root, triples in items:
        own_subjects = set(triples.subjects()) - {graph_iri(str(root))}
        assert own_subjects == {root, *owned[str(root)]}, "the item holds its own parts, no others"


@pytest.mark.spec("rp-iri-policy", "Ownership does not depend on IRI nesting", confidence="medium")
async def test_a_subject_stored_in_two_listed_graphs_goes_to_one_item_only(view):
    """The query names one graph per subject in a dict: a subject shared by two aggregates lands in one item."""
    default = POLICIES[0]
    session = await session_of(default)
    shared = URIRef("https://example.org/shared")
    for n in (1, 2):
        iri, triples = book(default, n, "Zorro")
        await session.add_graph(iri, [*triples, (shared, RDFS.label, Literal("shared"))])
    plan = Listings(view).plan(view.get_class("Book"), list_request([("label", "Zorro")]))
    items = items_of(await session.page(plan), plan)
    assert len(items) == 2, "both books are listed"
    assert sum(shared in set(triples.subjects()) for _, triples in items) == 1, (
        "a subject stored in two listed graphs goes to one item only"
    )


@pytest.mark.spec("rp-service-api", "A listing filters on an absent slot")
async def test_an_aggregate_holding_only_a_blank_node_part_is_not_absent(shelf, view, policy):
    """D-9: a part without an identifier is a blank node, and it is a value."""
    iri = policy.book_iri(8)
    _, triples = book(policy, 8, "Holder")
    await shelf.add_graph(iri, [*triples, (URIRef(iri), CHAPTER, BNode())])
    plan = ListPlan(
        target=str(view.get_uri(view.get_class("Book"), expand=True)),
        conditions=[Condition(predicate=str(CHAPTER), value="", absent=True)],
        limit=50,
        offset=0,
    )
    answer = await shelf.page(plan)
    assert policy.book_iri(8) not in {str(root) for root, _ in items_of(answer, plan)}, (
        "the book holding a blank-node chapter is not matched by absence"
    )
    assert total_of(answer, plan) == 5, "the five books with no chapter are matched, not it"


@pytest.mark.spec("rp-service-api", "A listing filters on an absent slot")
def test_conditions_without_absence_render_as_before_and_an_absent_one_renders_a_not_exists(view):
    """E14: the equal and contains parts are untouched; absence adds one FILTER NOT EXISTS."""
    listings = Listings(view)
    book_class = view.get_class("Book")

    def patterns(*params: tuple[str, str]) -> str:
        plan = listings.plan(book_class, list_request(list(params)))
        return condition_patterns("root", plan.conditions or [])

    equal = patterns(("label", "Dune"))
    contains = patterns(("label~", "du"))
    assert "NOT EXISTS" not in equal + contains, "no absence, no NOT EXISTS"
    assert "FILTER EXISTS" in contains, "contains still renders FILTER EXISTS"
    published = patterns(("absent", "published"))
    assert published.count("FILTER NOT EXISTS") == 1, "one absent condition, one NOT EXISTS"
    assert patterns(("label", "Dune"), ("absent", "published")).startswith(equal), (
        "the equal patterns come first and are unchanged"
    )
    assert patterns(("label", "Dune"), ("label~", "du"), ("absent", "published")) == (
        f"{equal} {contains} {published}"
    ), "equal, then contains, then absent, each as it renders alone"


SKOS_LABEL = "http://www.w3.org/2004/02/skos/core#prefLabel"
PUBLISHED = "http://purl.org/dc/terms/issued"
# What condition_patterns and listing_query returned for path-less conditions before `via` (E14).
BEFORE_EQUAL = f'?root <{SKOS_LABEL}> "Dune" .'
BEFORE_CONTAINS = (
    f"FILTER EXISTS {{ ?root <{SKOS_LABEL}> ?root_c0 . "
    'FILTER (CONTAINS(LCASE(STR(?root_c0)), LCASE("du"))) }'
)
BEFORE_ABSENT = f"FILTER NOT EXISTS {{ ?root <{PUBLISHED}> ?root_a0 . }}"
_BEFORE_MATCHING = (
    "\n  GRAPH ?graph { ?root a ?type . VALUES ?type { <http://purl.org/ontology/bibo/Book> } "
    f"{BEFORE_EQUAL} {BEFORE_CONTAINS} {BEFORE_ABSENT} "
    'FILTER (IRI(CONCAT(STR(?root), "/graph")) NOT IN '  # the root's own graph decides (#1193)
    "(<https://example.org/t/a/graph>, <https://example.org/t/b/graph>)) }\n"
    "  GRAPH <https://example.org/t/registry> { ?graph "
    "<https://meaningfy.ws/ns/rdf-persistence#kind> "
    "<https://meaningfy.ws/ns/rdf-persistence#Aggregate> ; "
    "<https://meaningfy.ws/ns/rdf-persistence#ownedBy> ?root }\n"
    "  FILTER (?graph NOT IN (<https://example.org/t/a/graph>, <https://example.org/t/b/graph>))\n"
)
BEFORE_QUERY_WITH_HIDDEN = (
    "\nCONSTRUCT { ?s ?p ?o . ?s <https://meaningfy.ws/ns/rdf-persistence#listedIn> ?graph . "
    "<http://purl.org/ontology/bibo/Book> <https://meaningfy.ws/ns/rdf-persistence#total> ?total } "
    "WHERE {\n  { SELECT (COUNT(DISTINCT ?root) AS ?total) WHERE { "
    + _BEFORE_MATCHING
    + " } }\n  UNION\n  { { SELECT DISTINCT ?root ?graph WHERE { "
    + _BEFORE_MATCHING
    + " } ORDER BY ASC(?root) LIMIT 50 OFFSET 0 } GRAPH ?graph { ?s ?p ?o } }\n}\n"
)


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged")
def test_a_path_less_condition_set_renders_exactly_as_before_whatever_is_hidden(view):
    """E14: the strings captured before `via` existed; hidden graphs add only the own-graph filter."""
    listings = Listings(view)
    book_class = view.get_class("Book")
    hidden = ["https://example.org/t/a/graph", "https://example.org/t/b/graph"]

    def patterns(*params: tuple[str, str]) -> str:
        plan = listings.plan(book_class, list_request(list(params)))
        return condition_patterns("root", plan.conditions or [], hidden)

    assert patterns(("label", "Dune")) == BEFORE_EQUAL, "equal renders as before"
    assert patterns(("label~", "du")) == BEFORE_CONTAINS, "contains renders as before"
    assert patterns(("absent", "published")) == BEFORE_ABSENT, "absent renders as before"
    plan = listings.plan(
        book_class,
        list_request([("label", "Dune"), ("label~", "du"), ("absent", "published")]),
        hidden,
    )
    text = listing_query(URIRef("https://example.org/t/registry"), plan)
    assert text == BEFORE_QUERY_WITH_HIDDEN, (
        "the whole query filters both the graph and the root's own"
    )


def _hop(subject: str, predicate: str, variable: str, hidden: str, inner: str) -> str:
    return (
        f"?{subject} <{predicate}> ?{variable} . "
        f'BIND (IRI(CONCAT(STR(?{variable}), "/graph")) AS ?{variable}_g) '
        f"FILTER (?{variable}_g NOT IN (<{hidden}>)) "
        f"GRAPH ?{variable}_g {{ {inner} }}"
    )


def test_a_path_condition_renders_nested_hops_in_a_filter_exists_with_hidden_on_every_hop():
    """D-2: FILTER EXISTS around the hops, `{variable}_p{n}_{j}` variables, NOT IN on each hop."""
    first, second, hidden = "http://x/first", "http://x/second", "http://x/h/graph"
    condition = Condition(predicate=SKOS_LABEL, value="herbert", contains=True, via=[first, second])
    inner = (
        f"FILTER EXISTS {{ ?root_p0_2 <{SKOS_LABEL}> ?root_p0_2_c0 . "
        'FILTER (CONTAINS(LCASE(STR(?root_p0_2_c0)), LCASE("herbert"))) }'
    )
    second_hop = _hop("root_p0_1", second, "root_p0_2", hidden, inner)
    first_hop = _hop("root", first, "root_p0_1", hidden, second_hop)
    assert condition_patterns("root", [condition], [hidden]) == (
        f"FILTER EXISTS {{ {first_hop} }}"
    ), "two nested hops, the last segment a contains on the last target"
    assert hidden not in condition_patterns("root", [condition]), "no hidden, no NOT IN"


def test_path_conditions_number_their_variables_apart_after_the_path_less_ones():
    one = Condition(predicate=SKOS_LABEL, value="a", via=["http://x/ref"])
    two = Condition(predicate=SKOS_LABEL, value="b", via=["http://x/ref"])
    plain = Condition(predicate=SKOS_LABEL, value="Dune")

    def exists(n: int, value: str) -> str:
        return (
            f"FILTER EXISTS {{ ?root <http://x/ref> ?root_p{n}_1 . "
            f'BIND (IRI(CONCAT(STR(?root_p{n}_1), "/graph")) AS ?root_p{n}_1_g) '
            f'GRAPH ?root_p{n}_1_g {{ ?root_p{n}_1 <{SKOS_LABEL}> "{value}" . }} }}'
        )

    assert condition_patterns("root", [one, plain, two]) == (
        f"{BEFORE_EQUAL} {exists(0, 'a')} {exists(1, 'b')}"
    ), "the path-less condition renders first; each path condition has its own p{n}"


def test_the_listing_query_passes_the_hidden_graphs_to_every_hop(view):
    hidden = "https://example.org/t/h/graph"
    plan = Listings(view).plan(view.get_class("Book"), list_request([("label", "Dune")]), [hidden])
    plan.conditions = [
        Condition(predicate=SKOS_LABEL, value="x", via=["http://x/ref"]),
    ]
    text = listing_query(URIRef("https://example.org/t/registry"), plan)
    prepareQuery(text)
    assert text.count(f"?root_p0_1_g NOT IN (<{hidden}>)") == 2, (
        "the page and the count both filter the hop"
    )


AUTHOR_LABEL = URIRef(SKOS_LABEL)
HERBERT, AUSTEN = "Frank Herbert", "Jane Austen"


def _linked_book(policy: Policy, n: int, label: str, **links: str) -> tuple[str, list[Triple]]:
    iri = policy.book_iri(n)
    model = Book(id=iri, label=label, description=f"{label}, a book.", **links)
    return iri, list(toy_mapper().to_triples(model))


@pytest.fixture
async def linked(policy) -> Session:
    """Two authors (1: Herbert, 2: Austen); books 1 to 4 (1 and 3 and 4 by Herbert, 3 follows 1, 4 follows 3); two displays."""
    return await linked_session(await session_of(policy), policy)


async def linked_session(session: Session, policy: Policy) -> Session:
    """``session`` holding the linked books: see ``linked``."""
    for n, name in [(1, HERBERT), (2, AUSTEN)]:
        iri = policy.aggregate_iri("author", "authors", n)
        model = Author(id=iri, label=name, description=f"{name}.")
        await session.add_graph(iri, toy_mapper().to_triples(model))
    herbert, austen = (policy.aggregate_iri("author", "authors", n) for n in (1, 2))
    for n, label, links in [
        (1, "Dune", {"written_by": herbert}),
        (2, "Emma", {"written_by": austen}),
        (3, "Children of Dune", {"written_by": herbert, "sequel_of": policy.book_iri(1)}),
        (4, "God Emperor", {"written_by": herbert, "sequel_of": policy.book_iri(3)}),
    ]:
        iri, triples = _linked_book(policy, n, label, **links)
        await session.add_graph(iri, triples)
    for n, features in [(1, [1, 3]), (2, [1, 2])]:
        iri = policy.aggregate_iri("display", "displays", n)
        model = Display(
            id=iri,
            label=f"Display {n}",
            description="d",
            features=[policy.book_iri(m) for m in features],
        )
        await session.add_graph(iri, toy_mapper().to_triples(model))
    return session


async def listed_of(
    session: Session,
    view: SchemaView,
    policy: Policy,
    cls: str,
    *params: tuple[str, str],
    hidden: Iterable[str] = (),
) -> tuple[list[int], int]:
    plan = Listings(view).plan(view.get_class(cls), list_request(list(params)), hidden)
    answer = await session.page(plan)
    return [policy.number(root) for root, _ in items_of(answer, plan)], total_of(answer, plan)


@pytest.mark.spec(
    "rp-service-api",
    "A listing filters through references",
    "a multivalued reference is listed once",
)
@pytest.mark.parametrize(
    ("cls", "params", "numbers", "total"),
    [
        ("Book", [("written_by.label", HERBERT)], [1, 3, 4], 3),  # S1
        ("Book", [("written_by.label", AUSTEN)], [2], 1),
        ("Book", [("written_by.label", "Nobody")], [], 0),
        ("Book", [("written_by.label~", "HERB")], [1, 3, 4], 3),  # S6
        (
            "Book",
            [("written_by.label~", "e")],
            [1, 2, 3, 4],
            4,
        ),  # S6: Herbert and Austen both hold an e
        ("Book", [("written_by.label~", "e"), ("limit", "2"), ("offset", "3")], [4], 4),
        (
            "Book",
            [("written_by.label", HERBERT), ("label~", "dune")],
            [1, 3],
            2,
        ),  # with a root filter
        ("Book", [("written_by.label", HERBERT), ("sort", "-label")], [4, 1, 3], 3),
        ("Book", [("sequel_of.written_by.label", HERBERT)], [3, 4], 2),  # S3b: two hops
        ("Book", [("sequel_of.sequel_of.written_by.label", HERBERT)], [4], 1),  # S3b: three hops
        ("Book", [("sequel_of.label", "Dune")], [3], 1),
        ("Book", [("sequel_of.label~", "dune")], [3, 4], 2),
        ("Display", [("features.written_by.label", HERBERT)], [1, 2], 2),  # S2: listed once
        ("Display", [("features.written_by.label", AUSTEN)], [2], 1),
        # E13, DEC-4: the two conditions need not hold of the same book
        (
            "Display",
            [("features.written_by.label", HERBERT), ("features.written_by.label", AUSTEN)],
            [2],
            1,
        ),
        ("Display", [("features.label~", "dune"), ("limit", "1")], [1], 2),
    ],
    ids=lambda v: (
        "&".join(f"{a}={b}" for a, b in v)
        if isinstance(v, list) and v and isinstance(v[0], tuple)
        else str(v)
    ),
)
async def test_a_path_filter_lists_the_aggregates_whose_referenced_aggregates_match(
    linked, view, policy, cls, params, numbers, total
):
    assert await listed_of(linked, view, policy, cls, *params) == (numbers, total), (
        "the page and the total hold the aggregates that reach a matching aggregate, once each"
    )


async def test_a_path_filter_on_a_reference_equality_matches_the_iri(linked, view, policy):  # S3
    herbert = policy.aggregate_iri("author", "authors", 1)
    assert await listed_of(linked, view, policy, "Book", ("sequel_of.written_by", herbert)) == (
        [3, 4],
        2,
    ), "the sequels of the books by that author"
    assert await listed_of(linked, view, policy, "Display", ("features.written_by", herbert)) == (
        [1, 2],
        2,
    ), "a display featuring two books by the author is listed once"


async def test_a_reference_to_an_aggregate_that_is_gone_matches_nothing(linked, view, policy):
    iri, triples = _linked_book(
        policy, 6, "Orphan", written_by=policy.aggregate_iri("author", "authors", 99)
    )
    await linked.add_graph(iri, triples)  # S9: a dangling IRI, no <author>/graph
    numbers, total = await listed_of(linked, view, policy, "Book", ("written_by.label~", "a"))
    assert 6 not in numbers, "the orphan has no author graph to match"
    assert (numbers, total) == ([1, 2, 3, 4], 4), "the others are unchanged"


@pytest.mark.spec(
    "rp-service-api", "A listing filters through references", "a statement in another graph"
)
async def test_a_statement_about_the_target_in_another_graph_does_not_match(linked, view, policy):
    austen = policy.aggregate_iri("author", "authors", 2)
    iri, triples = _linked_book(policy, 7, "Forger", written_by=austen)
    forged = (URIRef(austen), AUTHOR_LABEL, Literal(HERBERT))
    await linked.add_graph(
        iri, [*triples, forged]
    )  # S10: Austen is called Herbert in the book's graph
    assert await listed_of(linked, view, policy, "Book", ("written_by.label", HERBERT)) == (
        [1, 3, 4],
        3,
    ), "only the author's own graph speaks for the author"


@pytest.mark.spec(
    "rp-service-api", "A listing filters through references", "a hidden referenced aggregate"
)
async def test_a_graph_hidden_from_the_caller_hides_the_hop_it_would_reach(linked, view, policy):
    herbert = policy.aggregate_iri("author", "authors", 1)
    hidden = [str(graph_iri(herbert))]
    assert await listed_of(
        linked, view, policy, "Book", ("written_by.label", HERBERT), hidden=hidden
    ) == ([], 0), "S4: the author's graph is hidden, so no book matches through it"
    assert await listed_of(
        linked, view, policy, "Book", ("written_by.label", AUSTEN), hidden=hidden
    ) == (
        [2],
        1,
    ), "the other authors still match"


@pytest.mark.spec("rp-aggregate-store", "find filters through references", "a dotted keyword")
async def test_find_through_a_reference_ignores_prohibitions_on_the_referenced_graph(
    view, policy
):  # S8, PD-6
    refuses_authors = "/authors/"
    session = await linked_session(
        await session_of(
            policy,
            listings=Listings(view),
            may_read=lambda iri: refuses_authors not in iri,
        ),
        policy,
    )
    assert [
        policy.number(iri) for iri in await session.find(Book, **{"written_by.label": HERBERT})
    ] == [
        1,
        3,
        4,
    ], "a hidden author graph is still read by find: no hidden graph reaches its plan"


# E15: the texts that would break out of a literal, through a path equality and a path contains
@pytest.mark.spec(
    "rp-aggregate-store", "SPARQL is never built by concatenating input", "an injection attempt"
)
@pytest.mark.parametrize("policy", [POLICIES[0]], indirect=True, ids=["default"])
@pytest.mark.parametrize("name", ["written_by.label", "written_by.label~"])
@pytest.mark.parametrize(
    "text",
    [HOSTILE, '"', "\\", "}", "a\nb", "\\u0022"],
    ids=["break-out", "quote", "backslash", "brace", "newline", "unicode-escape"],
)
async def test_a_hostile_path_filter_value_matches_nothing_and_leaves_the_store_unchanged(
    linked, view, policy, name, text
):
    before = await listed_of(linked, view, policy, "Book")
    assert await listed_of(linked, view, policy, "Book", (name, text)) == ([], 0), (
        "the value stays one literal and matches nothing"
    )
    plan = Listings(view).plan(view.get_class("Book"), list_request([(name, text)]), [])
    prepareQuery(listing_query(URIRef(f"{FAKE_TENANT}/registry"), plan))
    assert await listed_of(linked, view, policy, "Book") == before, "and the store is unchanged"


@pytest.mark.spec("rp-aggregate-store", "SPARQL is never built by concatenating input")
def test_the_query_is_one_construct_with_the_total_and_no_value_pasted_in(view):
    plan = Listings(view).plan(view.get_class("Book"), list_request([("label", HOSTILE)]), [])
    text = listing_query(URIRef(f"{FAKE_TENANT}/registry"), plan)
    assert text.lstrip().startswith("CONSTRUCT"), "one query for the page"
    prepareQuery(text)
    assert text.count('\\"} ; DROP ALL ; #') == text.count("DROP ALL") > 0, (
        "every use is an escaped literal"
    )


MATCH = "A listing matches a text in any of several string slots"


@pytest.mark.spec("rp-service-api", MATCH)
def test_a_text_match_is_a_pattern_of_the_count_and_the_page_and_no_match_renders_as_before(view):
    listings, book = Listings(view), view.get_class("Book")
    plain = listings.plan(book, list_request([("label", "x")]), [])
    request = list_request([("label", "x")]).model_copy(
        update={"match_text": "dun", "match_slots": ["label", "description"]}
    )
    matched = listings.plan(book, request, [])
    assert matched.match_any, "the plan holds the match"
    text = listing_query(_REGISTRY, matched)
    assert text.count("?root_qp") == 2 * 2, "the pattern is in the count and in the page"
    assert "?root_qp" not in listing_query(_REGISTRY, plain), "a listing without q is as before"
    prepareQuery(text)


STAMP_SORT = "A listing sorts by an aggregate's creation and modification times"
DCTERMS = "http://purl.org/dc/terms/"
CREATED, MODIFIED = URIRef(f"{DCTERMS}created"), URIRef(f"{DCTERMS}modified")
_REGISTRY = URIRef(f"{FAKE_TENANT}/registry")


def _sort_value(view, key: str) -> str:
    plan = Listings(view).plan(view.get_class("Book"), list_request([("sort", key)]), [])
    return str(plan_terms(_REGISTRY, plan).sort_value)


@pytest.mark.spec("rp-service-api", STAMP_SORT)
@pytest.mark.parametrize(
    ("key", "expected"),
    [
        (
            "label",
            "OPTIONAL { GRAPH ?graph { ?root <http://www.w3.org/2004/02/skos/core#prefLabel> ?value } }",
        ),
        ("-created", f"OPTIONAL {{ GRAPH ?graph {{ ?graph <{CREATED}> ?value }} }}"),
        (
            "modified",
            f"OPTIONAL {{ GRAPH ?graph {{ ?graph <{MODIFIED}> ?m }} }} "
            f"OPTIONAL {{ GRAPH ?graph {{ ?graph <{CREATED}> ?c }} }} "
            "BIND (COALESCE(?m, ?c) AS ?value)",
        ),
    ],
    ids=["slot", "created", "modified"],
)
def test_the_sort_value_is_the_slots_value_or_the_graphs_stamp(view, key, expected):
    assert " ".join(_sort_value(view, key).split()) == expected, "the pattern that binds ?value"


@pytest.mark.spec("rp-service-api", STAMP_SORT)
def test_a_listing_by_iri_has_no_sort_value(view):
    plan = Listings(view).plan(view.get_class("Book"), list_request([]), [])
    assert plan_terms(_REGISTRY, plan).sort_value is None, "no value to bind"


@pytest.mark.spec(none="design decision D-10")
def test_the_summary_joins_the_page_roots_to_the_registry_by_their_owner_first(view):
    """Fuseki reads the patterns as written: with the kind first it scans every aggregate."""
    plan = Listings(view).plan(view.get_class("Book"), list_request([]), [])
    joined = summary_query(_REGISTRY, plan).partition("OFFSET 0 }")[2]
    owner_first = (
        f"GRAPH <{_REGISTRY}> {{ ?graph <https://meaningfy.ws/ns/rdf-persistence#ownedBy> ?root ; "
    )
    assert joined.lstrip().startswith(owner_first), "the pattern on the bound ?root comes first"


HELD_BY = "A listing filters by the collections that hold its aggregates"
SHELF_A, SHELF_B = "https://example.org/t1/shelf/a1", "https://example.org/t1/shelf/b2"
BOOK_A, BOOK_B = "https://example.org/t1/book/a", "https://example.org/t1/book/b"
NO_ROOT = "FILTER (?root != ?root)"


def _patterns(view, **membership) -> str:
    plan = (
        Listings(view)
        .plan(view.get_class("Book"), list_request([]), [])
        .model_copy(update=membership)
    )
    return " ".join(str(plan_terms(_REGISTRY, plan).patterns).split())


@pytest.mark.spec("rp-service-api", HELD_BY)
@pytest.mark.parametrize(
    ("membership", "present", "absent"),
    [
        ({"held_iris": [BOOK_A, BOOK_B]}, [f"VALUES ?root {{ <{BOOK_A}> <{BOOK_B}> }}"], [NO_ROOT]),
        ({"held_iris": []}, [NO_ROOT], ["VALUES ?root"]),
        (
            {"iris": [BOOK_A], "held_iris": [BOOK_A, BOOK_B]},
            [f"VALUES ?root {{ <{BOOK_A}> }}", f"VALUES ?root {{ <{BOOK_A}> <{BOOK_B}> }}"],
            [NO_ROOT],
        ),
        (
            {"excluded_iris": [BOOK_A, BOOK_B]},
            [f"FILTER (?root NOT IN (<{BOOK_A}>, <{BOOK_B}>))"],
            [NO_ROOT, "VALUES ?root"],
        ),
        ({"excluded_iris": []}, [], ["NOT IN (<", "VALUES ?root", NO_ROOT]),
        ({"excluded_iris": None, "held_iris": None}, [], ["NOT IN (<", "VALUES ?root", NO_ROOT]),
    ],
    ids=["held", "empty-membership", "held-and-id", "excluded", "empty-excluded", "unset"],
)
def test_the_resolved_membership_joins_the_patterns_of_the_listing(
    view, membership, present, absent
):
    text = _patterns(view, **membership)
    for part in present:
        assert part in text, f"{part} is in the patterns"
    for part in absent:
        assert part not in text, f"{part} is not in the patterns"


@pytest.mark.spec("rp-service-api", HELD_BY)
def test_a_listing_with_no_membership_renders_as_before(view):
    plan = Listings(view).plan(view.get_class("Book"), list_request([("label", "x")]), [])
    with_keys = plan.model_copy(update={"held_by": None, "held_iris": None, "excluded_iris": None})
    assert plan_terms(_REGISTRY, with_keys) == plan_terms(_REGISTRY, plan), "no membership, same"


@pytest.mark.spec("rp-service-api", HELD_BY)
def test_the_query_with_a_membership_is_valid_sparql(view):
    plan = Listings(view).plan(view.get_class("Book"), list_request([]), [])
    plan = plan.model_copy(update={"held_iris": [BOOK_A, BOOK_B], "excluded_iris": [BOOK_B]})
    prepareQuery(listing_query(_REGISTRY, plan))


JOINED = "A collection filter is joined inside the listing query"
HAS_PART = f"{DCTERMS}hasPart"
HIDDEN = "https://example.org/t1/book/h/graph"
OWN_GRAPH_SHOWN = f'FILTER (IRI(CONCAT(STR(?root), "/graph")) NOT IN (<{HIDDEN}>))'


def _join(shelf: str) -> MemberJoin:
    return MemberJoin(
        join_sources=[MemberSource(source_collection=shelf, source_graph=f"{shelf}/graph")]
    )


def _joined(side: str, shelf: str) -> str:
    """D-1's pattern of one source, as the one-row table of D-2, its variables named by ``side``."""
    return (
        f"VALUES (?{side}_source ?{side}_source_graph) {{ (<{shelf}> <{shelf}/graph>) }} "
        f"GRAPH ?{side}_source_graph {{ ?{side}_source <{HAS_PART}> ?root }} "
        f'FILTER (IRI(CONCAT(STR(?root), "/graph")) NOT IN (<{HIDDEN}>))'
    )


def _left_out(shelf: str) -> str:
    return f"FILTER NOT EXISTS {{ {_joined('excluded', shelf)} }}"


@pytest.mark.spec("rp-service-api", JOINED, "a plain shelf is joined")
@pytest.mark.parametrize(
    ("membership", "expected"),
    [
        ({"held_join": _join(SHELF_A)}, [_joined("held", SHELF_A)]),
        ({"excluded_join": _join(SHELF_B)}, [_left_out(SHELF_B)]),
        (
            {"held_join": _join(SHELF_A), "excluded_join": _join(SHELF_B)},
            [_joined("held", SHELF_A), _left_out(SHELF_B)],
        ),
    ],
    ids=["held", "excluded", "both"],
)
def test_a_member_join_is_read_from_its_collection_by_the_query(view, membership, expected):
    text = _patterns(view, hidden_graphs=[HIDDEN], **membership)
    for part in expected:
        assert text.count(part) == 1, f"{part} is in the patterns once"
    assert text.count("GRAPH ?") == len(expected), "one pattern per join"
    assert "VALUES ?root" not in text, "no member IRI is listed"
    assert ("FILTER NOT EXISTS" in text) == ("excluded_join" in membership), (
        "only the excluded join negates"
    )
    plan = Listings(view).plan(view.get_class("Book"), list_request([]), [HIDDEN])
    prepareQuery(listing_query(_REGISTRY, plan.model_copy(update=membership)))


GENRE = "http://schema.org/genre"
BOOK_TYPE = "http://schema.org/Book"
POETRY = Condition(predicate=GENRE, value="poetry")


def _ruled(shelf: str, conditions=(POETRY,), **source) -> MemberSource:
    return MemberSource(
        source_collection=shelf,
        source_graph=f"{shelf}/graph",
        rule_targets=[BOOK_TYPE],
        rule_conditions=list(conditions),
        **source,
    )


def _has_part(side: str, *shelves: str) -> str:
    rows = " ".join(f"(<{shelf}> <{shelf}/graph>)" for shelf in shelves)
    return (
        f"VALUES (?{side}_source ?{side}_source_graph) {{ {rows} }} "
        f"GRAPH ?{side}_source_graph {{ ?{side}_source <{HAS_PART}> ?root }}"
    )


def _rule(side: str, n: int, conditions=(POETRY,)) -> str:
    """D-2's rule branch of the source numbered ``n``, its conditions as ``condition_patterns``.

    The member's graph is read before the registry: after it, Fuseki scans every aggregate and a
    ruled page of 10,000 held is not answered in 45 s.
    """
    graph, kind = f"?{side}_rule_graph_{n}", f"?{side}_rule_type_{n}"
    where = " ".join(str(condition_patterns("root", conditions)).split())
    body = " ".join(p for p in (f"?root a {kind} . VALUES {kind} {{ <{BOOK_TYPE}> }}", where) if p)
    return (
        f"{{ GRAPH {graph} {{ {body} }} "
        f"GRAPH <{_REGISTRY}> {{ {graph} <{v.REGISTRY_KIND}> "
        f"<{v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]}> ; <{v.REGISTRY_OWNED_BY}> ?root }} "
        f"FILTER ({graph} NOT IN (<{HIDDEN}>)) }}"
    )


OWN_GRAPH = f'FILTER (IRI(CONCAT(STR(?root), "/graph")) NOT IN (<{HIDDEN}>))'


def _held(*branches: str) -> str:
    return f"{' UNION '.join(branches)} {OWN_GRAPH}"


def _not_held(*branches: str) -> str:
    return f"FILTER NOT EXISTS {{ {_held(*branches)} }}"


@pytest.mark.spec("rp-service-api", JOINED, "a ruled shelf is joined")
@pytest.mark.parametrize(
    ("membership", "expected"),
    [
        (
            {"held_join": MemberJoin(join_sources=[_ruled(SHELF_A)])},
            [_held("{ " + _has_part("held", SHELF_A) + " }", _rule("held", 0))],
        ),
        (
            {"held_join": MemberJoin(join_sources=[_ruled(SHELF_A, conditions=())])},
            [_held("{ " + _has_part("held", SHELF_A) + " }", _rule("held", 0, conditions=()))],
        ),
        (
            {
                "held_join": MemberJoin(join_sources=[_ruled(SHELF_A)]),
                "excluded_join": MemberJoin(join_sources=[_ruled(SHELF_B)]),
            },
            [
                _held("{ " + _has_part("held", SHELF_A) + " }", _rule("held", 0)),
                _not_held("{ " + _has_part("excluded", SHELF_B) + " }", _rule("excluded", 0)),
            ],
        ),
    ],
    ids=["held", "no-equality", "both"],
)
def test_a_rule_is_a_branch_of_the_join(view, membership, expected):
    text = _patterns(view, hidden_graphs=[HIDDEN], **membership)
    for part in expected:
        assert text.count(part) == 1, f"{part} is in the patterns once"
    variables = set(re.findall(r"\?(\w+)", text)) - {"root"}
    assert all(name.startswith(("held_", "excluded_")) for name in variables), (
        "every variable a join adds is named by its join, so none is MATCHING's or the other's"
    )
    assert "VALUES ?root" not in text, "no member IRI is listed"
    plan = Listings(view).plan(view.get_class("Book"), list_request([]), [HIDDEN])
    prepareQuery(listing_query(_REGISTRY, plan.model_copy(update=membership)))


def _plain(shelf: str, **source) -> MemberSource:
    return MemberSource(source_collection=shelf, source_graph=f"{shelf}/graph", **source)


@pytest.mark.spec("rp-service-api", JOINED, "a ruled shelf is joined")
@pytest.mark.parametrize(
    ("membership", "present", "absent"),
    [
        (
            {"held_join": MemberJoin(join_sources=[_ruled(SHELF_A), _ruled(SHELF_B)])},
            [
                _held(
                    "{ " + _has_part("held", SHELF_A, SHELF_B) + " }",
                    _rule("held", 0),
                    _rule("held", 1),
                )
            ],
            [],
        ),
        (
            {
                "held_join": MemberJoin(
                    join_sources=[_ruled(SHELF_A, source_names=False), _ruled(SHELF_B)]
                )
            },
            [
                _held(
                    "{ " + _has_part("held", SHELF_B) + " }",
                    _rule("held", 0),
                    _rule("held", 1),
                )
            ],
            [f"(<{SHELF_A}>"],
        ),
        (
            {"held_join": MemberJoin(join_sources=[_ruled(SHELF_A, source_names=False)])},
            [_held(_rule("held", 0))],
            ["VALUES (?held_source"],
        ),
        (
            {"held_join": MemberJoin(join_sources=[_plain(SHELF_A, source_names=False)])},
            [NO_ROOT],
            ["GRAPH", "NOT IN"],
        ),
        (
            {"excluded_join": MemberJoin(join_sources=[_plain(SHELF_A, source_names=False)])},
            [],
            ["GRAPH", "NOT IN", "FILTER"],
        ),
    ],
    ids=["two", "one-unnamed", "rule-only", "held-none", "excluded-none"],
)
def test_several_sources_are_one_join(view, membership, present, absent):
    text = _patterns(view, hidden_graphs=[HIDDEN], **membership)
    assert text.startswith(OWN_GRAPH_SHOWN), "the root's own graph is tested first (#1193)"
    text = text.removeprefix(OWN_GRAPH_SHOWN)  # the rest is the join's
    for part in present:
        assert text.count(part) == 1, f"{part} is in the patterns once"
    for part in absent:
        assert part not in text, f"{part} is not in the patterns"
    plan = Listings(view).plan(view.get_class("Book"), list_request([]), [HIDDEN])
    prepareQuery(listing_query(_REGISTRY, plan.model_copy(update=membership)))


@pytest.mark.spec("rp-service-api", JOINED, "a deep listing of collections")
@pytest.mark.parametrize(
    ("side", "name", "opening"),
    [("held_join", "held", "{"), ("excluded_join", "excluded", "MINUS { {")],
    ids=["held", "excluded"],
)
def test_the_structure_of_a_join_is_left_out_after_its_branches(view, side, name, opening):
    # grouped with MINUS: Fuseki never answers a NOT IN of 1,000 sub-collections in time
    expected = (
        f"{opening} {_held(_has_part(name, SHELF_A))} MINUS {{ VALUES ?root {{ <{SHELF_B}> }} }} }}"
    )
    join = MemberJoin(join_sources=[_plain(SHELF_A)], join_structure=[SHELF_B])
    text = _patterns(view, hidden_graphs=[HIDDEN], **{side: join})
    assert text.count(expected) == 1, "left out after the branches, inside the join"
    assert text.count(SHELF_B) == 1, "the structure is named once"


def _answer(stamps: dict[int, tuple[datetime, datetime | None]]) -> Graph:
    """An answer graph: per book number, the ``(created, modified)`` of its graph."""
    answer = Graph()
    for n, (created, modified) in stamps.items():
        root = URIRef(DEFAULT_IRIS.aggregate(FAKE_TENANT, "book", "books", str(UUID(int=n))))
        graph = graph_iri(root)
        answer.add((graph, v.VERSION, Literal("1")))
        answer.add((graph, CREATED, Literal(created)))
        if modified is not None:
            answer.add((graph, MODIFIED, Literal(modified)))
    return answer


@pytest.mark.spec("rp-service-api", STAMP_SORT)
@pytest.mark.parametrize(
    ("key", "order"),
    [
        ("created", [1, 2, 3]),
        ("-created", [3, 2, 1]),
        ("modified", [2, 3, 1]),
        ("-modified", [1, 3, 2]),
    ],
)
def test_items_of_orders_by_the_modified_stamp_else_the_created_one(view, key, order):
    day = lambda n: datetime(2026, 11, n, tzinfo=UTC)  # noqa: E731
    # book 1 was created first and changed last, so only `modified` moves it
    answer = _answer({1: (day(1), day(20)), 2: (day(2), None), 3: (day(3), None)})
    plan = Listings(view).plan(view.get_class("Book"), list_request([("sort", key)]), [])
    got = [UUID(str(root).rsplit("/", 1)[1]).int for root, _ in items_of(answer, plan)]
    assert got == order, "a graph with no modified stamp sorts by its created one"


class Clock:
    """A clock the test moves, so the stamps differ without a sleep."""

    def __init__(self) -> None:
        self.at = datetime(2026, 11, 8, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.at

    def pass_days(self, days: int) -> None:
        self.at += timedelta(days=days)


@pytest.fixture
async def chronicle(policy) -> Session:
    """Books 3, 1, 4, 2 created a day apart in that order; book 3, the oldest, changed ten days later."""
    clock, store = Clock(), FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    session = Session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=policy.tenant,
        principal=FAKE_PRINCIPAL,
        clock=clock,
        iris=policy.iris,
    )
    versions = {}
    for n in (3, 1, 4, 2):
        iri, triples = book(policy, n, f"Book {n}")
        versions[n] = await session.add_graph(iri, triples)
        clock.pass_days(1)
    clock.pass_days(10)
    iri, triples = book(policy, 3, "Book 3, changed")
    await session.replace_graph(iri, triples, versions[3])
    return session


def _page_plan(view, *params: tuple[str, str]):
    return Listings(view).plan(view.get_class("Book"), list_request(list(params)))


@pytest.mark.spec("rp-service-api", STAMP_SORT, "newest first")
@pytest.mark.spec("rp-service-api", STAMP_SORT, "last changed first")
@pytest.mark.parametrize(
    ("key", "numbers"),
    [
        ("created", [3, 1, 4, 2]),
        ("-created", [2, 4, 1, 3]),
        ("modified", [1, 4, 2, 3]),
        ("-modified", [3, 2, 4, 1]),
    ],
)
async def test_every_answer_lists_in_the_order_of_the_stamp(chronicle, view, policy, key, numbers):
    plan = _page_plan(view, ("sort", key))
    by_graph = [policy.number(root) for root, _ in items_of(await chronicle.page(plan), plan)]
    assert by_graph == numbers, "the CONSTRUCT answer"
    keyset = await chronicle.catalogue.page(plan)
    assert [policy.number(str(root)) for root, _ in keyset.items] == numbers, "the keyset answer"


@pytest.mark.spec("rp-service-api", STAMP_SORT, "by cursor")
async def test_a_keyset_walk_over_the_newest_first_repeats_and_skips_none(chronicle, view, policy):
    plan = _page_plan(view, ("sort", "-created"), ("limit", "1"))
    seen, after = [], None
    while True:
        page = await chronicle.catalogue.page(plan.replaced(after=after))
        seen += [policy.number(str(root)) for root, _ in page.items]
        if page.next_after is None:
            break
        after = position_after(next_cursor(plan, page.next_after), plan)
    assert seen == [2, 4, 1, 3], (
        "each book once, newest first, the cursor's key read back as a time"
    )
