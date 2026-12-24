"""The listing plan, its request and its query: families, paths, any-of, order and items (assurance-retrofit 5.5)."""

import pytest
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, Literal, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.sparql_patterns import order_by
from rdf_persistence.persistence.services.any_of_patterns import any_of_patterns
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    Filter,
    ListPlan,
    ListRequest,
    MemberJoin,
    MemberSource,
)
from rdf_persistence.persistence.services.list_parameters import http_list_request
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.listing_conditions import condition_patterns
from rdf_persistence.persistence.services.listing_query import items_of, listing_query
from rdf_persistence.persistence.services.text_match import contains_condition, match_patterns
from rdf_persistence.persistence.services.typed_values import typed_value
from rdf_persistence.schema.services import vocabulary as v

pytestmark = pytest.mark.spec(
    "rp-service-api", "A route serves its class's subclasses as themselves", confidence="medium"
)

SCHEMA = """
id: https://example.org/shelves
name: shelves
prefixes:
  linkml: https://w3id.org/linkml/
  ex: https://example.org/shelves/
default_prefix: ex
default_range: string
imports:
  - linkml:types
classes:
  AggregateRoot: {mixin: true}
  Person:
    mixins: [AggregateRoot]
    attributes:
      name: {}
  Poet:
    is_a: Person
    attributes:
      penname: {}
      mentor: {range: Person}
  Home:
    mixins: [AggregateRoot]
    annotations: {graph: meta}
    attributes:
      title: {}
  Book:
    mixins: [AggregateRoot]
    attributes:
      heading: {}
      author: {range: Person}
      home: {range: Home}
      pages: {range: integer}
  Novel:
    is_a: Book
    attributes:
      saga: {}
      editor: {range: Person}
"""
EX = "https://example.org/shelves/"
BOOK = EX + "Book"
REGISTRY = URIRef("https://example.org/t/registry")
HIDDEN = "https://example.org/t/books/1/graph"


@pytest.fixture(scope="module")
def view() -> SchemaView:
    return SchemaView(SCHEMA)


def plan_for(view: SchemaView, **request: object) -> ListPlan:
    return Listings(view).plan(view.get_class("Book"), ListRequest(**request))


@pytest.mark.parametrize(
    ("request_", "via"),
    [
        ({"filters": [Filter(slot="saga", value="x")]}, None),
        ({"filters": [Filter(slot="editor.name", value="x")]}, [EX + "editor"]),
    ],
    ids=["a-subclass-slot", "a-subclass-reference-first-in-a-path"],
)
def test_the_listed_class_is_filtered_with_the_slots_of_its_family(view, request_, via) -> None:
    [condition] = plan_for(view, **request_).conditions

    assert condition.via == via, "the filter is accepted and keeps its hops"


@pytest.mark.parametrize(
    "request_",
    [{"sort": "saga"}, {"match_slots": ["saga"], "match_text": "x"}],
    ids=["sort", "text-match"],
)
def test_the_listed_class_is_sorted_and_matched_on_the_slots_of_its_family(view, request_) -> None:
    plan = plan_for(view, **request_)

    assert plan.sort_by or plan.match_any, "a subclass slot is offered"


@pytest.mark.parametrize(
    "path",
    ["author.penname", "author.mentor.name"],
    ids=["a-subclass-slot-last", "a-subclass-reference-past-a-hop"],
)
def test_past_a_hop_only_the_slots_of_the_class_reached_are_offered(view, path: str) -> None:
    with pytest.raises(BadQuery, match="Person has no slot"):
        plan_for(view, filters=[Filter(slot=path, value="x")])


@pytest.mark.parametrize(
    ("request_", "named"),
    [
        ({"filters": [Filter(slot="home.title", value="x")]}, "home"),
        ({"filters": [Filter(slot="heading", value="x", contains=True, absent=True)]}, "heading"),
        ({"match_slots": ["heading"]}, "heading"),
    ],
    ids=["a-path-to-the-tenant-root", "contains-and-absent", "a-text-match-without-text"],
)
def test_a_refused_listing_names_the_slot(view, request_, named: str) -> None:
    with pytest.raises(BadQuery, match=named):
        plan_for(view, **request_)


def test_the_plan_keeps_the_iris_asked(view) -> None:
    assert plan_for(view, iris=[EX + "b1"]).iris == [EX + "b1"], "the plan lists those roots"


