"""A listing filter with several values: planned apart from the conditions, typed per value, rendered in one EXISTS (D-1, D-7)."""

import pytest
from rdflib import XSD, Literal, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.sparql import SparqlTerm, term
from rdf_persistence.core.domain.sparql_patterns import hop_patterns
from rdf_persistence.iris.domain.layout import GRAPH_SUFFIX
from rdf_persistence.persistence.services.any_of_patterns import any_of_patterns
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    Filter,
    ListRequest,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import TOY_SCHEMA

pytestmark = pytest.mark.spec(
    "rp-service-api", "A listing filter takes any of several values of one slot"
)

LIB = "https://example.org/ns/library#"
SCHEMA_ORG = "http://schema.org/"
LABEL = "http://www.w3.org/2004/02/skos/core#prefLabel"
HIDDEN = URIRef("https://example.org/hidden")


@pytest.fixture(scope="module")
def view():
    return load_schema(TOY_SCHEMA)


@pytest.fixture(scope="module")
def listings(view) -> Listings:
    return Listings(view)


def planned(listings, view, *filters: Filter):
    return listings.plan(
        view.get_class("Book"), ListRequest(limit=50, offset=0, filters=[*filters])
    )


def any_of(slot: str, *values: str) -> Filter:
    ordered = sorted(values)
    return Filter(slot=slot, value=ordered[0], any_of=ordered)


def test_each_value_is_typed_as_one_value_is_and_the_plan_holds_it_in_any_of(listings, view):
    plan = planned(
        listings, view, any_of("genre", "fiction", "poetry"), Filter(slot="isbn", value="1")
    )
    assert [c.value for c in plan.conditions or []] == ["1"], "a plain filter stays a condition"
    [condition] = plan.any_of or []
    assert condition.any_of == [f"{SCHEMA_ORG}Fiction", f"{SCHEMA_ORG}Poetry"], (
        "each value is typed by the range of the slot, in the order given"
    )
    assert (condition.predicate, condition.reference) == (f"{SCHEMA_ORG}genre", True), (
        "the slot's predicate; reference shared by every value"
    )


def test_a_literal_slot_shares_one_datatype_across_its_values(listings, view):
    [condition] = (
        planned(listings, view, any_of("published", "2020-01-31", "2021-02-01")).any_of or []
    )
    assert (condition.any_of, condition.datatype) == (
        ["2020-01-31", "2021-02-01"],
        str(XSD.date),
    ), "the lexical forms and their shared datatype"


def test_a_plan_without_an_any_of_filter_holds_none(listings, view):
    plan = planned(listings, view, Filter(slot="isbn", value="1"))
    assert plan.any_of is None, "no any_of slot unless a filter has one"


def test_a_path_any_of_filter_is_typed_on_its_last_slot_with_the_hops_as_via(listings, view):
    [condition] = planned(listings, view, any_of("written_by.label", "x", "y")).any_of or []
    assert (condition.predicate, condition.any_of, condition.via) == (
        LABEL,
        ["x", "y"],
        [f"{LIB}writtenBy"],
    ), "a path is resolved as for one value"


def test_a_value_is_expanded_alone_when_the_slot_holds_an_iri(listings, view):
    seen: list[str] = []

    def expand(text: str) -> str:
        seen.append(text)
        return f"https://example.org/a/{text}"

    plan = listings.plan(
        view.get_class("Book"),
        ListRequest(limit=50, offset=0, filters=[any_of("written_by", "1", "2")]),
        expand_iri=expand,
    )
    assert seen == ["1", "2"], "the expander is asked for each value"
    assert [c.any_of for c in plan.any_of or []] == [
        ["https://example.org/a/1", "https://example.org/a/2"]
    ], "each is expanded"


@pytest.mark.spec(
    "rp-service-api", "A listing filter takes any of several values of one slot", "one bad value"
)
@pytest.mark.parametrize(
    ("slot", "values"),
    [
        pytest.param("published", ("1922-02-02", "soon"), id="a-date-and-a-word"),
        pytest.param("genre", ("fiction", "nonsense"), id="an-enum-and-a-non-member"),
        pytest.param("written_by", ("https://example.org/a/1", "not an iri"), id="an-iri-slot"),
    ],
)
def test_one_value_that_is_not_a_value_of_the_slot_is_a_bad_query(listings, view, slot, values):
    with pytest.raises(BadQuery):
        planned(listings, view, any_of(slot, *values))


GENRE = Condition(
    predicate=f"{SCHEMA_ORG}genre",
    value=f"{SCHEMA_ORG}Fiction",
    reference=True,
    any_of=[f"{SCHEMA_ORG}Fiction", f"{SCHEMA_ORG}Poetry"],
)
YEARS = Condition(
    predicate=f"{SCHEMA_ORG}datePublished",
    value="1",
    datatype=str(XSD.integer),
    any_of=["1", "2"],
)
PATH = Condition(predicate=LABEL, value="x", via=[f"{LIB}writtenBy"], any_of=["x", "y"])


def test_a_condition_renders_its_values_in_a_values_inside_an_exists():
    got = any_of_patterns("root", [GENRE], [])
    assert got == SparqlTerm(
        f"FILTER EXISTS {{ ?root <{SCHEMA_ORG}genre> ?root_a0 . "
        f"VALUES ?root_a0 {{ <{SCHEMA_ORG}Fiction> <{SCHEMA_ORG}Poetry> }} }}"
    ), "one EXISTS, one VALUES of the typed terms: one row per root"


def test_a_literal_value_is_rendered_with_its_datatype_and_each_condition_has_its_variables():
    got = any_of_patterns("root", [GENRE, YEARS], [])
    one, two = term(Literal("1", datatype=XSD.integer)), term(Literal("2", datatype=XSD.integer))
    assert str(got).endswith(
        f"FILTER EXISTS {{ ?root <{SCHEMA_ORG}datePublished> ?root_a1 . "
        f"VALUES ?root_a1 {{ {one} {two} }} }}"
    ), "the second condition has its own variable and typed literals"
    assert "?root_a0" in got, "the first keeps its own"


def test_a_path_condition_tests_its_values_on_the_last_hop_inside_the_nesting():
    inner = SparqlTerm(
        f"?root_a0_1 <{LABEL}> ?root_a0_v . VALUES ?root_a0_v {{ {term(Literal('x'))} {term(Literal('y'))} }}"
    )
    nested = hop_patterns(
        "root", URIRef(f"{LIB}writtenBy"), "root_a0_1", GRAPH_SUFFIX, [HIDDEN], inner
    )
    assert any_of_patterns("root", [PATH], [str(HIDDEN)]) == SparqlTerm(
        f"FILTER EXISTS {{ {nested} }}"
    ), "the hop nesting of a path condition, hiding the hidden graphs, holding the VALUES"


def test_no_condition_renders_nothing():
    assert any_of_patterns("root", [], []) == SparqlTerm(""), "an empty plan adds no pattern"