def test_a_contains_condition_on_a_slot_of_no_text_names_it(view) -> None:
    pages = view.induced_slot("pages", "Book")

    with pytest.raises(BadQuery, match="'pages'"):
        contains_condition(view, view.get_class("Book"), pages, "1")


@pytest.mark.parametrize(
    ("slot", "text"),
    [("author", "not an iri"), ("pages", "many")],
    ids=["no-iri", "no-integer"],
)
def test_a_refused_value_is_named(view, slot: str, text: str) -> None:
    with pytest.raises(BadQuery, match=text):
        typed_value(view, view.induced_slot(slot, "Book"), text)


@pytest.mark.parametrize(
    ("conditions", "part"),
    [([], ""), ([Condition(predicate=EX + "heading", value="du", contains=True)], '"du"')],
    ids=["none", "one"],
)
def test_the_text_match_renders_the_conditions_it_is_given(conditions, part: str) -> None:
    text = str(match_patterns("root", conditions))

    assert (part in text) if part else (text == ""), "no conditions, no pattern"


@pytest.mark.parametrize(
    ("params", "named"),
    [
        ([("q", "a"), ("q", "b"), ("q_in", "heading")], "q must be given once"),
        ([("q", "a")], "q_in"),
    ],
    ids=["q-twice", "q-without-q_in"],
)
def test_a_refused_text_match_names_the_parameter(params, named: str) -> None:
    with pytest.raises(BadQuery, match=named):
        http_list_request(params, str)


AUTHOR_NAME = Condition(predicate=EX + "name", value="x", via=[EX + "author"])


def test_an_any_of_condition_is_in_the_query_and_skips_the_hidden_graphs() -> None:
    any_of = [AUTHOR_NAME.model_copy(update={"any_of": ["x", "y"]})]
    plan = ListPlan(target=BOOK, limit=5, offset=0, any_of=any_of, hidden_graphs=[HIDDEN])

    text = listing_query(REGISTRY, plan)

    assert str(any_of_patterns("root", any_of, [HIDDEN])) in text, "one of the values must hold"


def test_a_rule_of_a_joined_collection_crosses_no_hidden_graph() -> None:
    source = MemberSource(
        source_collection=EX + "c",
        source_graph=EX + "c/graph",
        rule_targets=[BOOK],
        rule_conditions=[AUTHOR_NAME],
    )
    plan = ListPlan(
        target=BOOK,
        limit=5,
        offset=0,
        held_join=MemberJoin(join_sources=[source]),
        hidden_graphs=[HIDDEN],
    )

    text = listing_query(REGISTRY, plan)

    assert str(condition_patterns("root", [AUTHOR_NAME], [HIDDEN])) in text, "hops skip hidden"


def test_equal_sort_values_are_ordered_by_iri_ascending() -> None:
    plan = ListPlan(target=BOOK, limit=5, offset=0, sort_by=EX + "heading", descending=True)

    text = listing_query(REGISTRY, plan)

    assert str(order_by(("key", True), ("root", False))) in text, "the IRI breaks ties upwards"


def _answer(values: dict[str, object]) -> Graph:
    """What a listing query answers: each root in its graph with its version and its sort value."""
    answer = Graph()
    for name, value in values.items():
        root = URIRef(f"{EX}books/{name}")
        graph = URIRef(f"{root}/graph")
        for subject, predicate, obj in (
            (graph, v.VERSION, Literal("1")),
            (root, URIRef(EX + "heading"), value),
        ):
            answer.add((subject, predicate, obj))
            answer.add((subject, v.LISTED_IN, graph))
    return answer


def _plan_by_heading() -> ListPlan:
    return ListPlan(target=BOOK, limit=5, offset=0, sort_by=EX + "heading")


@pytest.mark.parametrize(
    "values",
    [
        {"b": Literal(9), "a": Literal(10)},
        {"b": URIRef(EX + "1"), "a": URIRef(EX + "2")},
    ],
    ids=["numbers-by-value", "iris-by-their-text"],
)
def test_items_are_ordered_by_the_sort_values(values) -> None:
    items = items_of(_answer(values), _plan_by_heading())

    assert [root.rsplit("/", 1)[1] for root, _ in items] == ["b", "a"], "smallest value first"


def test_an_item_holds_its_triples_without_the_listing_marks() -> None:
    [(root, graph)] = items_of(_answer({"a": Literal("x")}), _plan_by_heading())

    assert set(graph) == {
        (URIRef(f"{root}/graph"), v.VERSION, Literal("1")),
        (root, URIRef(EX + "heading"), Literal("x")),
    }, "the aggregate's statements only"
